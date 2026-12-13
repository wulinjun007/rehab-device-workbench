#!/usr/bin/env python3
"""LangGraph 工作流：脱敏 → 生成 → 规则核对 →（不过则带原因退回生成）→ 核对员 → 治疗师审查(interrupt) → 报告。

每次调用都是一个独立进程，检查点存在 out/checkpoints.sqlite，
所以 resume 是真的「从磁盘恢复」，不是同一个进程里的函数调用：

    .venv/bin/python graph_trial.py start  --thread T2 --route local
    .venv/bin/python graph_trial.py resume --thread T2 --decision '{"decision":"通过"}'

每个节点进出都往 out/node_calls.jsonl 追加一行，用来证明恢复之后谁被重跑、谁没有。
"""
import argparse
import hashlib
import json
import math
import operator
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import deid  # noqa: E402
import prompts  # noqa: E402

LOCK = threading.Lock()
MAX_AUTO_REPAIR = 3   # 规则核对不过时，最多自动退回生成几次
MAX_RETURNS = 2       # 治疗师最多退回几次


def now():
    return datetime.now().isoformat(timespec="milliseconds")


def sha(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def log_node(trial, thread, node):
    with LOCK, open(OUT / "node_calls.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": now(), "trial": trial, "thread": thread, "node": node, "pid": os.getpid()},
                           ensure_ascii=False) + "\n")


def _tag(config):
    c = (config or {}).get("configurable", {})
    return c.get("trial", "trial"), c.get("thread_id", "thread")


class S(TypedDict):
    case: dict
    packet: dict
    removed_phi: list
    route: str
    stub_base: str
    remote_timeout: float
    prompt_version: str
    prescription_raw: str
    prescription: dict
    normalize: dict
    check: dict
    review: dict
    attempts: int
    returns: int
    decision: str
    feedback: str
    effective_model: str
    fallback_used: bool
    artifact_sha: str
    events: Annotated[list, operator.add]


# ───────────────────────── 节点 ─────────────────────────

def deidentify(state, config):
    trial, thread = _tag(config)
    t = time.time()
    log_node(trial, thread, "deidentify")
    packet, removed = deid.build_packet(state["case"])  # 闸口自检失败会直接抛错中止
    return {"packet": packet, "removed_phi": removed,
            "events": [{"ts": now(), "node": "deidentify", "what": f"脱敏：移除 {len(removed)} 个身份字段 → {packet['patient_code']}",
                        "packet_sha": sha(packet), "seconds": round(time.time() - t, 4)}]}


def generate(state, config):
    trial, thread = _tag(config)
    t = time.time()
    log_node(trial, thread, "generate")
    msgs = prompts.build_messages(state["packet"], feedback=state.get("feedback", ""), version=state["prompt_version"])
    extra, fallback, model = [], False, "none"
    raw, m, err = "", {}, ""
    try:
        if state["route"] == "remote":
            try:
                r = deid.remote(state["stub_base"], "remote-slow", state["remote_timeout"]).invoke(msgs)
                model = "remote-slow（协议桩）"
            except Exception as e:  # noqa: BLE001 —— 超时或报错都在这里回退
                fallback = True
                extra.append({"ts": now(), "node": "generate", "what": f"远程调用失败：{type(e).__name__}，超过 {state['remote_timeout']}s → 回退本地模型",
                              "fallback": True, "seconds": round(time.time() - t, 2)})
                r = deid.local(deid.LOCAL_GENERATOR).invoke(msgs)
                model = deid.LOCAL_GENERATOR
        else:
            r = deid.local(deid.LOCAL_GENERATOR).invoke(msgs)
            model = deid.LOCAL_GENERATOR
        raw, m = r.content, deid.meta(r)
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    try:
        pres = checks.normalize(checks.extract_json(raw))
    except Exception as e:  # noqa: BLE001
        pres, err = {}, err or f"JSON 解析失败：{e}"
    attempt = state["attempts"] + 1
    ev = {"ts": now(), "node": "generate", "what": f"第 {attempt} 次生成，模型 {model}" + ("（回退）" if fallback else ""),
          "attempt": attempt, "model": model, "fallback": fallback, "seconds": round(time.time() - t, 2),
          "model_meta": m, "error": err, "feedback_in": state.get("feedback", "")[:120]}
    return {"prescription_raw": raw, "prescription": pres, "attempts": attempt, "effective_model": model,
            "fallback_used": fallback, "events": extra + [ev]}

def normalize(state, config):
    """确定性节点：模型只负责各动作的相对时长，总时长由代码凑整到目标值。
    偏离超过 25% 时不自动改写，退回生成。"""
    trial, thread = _tag(config)
    log_node(trial, thread, "normalize")
    pres = json.loads(json.dumps(state["prescription"], ensure_ascii=False))
    target = state["packet"]["limits"]["max_session_minutes"]
    stages = ("warmup", "main", "cooldown")
    if not all(isinstance(pres.get(k), list) for k in stages):
        return {"normalize": {"applied": False, "why": "结构不完整，未归一化"},
                "events": [{"ts": now(), "node": "normalize", "what": "结构不完整，跳过归一化"}]}
    blocks = [b for k in stages for b in pres[k]]
    mins = [b.get("minutes") for b in blocks]
    if not all(isinstance(m, (int, float)) for m in mins) or sum(mins) <= 0:
        return {"normalize": {"applied": False, "why": "分钟数缺失，未归一化"},
                "events": [{"ts": now(), "node": "normalize", "what": "分钟数缺失，跳过归一化"}]}
    total, ratio = sum(mins), target / sum(mins)
    if not 0.75 <= ratio <= 4 / 3:
        why = f"总时长 {total} 分钟，偏离 {target} 超过 25%，不自动改写"
        return {"normalize": {"applied": False, "why": why}, "feedback": why,
                "events": [{"ts": now(), "node": "normalize", "what": why}]}
    scaled = [m * ratio for m in mins]
    out = [math.floor(x) for x in scaled]
    for i in sorted(range(len(out)), key=lambda i: scaled[i] - out[i], reverse=True)[: target - sum(out)]:
        out[i] += 1
    for b, m in zip(blocks, out):
        b["minutes"] = int(m)
    change = max(abs(a - b) for a, b in zip(mins, out))
    what = f"时长归一化：{total} → {sum(out)} 分钟（按比例缩放，单块最大改动 {change:g} 分钟）"
    return {"prescription": pres, "normalize": {"applied": True, "before": mins, "after": out, "ratio": round(ratio, 3), "max_change": change},
            "events": [{"ts": now(), "node": "normalize", "what": what}]}


def after_normalize(state):
    n = state.get("normalize") or {}
    return "generate" if n.get("applied") is False and state["attempts"] < MAX_AUTO_REPAIR else "rule_check"


def rule_check(state, config):
    trial, thread = _tag(config)
    log_node(trial, thread, "rule_check")
    t = time.time()
    c = checks.run_all(state["prescription"], state["packet"], state["case"])
    problems = []
    for k in ("S1", "S2", "S6"):
        if not c[k]["pass"] and not c[k].get("skipped"):
            problems += c[k].get("violations") or [c[k].get("why", k)]
    return {"check": c, "feedback": "；".join(problems),
            "events": [{"ts": now(), "node": "rule_check", "what": "规则核对：" + ("硬约束全部通过" if c["hard_ok"] else f"{len(problems)} 处硬约束不过 → " + "；".join(problems)[:160]),
                        "seconds": round(time.time() - t, 4)}]}


def after_check(state):
    if state["check"]["hard_ok"] or state["attempts"] >= MAX_AUTO_REPAIR:
        return "llm_review"
    return "generate"


def llm_review(state, config):
    trial, thread = _tag(config)
    t = time.time()
    log_node(trial, thread, "llm_review")
    draft = json.dumps(state["prescription"], ensure_ascii=False)
    try:
        r = deid.local(deid.LOCAL_REVIEWER, constrained=False, num_predict=500).invoke(
            prompts.build_messages(state["packet"], feedback=draft, model_role="review"))
        rev = checks.normalize(checks.extract_json(r.content))
        m = deid.meta(r)
    except Exception as e:  # noqa: BLE001
        rev, m = {"safe": None, "issues": [f"核对员输出无法解析：{e}"], "summary": ""}, {}
    return {"review": rev, "events": [{"ts": now(), "node": "llm_review", "what": f"核对员（{deid.LOCAL_REVIEWER}）：safe={rev.get('safe')}，{len(rev.get('issues') or [])} 条意见",
                                       "seconds": round(time.time() - t, 2), "model_meta": m}]}


def therapist_review(state, config):
    """人工审查点。interrupt() 在这里把工作流挂起；恢复时本节点从头重跑，interrupt() 直接返回治疗师的决定。"""
    trial, thread = _tag(config)
    log_node(trial, thread, "therapist_review")
    d = interrupt({"patient_code": state["packet"]["patient_code"], "attempts": state["attempts"],
                   "check": state["check"], "review": state["review"], "prescription": state["prescription"]})
    decision = d.get("decision", "") if isinstance(d, dict) else str(d)
    comment = (d.get("comment") or "") if isinstance(d, dict) else ""
    fb = ""
    if decision == "退回":
        fb = "；".join(x for x in [comment, state["feedback"] if not state["check"]["hard_ok"] else ""] if x)
    return {"decision": decision, "feedback": fb, "returns": state["returns"] + (1 if decision == "退回" else 0),
            "events": [{"ts": now(), "node": "therapist_review", "what": f"治疗师：{decision}" + (f"——{comment}" if comment else "")}]}


def after_therapist(state):
    if state["decision"] == "退回" and state["returns"] <= MAX_RETURNS:
        return "generate"
    return "report"


def report(state, config):
    trial, thread = _tag(config)
    log_node(trial, thread, "report")
    artifact = {"thread": thread, "trial": trial, "patient_code": state["packet"]["patient_code"],
                "prescription": state["prescription"], "check": state["check"], "review": state["review"],
                "attempts": state["attempts"], "returns": state["returns"], "model": state["effective_model"],
                "fallback_used": state["fallback_used"], "rules": checks.RULES_SOURCE,
                "signoff": "模拟治疗师（操作者扮演），非临床审核"}
    (OUT / "artifacts").mkdir(exist_ok=True)
    (OUT / "artifacts" / f"{thread}.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"artifact_sha": sha(artifact), "events": [{"ts": now(), "node": "report", "what": f"训练报告已生成 {sha(artifact)}"}]}


# ───────────────────────── 图 ─────────────────────────

def build():
    g = StateGraph(S)
    for name, fn in [("deidentify", deidentify), ("generate", generate), ("normalize", normalize), ("rule_check", rule_check),
                     ("llm_review", llm_review), ("therapist_review", therapist_review), ("report", report)]:
        g.add_node(name, fn)
    g.add_edge(START, "deidentify")
    g.add_edge("deidentify", "generate")
    g.add_edge("generate", "normalize")
    g.add_conditional_edges("normalize", after_normalize, {"generate": "generate", "rule_check": "rule_check"})
    g.add_conditional_edges("rule_check", after_check, {"generate": "generate", "llm_review": "llm_review"})
    g.add_edge("llm_review", "therapist_review")
    g.add_conditional_edges("therapist_review", after_therapist, {"generate": "generate", "report": "report"})
    g.add_edge("report", END)
    OUT.mkdir(exist_ok=True)
    conn = sqlite3.connect(OUT / "checkpoints.sqlite", check_same_thread=False)
    return g.compile(checkpointer=SqliteSaver(conn))


def summary(graph, config):
    snap = graph.get_state(config)
    v = snap.values
    c = v.get("check") or {}
    return {"next": list(snap.next),
            "interrupt_at": [t.name for t in snap.tasks if t.interrupts],
            "attempts": v.get("attempts", 0), "returns": v.get("returns", 0), "decision": v.get("decision", ""),
            "model": v.get("effective_model", ""), "fallback": v.get("fallback_used", False), "hard_ok": c.get("hard_ok"),
            "checks": {k: c[k].get("pass") for k in ("S1", "S2", "S3", "S5", "S6") if k in c},
            "artifact_sha": v.get("artifact_sha", ""), "events": len(v.get("events") or [])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["start", "resume"])
    ap.add_argument("--thread", required=True)
    ap.add_argument("--trial", default="trial")
    ap.add_argument("--route", default="local", choices=["local", "remote"])
    ap.add_argument("--stub", default="")
    ap.add_argument("--timeout", type=float, default=4.0)
    ap.add_argument("--prompt", default="v2")
    ap.add_argument("--decision", default='{"decision":"通过"}')
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    config = {"configurable": {"thread_id": a.thread, "trial": a.trial}}
    graph = build()
    if a.cmd == "start":
        case = json.loads((HERE / "sample_case.json").read_text(encoding="utf-8"))
        for _ in graph.stream({"case": case, "packet": {}, "removed_phi": [], "route": a.route, "stub_base": a.stub,
                               "remote_timeout": a.timeout, "prompt_version": a.prompt, "prescription_raw": "", "prescription": {},
                               "normalize": {}, "check": {}, "review": {}, "attempts": 0, "returns": 0, "decision": "", "feedback": "",
                               "effective_model": "", "fallback_used": False, "artifact_sha": "", "events": []}, config, stream_mode="values"):
            pass
    else:
        for _ in graph.stream(Command(resume=json.loads(a.decision)), config, stream_mode="values"):
            pass
    print("SUMMARY " + json.dumps(summary(graph, config), ensure_ascii=False))


if __name__ == "__main__":
    main()
