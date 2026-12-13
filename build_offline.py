#!/usr/bin/env python3
"""生成完全自包含的离线版：图片和视频都编进文件内部，不依赖任何外部路径。

    python3 build_offline.py

产物：handbook-offline.html（约 3 MB）
打开方式：双击，或拖进浏览器。断网、移动位置、换目录都不影响。
"""
import base64
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
PAGES = [("index.html", "首页", "top"), ("workflows.html", "20 个工作流", "workflows"), ("trials.html", "实测记录", "trials"),
         ("strategy.html", "需求与分层", "strategy"), ("risks.html", "风险与思维模型", "risks"),
         ("performance.html", "性能分析", "performance"), ("design.html", "设计依据", "design")]

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4", ".svg": "image/svg+xml"}


def data_uri(rel):
    p = ROOT / rel
    if not p.exists():
        return None
    mime = MIME.get(p.suffix.lower(), "application/octet-stream")
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def inline_assets(html):
    """把 src="assets/..." 换成 data URI；换不掉的保留原样并记下来。"""
    missing = []
    def sub(m):
        rel = m.group(2)
        uri = data_uri(rel)
        if uri is None:
            missing.append(rel)
            return m.group(0)
        return f'{m.group(1)}="{uri}"'
    html = re.sub(r'(src|poster)="(assets/[^"]+)"', sub, html)
    return html, missing


css = (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")
js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
palette = (ROOT / "assets" / "palette.js").read_text(encoding="utf-8")
index_html = (ROOT / "index.html").read_text(encoding="utf-8")
flow = (re.search(r"<script>window\.__FLOW__=.*?</script>", index_html, re.S) or [""])[0]
idx = (re.search(r"<script>window\.__INDEX__=.*?</script>", index_html, re.S) or [""])[0]

sections, missing_all = [], []
for html_name, title, slug in PAGES:
    raw = (ROOT / html_name).read_text(encoding="utf-8")
    body = re.search(r"<main[^>]*>([\s\S]*?)</main>", raw).group(1)
    for h, _, s in PAGES:
        body = body.replace(f'href="{h}"', f'href="#{s}"')
    body = body.replace('href="index.html#player"', 'href="#top"')
    body, miss = inline_assets(body)
    missing_all += miss
    sections.append(f'<section id="{slug}" class="page-sec">\n{body}\n</section>')

nav = "".join(f'<a class="link" href="#{s}">{t}</a>' for _, t, s in PAGES)

out = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>康复器械 × AI 工作流手册（离线单文件）</title>
<style>{css}
.page-sec {{ border-top: 1px solid var(--line); }}
.page-sec:first-of-type {{ border-top: 0; }}
</style>
</head>
<body>
<a class="skip" href="#top">跳到主要内容</a>
<nav class="nav" aria-label="站内导航"><div class="wrap nav__in">
<a class="nav__brand" href="#top">康复器械 × AI 工作流</a>{nav}
<button class="nav__find" type="button" data-open-index aria-label="打开页面内索引">查找 <kbd>⌘K</kbd></button>
</div></nav>
<main id="main">
{''.join(sections)}
</main>
<footer class="foot"><div class="wrap">
<p class="legal small">离线单文件版：图片与视频已编入本文件，不需要联网，也不依赖同目录的其他文件。病例是编的，安全规则是演示用示例规则，没有经过临床审核。监管文号、医保价格、岗位薪资未核实。</p>
</div></footer>
{flow}
{idx}
<script>{js}</script>
<script>{palette}</script>
</body>
</html>
"""
path = ROOT / "handbook-offline.html"
path.write_text(out, encoding="utf-8")
print(f"{path.name}  {path.stat().st_size / 1024 / 1024:.2f} MB")
if missing_all:
    print("未内联（缺文件）:", sorted(set(missing_all)))
imgs = out.count("data:image")
vids = out.count("data:video")
print(f"内联图片 {imgs} 处，内联视频 {vids} 处")
