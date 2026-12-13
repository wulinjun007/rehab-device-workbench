"""手绘 SVG 图表。不引第三方库，颜色与字重跟全站一致。

每个函数返回一段 <svg> 字符串，调用方负责包容器。
约定：坐标在 viewBox 内，字号 11–14，主色 --ink(#1d1d1f)，强调 --blue(#0071e3)，
其余用灰阶；不用渐变、不用投影。
"""
import html

INK = "#1d1d1f"
INK2 = "#424245"
INK3 = "#6e6e73"
LINE = "#d2d2d7"
SOFT = "#e8e8ed"
BLUE = "#0071e3"
OK = "#2f9e6a"
WARN = "#b57600"
BAD = "#d2453c"
FONT = '-apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif'


def e(x):
    return html.escape(str(x), quote=True)


def _svg(w, h, body, title, desc=""):
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(title)}" '
            f'style="width:100%;height:auto;font-family:{FONT}">'
            f"<title>{e(title)}</title>" + (f"<desc>{e(desc)}</desc>" if desc else "") + body + "</svg>")


# ── 1. 效应量点图（策略页） ────────────────────────────────────────

EFFECTS = [
    ("机器人训练 · 日常生活能力", 0.31, 0.09, 0.52, "高", OK),
    ("机器人训练 · 上肢功能", 0.32, 0.18, 0.46, "高", OK),
    ("机器人训练 · 肌力", 0.46, 0.16, 0.77, "高", OK),
    ("虚拟现实替代其他疗法", 0.20, 0.12, 0.28, "低", WARN),
    ("虚拟现实加在常规治疗之外", 0.42, 0.26, 0.58, "中", BLUE),
    ("虚拟现实对步速", 0.03, None, None, "极低", INK3),
]


def effect_plot():
    """横轴 0–0.8；虚线标 0.2（小）与 0.5（中）；有置信区间的画横线。"""
    L, R, T, row = 236, 600, 46, 34
    W, H = 820, T + row * len(EFFECTS) + 46
    x = lambda v: L + v / 0.8 * (R - L)  # noqa: E731
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">效应量 SMD（标准化均数差，越大表示改善越多）</text>']
    for v, label in ((0, "0"), (0.2, "0.2 小"), (0.5, "0.5 中"), (0.8, "0.8 大")):
        b.append(f'<line x1="{x(v)}" y1="{T - 14}" x2="{x(v)}" y2="{H - 34}" stroke="{LINE}" stroke-width="1"/>')
        b.append(f'<text x="{x(v)}" y="{H - 18}" font-size="11" fill="{INK3}" text-anchor="middle">{label}</text>')
    b.append(f'<rect x="{x(0)}" y="{T - 14}" width="{x(0.2) - x(0)}" height="{H - T - 20}" fill="{SOFT}" opacity=".45"/>')
    for i, (name, v, lo, hi, cert, color) in enumerate(EFFECTS):
        y = T + i * row + 10
        b.append(f'<text x="8" y="{y + 4}" font-size="12" fill="{INK2}">{e(name)}</text>')
        if lo is not None:
            b.append(f'<line x1="{x(lo)}" y1="{y}" x2="{x(hi)}" y2="{y}" stroke="{color}" stroke-width="2" opacity=".45"/>')
            b.append(f'<line x1="{x(lo)}" y1="{y - 4}" x2="{x(lo)}" y2="{y + 4}" stroke="{color}" stroke-width="1.5" opacity=".45"/>')
            b.append(f'<line x1="{x(hi)}" y1="{y - 4}" x2="{x(hi)}" y2="{y + 4}" stroke="{color}" stroke-width="1.5" opacity=".45"/>')
        b.append(f'<circle cx="{x(v)}" cy="{y}" r="6.5" fill="{color}"/>')
        txt = f"{v:.2f}" + (f"  [{lo:.2f}, {hi:.2f}]" if lo is not None else "  证据极不确定")
        b.append(f'<text x="{R + 14}" y="{y + 4}" font-size="12" fill="{INK}" font-weight="500">{e(txt)}</text>')
        b.append(f'<text x="{W - 2}" y="{y + 4}" font-size="11" fill="{INK3}" text-anchor="end">{e(cert)}</text>')
    b.append(f'<text x="{W - 2}" y="16" font-size="11" fill="{INK3}" text-anchor="end">证据确定性</text>')
    return _svg(W, H, "".join(b), "四个比较的效应量与置信区间",
                "机器人训练三项 0.31 到 0.46；虚拟现实替代疗法 0.20；加在常规治疗之外 0.42；对步速几乎无作用。")


# ── 2. 项目散点：业务适配 × 追踪恢复，气泡=星数 ──────────────────────

def project_scatter(projects):
    L, R, T, B = 92, 700, 34, 430
    W, H = 760, B + 62
    x = lambda v: L + (v - 3) / 7 * (R - L)          # 适配 3–10
    y = lambda v: B - (v - 0) / 10 * (B - T)          # 恢复 0–10
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">横轴：业务适配　纵轴：追踪与恢复　气泡大小：Star 数（对数）</text>']
    for v in range(4, 11):
        b.append(f'<line x1="{x(v)}" y1="{T}" x2="{x(v)}" y2="{B}" stroke="{SOFT}" stroke-width="1"/>')
        b.append(f'<text x="{x(v)}" y="{B + 18}" font-size="11" fill="{INK3}" text-anchor="middle">{v}</text>')
    for v in (0, 2, 4, 6, 8, 10):
        b.append(f'<line x1="{L}" y1="{y(v)}" x2="{R}" y2="{y(v)}" stroke="{SOFT}" stroke-width="1"/>')
        b.append(f'<text x="{L - 10}" y="{y(v) + 4}" font-size="11" fill="{INK3}" text-anchor="end">{v}</text>')
    b.append(f'<line x1="{L}" y1="{B}" x2="{R}" y2="{B}" stroke="{LINE}" stroke-width="1.2"/>')
    b.append(f'<line x1="{L}" y1="{T}" x2="{L}" y2="{B}" stroke="{LINE}" stroke-width="1.2"/>')
    import math
    for p in projects:
        r = 4 + math.log10(max(p["stars"], 1)) * 2.4
        color = OK if p["level"] == "实测通过" else WARN if p["level"] == "实测受限" else BLUE if p["fit"] >= 8 else "#8e8e93"
        b.append(f'<circle cx="{x(p["fit"]):.1f}" cy="{y(p["trace_s"]):.1f}" r="{r:.1f}" fill="{color}" opacity=".38" stroke="{color}" stroke-width="1.4"/>')
    labels = [("langgraph", 6, -12), ("n8n", 8, -12), ("rehab-robot-mcp", 10, 4), ("litellm", -8, -12),
              ("dbos-transact-py", 10, 4), ("ollama", 10, 4), ("langgenius/dify", 8, -12), ("promptfoo", 8, 14)]
    for key, dx, dy in labels:
        p = next((q for q in projects if q["repo"].endswith(key) or q["repo"] == key), None)
        if not p:
            continue
        b.append(f'<text x="{x(p["fit"]) + dx:.1f}" y="{y(p["trace_s"]) + dy:.1f}" font-size="11" fill="{INK2}" '
                 f'text-anchor="{"end" if dx < 0 else "start"}">{e(p["repo"].split("/")[-1])}</text>')
    b.append(f'<text x="{R}" y="{B + 40}" font-size="11" fill="{INK3}" text-anchor="end">'
             f'绿=实测通过　黄=实测受限　蓝=业务适配≥8　灰=其余</text>')
    return _svg(W, H, "".join(b), "20 个项目的业务适配与恢复能力分布",
                "左上角是高恢复低适配的工具，右下角是高适配低恢复的康复专项。星数大的气泡集中在中间。")


# ── 3. 性能条形对比 ────────────────────────────────────────────

def perf_bars(local, live):
    rows = [("首页", "index.html"), ("20 个工作流", "workflows.html"), ("实测记录", "trials.html"),
            ("需求与分层", "strategy.html"), ("风险与思维模型", "risks.html"),
            ("性能分析", "performance.html"), ("设计依据", "design.html")]
    W, L, R = 760, 150, 690
    row_h, top = 46, 44
    H = top + row_h * len(rows) + 30
    mx = 16.0
    x = lambda v: L + min(v, mx) / mx * (R - L)  # noqa: E731
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">最大内容绘制（秒）。上：本机静态服务　下：线上 GitHub Pages，同样限速</text>']
    for v in (0, 4, 8, 12, 16):
        b.append(f'<line x1="{x(v)}" y1="{top - 12}" x2="{x(v)}" y2="{H - 20}" stroke="{SOFT}" stroke-width="1"/>')
        b.append(f'<text x="{x(v)}" y="{H - 4}" font-size="11" fill="{INK3}" text-anchor="middle">{v}s</text>')
    for i, (name, key) in enumerate(rows):
        y = top + i * row_h
        lv = local["pages"].get(key, {}).get("lcp_ms", 0) / 1000
        rv = live["pages"].get(key, {}).get("lcp_ms", 0) / 1000
        b.append(f'<text x="8" y="{y + 22}" font-size="12" fill="{INK2}">{e(name)}</text>')
        if lv > 0:
            b.append(f'<rect x="{L}" y="{y + 2}" width="{max(2, x(lv) - L):.1f}" height="12" rx="3" fill="{BLUE}"/>')
            b.append(f'<text x="{x(lv) + 8:.1f}" y="{y + 12}" font-size="11" fill="{INK3}">{lv:.2f}</text>')
        else:
            b.append(f'<text x="{L + 6}" y="{y + 13}" font-size="11" fill="{INK3}">本机未测</text>')
        b.append(f'<rect x="{L}" y="{y + 19}" width="{max(2, x(rv) - L):.1f}" height="12" rx="3" fill="{INK}" opacity=".72"/>')
        b.append(f'<text x="{x(rv) + 8:.1f}" y="{y + 29}" font-size="11" fill="{INK3}">{rv:.2f}</text>')
    return _svg(W, H, "".join(b), "本机与线上的最大内容绘制对比", "线上每页都比本机慢 1 倍以上，实测记录那一页差得最多。")


def experiment_bars():
    W, H, L, R = 760, 210, 210, 690
    data = [("首页 · 现在", 808, INK3), ("首页 · 样式内联", 384, BLUE),
            ("20 个工作流 · 现在", 724, INK3), ("20 个工作流 · 样式内联", 392, BLUE)]
    mx = 900
    x = lambda v: L + v / mx * (R - L)  # noqa: E731
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">最大内容绘制（毫秒），三次中位数</text>']
    for i, (name, v, color) in enumerate(data):
        y = 44 + i * 40
        b.append(f'<text x="8" y="{y + 15}" font-size="12" fill="{INK2}">{e(name)}</text>')
        b.append(f'<rect x="{L}" y="{y + 2}" width="{x(v) - L:.1f}" height="18" rx="4" fill="{color}" opacity="{0.55 if color == INK3 else 1}"/>')
        b.append(f'<text x="{x(v) + 10:.1f}" y="{y + 16}" font-size="12" fill="{INK}" font-weight="500">{v} ms</text>')
    b.append(f'<line x1="{x(250)}" y1="34" x2="{x(250)}" y2="{H - 26}" stroke="{BAD}" stroke-width="1.2" stroke-dasharray="4 4"/>')
    b.append(f'<text x="{x(250) + 6}" y="{H - 12}" font-size="11" fill="{BAD}">物理下限约 250 ms</text>')
    b.append(f'<text x="{x(808) - 6}" y="{H - 12}" font-size="11" fill="{OK}" text-anchor="end">省 424 ms，2.1 倍</text>')
    return _svg(W, H, "".join(b), "样式表内联前后的对比", "首页从 808 毫秒降到 384 毫秒，20 个工作流从 724 降到 392。")


# ── 4. 五轮修改的通过率台阶 ────────────────────────────────────

def rounds_step():
    steps = [("v1 零样本", 0, 0), ("v2 写死字段", 3, 0), ("v3 约束解码", 6, 0),
             ("v4 加归一化", 6, 0), ("v5 关节分开判", 6, 0)]
    W, H, L, B, T = 760, 320, 64, 236, 40
    x = lambda i: L + 40 + i * 130  # noqa: E731
    y = lambda v: B - v / 6 * (B - T)  # noqa: E731
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">六次生成里通过「结构合法」的次数（上限 6）</text>']
    for v in (0, 2, 4, 6):
        b.append(f'<line x1="{L}" y1="{y(v)}" x2="{W - 20}" y2="{y(v)}" stroke="{SOFT}" stroke-width="1"/>')
        b.append(f'<text x="{L - 10}" y="{y(v) + 4}" font-size="11" fill="{INK3}" text-anchor="end">{v}</text>')
    pts = [(x(i), y(s[1])) for i, s in enumerate(steps)]
    b.append('<path d="M' + " L".join(f"{a:.1f} {c:.1f}" for a, c in pts) + f'" fill="none" stroke="{BLUE}" stroke-width="2.5"/>')
    for i, (name, s1, _) in enumerate(steps):
        b.append(f'<circle cx="{x(i):.1f}" cy="{y(s1):.1f}" r="6" fill="#fff" stroke="{BLUE}" stroke-width="2.5"/>')
        b.append(f'<text x="{x(i):.1f}" y="{y(s1) - 14:.1f}" font-size="12" fill="{INK}" font-weight="600" text-anchor="middle">{s1}/6</text>')
        b.append(f'<text x="{x(i):.1f}" y="{B + 22}" font-size="11" fill="{INK2}" text-anchor="middle">{e(name)}</text>')
    # 第二条数据：六项全过的次数，五轮都是 0；画在零线上方一点，避免压住蓝点
    yy = y(0) - 9
    b.append(f'<line x1="{L}" y1="{yy}" x2="{W - 20}" y2="{yy}" stroke="{BAD}" stroke-width="1.4" stroke-dasharray="5 4"/>')
    for i in range(len(steps)):
        b.append(f'<rect x="{x(i) - 4:.1f}" y="{yy - 4}" width="8" height="8" rx="2" fill="{BAD}"/>')
    b.append(f'<text x="{W - 20}" y="{yy - 12}" font-size="11" fill="{BAD}" text-anchor="end">六项全过（S1–S6）：五轮都是 0/6</text>')
    b.append(f'<text x="{L}" y="{B + 48}" font-size="11" fill="{INK3}">结构问题被拦住了，算术和安全问题没有被拦住——所以红线一直贴在 0 上。</text>')
    return _svg(W, H, "".join(b), "五轮修改后结构合法率的提升",
                "结构合法从 0/6 升到 6/6，但整体通过始终为 0/6。")


# ── 5. 20 个风险的命中条 ────────────────────────────────────────

def risk_strip(hits):
    W, cell, gap, top = 760, 30, 8, 34
    cols = 10
    rows = 2
    H = top + rows * (cell + 26) + 10
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">20 个风险，这一轮调查里实际出现了几个（实心=出现）</text>']
    for i, hit in enumerate(hits):
        r, c = divmod(i, cols)
        x = c * (cell + gap) + 4
        y = top + r * (cell + 26)
        b.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="6" fill="{BAD if hit else SOFT}" opacity="{0.85 if hit else 1}"/>')
        b.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 4}" font-size="11" text-anchor="middle" '
                 f'fill="{"#fff" if hit else INK3}" font-weight="{"600" if hit else "400"}">{i + 1}</text>')
        b.append(f'<text x="{x + cell / 2}" y="{y + cell + 14}" font-size="10" fill="{INK3}" text-anchor="middle">{"中" if hit else "—"}</text>')
    n = sum(1 for h in hits if h)
    b.append(f'<text x="{W - 4}" y="{H - 2}" font-size="12" fill="{INK}" text-anchor="end">20 条里中了 {n} 条</text>')
    return _svg(W, H, "".join(b), "20 个风险的命中情况", f"20 条里这一轮实际出现了 {n} 条。")


# ── 6. 四个层级的阶梯：执行在缩小，判断在变大 ──────────────────────

TIERS = [("30–80 万", "交互设计 / 产品", 0.78, "写初稿、查资料"),
         ("100–300 万", "方向负责人", 0.55, "跑实验、比基线"),
         ("500 万–千万", "技术负责人", 0.30, "定标准、当对手"),
         ("上亿", "押注路线的人", 0.12, "推演路线、下注")]


def tier_ladder():
    W, H = 820, 340
    L, R, T, B = 40, 780, 62, 250
    step = (R - L) / 4
    b = [f'<text x="0" y="16" font-size="13" fill="{INK3}">每一层里，AI 承担的和人承担的</text>']
    b.append(f'<text x="{W - 210}" y="16" font-size="11" fill="{BLUE}" font-weight="500">■ AI 承担的执行</text>')
    b.append(f'<text x="{W - 96}" y="16" font-size="11" fill="{INK}" font-weight="500">■ 人守住的判断</text>')
    for i, (pay, who, exec_ratio, what) in enumerate(TIERS):
        x = L + i * step
        h = 46 + i * 40
        y = B - h
        w = step - 18
        b.append(f'<rect x="{x:.0f}" y="{y}" width="{w * exec_ratio:.0f}" height="{h}" rx="5" fill="{BLUE}" opacity=".28"/>')
        b.append(f'<rect x="{x + w * exec_ratio:.0f}" y="{y}" width="{w * (1 - exec_ratio):.0f}" height="{h}" rx="5" fill="{INK}" opacity=".82"/>')
        b.append(f'<text x="{x:.0f}" y="{y - 24}" font-size="13" fill="{INK}" font-weight="600">{e(pay)}</text>')
        b.append(f'<text x="{x:.0f}" y="{y - 8}" font-size="11" fill="{INK2}">{e(what)}</text>')
        b.append(f'<text x="{x:.0f}" y="{B + 18}" font-size="11" fill="{INK3}">{e(who)}</text>')
    b.append(f'<line x1="{L}" y1="{B}" x2="{R}" y2="{B}" stroke="{LINE}" stroke-width="1.2"/>')
    return _svg(W, H, "".join(b), "四个年薪层级的 AI 分工变化",
                "越往上，蓝色（AI 执行）越窄，深色（人判断）越宽。")
