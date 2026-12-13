#!/usr/bin/env python3
"""对比度自查：文字颜色对背景颜色，正文要求 ≥ 4.5:1（impeccable craft-floor；Apple HIG accessibility › Vision）。"""
import json, pathlib, re
def lum(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True); return (x + 0.05) / (y + 0.05)
PAIRS = [("正文次要文字", "#6e6e73", "#ffffff"), ("浅灰底上的次要文字", "#6e6e73", "#f5f5f7"), ("链接", "#0066cc", "#ffffff"),
         ("按钮文字", "#ffffff", "#0071e3"), ("深色区块引导语", "#a1a1a6", "#000000"), ("深色区块链接", "#2997ff", "#000000"),
         ("徽标：通过", "#1a6b43", "#e7f3ec"), ("徽标：受限", "#8a5200", "#fbf0dd"), ("徽标：信息", "#0059b3", "#eaf3ff"),
         ("表格表头", "#6e6e73", "#f5f5f7"), ("命令块文字", "#f5f5f7", "#1d1d1f"), ("浅色说明文字", "#6e6e73", "#fafafc")]
rows = [{"pair": n, "ratio": round(ratio(a, b), 2), "pass": ratio(a, b) >= 4.5} for n, a, b in PAIRS]
for r in rows: print(f"{r['ratio']:5.2f}  {'OK ' if r['pass'] else 'LOW'}  {r['pair']}")
pathlib.Path("research/raw/contrast.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
