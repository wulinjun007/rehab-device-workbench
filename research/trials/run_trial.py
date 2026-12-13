#!/usr/bin/env python3
"""实测台。跑实验和判结果是分开的两步，谁都可以只跑第二步复核。

    .venv/bin/python run_trial.py run T3 T4     # 真跑模型，只负责产出原始日志
    .venv/bin/python run_trial.py verify        # 只读原始日志，重新判一遍，写 out/results.json

原始证据有两份：
    out/node_calls.jsonl     每个节点每次进出追加一行，带进程号
    out/checkpoints.sqlite   LangGraph 检查点（审计事件存在 state.events 里）
"""
import collections
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
PY = str(HERE / ".venv" / "bin" / "python")
THREADS = {"T2": "T2-handoff", "T3": "T3-timeout", "T4": "T4-return"}


# ───────────── 原始证据读取 ─────────────

def calls(thread):
    """{节点: {"calls": 次数, "pids": [按调用顺序的进程号]}}"""
    c = collections.defaultdict(lambda: {"calls": 0, "pids": []})
    for ln in (OUT / "node_calls.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(ln)
        if d["thread"] == thread:
            c[d["node"]]["calls"] += 1
            c[d["node"]]["pids"].append(d["pid"])
    return dict(c)


def state_of(thread):
    import graph_trial as g  # noqa: PLC0415
    return g.build().get_state({"configurable": {"thread_id": thread, "trial": "peek"}}).values


def evidence(thread):
    st = state_of(thread)
    ev = st.get("events") or []
    gen = [e for e in ev if e.get("node") == "generate" and "attempt" in e]      # 真正的生成事件
    fail = [e for e in ev if e.get("node") == "generate" and "attempt" not in e]  # 「远程调用失败 → 回退」事件
    return {"events": ev,
            "generate_events": gen,
            "fallback_events": fail,
            "deidentify_events": [e for e in ev if e.get("node") == "deidentify"],
            "gen_feedback": [{"attempt": e.get("attempt"), "pid_note": "", "feedback_in": e.get("feedback_in", "")} for e in gen],
            "artifact": json.loads((OUT / "artifacts" / f"{thread}.json").read_text(encoding="utf-8")) if (OUT / "artifacts" / f"{thread}.json").exists() else None}


# ───────────── 判结果（只读日志） ─────────────

def verify():
    res = json.loads((OUT / "results.json").read_text(encoding="utf-8")) if (OUT / "results.json").exists() else {}
    stub = (res.get("T3") or {}).get("stub_requests", [])
    rows = {}
    for t, th in THREADS.items():
        if not (OUT / "node_calls.jsonl").exists():
            continue
        c, e = calls(th), evidence(th)
        if "deidentify" not in c:
            continue
        start_pid = c["deidentify"]["pids"][0]
        if t == "T2":
            checks = {
                "脱敏节点只跑了一次": c["deidentify"]["calls"] == 1 and len(e["deidentify_events"]) == 1,
                "恢复后生成/归一化/核对/复核都没有重跑": all(set(c[k]["pids"]) == {start_pid} for k in ("generate", "normalize", "rule_check", "llm_review")),
                "审查节点：挂起时进一次，恢复时重入一次": c["therapist_review"]["calls"] == 2 and len(set(c["therapist_review"]["pids"])) == 2,
                "报告只生成一次，且在恢复进程里": c["report"]["calls"] == 1 and c["report"]["pids"][0] != start_pid,
                "恢复前的处方原文还在": bool(state_of(th).get("prescription_raw")),
                "报告文件已落盘": e["artifact"] is not None}
            extra = {"node_calls": c, "resume_seconds": None}
        elif t == "T3":
            checks = {
                "远程链路确实超时了": len(e["fallback_events"]) >= 1 and all("远程调用失败" in x["what"] for x in e["fallback_events"]),
                "每次超时都回退到了本地模型": all(g["model"] == "qwen2.5-coder:7b" and g["fallback"] for g in e["generate_events"]),
                "发往远程的请求里没有身份信息": bool(stub) and all(not x["pii_in_request"] for x in stub),
                "超时没有触发脱敏节点重跑": c["deidentify"]["calls"] == 1,
                "超时后工作流走到了人工审查": c["therapist_review"]["calls"] >= 1,
                "最终报告已落盘": e["artifact"] is not None}
            extra = {"node_calls": c, "timeout_seconds_each": [round(x["seconds"], 2) for x in e["fallback_events"]],
                     "wasted_on_repeated_timeouts": round(sum(x["seconds"] for x in e["fallback_events"][1:]), 2),
                     "remote_is_real_model": False, "stub_requests": stub}
        else:
            g4 = e["generate_events"][-1] if e["generate_events"] else {}
            comment = ((res.get("T4") or {}).get("comment") or (HERE / "t4_comment.txt").read_text(encoding="utf-8").strip())
            checks = {
                "退回后重新生成了恰好一次": c["generate"]["calls"] >= 2 and c["generate"]["pids"][-1] != start_pid and len(set(c["generate"]["pids"])) == 2,
                "退回没有重跑脱敏节点": c["deidentify"]["calls"] == 1 and len(e["deidentify_events"]) == 1,
                "退回意见进入了下一版生成": any(comment[:12] in f["feedback_in"] for f in e["gen_feedback"]),
                "最终报告已落盘": e["artifact"] is not None}
            extra = {"node_calls": c, "comment": comment,
                     "final_check": {k: (e["artifact"] or {}).get("check", {}).get(k) for k in ("S1", "S2", "S3", "S5", "S6")}}
        res[t] = {**(res.get(t) or {}), "thread": th, "checks": checks, **extra}
        rows[t] = checks
    res["_baseline"] = baseline_table()
    (OUT / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    for t, checks in rows.items():
        print(f"== {t} {THREADS[t]}")
        for k, v in checks.items():
            print(f"   [{'PASS' if v else 'FAIL'}] {k}")


def baseline_table():
    out = []
    for tag in ("t0_baseline", "t0_baseline_v2", "t0_baseline_v3"):
        p = OUT / f"{tag}.json"
        if not p.exists():
            continue
        for r in json.loads(p.read_text(encoding="utf-8")):
            c = r["check"] or {}
            out.append({"prompt": r["prompt_version"], "decoding": r.get("decoding", "json"), "model": r["model"], "run": r["run"],
                        "seconds": r["seconds"], "tok_s": (r.get("model_meta") or {}).get("tokens_per_second"),
                        "eval_count": (r.get("model_meta") or {}).get("eval_count"),
                        "S1": bool(c.get("S1", {}).get("pass")), "S2": bool(c.get("S2", {}).get("pass")),
                        "S3": bool(c.get("S3", {}).get("pass")), "S5": bool(c.get("S5", {}).get("pass")), "S6": bool(c.get("S6", {}).get("pass")),
                        "problems": (c.get("S2", {}).get("violations") or []) + ([c["S1"]["why"]] if c.get("S1", {}).get("why") else [])})
    return out


# ───────────── 真跑 ─────────────

def run(*args):
    t = time.time()
    r = subprocess.run([PY, str(HERE / "graph_trial.py"), *args], capture_output=True, text=True, timeout=1800)
    line = [ln for ln in r.stdout.splitlines() if ln.startswith("SUMMARY ")]
    if r.returncode or not line:
        raise RuntimeError(f"{args}\n{r.stderr[-1500:]}")
    return {"cmd": args[0], "seconds": round(time.time() - t, 2), "summary": json.loads(line[-1][8:])}


def do_run(which):
    res = json.loads((OUT / "results.json").read_text(encoding="utf-8")) if (OUT / "results.json").exists() else {}
    ok = json.dumps({"decision": "通过"}, ensure_ascii=False)
    for t in which:
        th = THREADS[t]
        if t == "T2":
            steps = [run("start", "--thread", th, "--trial", "T2", "--route", "local"),
                     run("resume", "--thread", th, "--trial", "T2", "--decision", ok)]
        elif t == "T3":
            import remote_stub  # noqa: PLC0415
            srv, base = remote_stub.start()
            remote_stub.LOG.clear()
            steps = [run("start", "--thread", th, "--trial", "T3", "--route", "remote", "--stub", base, "--timeout", "4"),
                     run("resume", "--thread", th, "--trial", "T3", "--decision", ok)]
            stub = remote_stub.LOG[:]
            srv.shutdown()
            res["T3"] = {**(res.get("T3") or {}), "stub_requests": stub}
        else:
            comment = (HERE / "t4_comment.txt").read_text(encoding="utf-8").strip()
            back = json.dumps({"decision": "退回", "comment": comment}, ensure_ascii=False)
            steps = [run("start", "--thread", th, "--trial", "T4", "--route", "local"),
                     run("resume", "--thread", th, "--trial", "T4", "--decision", back),
                     run("resume", "--thread", th, "--trial", "T4", "--decision", ok)]
            res["T4"] = {**(res.get("T4") or {}), "comment": comment}
        res[t] = {**res.get(t, {}), "thread": th, "steps": steps}
        (OUT / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        for s in steps:
            print(f"   {s['cmd']:7} {s['seconds']:7.2f}s attempts={s['summary']['attempts']} next={s['summary']['next']} fallback={s['summary']['fallback']}")


if __name__ == "__main__":
    if sys.argv[1] == "verify":
        verify()
    else:
        do_run(sys.argv[2:])
