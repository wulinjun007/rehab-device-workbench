#!/usr/bin/env python3
"""生成静态站点。只依赖 Python 标准库，没有构建框架。

    python3 build.py

读 data/ 与 research/trials/out/，把 index.html 等页面和 assets/ 写到仓库根目录，
供 GitHub Pages 直接发布。改内容请改数据文件，不要手改生成结果。
"""
import hashlib
import html
import json
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "src"
DATA = ROOT / "data"
OUT = ROOT / "research" / "trials" / "out"
PAGES = [("index.html", "首页"), ("workflows.html", "20 个工作流"), ("trials.html", "实测记录"),
         ("strategy.html", "需求与分层"), ("risks.html", "风险与思维模型"), ("performance.html", "性能分析"),
         ("design.html", "设计依据")]


def e(x):
    return html.escape(str(x), quote=True)


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def trial(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


# ───────────────────────── 资源 ─────────────────────────

def assets():
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    stamp = {}
    for name in ("styles.css", "app.js", "palette.js"):
        text = (SRC / name).read_text(encoding="utf-8")
        (out / name).write_text(text, encoding="utf-8")
        stamp[name] = hashlib.sha1(text.encode()).hexdigest()[:8]
    return stamp


# ───────────────────────── 页面骨架 ─────────────────────────

_STAMP = {}


def stamp():
    if not _STAMP:
        _STAMP.update(assets())
    return _STAMP


def build_index():
    """页面内索引的数据：20 个项目 + 每个小节标题 + 几条最常被问的结论。"""
    items = []
    for p in load("projects.json")["projects"]:
        items.append({"t": p["repo"].split("/")[1], "k": f'第 {p["rank"]} 名 · {p["total"]:.1f} 分',
                      "s": p["step"][:60], "u": f'workflows.html#p{p["rank"]}'})
    # 各页的小节标题，直接从生成好的 HTML 里取
    PG = {"index.html": "", "trials.html": "trials.html", "strategy.html": "strategy.html",
          "risks.html": "risks.html", "performance.html": "performance.html", "design.html": "design.html", "workflows.html": "workflows.html"}
    for fname, base in PG.items():
        f = ROOT / fname
        if not f.exists():
            continue
        html = f.read_text(encoding="utf-8")
        for m in re.finditer(r'<(h2|h3)(?: id="([^"]+)")?[^>]*>(.*?)</\1>', html, re.S):
            text = re.sub(r"<[^>]+>", "", m.group(3)).strip()
            if not text or len(text) > 60:
                continue
            anchor = m.group(2) or ""
            items.append({"t": text, "k": "小节", "s": fname.replace(".html", ""), "u": f"{base}{'#' + anchor if anchor else ''}"})
    for t, k, u in [
        ("为什么 18 次没有一次全过", "结论", "trials.html"),
        ("约束解码把结构问题清零", "结论", "trials.html"),
        ("退回不等于改对", "结论", "trials.html"),
        ("两篇 Cochrane 的效应量", "结论", "strategy.html"),
        ("虚拟现实 0.20 对 0.42", "结论", "strategy.html"),
        ("唯一有 100 倍空间的能力", "结论", "performance.html"),
        ("加载速度到不了 100 倍", "结论", "performance.html"),
        ("先试第 1 名 LangGraph", "入口", "workflows.html"),
        ("20 个风险的检测信号", "清单", "risks.html"),
        ("五轮优化各改了什么", "记录", "design.html"),
    ]:
        items.append({"t": t, "k": k, "s": "", "u": u})
    # 标题里常出现和项目名重复的（h3 就是 owner/name），按标题去重
    seen, uniq = set(), []
    for it in items:
        # h3 标题常写成 owner/name，和项目名是同一条，按最后一段归一
        key = it["t"].lower().replace(" ", "").split("/")[-1]
        if key in seen:
            continue
        seen.add(key)
        uniq.append(it)
    return uniq


_INDEX = {}


def page(title, desc, body, active, flow=None):
    st = stamp()
    if not _INDEX:
        _INDEX["json"] = json.dumps(build_index(), ensure_ascii=False, separators=(",", ":"))
    nav = "".join(f'<a class="link" href="{href}"{" aria-current=\"page\"" if href == active else ""}>{e(t)}</a>' for href, t in PAGES)
    script = '<script>window.__FLOW__=' + json.dumps(flow, ensure_ascii=False, separators=(",", ":")) + ";</script>" if flow else ""
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="theme-color" content="#ffffff">
<link rel="stylesheet" href="assets/styles.css?v={st['styles.css']}">
<link rel="icon" href="data:image/svg+xml,{FAVICON}">
</head>
<body>
<a class="skip" href="#main">跳到主要内容</a>
<nav class="nav" aria-label="站内导航"><div class="wrap nav__in"><a class="nav__brand" href="index.html">康复器械 × AI 工作流</a>{nav}<button class="nav__find" type="button" data-open-index aria-label="打开页面内索引">查找 <kbd>⌘K</kbd></button></div></nav>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="cols">
<div><p class="foot__t">这份手册</p><p class="small">2026 年 12 月 13 日做的一次调查。GitHub 星数、版本、许可都查于当天；实测在这台 Mac 上完成，原始日志随仓库公开。</p></div>
<div><p class="foot__t">页面</p><ul>{"".join(f'<li><a href="{h}">{e(t)}</a></li>' for h, t in PAGES if h != "index.html")}</ul></div>
<div><p class="foot__t">源码与证据</p><ul><li><a href="{REPO}">GitHub 仓库</a></li><li><a href="{REPO}/tree/main/research">抓取脚本与原始数据</a></li><li><a href="{REPO}/tree/main/research/trials">实测代码</a></li></ul></div>
</div>
<p class="legal small">手册里的病例是编的，安全规则是演示用的示例规则，没有经过临床审核。文中的「治疗师」由操作者扮演。真实使用前，规则表必须由执业治疗师逐条确认。星数只作同分时的参考。</p>
</div></footer>
{script}
<script>window.__INDEX__={_INDEX["json"]};</script>
<script src="assets/app.js?v={st['app.js']}"></script>
<script src="assets/palette.js?v={st['palette.js']}"></script>
</body>
</html>
"""


FAVICON = html.escape('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="%231d1d1f"/><path d="M8 20l5-8 4 6 3-4 4 6" fill="none" stroke="%23fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>', quote=True)
REPO = "https://github.com/wulinjun007/rehab-device-workbench"
TOC_BLURB = {"workflows.html": "排名、机制图、分支演示、试跑命令", "trials.html": "基线、五轮修改、三条路径的原始日志",
             "strategy.html": "需求重写、四个年薪层级怎么用 AI、七个问题", "risks.html": "20 个风险的检测信号，20 个思维模型的核对结果",
             "performance.html": "这个站的真实运行数据和它的性能上限", "design.html": "参照了谁，五轮优化各改了什么"}


# ───────────────────────── 首屏插画 ─────────────────────────

def hero_svg():
    """上肢康复机器人训练场景。线条加三种平涂，不用渐变和阴影。"""
    return """<svg class="hero-illo" viewBox="0 0 960 520" role="img" aria-labelledby="illo-t illo-d">
<title id="illo-t">上肢康复机器人训练场景</title>
<desc id="illo-d">一位患者坐在训练椅上，患侧手臂握住上肢康复机器人的手柄，屏幕上显示训练次数，左上角是一张训练处方。</desc>
<line x1="120" y1="440" x2="880" y2="440" stroke="#d2d2d7" stroke-width="2" stroke-linecap="round"/>
<!-- 处方卡 -->
<rect x="40" y="36" width="236" height="216" rx="20" fill="#fff" stroke="#d2d2d7"/>
<text x="66" y="76" font-size="18" font-weight="600" fill="#1d1d1f">训练处方</text>
<text x="66" y="98" font-size="12" fill="#6e6e73">患者 P-0001 · 第 45 天</text>
<circle cx="72" cy="132" r="5" fill="#0071e3"/><text x="88" y="137" font-size="14" fill="#424245">热身</text><text x="250" y="137" font-size="14" fill="#1d1d1f" text-anchor="end">6 分钟</text>
<circle cx="72" cy="162" r="5" fill="#1d1d1f"/><text x="88" y="167" font-size="14" fill="#424245">主训练</text><text x="250" y="167" font-size="14" fill="#1d1d1f" text-anchor="end">20 分钟</text>
<circle cx="72" cy="192" r="5" fill="#a1a1a6"/><text x="88" y="197" font-size="14" fill="#424245">放松</text><text x="250" y="197" font-size="14" fill="#1d1d1f" text-anchor="end">4 分钟</text>
<rect x="84" y="212" width="148" height="26" rx="13" fill="#fbf0dd"/><text x="158" y="230" font-size="12" fill="#8a5200" text-anchor="middle">待治疗师复核</text>
<path d="M278 170 C330 172 356 186 382 202" fill="none" stroke="#c7c7cc" stroke-width="1.5" stroke-dasharray="4 6"/>
<!-- 训练椅 -->
<rect x="292" y="372" width="12" height="68" rx="6" fill="#e8e8ed"/><rect x="422" y="372" width="12" height="68" rx="6" fill="#e8e8ed"/>
<rect x="276" y="330" width="178" height="16" rx="8" fill="#e8e8ed"/>
<rect x="266" y="196" width="16" height="150" rx="8" fill="#e8e8ed"/>
<!-- 患者 -->
<circle cx="370" cy="150" r="36" fill="#fff" stroke="#1d1d1f" stroke-width="2.5"/>
<path d="M374 188 C396 204 404 250 400 330 L326 330 C318 276 326 216 348 190 Z" fill="#e8e8ed" stroke="#1d1d1f" stroke-width="2.5" stroke-linejoin="round"/>
<path d="M370 338 L494 338 L502 432" fill="none" stroke="#1d1d1f" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M500 434 L544 434" fill="none" stroke="#1d1d1f" stroke-width="22" stroke-linecap="round"/>
<!-- 患侧手臂 -->
<path class="draw" d="M388 210 L468 240 L520 252" fill="none" stroke="#0071e3" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="388" cy="210" r="7" fill="#fff" stroke="#0071e3" stroke-width="3"/>
<circle cx="468" cy="240" r="7" fill="#fff" stroke="#0071e3" stroke-width="3"/>
<!-- 机器人 -->
<rect x="676" y="410" width="170" height="30" rx="10" fill="#1d1d1f"/>
<rect x="746" y="262" width="30" height="152" rx="9" fill="#e8e8ed" stroke="#1d1d1f" stroke-width="2.5"/>
<rect x="700" y="298" width="122" height="92" rx="12" fill="#fff" stroke="#1d1d1f" stroke-width="2.5"/>
<rect x="716" y="352" width="92" height="8" rx="4" fill="#e8e8ed"/><rect x="716" y="352" width="58" height="8" rx="4" fill="#0071e3"/>
<text x="716" y="330" font-size="26" font-weight="600" fill="#1d1d1f">14</text><text x="756" y="330" font-size="12" fill="#6e6e73">次 · 伸肘</text>
<line x1="761" y1="250" x2="648" y2="194" stroke="#1d1d1f" stroke-width="14" stroke-linecap="round"/>
<circle cx="761" cy="250" r="20" fill="#fff" stroke="#1d1d1f" stroke-width="2.5"/><circle cx="761" cy="250" r="7" fill="#0071e3"/>
<circle cx="648" cy="194" r="15" fill="#fff" stroke="#1d1d1f" stroke-width="2.5"/><circle cx="648" cy="194" r="5" fill="#1d1d1f"/>
<line x1="648" y1="194" x2="544" y2="247" stroke="#1d1d1f" stroke-width="10" stroke-linecap="round"/>
<circle cx="542" cy="247" r="10" fill="#fff" stroke="#1d1d1f" stroke-width="2.5"/>
<!-- 够取轨迹 -->
<path d="M534 238 C566 176 592 128 640 104" fill="none" stroke="#0071e3" stroke-width="2.5" stroke-dasharray="1 9" stroke-linecap="round"/>
<circle cx="648" cy="100" r="13" fill="none" stroke="#0071e3" stroke-width="2.5"/><circle cx="648" cy="100" r="4" fill="#0071e3"/>
<text x="668" y="92" font-size="13" fill="#0059b3">够取目标</text>
<text x="676" y="468" font-size="13" fill="#6e6e73">上肢康复机器人</text>
</svg>"""


# ───────────────────────── 流程播放器数据 ─────────────────────────

def flow_steps(events, note_prefix=""):
    steps = []

    def add(on, wire, log, kind="", cap=""):
        steps.append({"on": on, "wire": wire, "log": log, "kind": kind, "cap": cap})

    for x in events:
        n, what, sec = x.get("node"), x.get("what", ""), x.get("seconds")
        t = f" ({sec}s)" if isinstance(sec, (int, float)) else ""
        if "fallback" in x and "attempt" not in x:
            add({"gen": "warn"}, {"m1": 1}, f"[generate] {what}{t}", "warn", "远程模型在 4 秒内没有回应。工作流没有中止，改用本地模型接着做。")
        elif n == "deidentify":
            add({"card": "ok", "deid": "ok"}, {"m0": 1}, f"[deidentify] {what}{t}", "", "身份字段在进入模型之前被移除，包里只剩患者代号。")
        elif n == "generate":
            fb = "（回退）" if x.get("fallback") else ""
            kind = "warn" if x.get("fallback") else ""
            add({"gen": "ok" if not fb else "warn"}, {"m1": 1}, f"[generate] {what}{t}", kind,
                f"第 {x.get('attempt')} 次生成。{'回退后由本地模型完成。' if fb else '这次生成花了 ' + str(sec) + ' 秒。'}")
            steps[-1]["on"]["gen"] = "warn" if fb else "ok"
        elif n == "normalize":
            if (x.get("applied") is False) or "不自动改写" in what:
                add({"norm": "warn"}, {"m2": 1}, f"[normalize] {what}", "warn", "总时长偏得太远，代码不替它改，退回重新生成。")
            else:
                add({"norm": "ok"}, {"m2": 1}, f"[normalize] {what}{t}", "", "模型只管各动作的相对时长，凑成 30 分钟由代码完成。")
        elif n == "rule_check":
            ok = "全部通过" in what
            add({"check": "ok" if ok else "bad"}, {"m3": 1, "repair": 0 if ok else 1}, f"[rule_check] {what}", "" if ok else "bad",
                "硬约束通过。" if ok else "规则核对没过，带着具体原因退回生成。脱敏和前面的步骤不动。")
        elif n == "llm_review":
            add({"review": "ok"}, {"m4": 1, "repair": 0}, f"[llm_review] {what}{t}", "", "第二个本地模型做一遍语义复核，意见仅供参考。")
        elif n == "therapist_review":
            ret = "退回" in what
            add({"human": "human"}, {"m5": 1, "ret": 1 if ret else 0}, f"[therapist_review] {what}", "human",
                "工作流在这里挂起，状态写进磁盘。" if ret else "治疗师通过，状态从磁盘里读回来，接着出报告。")
        elif n == "report":
            add({"human": "ok", "report": "ok"}, {"m6": 1}, f"[report] {what}", "ok", "报告落盘，整条审计记录跟着一起保存。")
    return steps


def flow_data():
    normal = {"label": "正常执行", "note": "设计路径示意，不是实测日志。实测里没有一次生成能在第一轮通过规则核对。",
              "steps": [
                  {"on": {"card": "ok", "deid": "ok"}, "wire": {"m0": 1}, "log": "[deidentify] 脱敏：移除 4 个身份字段 → P-0001", "cap": "身份字段在进入模型之前被移除，包里只剩患者代号。"},
                  {"on": {"gen": "run"}, "wire": {"m1": 1}, "log": "[generate] 第 1 次生成", "cap": "模型拿到脱敏包，按固定结构输出处方。"},
                  {"on": {"gen": "ok", "norm": "ok"}, "wire": {"m2": 1}, "log": "[normalize] 时长归一化：28 → 30 分钟", "cap": "模型只管各动作的相对时长，凑成 30 分钟由代码完成。"},
                  {"on": {"check": "ok"}, "wire": {"m3": 1}, "log": "[rule_check] 规则核对：硬约束全部通过", "cap": "时长、限位、助力、禁忌、隐私逐条核对。"},
                  {"on": {"review": "ok"}, "wire": {"m4": 1}, "log": "[llm_review] 核对员复核", "cap": "第二个本地模型做一遍语义复核，意见仅供参考。"},
                  {"on": {"human": "human"}, "wire": {"m5": 1}, "log": "[therapist_review] 治疗师：通过", "cap": "治疗师看过处方和核对结果，决定通过。"},
                  {"on": {"human": "ok", "report": "ok"}, "wire": {"m6": 1}, "log": "[report] 训练报告已生成", "cap": "报告落盘，整条审计记录跟着一起保存。"}]}
    t3 = flow_steps(trial("audit_T3-timeout.json")["events"])
    t4 = flow_steps(trial("audit_T4-return.json")["events"])
    return {"normal": normal, "timeout": {"label": "模型超时", "steps": t3}, "return": {"label": "人工退回", "steps": t4}}


def player():
    nodes = [("card", "评估卡", "脱敏前的病例"), ("deid", "脱敏闸口", "确定性代码"), ("gen", "处方生成", "本地或远程模型"),
             ("norm", "时长归一化", "确定性代码"), ("check", "规则核对", "S1·S2·S6 硬约束"), ("review", "核对员", "第二个本地模型"),
             ("human", "治疗师审查", "人工，可中断"), ("report", "训练报告", "落盘并留审计")]
    node_html = "".join(f'<div class="fnode" data-node="{i}"><span class="fnode__t">{e(t)}</span><span class="fnode__s">{e(s)}</span></div>' for i, t, s in nodes)
    return f"""<div class="player" data-player>
<div class="player__bar">
<div class="seg" role="group" aria-label="选择路径">
<button data-path="normal" aria-pressed="true">正常执行</button><button data-path="timeout" aria-pressed="false">模型超时</button><button data-path="return" aria-pressed="false">人工退回</button>
</div>
<span class="spacer"></span><span class="player__step" data-step>1 / 7</span>
<button class="btn btn--ghost" data-act="prev" aria-label="上一步">上一步</button>
<button class="btn" data-act="play">播放</button>
<button class="btn btn--ghost" data-act="next" aria-label="下一步">下一步</button>
</div>
<p class="player__note small muted" data-note>设计路径示意，不是实测日志。实测里没有一次生成能在第一轮通过规则核对。</p>
<div class="player__stage"><div class="flowbox"><svg class="flow-wires" aria-hidden="true"></svg>{node_html}</div></div>
<p class="player__cap" data-cap aria-live="polite"></p>
<ol class="player__log" aria-label="步骤日志"></ol>
</div>"""


# ───────────────────────── 首页 ─────────────────────────

def page_index():
    sample = load("sample_task.json")
    base = trial("results.json")["_baseline"]
    kv = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in sample["card"])
    checks = "".join(f'<li><strong>{e(c["id"])}</strong> {e(c["name"])}：{e(c["rule"])}</li>' for c in sample["checks"])
    deliv = "".join(f"<li>{e(d)}</li>" for d in sample["deliverables"])
    # 18 次基线：行 = 配置，列 = S1 S2 S3 S5 S6，格子 = 通过次数
    groups = {}
    for r in base:
        groups.setdefault((r["prompt"], r["decoding"], r["model"]), []).append(r)
    cells = ""
    for (pv, dec, m), rows in groups.items():
        label = f"{'提示 ' + pv} · {'约束解码' if dec == 'schema' else '自由 JSON'} · {m.replace('qwen2.5-coder', 'coder')}"
        cells += f'<div class="matrix__rowhead">{e(label)}</div>'
        for s in ("S1", "S2", "S3", "S5", "S6"):
            k = sum(1 for r in rows if r[s])
            cells += f'<div class="cell" data-v="{1 if k == len(rows) else 0 if k == 0 else "na"}" title="{s}：{k}/{len(rows)} 次通过"></div>'
    head = "".join(f'<div class="matrix__colhead">{s}</div>' for s in ("S1", "S2", "S3", "S5", "S6"))
    toc = "".join(f'<a href="{h}"><span>{e(t)}</span><span>{e(TOC_BLURB[h])}</span></a>' for h, t in PAGES[1:])
    body = f"""
<header class="hero"><div class="wrap">
<h1>康复器械的 AI 工作流手册</h1>
<p class="lead">从一张脑卒中患者的上肢训练处方出发。GitHub 上 20 个工作流逐项查源码，在本机把生成、核对、超时回退和人工退回各跑了一遍，最后回到第一性原理问七个问题。</p>
<p class="hero__meta"><span>2026 年 12 月 13 日</span><span>星数、版本、许可均查于当天</span><span>病例为虚构</span></p>
<div class="hero__art">{hero_svg()}</div>
</div></header>

<section class="section section--dark"><div class="wrap">
<h2>先定一件活：一次上肢训练处方</h2>
<p class="lead">题目只有「康复器械」四个字的时候，挑一件最有代表性的活儿。它要同时碰评估、器械参数、安全约束和人工签字，后面 20 个项目都拿它来对位。</p>
<div class="split" style="margin-top:48px">
<div><h3>输入：脱敏前的评估卡</h3><dl class="kv" style="margin-top:20px">{kv}</dl></div>
<div><h3>交付物</h3><ul style="margin-top:20px">{deliv}</ul>
<h3 style="margin-top:36px">通过标准</h3><ul style="margin-top:16px">{checks}</ul></div>
</div>
</div></section>

<section class="section"><div class="wrap">
<h2>一张处方走过的路</h2>
<p class="lead">八个站点。换下面三条路径，逐步看每个站点发生了什么。</p>
<div style="margin-top:40px">{player()}</div>
</div></section>

<section class="scrub" data-scrub>
<div class="scrub__sticky">
<video src="assets/handbook.mp4" poster="assets/video-poster.jpg" muted playsinline preload="metadata" aria-label="动画：一张训练处方走过的路"></video>
</div>
</section>

<section class="section section--alt"><div class="wrap">
<h2>实测先说了什么</h2>
<div class="split" style="margin-top:40px">
<div class="stack-l">
<p>本地小模型直接出处方，18 次里没有一次全过。把结构交给解码器、把算术交给代码之后，剩下的问题是安全限位和禁忌动作，这两样最后还得看治疗师。</p>
<p>三条路径的 16 项机制检查全部通过。跨进程恢复后脱敏节点没有重跑，远程超时后回退本地，发出去的请求里没有身份信息。</p>
<p><a href="trials.html">看完整的实测记录</a></p>
</div>
<div><h3 style="margin-bottom:16px">18 次单模型直出，各项通过的次数</h3>
<div class="matrix" style="grid-template-columns: minmax(0, 1fr) repeat(5, 26px)"><div></div>{head}{cells}</div>
<p class="small muted" style="margin-top:16px">绿色是三次全过，红色是一次没过。S1 把结构和总时长算在一起，所以约束解码之后它仍然会红。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap wrap--narrow">
<h2>接着看</h2>
<div class="toc" style="margin-top:32px">{toc}</div>
</div></section>
"""
    return page("康复器械的 AI 工作流手册", "从一张上肢康复训练处方出发：核验 GitHub 上 20 个工作流，在本机实测生成、核对、超时回退与人工退回。", body, "index.html", flow_data())


if __name__ == "__main__":
    pages = {"index.html": page_index()}
    try:
        import pages_extra  # noqa: F401
        pages.update(pages_extra.build(globals()))
    except ImportError:
        pass
    for name, content in pages.items():
        (ROOT / name).write_text(content, encoding="utf-8")
        print(f"{name:18} {len(content.encode()) // 1024:4} KB")
