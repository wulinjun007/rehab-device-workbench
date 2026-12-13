"""T0 单模型基线：脱敏包 → 一个本地模型直出 → 确定性裁判。不走工作流。

    .venv/bin/python t0_baseline.py --version v1 --runs 3
"""
import argparse
import json
import time
from pathlib import Path

import checks
import deid
import prompts

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--models", default="qwen3:4b,qwen2.5-coder:7b")
    ap.add_argument("--tag", default="t0_baseline")
    ap.add_argument("--free", action="store_true", help="不做 Schema 约束解码")
    a = ap.parse_args()

    case = json.loads((HERE / "sample_case.json").read_text(encoding="utf-8"))
    packet, removed = deid.build_packet(case)
    rows = []
    for model in a.models.split(","):
        for i in range(1, a.runs + 1):
            t = time.time()
            err = ""
            raw, pres, check = "", None, None
            try:
                r = deid.local(model, constrained=not a.free).invoke(prompts.build_messages(packet, version=a.version))
                raw = r.content
                m = deid.meta(r)
                try:
                    pres = checks.normalize(checks.extract_json(raw))
                except Exception as e:  # noqa: BLE001
                    err = f"JSON 解析失败：{e}"
                    pres = {}
                check = checks.run_all(pres, packet, case)
            except Exception as e:  # noqa: BLE001
                m, err = {}, f"调用失败：{type(e).__name__}: {e}"
            row = {"prompt_version": a.version, "decoding": "json" if a.free else "schema", "model": model, "run": i, "seconds": round(time.time() - t, 2),
                   "model_meta": m, "error": err, "raw": raw, "prescription": pres, "check": check}
            rows.append(row)
            c = check or {}
            flags = " ".join(f"{k}={'✓' if (c.get(k) or {}).get('pass') else '✗'}" for k in ("S1", "S2", "S3", "S5", "S6"))
            print(f"[{a.version}{'' if not a.free else '/free'}] {model:18} run{i}  {row['seconds']:6.2f}s  "
                  f"{m.get('tokens_per_second', '-'):>5} tok/s  {flags}  {err or (c.get('S2', {}).get('violations') or c.get('S1', {}).get('why') or '')}",
                  flush=True)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{a.tag}.json"
    prev = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    path.write_text(json.dumps(prev + rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
