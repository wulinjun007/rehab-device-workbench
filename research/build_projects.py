#!/usr/bin/env python3
"""把人工判断（data/curation.py）和 GitHub 原始数据（research/raw/github/_meta*.json）合并成 data/projects.json。

星数、版本、许可、最近提交时间只从 API 的原始返回里取；对不上就报错，不让它悄悄进页面。
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data.curation import ALTERNATES, PROJECTS  # noqa: E402

META = {}
for name in ("_meta.json", "_meta_domain.json"):
    for m in json.loads((ROOT / "research" / "raw" / "github" / name).read_text(encoding="utf-8")):
        if m.get("full_name"):
            META[m["full_name"].lower()] = m

rows, problems = [], []
for p in PROJECTS:
    m = META.get(p["repo"].lower())
    if not m:
        problems.append("没有元数据: " + p["repo"]); continue
    lic = m.get("license")
    fit, mix, trace, maint = p["score"]
    rows.append({
        "repo": m["full_name"], "url": m["html_url"], "desc": m.get("description") or "", "stars": m["stargazers_count"],
        "license": lic or "未声明", "pushed_at": (m.get("pushed_at") or "")[:10], "archived": bool(m.get("archived")),
        "release": (m.get("latest_release") or {}).get("tag"), "release_at": ((m.get("latest_release") or {}).get("published_at") or "")[:10],
        "readme_url": (m.get("readme") or {}).get("html_url"), "group": p["group"], "step": p["step"], "mechanism": p["mechanism"],
        "borrow": p["borrow"], "client": p["client"], "infer": p["infer"], "sel": p["sel"], "handoff": p["handoff"], "storage": p["storage"],
        "trace": p["trace"], "level": p["level"], "license_note": p["license_note"], "cmd": p["cmd"], "pass_when": p["pass_when"],
        "diag": p["diag"], "shot": p.get("shot"), "fit": fit, "mix": mix, "trace_s": trace, "maint": maint,
        "total": round(fit * 0.4 + mix * 0.3 + trace * 0.2 + maint * 0.1, 2),
    })
rows.sort(key=lambda r: (-r["total"], -r["stars"]))
for i, r in enumerate(rows, 1):
    r["rank"] = i
alts = []
for repo, how, why in ALTERNATES:
    m = META.get(repo.lower())
    alts.append({"repo": repo, "how": how, "why": why, "stars": m["stargazers_count"] if m else None, "url": m["html_url"] if m else "https://github.com/" + repo})
out = {"retrieved": "2026-12-13", "weights": {"fit": 40, "mix": 30, "trace": 20, "maint": 10}, "projects": rows, "alternates": alts}
(ROOT / "data" / "projects.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
for r in rows:
    print(f"{r['rank']:2} {r['total']:4.1f}  {r['fit']}/{r['mix']}/{r['trace_s']}/{r['maint']}  ★{r['stars']:>6}  {r['repo'][:44]:44} {r['level']}")
print("problems:", problems, "| alternates without meta:", [a["repo"] for a in alts if a["stars"] is None])
