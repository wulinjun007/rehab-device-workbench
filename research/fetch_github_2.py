#!/usr/bin/env python3
"""Round 2: domain scan (Chinese + medical agents) and the design-system leaderboard."""
import json, pathlib, subprocess, time

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw" / "github"
(RAW / "search2").mkdir(parents=True, exist_ok=True)

def gh(path, *extra):
    r = subprocess.run(["gh", "api", path, *extra], capture_output=True, text=True)
    return (json.loads(r.stdout), None) if r.returncode == 0 else (None, r.stderr.strip())

def search(tag, queries, per_page=50):
    for i, q in enumerate(queries):
        res, err = gh("search/repositories", "-X", "GET", "-f", f"q={q}",
                      "-f", "sort=stars", "-f", "order=desc", "-f", f"per_page={per_page}")
        if res is None:
            print("ERR", q, err[:120]); time.sleep(5); continue
        items = [{"full_name": it["full_name"], "stars": it["stargazers_count"],
                  "desc": (it.get("description") or "")[:160], "pushed_at": it["pushed_at"][:10],
                  "license": (it.get("license") or {}).get("spdx_id"), "archived": it["archived"],
                  "topics": it.get("topics", [])[:6]} for it in res.get("items", [])]
        (RAW / "search2" / f"{tag}_{i:02d}.json").write_text(
            json.dumps({"q": q, "total": res.get("total_count"), "items": items}, ensure_ascii=False, indent=2))
        print(f"[{tag} {i:02d}] {q}  total={res.get('total_count')}")
        for it in items[:int(per_page * 0.6)]:
            print(f"      {it['stars']:>7}  {it['full_name']:48} {it['desc'][:62]}")
        time.sleep(2.3)

DOMAIN = ["康复机器人", "康复训练", "运动处方", "physiotherapy", "serious games health",
          "rehabilitation assessment", "rehabilitation dataset", "UI-PRISM",
          "medical agent workflow LLM clinical", "exoskeleton", "kinect rehabilitation", "icf"]

DESIGN = ["design system in:name,description,readme", "design-system in:name,topics",
          "ui component library in:name,description", "ui components in:name,description,readme",
          "headless ui in:name,description,readme", "human interface guidelines in:name,description,readme",
          "animation library in:name,description,readme", "component library in:name,description,readme"]

if __name__ == "__main__":
    import sys
    {"domain": lambda: search("dom", DOMAIN), "design": lambda: search("dsg", DESIGN)}[sys.argv[1]]()
