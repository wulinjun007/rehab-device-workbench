#!/usr/bin/env python3
"""Design-system leaderboard. Only topic/name queries (no README matching) to keep noise out."""
import json, pathlib, subprocess, time
RAW = pathlib.Path(__file__).resolve().parent / "raw" / "github"
(RAW / "search2").mkdir(parents=True, exist_ok=True)
Q = ["topic:design-system", "design-system in:name", "topic:ui-components", "topic:component-library",
     "topic:design-guidelines", "topic:design-tokens", "design system in:name,description", "ui kit in:name,description"]
seen = {}
for i, q in enumerate(Q):
    r = subprocess.run(["gh", "api", "-X", "GET", "search/repositories", "-f", f"q={q}", "-f", "sort=stars",
                        "-f", "order=desc", "-f", "per_page=50"], capture_output=True, text=True)
    if r.returncode: print("ERR", q, r.stderr[:100]); continue
    d = json.loads(r.stdout)
    items = [{"full_name": it["full_name"], "stars": it["stargazers_count"], "desc": (it.get("description") or "")[:140],
              "pushed_at": it["pushed_at"][:10], "license": (it.get("license") or {}).get("spdx_id"), "archived": it["archived"]}
             for it in d.get("items", [])]
    (RAW / "search2" / f"dsq_{i:02d}.json").write_text(json.dumps({"q": q, "total": d.get("total_count"), "items": items}, ensure_ascii=False, indent=2))
    for it in items:
        seen.setdefault(it["full_name"].lower(), dict(it, q=[q]))
        seen[it["full_name"].lower()]["q"].append(q) if q not in seen[it["full_name"].lower()]["q"] else None
    print(f"[{i}] {q} total={d.get('total_count')}")
    time.sleep(2.3)
print("unique", len(seen))
for i, it in enumerate(sorted(seen.values(), key=lambda x: -x["stars"])[:120], 1):
    print(f"{i:3} {it['stars']:>7} {it['full_name'][:46]:46} {it['desc'][:64]}")
