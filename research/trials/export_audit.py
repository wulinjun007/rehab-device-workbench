#!/usr/bin/env python3
"""把三个 thread 的审计事件、处方原文导出成 out/audit_*.json，网站构建只读这些文件。"""
import json, sys
from pathlib import Path
sys.argv = ["x"]
import graph_trial as g
OUT = Path(__file__).resolve().parent / "out"
for th in ("T2-handoff", "T3-timeout", "T4-return"):
    st = g.build().get_state({"configurable": {"thread_id": th, "trial": "export"}}).values
    (OUT / f"audit_{th}.json").write_text(json.dumps({
        "thread": th, "events": st.get("events") or [], "check": st.get("check"), "review": st.get("review"),
        "normalize": st.get("normalize"), "prescription": st.get("prescription"), "attempts": st.get("attempts"),
        "returns": st.get("returns"), "effective_model": st.get("effective_model"), "fallback_used": st.get("fallback_used")},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(th, len(st.get("events") or []), "events exported")
