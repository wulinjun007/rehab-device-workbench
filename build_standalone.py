#!/usr/bin/env python3
"""把七个页面合成一个单文件，双击就能看，不需要服务器、不需要联网。

    python3 build_standalone.py

产物：全站单文件.html
- 样式和脚本内联
- 七个页面按顺序叠成七段，导航改成锚点
- 视频仍用 assets/handbook.mp4 相对路径（和本文件同目录即可）
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
PAGES = [("index.html", "首页", "top"), ("workflows.html", "20 个工作流", "workflows"), ("trials.html", "实测记录", "trials"),
         ("strategy.html", "需求与分层", "strategy"), ("risks.html", "风险与思维模型", "risks"),
         ("performance.html", "性能分析", "performance"), ("design.html", "设计依据", "design")]
SLUG = {h: s for h, _, s in PAGES}

css = (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")
js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
index_html = (ROOT / "index.html").read_text(encoding="utf-8")
m = re.search(r"<script>window\.__FLOW__=.*?</script>", index_html, re.S)
flow = m.group(0) if m else ""
mi = re.search(r"<script>window\.__INDEX__=.*?</script>", index_html, re.S)
index = mi.group(0) if mi else ""
palette = (ROOT / "assets" / "palette.js").read_text(encoding="utf-8")

sections = []
for html_name, title, slug in PAGES:
    raw = (ROOT / html_name).read_text(encoding="utf-8")
    body = re.search(r"<main[^>]*>([\s\S]*?)</main>", raw).group(1)
    # 页内链接改成锚点
    for h, _, s in PAGES:
        body = body.replace(f'href="{h}"', f'href="#{s}"')
    body = body.replace('href="index.html#player"', 'href="#top"')
    # 页头统一：加一条分隔
    sections.append(f'<section id="{slug}" class="page-sec">\n{body}\n</section>')

nav = "".join(f'<a class="link" href="#{s}">{t}</a>' for _, t, s in PAGES)

out = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>康复器械 × AI 工作流手册（单文件离线版）</title>
<style>{css}
/* 单文件版专用：每页之间加一条明显的分隔 */
.page-sec {{ border-top: 1px solid var(--line); }}
.page-sec:first-of-type {{ border-top: 0; }}
</style>
</head>
<body>
<a class="skip" href="#top">跳到主要内容</a>
<nav class="nav" aria-label="站内导航"><div class="wrap nav__in">
<a class="nav__brand" href="#top">康复器械 × AI 工作流</a>{nav}<button class="nav__find" type="button" data-open-index aria-label="打开页面内索引">查找 <kbd>⌘K</kbd></button>
</div></nav>
<main id="main">
{''.join(sections)}
</main>
<footer class="foot"><div class="wrap">
<p class="legal small">单文件离线版，内容与线上一致。病例是编的，安全规则是演示用示例规则，没有经过临床审核。监管文号、医保价格、岗位薪资未核实。</p>
</div></footer>
{flow}
{index}
<script>{js}</script>
<script>{palette}</script>
</body>
</html>
"""
path = ROOT / "全站单文件.html"
path.write_text(out, encoding="utf-8")
print(f"{path.name}  {len(out.encode()) / 1024:.0f} KB")
