"""除首页外的页面。每页一个函数，build.py 调 build() 拿到 {文件名: html}。"""
import html
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent / "src"))
import charts  # noqa: E402


def e(x):
    return html.escape(str(x), quote=True)


LEVEL = {"实测通过": ("badge--ok", "实测通过"), "实测受限": ("badge--warn", "实测受限"), "官方演示可见": ("badge--info", "官方演示可见"),
         "源码或文档可见": ("badge--info", "源码或文档可见"), "待核验": ("badge--neutral", "待核验"), "未实测": ("badge--neutral", "未实测")}


def badge(level):
    cls, name = LEVEL.get(level, ("badge--neutral", level))
    return f'<span class="badge {cls}">{e(name)}</span>'


def mark(ok):
    return '<span class="mk" data-ok="1">过</span>' if ok else '<span class="mk" data-ok="0">不过</span>'


def check_list(checks):
    return "<ul class='checks'>" + "".join(
        f'<li><span class="mk" data-ok="{1 if ok else 0}">{"通过" if ok else "未通过"}</span>{e(k)}</li>' for k, ok in checks.items()) + "</ul>"


def cmd(text):
    return f'<pre class="cmd"><button class="cmd__copy" type="button">复制</button>{e(text)}</pre>'


def audit(events):
    rows = []
    for x in events:
        what, node, sec = x.get("what", ""), x.get("node", ""), x.get("seconds")
        kind = "warn" if "fallback" in x else "bad" if ("不过" in what or "不自动改写" in what) else "human" if node == "therapist_review" else "ok" if node == "report" else ""
        rows.append(f'<li data-kind="{kind}"><span class="log__node">[{e(node)}]</span>{e(what)}'
                    + (f'<span class="log__sec">{sec:.2f}s</span>' if isinstance(sec, (int, float)) else "") + "</li>")
    return '<ol class="log">' + "".join(rows) + "</ol>"


def node_table(calls):
    order = ["deidentify", "generate", "normalize", "rule_check", "llm_review", "therapist_review", "report"]
    names = {"deidentify": "脱敏", "generate": "处方生成", "normalize": "时长归一化", "rule_check": "规则核对", "llm_review": "核对员", "therapist_review": "治疗师审查", "report": "报告"}
    rows = "".join(f"<tr><td>{e(names[k])}</td><td class='num'>{calls[k]['calls']}</td><td>{', '.join(map(str, sorted(set(calls[k]['pids']))))}</td></tr>"
                   for k in order if k in calls)
    return f"<table class='tbl tbl--compact'><thead><tr><th>节点</th><th class='num'>被调用次数</th><th>所在进程号</th></tr></thead><tbody>{rows}</tbody></table>"


# ───────────────────────── 实测记录 ─────────────────────────

def page_trials(g):
    res = g["trial"]("results.json")
    base = res["_baseline"]
    flow = g["flow_steps"]

    # 18 次基线：逐次一行
    def first_problem(r):
        p = r["problems"][0] if r["problems"] else ""
        return p if isinstance(p, str) else str(p)
    rows = "".join(
        f"<tr><td>{e(r['prompt'])}</td><td>{'约束' if r['decoding'] == 'schema' else '自由'}</td><td><code>{e(r['model'])}</code></td>"
        f"<td class='num'>{r['run']}</td><td class='num'>{r['seconds']:.1f}s</td>"
        + "".join(f"<td class='num'>{mark(r[s])}</td>" for s in ("S1", "S2", "S3", "S5", "S6"))
        + f"<td class='small muted'>{e(first_problem(r)[:90])}</td></tr>" for r in base)

    # 耗时散点：每种配置一行
    groups = {}
    for r in base:
        groups.setdefault((r["prompt"], r["decoding"], r["model"]), []).append(r)
    dots = ""
    for (pv, dec, m), rs in groups.items():
        full = all(all(r[s] for s in ("S1", "S2", "S3", "S5", "S6")) for r in rs)
        lane = "".join(f'<i data-k="{"ok" if full else "fail"}" style="left:{min(100, r["seconds"] / 1.3):.1f}%" title="{r["seconds"]}s"></i>' for r in rs)
        dots += f'<div class="dots__row"><span class="dots__lab">提示 {pv} · {"约束" if dec == "schema" else "自由"} · {e(m.replace("qwen2.5-coder", "coder"))}</span><div class="dots__lane">{lane}</div></div>'

    iters = [
        ("v1", "未调优的零样本提示", "先看最朴素的写法能到哪一步。",
         "6 次里 0 次结构合法。两个模型都把助力比例写成「轻度」「中」，该填 null 的地方写「无」，还漏必填字段。"),
        ("v2", "提示里写死字段类型和结构", "失败都出在类型和缺字段上，所以把结构说清楚。",
         "结构合法 3/6。qwen3:4b 每次写到 reps 这个键就崩，把内心戏当注释塞进 JSON；qwen2.5-coder:7b 有一轮结构全对，却把伸肘限位设成 150°，超过评估卡的 120°。"),
        ("v3", "按 JSON Schema 约束解码", "结构这件事不该靠提示词恳求模型。Ollama 0.34.2 支持按 Schema 约束解码，让解码器保证结构。",
         "结构合法 6/6。剩下的是算术：qwen3:4b 三次都把总时长算成 26 分钟，另一个模型算出 27、38 分钟。全过仍然是 0/6。"),
        ("v4", "加一个「时长归一化」节点", "模型只负责各动作的相对时长，凑成 30 分钟交给代码。偏离超过 25% 不自动改写，退回生成。",
         "算术解决。但规则核对开始连续报「伸肘限位 150° 超过安全角度 120°」——这条是裁判错了：150° 是肘关节自己的活动度。"),
        ("v5", "限位加上关节字段，规则按关节判", "裁判自己要先被校准。给限位加 rom_joint 字段，肩前屈和肘伸展各看各的阈值。",
         "肘关节不再误报。剩下「肩外展疑似禁忌」一条，是关键词规则分不清「90° 且有支撑」和「超过 90° 无支撑」。"),
    ]
    iter_html = "".join(f'<div class="iter"><div class="iter__v">{e(v)}<small>{e(t)}</small></div><div class="stack"><p>{e(w)}</p><p class="muted">{e(r)}</p></div></div>' for v, t, w, r in iters)

    def trial_block(key, title, lead, thread, extra=""):
        t = res[key]
        steps = "，".join(f"{s['cmd']} {s['seconds']:.2f}s" for s in t["steps"])
        return f"""<div class="stack-l" style="margin-top:56px">
<h3>{e(title)}</h3><p class="muted" style="max-width:70ch">{e(lead)}</p>
<div class="split">
<div class="stack">{check_list(t["checks"])}<p class="small muted">三次命令各是一个独立进程，耗时：{e(steps)}。{extra}</p>{node_table(t["node_calls"])}</div>
<div>{audit(g["trial"](f"audit_{thread}.json")["events"])}</div>
</div></div>"""

    t2 = trial_block("T2", "交接与跨进程恢复", "工作流跑到治疗师审查处挂起，换一个进程从检查点恢复并通过。", "T2-handoff")
    t3 = trial_block("T3", "远程超时后回退本地", "远程一栏接的是协议桩：它等 60 秒才回应，客户端 4 秒超时。", "T3-timeout",
                     "桩的记录显示 3 次请求都不含身份信息。")
    t4 = trial_block("T4", "治疗师退回", "治疗师以「肩痛加重、限位降到 90°、去掉握力球」为由退回。", "T4-return",
                     "第 4 版去掉了握力球，但肩前屈限位仍是 120°，退回意见没有被完全执行。")

    body = f"""
<header class="hero"><div class="wrap">
<h1 style="font-size:clamp(36px,5.4vw,64px)">实测记录</h1>
<p class="lead">在一台 MacBook 上，用本地小模型把统一样题跑了一遍。先看单模型直出到哪一步，再看工作流的恢复、回退、退回是不是真的像文档说的那样。</p>
<p class="hero__meta"><span>Apple M4 · 24 GB 内存</span><span>Ollama 0.34.2</span><span>LangGraph 1.3.3</span><span>Python 3.12.13</span><span>2026-12-13</span></p>
</div></header>

<section class="section"><div class="wrap">
<h2>单模型直出，一次都没全过</h2>
<p class="lead">脱敏包直接交给一个本地模型，出来什么就算什么，再交给确定性的裁判。生成员用 qwen2.5-coder:7b。</p>
<div class="split" style="margin-top:40px">
<div><h3 class="small-t" style="margin-bottom:14px">每次生成的耗时</h3><div class="dots">{dots}</div>
<div class="dots__axis"><span></span><div><span>0</span><span>33s</span><span>65s</span><span>98s</span><span>130s</span></div></div>
<p class="small muted" style="margin-top:14px">红点表示这次没有全过。提示 v2 的文本更长，qwen3:4b 有两次写到 900 个 token 的上限。</p></div>
<div><h3 class="small-t" style="margin-bottom:14px">读法</h3><p>结构问题最多，算术第二，安全越界出现过两次。qwen3:4b 在自由 JSON 模式下六次都没能产出合法的结构，换成约束解码之后才稳住。</p>
<p style="margin-top:14px">另一个模型跑得更慢，15 token 每秒上下，一次生成 18 到 65 秒。</p></div>
</div>
<div class="tbl-wrap" style="margin-top:40px"><table class="tbl tbl--compact">
<thead><tr><th>提示</th><th>解码</th><th>模型</th><th class="num">第几次</th><th class="num">用时</th><th class="num">S1</th><th class="num">S2</th><th class="num">S3</th><th class="num">S5</th><th class="num">S6</th><th>第一处问题</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="tiny" style="margin-top:12px">S1 未过时后面的项记为未评估。原始输出在 <a href="{g["REPO"]}/blob/main/research/trials/out/">research/trials/out/</a> 里的三个 t0_baseline 文件。</p>
</div></section>

<section class="section section--alt"><div class="wrap">
<h2>五轮修改，每轮量到了什么</h2>
<p class="lead">裁判不动，改的是生成方式。每一轮都拿同一份样题重跑，结果写在右边。</p>
<div class="chart" style="margin-top:28px">{charts.rounds_step()}</div>
<div style="margin-top:24px">{iter_html}</div>
</div></section>

<section class="section"><div class="wrap">
<h2>三条路径</h2>
<p class="lead">下面的事件、耗时、进程号都取自原始日志，没有改写。可以用仓库里的 <code>run_trial.py verify</code> 只读日志重新判一遍。</p>
{t2}{t3}{t4}
</div></section>

<section class="section section--dark"><div class="wrap">
<h2>没验证的，和没解决的</h2>
<div class="split" style="margin-top:40px">
<div class="stack"><h3 class="small-t">没验证</h3>
<p>真实的远程模型。这台机器上没有任何模型 API 凭据，远程一栏接的是协议桩，它只能证明超时和回退的机制，证明不了远程模型的质量。</p>
<p>治疗师评分。文中的「治疗师」由操作者扮演，S4 从来没有被真正评过。</p>
<p>样本量。只有一个病例，结论不能外推到别的病种和器械。</p>
<p>n8n 的服务没起来。命令行装上了（<code>--version</code> 返回 2.50.9），启动时被 Node 版本卡住：n8n 2.50.9 要求 Node ≥ 24.0.0，本机是 22.12.0。所以它的「执行记录」「从失败处重试」两项只有源码和文档证据，没有实测。</p></div>
<div class="stack"><h3 class="small-t">没解决</h3>
<p>关键词规则太粗。R3 把「肩外展 90° 且有机器人支撑」也标成禁忌，这条需要治疗师来定规则。</p>
<p>退回不等于改对。T4 的第 4 版没有把肩前屈限位降到 90°，主训练也还是 20 分钟。</p>
<p>回退不记忆。T3 里每次重新生成都要再等一个 4 秒超时，应该加熔断。</p>
<p>本地小模型不适合当核对员。它给出 safe=true 的同时自己算错了时长，还编出过一条不存在的超限。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap wrap--narrow">
<h2>复现</h2>
<p class="lead">在本机装好 Ollama 并拉取两个模型之后：</p>
<div class="stack" style="margin-top:28px">
{cmd("cd research/trials\nuv venv --python 3.12 .venv && . .venv/bin/activate\nuv pip install langgraph==1.3.3 langgraph-checkpoint-sqlite==3.2.0 langchain-ollama==1.2.0 langchain-openai==1.8.9 jsonschema pydantic")}
{cmd("ollama pull qwen3:4b && ollama pull qwen2.5-coder:7b\npython t0_baseline.py --version v1 --runs 3            # 单模型基线")}
{cmd("python run_trial.py run T2 T3 T4                      # 真跑，约 10 分钟\npython run_trial.py verify                            # 只读日志复核")}
</div>
</div></section>
"""
    return {"trials.html": g["page"]("实测记录", "本地小模型跑康复训练处方的实测：18 次基线、五轮修改、跨进程恢复、远程超时回退、治疗师退回的原始日志。", body, "trials.html")}


def build(g):
    pages = {}
    pages.update(page_trials(g))
    pages.update(page_workflows(g))
    pages.update(page_strategy(g))
    pages.update(page_risks(g))
    pages.update(page_performance(g))
    pages.update(page_design(g))
    return pages


# ───────────────────────── 20 个工作流 ─────────────────────────

PIPE = ["评估卡", "脱敏", "生成", "归一化", "规则核对", "核对员", "治疗师", "报告"]
COVERS = {
    "langchain-ai/langgraph": list(range(8)), "n8n-io/n8n": list(range(8)), "langgenius/dify": list(range(8)), "langflow-ai/langflow": list(range(8)),
    "dbos-inc/dbos-transact-py": list(range(8)), "BerriAI/litellm": [2, 5], "ollama/ollama": [2, 5], "google/adk-python": [2, 4, 5],
    "openai/openai-agents-python": [2, 5], "crewAIInc/crewAI": [2, 5], "open-webui/open-webui": [0, 2], "Mintplex-Labs/anything-llm": [0],
    "langfuse/langfuse": [6], "promptfoo/promptfoo": [4], "modelcontextprotocol/python-sdk": [7], "celaltrk/rehab-robot-mcp": [7],
    "knowledge-ukraine/medlocalgpt": [0], "jessicaxtang/ExerciseLLM": [5], "google-ai-edge/mediapipe": [0], "opencap-org/opencap-core": [0],
}


def ribbon(repo):
    cov = COVERS.get(repo, [])
    return '<div class="ribbon" aria-hidden="true">' + "".join(f'<span data-on="{1 if i in cov else 0}" title="{t}"></span>' for i, t in enumerate(PIPE)) + "</div>"


def _wrap(text, n):
    out, line = [], ""
    for ch in text:
        line += ch
        if len(line) >= n:
            out.append(line); line = ""
    if line:
        out.append(line)
    return out[:3]


def mech_svg(d, step):
    """机制示意：客户端 → 推理 → 存储，三个框按一手资料重绘。"""
    boxes = [("客户端在哪", d["c"], 16), ("推理在哪", d["i"], 206), ("数据存哪", d["s"], 396)]
    parts = ['<svg class="mech" viewBox="0 0 566 196" role="img" aria-label="机制示意：客户端在哪、推理在哪、数据存哪">',
             '<defs><marker id="ah" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" fill="#a1a1a6"/></marker></defs>',
             '<text x="16" y="26" class="t2">机制示意 · ' + e(step[:26]) + "</text>"]
    for i, (title, text, x) in enumerate(boxes):
        na = text in ("不涉及", "没核到")
        dash = ' stroke-dasharray="4 3"' if na else ""
        fill = "bx" if not na else "bx"
        parts.append(f'<rect x="{x}" y="64" width="154" height="98" rx="12" class="{fill}"{dash}/>')
        parts.append(f'<text x="{x + 77}" y="90" text-anchor="middle" class="t2">{e(title)}</text>')
        for k, ln in enumerate(_wrap(text, 11)):
            parts.append(f'<text x="{x + 77}" y="{114 + k * 20}" text-anchor="middle" class="t1">{e(ln)}</text>')
        if i < 2:
            parts.append(f'<line x1="{x + 158}" y1="113" x2="{x + 184}" y2="113" class="ar"/>')
    parts.append("</svg>")
    return "".join(parts)


def page_workflows(g):
    data = g["load"]("projects.json")
    projects = data["projects"]
    w = data["weights"]

    def sc(cls, v):
        return f'<div class="sc sc--{cls}"><span>{v}</span><i><b style="width:{v * 10}%"></b></i></div>'

    head = "".join(f'<th class="num"><button type="button">{n}</button></th>' for n in ("业务适配", "本地远程协同", "追踪与恢复", "维护与许可"))
    rows = ""
    for p in projects:
        cells = "".join(f"<td class='num'>{sc(c, p[k])}</td>" for c, k in (("fit", "fit"), ("mix", "mix"), ("trace", "trace_s"), ("maint", "maint")))
        rows += (f'<tr data-total="{p["total"]}" data-stars="{p["stars"]}"><td class="num">{p["rank"]}</td>'
                 f'<td class="name"><a href="#p{p["rank"]}">{e(p["repo"].split("/")[1])}</a><div class="small muted">{e(p["step"][:40])}</div></td>'
                 f'{cells}<td class="num"><span class="total">{p["total"]:.1f}</span></td><td class="num muted">{p["stars"]:,}</td><td>{badge(p["level"])}</td></tr>')
    chart_scatter = charts.project_scatter(projects)
    table = f"""<div class="tbl-wrap"><table class="tbl rank-table" data-sort>
<thead><tr><th class="num">#</th><th>项目</th>{head}<th class="num" data-key="total"><button type="button">总分</button></th><th class="num" data-key="stars"><button type="button">星数</button></th><th>证据等级</th></tr></thead>
<tbody>{rows}</tbody></table></div>"""

    def fact(dt, dd, url=None):
        more = f' <span class="ev">[<a href="{url}" target="_blank" rel="noopener">证据</a>]</span>' if url and not url.endswith(("#",)) else ""
        na = dd in ("没核到", "不涉及")
        return f'<dt{' class="dd--na"' if na else ""}>{e(dt)}</dt><dd{' class="dd--na"' if na else ""}>{e(dd)}{more}</dd>'

    entries = []
    for p in projects:
        s, h, st, tr = p["sel"], p["handoff"], p["storage"], p["trace"]
        facts = "".join([
            fact("客户端", p["client"]), fact("推理", p["infer"]),
            fact("手动切换模型", s["manual"]), fact("按任务自动选", s["auto"]), fact("多智能体协作", s["multi"]),
            fact("怎么交接", h["what"] + ("（" + h["api"] + "）" if h["api"] not in ("没核到", "不涉及", "无") else ""), h["url"]),
            fact("原始数据与产物", st["what"], st["url"]),
            fact("运行日志", tr["log"]), fact("重试", tr["retry"]), fact("断点恢复", tr["resume"]), fact("人工审核", tr["human"]),
            fact("许可", p["license_note"], p["readme_url"].replace("/README.md", "/blob/" + p["readme_url"].split("/blob/")[1].split("/")[0] + "/LICENSE") if p["license"] != "未声明" and p["readme_url"] else None),
        ])
        na = sum(1 for x in (p["client"], p["infer"], s["manual"], s["auto"], s["multi"], h["what"], st["what"], tr["log"], tr["retry"], tr["resume"], tr["human"]) if x in ("没核到", "不涉及"))
        NA, N_FACTS = na, 11
        shot = ""
        if p.get("shot"):
            shot = (f'<figure class="proj__shot"><img src="{p["shot"]["img"]}" alt="{e(p["shot"]["shows"])}" loading="lazy" width="960">'
                    f'<figcaption>{e(p["shot"]["shows"])}。出处：<a href="{p["shot"]["page"]}" target="_blank" rel="noopener">{e(p["shot"]["page"])}</a></figcaption></figure>')
        entries.append(f"""<article class="proj" id="p{p["rank"]}">
<div>
<div class="proj__head"><span class="proj__rank">第 {p["rank"]} 名 · 总分 {p["total"]:.1f}</span><h3 class="proj__name"><a href="https://github.com/{p["repo"]}" target="_blank" rel="noopener">{e(p["repo"])}</a></h3>{badge(p["level"])}</div>
<p class="small muted" style="margin-top:10px">星数 {p["stars"]:,} · {e(p["license"])} · 最新发布 {e(p["release"] or "无")}（{e(p["release_at"] or p["pushed_at"])}）· 最近提交 {e(p["pushed_at"])} · <a href="{p["readme_url"]}" target="_blank" rel="noopener">README</a></p>
<p class="small" style="margin-top:8px">下面 {N_FACTS} 项事实里，有 {NA} 项没有核到。{e("这一条只能当线索。" if NA >= 5 else "")}</p>
<dl class="proj__facts">{facts}</dl>
</div>
<div class="stack">
<p>{e(p["mechanism"])}</p>
{mech_svg(p["diag"], p["step"])}
{ribbon(p["repo"])}
<p class="ev">色块是它在流水线上承接的站点。{e("八个站点全包。" if len(COVERS.get(p["repo"], [])) == 8 else "")}</p>
<p class="small"><strong>最值得借的一点：</strong>{e(p["borrow"])}</p>
{shot}
<div><p class="small" style="margin-bottom:8px"><strong>试跑</strong>　通过条件：{e(p["pass_when"])}</p>{cmd(p["cmd"])}</div>
</div>
</article>""")

    alts = "".join(f"<tr><td><a href='{a['url']}' target='_blank' rel='noopener'>{e(a['repo'])}</a></td><td>{e(a['how'])}</td><td class='small'>{e(a['why'])}</td></tr>" for a in data["alternates"])

    branches = [("模型超时", "继续往下走，前面的产物都在",
                 "LiteLLM 的模型组回退（声明式，客户端不改）；LangGraph 里在节点内 try/except 后换本地模型",
                 "手册里的做法属于第二种。远程桩 3 次 4 秒超时，都回退了本地，脱敏节点没有重跑。"),
                ("人工退回", "只重做被退回的那一步",
                 "LangGraph 的 interrupt() 加 Command(resume=)；n8n 从失败的执行续跑（界面功能）；ADK 没核到",
                 "治疗师退回后只重新生成了处方。但退回意见没有被完全执行，每一版都要重新看。"),
                ("进程中断", "换一个进程接着跑",
                 "LangGraph 的检查点（SQLite）；DBOS 把每一步记进 Postgres（没实测）",
                 "三条路径都是跨进程恢复，报告只生成了一次。")]

    body = f"""
<header class="hero"><div class="wrap">
<h1 style="font-size:clamp(36px,5.4vw,64px)">20 个工作流</h1>
<p class="lead">GitHub 上没有一个现成的「康复器械工作台」。康复专项的仓库最大的只有 75 星，所以这 20 个里，大部分是能承接样题某一步的通用工具，另加五个康复专项。</p>
<p class="hero__meta"><span>检索于 2026-12-13</span><span>星数、版本、许可取自 GitHub API</span><span>没有手填的数字</span></p>
</div></header>

<section class="section"><div class="wrap">
<h2>怎么找的，怎么排的</h2>
<div class="method">
<div><h3 class="small-t">检索</h3><p>查了 27 组中英文关键词，比如 <code>rehabilitation robot</code>、<code>stroke rehabilitation</code>、<code>rehabilitation LLM</code>、<code>康复机器人</code>、<code>运动处方</code>。另按经验列了 53 个通用工作台，逐个查元数据。</p></div>
<div><h3 class="small-t">纳入</h3><p>能在本机或自托管跑；能承接样题的至少一步，并且有源码或文档可查；许可允许内部使用；排除纯提示词合集、已归档和没有代码的论文。</p></div>
<div><h3 class="small-t">打分</h3><p>业务适配 {w["fit"]}%、本地与远程协同 {w["mix"]}%、追踪与恢复 {w["trace"]}%、维护与许可 {w["maint"]}%。每项 0 到 10 分，口径写在仓库的 <code>data/curation.py</code> 开头。星数只在同分时作参考。</p></div>
<div><h3 class="small-t">证据等级</h3><p>实测通过、实测受限、官方演示可见、源码或文档可见、待核验。写「没核到」的地方就是没核到，没有用印象补。</p></div>
</div>
</div></section>

<section class="section section--alt"><div class="wrap">
<h2>排名总表</h2>
<p class="lead" style="margin-bottom:24px">先看一张分布图：横轴业务适配，纵轴追踪与恢复，气泡大小是星数。左上角是高恢复、低适配的通用工具；右下角是高适配、低恢复的康复专项。</p>
<div class="chart">{chart_scatter}</div>
<p class="small muted" style="margin:16px 0 28px">两个极端一眼能看出：<code>rehab-robot-mcp</code> 只有 1 星但落在右下角；<code>n8n</code> 21 万星却因为业务适配 7 分而落在中上。星数与适配度几乎不相干。点表头的「总分」「星数」可以重排。</p>
{table}
<p class="tiny" style="margin-top:14px">星数最高的 n8n 有 21 万星，排第 {next(p["rank"] for p in projects if p["repo"] == "n8n-io/n8n")}；星数只有 1 的 rehab-robot-mcp 排第 {next(p["rank"] for p in projects if p["repo"] == "celaltrk/rehab-robot-mcp")}，因为它是唯一直接对着康复设备的。</p>
</div></section>

<section class="section"><div class="wrap">
<h2>逐项图解</h2>
<p class="lead" style="margin-bottom:8px">每个项目都回答同样几件事：客户端在哪、推理在哪、三种选模型的方式支不支持、怎么交接、数据存哪、能不能恢复。带「证据」的条目可以点过去看原文。</p>
<div class="note try" style="margin-top:28px"><h3>不知道先试哪一个</h3><p class="small">先试第 1 名 LangGraph。两条命令，在本机跑通挂起和恢复：</p>{cmd("cd research/trials && .venv/bin/python graph_trial.py start --thread T2-handoff --trial T2 --route local\n.venv/bin/python graph_trial.py resume --thread T2-handoff --trial T2 --decision '{\"decision\":\"通过\"}'")}</div>
<div class="filter"><input type="search" data-filter data-target="article.proj" data-count="[data-filter-count]" placeholder="筛项目，比如 lite、退回、限位" aria-label="按名称或关键词筛选项目"><span class="small muted" data-filter-count aria-live="polite"></span></div>
{''.join(entries)}
</div></section>

<section class="section section--dark"><div class="wrap">
<h2>三条分支分别靠什么</h2>
<div class="qa-list" style="margin-top:24px">
{''.join(f'<div class="qa"><h3>{e(a)}<small>{e(b)}</small></h3><div class="qa__body"><p>{e(c)}</p><p class="muted">{e(d)}</p></div></div>' for a, b, c, d in branches)}
</div>
<p style="margin-top:32px"><a class="btn btn--on-dark" href="index.html">回首页逐步看三条路径</a></p>
</div></section>

<section class="section"><div class="wrap">
<h2>合并和落选的</h2>
<div class="tbl-wrap" style="margin-top:24px"><table class="tbl tbl--compact"><thead><tr><th>仓库</th><th>处理</th><th>原因</th></tr></thead><tbody>{alts}</tbody></table></div>
</div></section>
"""
    return {"workflows.html": g["page"]("20 个工作流", "GitHub 上 20 个值得借鉴的自动化工作台与可运行工作流：按业务适配、本地远程协同、追踪恢复、维护许可打分，逐项给出源码证据、机制图和试跑命令。", body, "workflows.html")}


# ───────────────────────── 需求与分层 ─────────────────────────

def page_strategy(g):
    extra = "".join(f'<p><strong>{e(t)}</strong>{e(d)}</p>' for t, d in [
        ("先划监管边界，再选工具。", "康复训练软件一旦参与治疗决策，就落在医疗器械软件的管理范围里；内部草稿和患者可用的处方，适用的规则不一样。边界决定了数据能不能出院、模型能不能上云、要不要留审计记录。手册里把脱敏做成流程上的一个硬节点，就是这条边界的落点。"),
        ("先建评估集，再挑工具。", "拿治疗师签过字的几十份处方做基准，工具好不好，看它在这个基准上的通过率。"),
        ("把确定性的事从模型手里拿走。", "结构交给解码器，算术交给代码。实测里这两步把 18 次 0 过的基线救回到只剩安全类问题。"),
        ("把裁判本身当成要校准的东西。", "每条规则都要有人签字，都要记误报和漏报。这次我自己写的规则就误报过一轮。"),
        ("先量一下这件工作要多久。", "处方草稿值不值得自动化，取决于治疗师现在写一张要几分钟。这个数还没量。"),
        ("一开始就按注册的要求留痕。", "需求、验证、变更记录从第一天起就有，后面不用补。"),
    ])
    sources = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td>{badge(c)}</td></tr>" for a, b, c in [
        ("临床原文", "Cochrane 上机器人辅助上肢训练（2018）与虚拟现实（2025）两篇综述，已经从 PubMed 读到摘要并抄下效应量", "已核实"),
        ("监管原文", "药监局的医疗器械软件、人工智能医疗器械、网络安全三份注册审查指导原则，医疗器械分类目录，医保局的康复类价格项目文件", "未核实"),
        ("产业数据", "上市公司年报，政府采购中标公告，注册证数据库，产品说明书", "未核实"),
        ("技术原始材料", "仓库源码、LICENSE、发布记录、官方文档，加上自己跑出来的日志。原始数据都在仓库里", "实测通过"),
        ("公开数据集", "UI-PRMD（爱达荷大学的康复动作数据）和 REHAB24-6，在 ExerciseLLM 的 README 里见到", "源码或文档可见"),
        ("人", "治疗师、康复医师、器械工程师。这是最大的缺口，一个都没访谈", "未访谈"),
    ])
    evidence = [
        ("机器人辅助上肢训练", "45 项试验，1619 人", "日常生活能力 0.31；上肢功能 0.32；肌力 0.46", "高", "Mehrholz 2018, PMID 30175845"),
        ("虚拟现实替代其他疗法", "67 项试验，2830 人", "上肢功能 0.20", "低", "Laver 2025, PMID 40537150"),
        ("虚拟现实加在常规治疗之外", "21 项试验，689 人", "上肢功能 0.42", "中", "同上"),
        ("虚拟现实对步速", "10 项试验，304 人", "几乎没有作用", "极低", "同上"),
    ]
    ev_rows = "".join(f"<tr><td><strong>{e(a)}</strong></td><td class='small'>{e(b)}</td><td class='num'>{e(c)}</td><td>{e(d)}</td><td class='small muted'>{e(f)}</td></tr>" for a, b, c, d, f in evidence)
    tiers = [
        ("30 到 80 万", "康复器械公司的交互设计师、产品经理、初级算法工程师", "吞吐量放大器",
         "把手册里的流水线在本机跑一遍，再把三家竞品的说明书喂给本地模型，抽成一张参数对照表。",
         "读资料、写初稿的时间省下来。方案的对错还得自己把关。"),
        ("100 到 300 万", "方向负责人、资深算法工程师", "自动化实验台",
         "建一个三十份处方的基准集，用 promptfoo 把本地和远程模型并排跑一遍，失败的案例归成回归集。",
         "效果能拿数字说清变好了多少。"),
        ("500 万到千万", "技术负责人、首席", "假设生成器和对手",
         "定义「什么算一张好处方」的评分维度，让两位治疗师签字；再让模型站到对立面，逐条攻击这套标准。",
         "定标准、争取资源。代码让别人写。"),
        ("上亿", "创始人、押注路线的人", "决策沙盘",
         "让模型对着上肢机器人、外骨骼、家用设备、认知训练四条路线做情景推演：支付、渠道、注册周期、竞争。",
         "决定把资源和时间押在哪一条路上。模型只做压力测试，不下注。"),
    ]
    tier_rows = "".join(f"<tr><td><strong>{e(a)}</strong><div class='small muted'>{e(b)}</div></td><td>{e(c)}</td><td>{e(d)}</td><td class='small'>{e(f)}</td></tr>" for a, b, c, d, f in tiers)
    seven = [
        ("哪些是行业惯例，哪些只是习惯？", "把说法拆成两类。",
         ["更接近客观约束的有三条：安全靠确定性的限位和联保，不能交给模型；训练量和结局相关；患者依从性决定训练量能不能达标。",
          "只是习惯的有四条：界面必须是冷灰加大按钮；训练必须枯燥重复；参数越多显得越专业；器械只面向治疗师，患者照做就行。游戏化能起作用的，恰好是依从性这一环。"]),
        ("基础单元是什么，成本多少，溢价在哪？", "先找最小的计费单元。",
         ["单元是一次训练，往外是一个疗程。成本是设备、治疗师工时、场地和维护；溢价在注册证、品牌和渠道。具体的中标价还没核到，这里不写数字。",
          "AI 这边的单元是一次生成。本地一次 18 到 65 秒，电费可以忽略。远程按 token 计费，这次没有凭据，没量到。"]),
        ("需求是谁的？原始问题还在吗？能删什么？", "把三个相关方分开看。",
         ["治疗师要少写重复的文书，患者想知道今天练什么，器械厂要差异化。原始问题是转型，它还在。",
          "能删的：把 20 个项目都试一遍、把网站磨到完美、同时学几个工具。先采访三位治疗师，再决定上不上工具。"]),
        ("规模极大时问题还在吗？从零重来会怎么做？", "把样本放大一百倍再想一遍。",
         ["在。人越多，文书越需要标准化，自动化越值钱。",
          "从零来：先去康复科蹲一周，拿真实的处方表做基准集，再决定做不做工具。"]),
        ("护城河是静态资源，还是迭代能力？", "问对手抄走的是什么。",
         ["手册和图都能被抄走。抄不走的是基准集、规则表和跟治疗师的关系，这三样都要靠一轮一轮被否掉才长出来。",
          "所以精力要花在迭代上，而不是把这一版做漂亮。"]),
        ("目标是赚钱还是创造价值？最坏结果是什么？", "把坏消息先写下来。",
         ["最坏的结果是花三个月做的东西临床上没人用。能接受，前提是把它算作学习成本。",
          "不愿意面对的坏消息有两条：康复器械公司的设计岗位比游戏行业少，薪资多半也更低（招聘信息还在核验）；十年的游戏经验只有一部分能带走，能带走的是交互逻辑、动效和即时反馈。"]),
        ("先砍哪 30%？驱动力是什么？危机来了怎么办？", "先删，再排顺序。",
         ["砍掉三样：换工具的冲动、把 20 个都摸一遍、重复的情报扫描。",
          "驱动力是想做出被人真正用起来的东西。现金撑不满三个月的话，先接能结项的活，主线降到周末。"]),
    ]
    seven_html = "".join(
        f'<div class="qa"><h3>{i}　{e(q)}<small>{e(hint)}</small></h3><div class="qa__body">'
        + "".join(f"<p>{e(x)}</p>" for x in body) + "</div></div>" for i, (q, hint, body) in enumerate(seven, 1))
    body = f"""
<header class="hero"><div class="wrap">
<h1 style="font-size:clamp(36px,5.4vw,64px)">需求与分层</h1>
<p class="lead">原始需求是三句话：围绕康复器械找 20 个工作流，搭一条本地能跑的流水线，做成网站。下面先把它重写成一份站得住的需求，再看四个年薪层级的人会怎么用它，最后用七个问题回头审一遍。</p>
</div></header>

<section class="section section--alt"><div class="wrap">
<h2>行家会多做什么</h2>
<p class="lead">原始需求里没提、但换一个做过医疗器械软件的人一定会做的事。</p>
<div class="split" style="margin-top:40px"><div class="stack">{extra}</div>
<div><h3 style="margin-bottom:18px">他们会从哪些原始材料入手</h3><div class="tbl-wrap"><table class="tbl tbl--compact"><thead><tr><th>素材</th><th>具体是什么</th><th>本次状态</th></tr></thead><tbody>{sources}</tbody></table></div>
<p class="small muted" style="margin-top:16px">二手的行研报告、公众号综述、别人整理好的清单都不在清单里。它们可以用来找线索，不能用来当依据。</p></div></div>
<div class="split" style="margin-top:56px">
<div><h3 style="margin-bottom:18px">用的方法</h3><p class="small">任务分解、失效模式分析、设计控制（需求到验证确认）、可用性工程、评估驱动开发、对照实验、成本与延时建模、事前验尸、红队测试。</p>
<p class="small muted" style="margin-top:12px">这次用上的有四样：评估驱动开发、对照实验、事前验尸，加上把每条结论挂到证据链接上的习惯。剩下的是知道该用、还没用。</p></div>
<div><h3 style="margin-bottom:18px">用的工具</h3><p class="small">gh 命令行取证，LangGraph 做编排和检查点，LiteLLM 做路由，promptfoo 做评估，Langfuse 做追踪，Ollama 做本地推理，MediaPipe 和 OpenCap 量动作。</p>
<p class="small muted" style="margin-top:12px">真正用熟的只有前两个和 Ollama。工具清单列出来是为了知道缺口在哪。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap">
<h2>凭什么相信这个结果</h2>
<p class="lead">除了我和这个网站，还有几样外面的东西可以对账。</p>
<h3 style="margin-top:40px">临床效应量：两篇 Cochrane 综述</h3>
<figure class="figure" style="margin-top:22px">
<video src="assets/effect.mp4" poster="assets/effect-poster.jpg" muted playsinline loop controls preload="metadata" aria-label="动画：虚拟现实替代疗法与加练的效应量对比"></video>
<figcaption><b>自制动画，16 秒。</b>两篇 Cochrane 综述的效应量摆在一起：替代其他疗法 0.20，加在常规治疗之外 0.42。数字取自摘要，动画按数字重绘。</figcaption>
</figure>
<div class="chart" style="margin-top:22px">{charts.effect_plot()}</div>
<details class="acc" style="margin-top:8px"><summary>看表格：每个比较的规模与出处</summary><div class="acc__body">
<div class="tbl-wrap"><table class="tbl tbl--compact"><thead><tr><th>比较</th><th>规模</th><th class="num">效应量 SMD</th><th>证据确定性</th><th>出处</th></tr></thead><tbody>{ev_rows}</tbody></table></div>
</div></details>
<p class="small muted" style="margin-top:14px">SMD 0.2 算小，0.5 算中，0.8 以上算大。这些都是小到中等。</p>
<div class="split" style="margin-top:32px">
<div class="stack"><p>两行放在一起看最有意思：虚拟现实<strong>替代</strong>别的疗法只有 0.20，<strong>加</strong>在常规治疗之外是 0.42。差别很可能不在虚拟现实本身，而在多出来的训练时间。所以评价一个康复交互方案，第一问是「它增加了有效训练量吗」，不是「它好不好玩」。</p>
<p class="small muted">机器人训练那一篇的结论里还带一句保留：试验之间的强度、时长、训练量差异很大，结果要谨慎解读。这一点和「每个患者都得单独定处方」是同一件事的两面。</p></div>
<div class="stack"><h3 class="small-t">这份手册能对账的四层</h3>
<ol class="small" style="line-height:1.6">
<li><strong>临床文献</strong>：上面两篇综述，摘要公开，谁都能重查。</li>
<li><strong>源码</strong>：20 个项目的每条结论都挂到具体的文件和行，链接里的提交号固定，不会随仓库更新失效。</li>
<li><strong>日志</strong>：18 次基线和三条路径的原始输出都在仓库里，<code>verify</code> 命令能从日志重算一遍结论。</li>
<li><strong>对照实验</strong>：样式表内联那一组，各跑三次，数字在性能分析页。</li>
</ol>
<p class="small muted">不能对账的部分也说清楚：监管文号、价格、岗位薪资全部未核实，网站上标的就是「未核实」。</p></div>
</div>
</div></section>

<section class="section section--alt"><div class="wrap wrap--narrow">
<h2>重写后的需求</h2>
<div class="note note--ok" style="margin-top:28px;font-size:16px;line-height:1.7">
<p>为康复科的单次训练处方做一条可复核的草稿流水线。</p>
<p style="margin-top:14px">输入是脱敏评估卡，输出是结构化处方、给患者的说明和核对结果。带身份信息的原始记录不出本机，远程模型只能收到脱敏包，发出去的每一份请求都要有记录可查。结构由解码器保证，总时长由代码保证，安全规则经执业治疗师签字后才生效。</p>
<p style="margin-top:14px">每一步都留日志。人工审查之后可以退回，退回只重做处方这一步。工具选型看三件事：它在基准集上的通过率、恢复时会不会重跑、许不许内部使用。星数只在同分时参考。</p>
<p style="margin-top:14px">验收交三样：能重跑的脚本、原始日志、每一项结论对应的证据链接。做不到的那几项，写明没做到和原因。</p>
</div>
<p class="small muted" style="margin-top:16px">和原始需求相比，多了四样东西：监管边界、基准集、裁判的签字，以及「没做到的要写明」。</p>
</div></section>

<section class="section section--dark"><div class="wrap">
<h2>四个层级的人，现在会怎么用它</h2>
<p class="lead">同一份手册，不同位置的人拿走的东西不一样。越往上，AI 承担的执行越少，人承担的判断越多——这张图是这条规律的样子。</p>
<div class="chart chart--paper" style="margin-top:28px">{charts.tier_ladder()}</div>
<div class="tbl-wrap" style="margin-top:36px"><table class="tbl"><thead><tr><th>年薪量级</th><th>在这个主题里是谁</th><th>AI 当什么</th><th>本周做一件事</th><th>价值在哪</th></tr></thead><tbody>{tier_rows}</tbody></table></div>
<div class="split" style="margin-top:48px">
<div><h3>给有交互设计背景的人</h3><ol class="small" style="margin-top:14px">
<li>别停在让 AI 帮你写方案。先给任务写一套评判维度，比如认知负荷、误触概率、紧急情况下的容错，让方案批量生成之后自动对照打分，你来校准打分标准。</li>
<li>每次都让模型站到方案的对立面，推演最坏的情况。</li>
<li>分水岭不在提示词写得好不好，在能不能定义问题、定义怎么算好、搭出能复现的验证。</li></ol></div>
<div><h3>放到康复器械上，具体是什么</h3><p class="small">评判维度可以换成：治疗师改了几处才敢用、限位越界抓到几次、退回之后改对了几次、一张处方从草稿到签字要多久。前两项这次已经能量了，后两项要等真实科室。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap">
<h2>七个问题</h2>
<p class="lead" style="max-width:60ch">问题是：一个有游戏和车载交互背景的设计师，想在康复器械方向建立优势，并用 AI 工作流加速。这件事成立吗？</p>
<div style="margin-top:24px">{seven_html}</div>
<div class="note" style="margin-top:40px"><strong>结论与行动</strong><ol style="margin-top:10px">
<li>第 1 周：约三位治疗师，各聊四十分钟，只问两件事，写一张处方要多久，哪一步最烦。</li>
<li>第 2 周：拿十份脱敏处方做基准集，把规则表交给其中一位签字。</li>
<li>第 3 周：用手册里的流水线跑这十份，出第一份通过率报告。</li>
<li>第 4 周：把结果做成十五分钟的演示，拿给一家器械厂的产品经理看。</li></ol>
<p style="margin-top:12px">四周之后如果没有一个治疗师愿意继续看第二版，就停。这件事成立与否，由他们说了算。</p></div>
</div></section>
"""
    return {"strategy.html": g["page"]("需求与分层", "把「围绕康复器械找 20 个工作流」重写成一份站得住的需求：行家会多做什么、从哪些原始材料入手、凭什么相信结果；四个年薪层级怎么用；七个第一性原理问题。", body, "strategy.html")}


# ───────────────────────── 风险与思维模型 ─────────────────────────

RISKS = [
    ("情报过载，分析到瘫痪", "收藏的资料超过读过的，连续三天没有产出新东西", "停掉定时看情报。有具体岗位要投、有公司要核的时候再临时查。", "出现过：领域扫描跑了 27 组关键词，真正用上的不到十个仓库。"),
    ("完美主义，作品集永远差一点", "同一页改了三遍以上，没有人看过", "给作品设硬截止：周五之前发出三个案例，不管完不完整。", ""),
    ("在两个城市之间反复比较", "比较的表格越做越细，投递记录是空的", "两边同时各投一批，用真实回复率决定重心。", ""),
    ("薪资锚得太高", "因为达不到理想数字，放弃能进的岗位", "目标拆成两层：先进体系的岗位，和理想的岗位，并行投。", ""),
    ("被沉没成本绑住", "介绍自己时前三句都在讲过去十年", "开头先写能解决对方什么问题，过去的经验只留能迁移的部分。", ""),
    ("全有或全无的转型", "觉得进不了理想岗位就等于失败", "接受中间态。供应商岗、相关外包都算有效的过渡。", ""),
    ("工具跳跃", "收藏夹里躺着三个以上没做完的工具教程", "一个月只把一个工具用到能做出完整案例，其余记进以后再看。", "出现过：候选池 53 个通用工具，细看的只有 20 个，真正上手的 3 个。"),
    ("确认偏误", "只收集支持自己判断的证据", "每次看资料，强制记下一条对自己不利的信息，每周复盘。", "出现过：我写的限位规则不分关节，连续三轮把合规的肘部限位报成越界，还把模型带偏了一轮。"),
    ("并行项目分散精力", "同时有三个主线在推进", "只留一个主线，其余降到周末。", "出现过：九件事并行，靠一份待办清单才没有断线。"),
    ("靠感觉判断准备程度", "说不出本周投了几份、收到几封回复", "用投递数量和面试反馈当进度指标。", ""),
    ("年龄焦虑被放大", "用「是不是已经晚了」衡量进展", "以 90 天为单位看进展。", ""),
    ("低估量产流程和组织经验", "作品里只讲会用什么工具", "案例里主动写约束条件：硬件限制、跨部门协作、版本迭代。", "出现过：样题里的安全规则没有一条经过临床审核。"),
    ("怕错过新方向", "每出现一个新工具就想立刻学", "先问一句它是否比当前主线更优先。不是，就记下来下周再看。", ""),
    ("只看短期可量化的东西", "每天结束时只数得清发了多少条", "每天留一个看不见进度的动作，比如写一份复盘。", ""),
    ("自我叙事固化", "标题仍然是某某背景的某某尝试", "标题改成要解决的问题。", ""),
    ("用准备来回避行动", "「再准备一下」连续出现两周", "给准备完成设硬指标，达标立刻开始。", ""),
    ("比较对象选错", "拿自己和已经入行多年的人比终点", "对标同样背景转型的人，看他们的路径。", ""),
    ("高估 AI 的能力", "交出去的东西没有一条经过核对", "AI 参与的部分标明人工决策过程，面试时讲怎么处理约束。", "出现过：让本地小模型当核对员，它给出安全结论的同时自己算错了。"),
    ("目标漂移", "本周做的事和月初写的目标对不上", "把唯一优先级写成一句话，贴在显眼处。", ""),
    ("负面自我对话的闭环", "「还没准备好」一天出现多次", "把它换成一个最小动作：发一份、改一页、联系一个人。", ""),
]

MODELS = [
    ("第一性原理", "哪些结论是从不可推翻的事实推出来的？", "实测的数、源码行、API 返回值都是。评分口径是主观判断，已单独标出。", "保留，并把口径公开。"),
    ("系统思维", "站点之间的连接画出来了吗？", "首页的流程播放器画了八个站点和两条回路。", "保留。"),
    ("概率思维", "有没有把一次结果说成必然？", "基线每档只跑了三次。网站写了次数，没有下「永远不行」的结论。", "保留，样本量写在显眼处。"),
    ("复利思维", "哪些东西会越用越值钱？", "基准集和规则表会。手册本身不会。", "在七个问题里点明。"),
    ("逆向思维", "先想了怎么搞砸吗？", "第 20 条风险、七个问题的最坏结果都是这个方向。", "保留。"),
    ("二阶思维", "退回之后发生了什么？", "退回不等于改对：第 4 版没有降限位。这条写了。", "保留。"),
    ("机会成本", "做这个放弃了什么？", "访谈治疗师的时间被做网站占掉了，这是最大的机会成本。", "在风险页标出。"),
    ("边际思维", "第 21 个项目还值得看吗？", "不值得。所以第 8 名之后只给了事实和命令。", "保留。"),
    ("均值回归", "一次好结果会不会是运气？", "T2 到 T4 每条只跑了一遍，机制结论可靠，质量结论不可靠。", "在实测页写明。"),
    ("帕累托法则", "两成的投入带来了几成结果？", "LangGraph 加 Ollama 加一个裁判，撑起了全部实测。", "保留。"),
    ("奥卡姆剃刀", "有没有更简单的解释？", "规则核对连续报错，最简单的解释是规则写错了，确实如此。", "保留，写进五轮修改。"),
    ("证实偏差", "主动找过反证吗？", "找到了：自己的规则误报。", "保留。"),
    ("认知偏误清单", "定价和文案里有没有锚定、损失厌恶？", "网站没有定价。文案里的自夸词已按清单清过一遍。", "见设计依据页。"),
    ("峰终定律", "体验的最高点和结束点在哪？", "最高点是流程播放器，结束点是设计依据页的致谢。中间的 20 个项目是低谷。", "缺口，见下。"),
    ("福格行为模型", "读者有动机、有能力、有触发去用命令吗？", "命令可以一键复制，通过条件写在旁边。触发没有：没有告诉读者先试哪一个。", "缺口，见下。"),
    ("地图不等于疆域", "网站呈现的是康复科的真实情况吗？", "不是。全部基于一个虚构病例和操作者的想象。", "已写在页脚和实测页。"),
    ("能力圈", "哪些地方在圈外？", "临床规则、监管条款、行业薪资都在圈外，全部标了待核验或没核到。", "保留。"),
    ("囚徒困境", "有没有个体理性导致集体更差的局面？", "器械厂各自不开放数据，谁也攒不出基准集。", "缺口，见下。"),
    ("代理问题", "谁的目标和谁的不一致？", "让模型给自己打分就是代理问题，核对员给 safe=true 却算错时长。", "已写进实测页。"),
    ("反脆弱", "波动来了会更强还是更坏？", "会被否掉的规则才靠得住。被治疗师否十次之后的规则表，比第一版强。", "保留。"),
]
EXTRA = [
    ("菲茨定律", "从交互设计借来的。目标越大越近，点中越快。", "播放器的三个路径按钮挨在一起，尺寸相同。", "已符合。"),
    ("希克定律", "选项越多，决定越慢。", "首页只有三条路径，没有更多。", "已符合。"),
    ("多尔蒂阈值", "响应在 400 毫秒内，人才觉得是即时的。", "播放器每步切换在 200 毫秒内完成。", "已符合。"),
    ("证据等级", "量表 meta 分析高于专家意见。", "监管和临床的事实等级没在页面上标出来。", "缺口，待核验结果回来后补。"),
    ("Cynefin 框架", "问题分简单、繁杂、复杂、混乱四类。", "脱敏是简单问题，用规则；处方难度是繁杂问题，请专家；患者依从性是复杂问题，只能试探。", "新增，写进七个问题的回答。"),
    ("实物期权", "小的、下行有限的下注。", "四周验证计划就是一份期权：成本是一个月，下行有限。", "新增，写进结论与行动。"),
]


def page_risks(g):
    items = "".join(
        f'<li class="risk"><label><input type="checkbox" value="{i}"><span class="risk__t">第 {i} 条　{e(t)}'
        f'<span class="risk__sig"><b>怎么发现：</b>{e(sig)}</span>'
        f'<span class="risk__act"><b>怎么办：</b>{e(act)}{"<br><b>这次：</b>" + e(hit) if hit else ""}</span></span></label></li>'
        for i, (t, sig, act, hit) in enumerate(RISKS, 1))
    model_rows = "".join(f"<tr><td>{e(m)}</td><td class='small'>{e(q)}</td><td class='small'>{e(a)}</td><td class='small muted'>{e(d)}</td></tr>" for m, q, a, d in MODELS)
    extra_rows = "".join(f"<tr><td>{e(m)}</td><td class='small'>{e(q)}</td><td class='small'>{e(a)}</td><td class='small muted'>{e(d)}</td></tr>" for m, q, a, d in EXTRA)
    body = f"""
<header class="hero"><div class="wrap">
<h1 style="font-size:clamp(36px,5.4vw,64px)">风险与思维模型</h1>
<p class="lead">同一份风险清单，换个主题照样适用。下面 20 条每条都配了一个「怎么发现」的信号，勾中自己中了的那几条。再用 20 个思维模型把整份手册过一遍，列出缺口。</p>
</div></header>

<section class="section"><div class="wrap wrap--narrow">
<h2>20 个风险</h2>
<p class="lead" style="margin-bottom:8px">勾选状态只存在你这台设备的浏览器里，不会上传。</p>
<div class="risk__tools" style="margin:20px 0 8px"><span class="small muted" data-risk-count></span><button class="btn btn--ghost" data-risk-clear type="button">清空</button></div>
<div class="chart" style="margin-bottom:12px">{charts.risk_strip([bool(h) for *_x, h in RISKS])}</div>
<ul class="stack" data-risks style="list-style:none;padding:0">{items}</ul>
</div></section>

<section class="section section--alt"><div class="wrap">
<h2>用 20 个思维模型核对这份手册</h2>
<p class="lead" style="margin-bottom:28px">每个模型问一个问题。答不上来的就是缺口，处理办法写在最后一列。</p>
<div class="tbl-wrap"><table class="tbl tbl--compact"><thead><tr><th>模型</th><th>问了什么</th><th>核对结果</th><th>处理</th></tr></thead><tbody>{model_rows}</tbody></table></div>
<h3 style="margin:56px 0 20px">原清单不够用，补了六个</h3>
<p class="small muted" style="margin-bottom:20px;max-width:60ch">原清单偏战略。指导一个网站的方向，还缺交互规律、证据分级和问题分类。</p>
<div class="tbl-wrap"><table class="tbl tbl--compact"><thead><tr><th>模型</th><th>是什么</th><th>核对结果</th><th>处理</th></tr></thead><tbody>{extra_rows}</tbody></table></div>
<div class="note note--warn" style="margin-top:40px"><strong>还没补的三个缺口</strong>
<p style="margin-top:8px">峰终定律：中间 20 个项目读起来最累，需要一个更好的入口顺序。福格模型：没有告诉读者先试哪一个，下面补一句，先试第 1 名 LangGraph，命令在它的条目里。囚徒困境：单方面解不了，只能在小范围先攒基准集。</p></div>
</div></section>
"""
    return {"risks.html": g["page"]("风险与思维模型", "20 个风险各配一个检测信号和处置办法，并标出这次调查里实际出现过的；用 20 个思维模型核对整份手册，另外补了 6 个。", body, "risks.html")}


# ───────────────────────── 性能分析 ─────────────────────────

CAPS = [
    ("第一条有用内容到达读者眼前", "808 毫秒", "约 250 毫秒，一个网络往返加渲染", "3 倍", "做不到 100 倍。剩下的差距是物理定律：内容再小，也得等一个往返。"),
    ("读者定位到自己要的那一条结论", "没量过，估计一两分钟", "约 1 秒", "大约 100 倍", "唯一有 100 倍空间的地方。办法是一个页面内的索引，输入两三个字就跳过去。"),
    ("数据的新鲜度", "手动，做完了就不更新", "每小时", "看怎么算", "星数、版本每天在变。一个定时任务就能把「永不更新」变成「每小时更新」。"),
    ("单次访问的成本与并发", "接近零，静态文件走内容分发", "零", "没有空间", "已经在下限上。"),
    ("产出一条经过验证的结论", "首次约一个半小时", "由人的判断决定", "首次没有空间", "首次研究的时间花在判断上，压不动。重跑一遍只要几分钟，这一段已经是自动的。"),
]


def page_performance(g):
    perf = json.loads((g["ROOT"] / "research" / "raw" / "perf_local.json").read_text(encoding="utf-8"))
    live = json.loads((g["ROOT"] / "research" / "raw" / "perf_live.json").read_text(encoding="utf-8"))
    names = {"index.html": "首页", "workflows.html": "20 个工作流", "trials.html": "实测记录", "strategy.html": "需求与分层", "risks.html": "风险与思维模型", "performance.html": "性能分析", "design.html": "设计依据"}
    rows_live = ""
    for k, r in live["pages"].items():
        rows_live += (f"<tr><td>{names.get(k, k)}</td><td class='num'>{r['html_transfer'] / 1024:.0f} KB</td><td class='num'>{r['html_bytes'] / 1024:.0f} KB</td>"
                      f"<td class='num'>{r['ttfb_ms'] / 1000:.2f} s</td><td class='num'>{r['lcp_ms'] / 1000:.2f} s</td><td class='num'>{r['cls']}</td></tr>")
    exp = json.loads((g["ROOT"] / "research" / "raw" / "perf_experiment.json").read_text(encoding="utf-8"))
    names = {"index.html": "首页", "workflows.html": "20 个工作流", "trials.html": "实测记录", "strategy.html": "需求与分层", "risks.html": "风险与思维模型", "performance.html": "性能分析", "design.html": "设计依据"}
    rows = ""
    for k, r in perf["pages"].items():
        rows += (f"<tr><td>{e(names.get(k, k))}</td><td class='num'>{r['html_bytes'] / 1024:.0f} KB</td><td class='num'>{r['requests']}</td><td class='num'>{r['dom_nodes']:,}</td>"
                 f"<td class='num'>{r['ttfb_ms']} ms</td><td class='num'>{r['fcp_ms']} ms</td><td class='num'>{r['lcp_ms']} ms</td><td class='num'>{r['cls']}</td>"
                 f"<td class='num'>{', '.join(str(x) for x in r['longtasks']) or '无'}</td></tr>")
    b, i = exp["baseline"], exp["inline_css"]
    med = lambda xs: sorted(xs)[1]  # noqa: E731
    cap_rows = "".join(f"<tr><td><strong>{e(a)}</strong></td><td>{e(bb)}</td><td>{e(c)}</td><td class='num'>{e(d)}</td><td class='small'>{e(f)}</td></tr>" for a, bb, c, d, f in CAPS)
    body = f"""
<header class="hero"><div class="wrap">
<h1 style="font-size:clamp(36px,5.4vw,64px)">性能分析</h1>
<p class="lead">题目是：不加资源，把这个系统的某项能力提升 100 倍。先量，再算每一项的物理下限，最后看哪一项真的有 100 倍的空间。页面代码没有改，实验只在一个副本上做。</p>
<p class="hero__meta"><span>测量于 {e(perf["measured_at"][:10])}</span><span>{e(perf["conditions"]["network"])}</span><span>{e(perf["conditions"]["cpu"])}</span></p>
</div></header>

<section class="section"><div class="wrap">
<h2>先量：现在是什么水平</h2>
<p class="lead" style="margin-bottom:24px">本机 Chrome 无头模式，从本地静态服务载入，每个数字都来自浏览器的计时接口。</p>
<div class="tbl-wrap"><table class="tbl tbl--compact"><thead><tr><th>页面</th><th class="num">HTML</th><th class="num">请求数</th><th class="num">DOM 节点</th><th class="num">首字节</th><th class="num">首次内容绘制</th><th class="num">最大内容绘制</th><th class="num">布局偏移</th><th class="num">长任务（毫秒）</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small muted" style="margin-top:16px;max-width:70ch">读法：首字节那一列的 150 毫秒是模拟出来的网络往返。最大内容绘制和首次内容绘制一样，因为页面上最大的元素是标题文字。布局偏移全是 0，没有东西在加载过程中跳位置。</p>
<div class="chart" style="margin-top:28px">{charts.perf_bars(perf, live)}</div>
<div class="note note--warn" style="margin-top:20px"><strong>加图表和视频之后，数字变差了。</strong>
<p style="margin-top:8px">同样的条件重测：首页的最大内容绘制从 804 涨到 968 毫秒，需求页 1096，设计依据 1076。原因是这三页多了图、视频封面和两张实拍图，请求数从 3–4 个涨到 6 个。20 个工作流那一页只涨了 48 毫秒，因为它的内容本来就在 HTML 里，加图没有增加请求。</p>
<p style="margin-top:8px">这个代价是清楚的：换来的是同样的数据不用读表格。值不值由读者判断，这里只把两个数都摆出来。</p></div>
</div></section>

<section class="section section--alt"><div class="wrap">
<h2>线上再量一次：瓶颈换位置了</h2>
<p class="lead">同一个脚本，对着 GitHub Pages 的线上地址跑，同样加 150 毫秒往返和 1.6 Mbps 限速。HTML 经服务端压缩后只有 5–19 KB，但首字节在 0.9 到 9.8 秒之间。</p>
<div class="tbl-wrap" style="margin-top:24px"><table class="tbl tbl--compact"><thead><tr><th>页面</th><th class="num">传输大小（压缩后）</th><th class="num">解压后</th><th class="num">首字节</th><th class="num">最大内容绘制</th><th class="num">布局偏移</th></tr></thead><tbody>{rows_live}</tbody></table></div>
<div class="split" style="margin-top:28px">
<div class="stack"><p>本机测得 636–804 毫秒，线上是 1.3–14.8 秒。差的不在页面本身：压缩后的字节数只有原来的三分之一到五分之一。差在边缘节点——第一次访问要冷启动，中间还要建立连接。</p>
<p>实测记录那一页的 9.8 秒是异常值，同一轮里其他页是 0.9 到 3.4 秒。没有复测，所以原样列在这里，不取平均。</p></div>
<div class="stack"><p class="small"><strong>这条数据改变了结论：</strong>本机测的时候，省一个请求能换两倍；线上测的时候，页面大小已经不是瓶颈了，边缘往返才是。想再快，方向是让内容离读者更近、让重复访问命中缓存，而不是继续压 HTML。</p>
<p class="small muted">对个人站点来说，这些手段的可控空间很小，GitHub Pages 不开放边缘配置。所以这一项的结论是：不在我的控制范围内，不值得投入。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap">
<h2>再算：五项能力各自的下限</h2>
<p class="lead" style="margin-bottom:24px">这个系统做的事只有一件：把经过验证的结论送到读者眼前，并且让人能复核。拆成五项可以度量的能力。</p>
<div class="tbl-wrap"><table class="tbl"><thead><tr><th>能力</th><th>现在</th><th>下限</th><th class="num">最多能提几倍</th><th>说明</th></tr></thead><tbody>{cap_rows}</tbody></table></div>
</div></section>

<section class="section"><div class="wrap">
<h2>对照实验：把样式表内联进页面</h2>
<p class="lead" style="margin-bottom:24px">基线是现在的版本：浏览器先取 HTML，再取样式表，渲染要等两个往返。副本把样式表直接写进每个页面，省掉一次请求。两边各跑三次，取中位数。</p>
<div class="tbl-wrap"><table class="tbl tbl--compact"><thead><tr><th>页面</th><th>三次的最大内容绘制</th><th class="num">中位数</th><th class="num">请求数</th><th class="num">HTML 大小</th></tr></thead><tbody>
<tr><td>首页，现在</td><td class='num'>{", ".join(str(x) for x in b["index.html"]["lcp_ms"])} ms</td><td class='num'><strong>{med(b["index.html"]["lcp_ms"])} ms</strong></td><td class='num'>{b["index.html"]["requests"]}</td><td class='num'>{b["index.html"]["html_bytes"] / 1024:.0f} KB</td></tr>
<tr><td>首页，内联样式</td><td class='num'>{", ".join(str(x) for x in i["index.html"]["lcp_ms"])} ms</td><td class='num'><strong>{med(i["index.html"]["lcp_ms"])} ms</strong></td><td class='num'>{i["index.html"]["requests"]}</td><td class='num'>{i["index.html"]["html_bytes"] / 1024:.0f} KB</td></tr>
<tr><td>20 个工作流，现在</td><td class='num'>{", ".join(str(x) for x in b["workflows.html"]["lcp_ms"])} ms</td><td class='num'><strong>{med(b["workflows.html"]["lcp_ms"])} ms</strong></td><td class='num'>{b["workflows.html"]["requests"]}</td><td class='num'>{b["workflows.html"]["html_bytes"] / 1024:.0f} KB</td></tr>
<tr><td>20 个工作流，内联样式</td><td class='num'>{", ".join(str(x) for x in i["workflows.html"]["lcp_ms"])} ms</td><td class='num'><strong>{med(i["workflows.html"]["lcp_ms"])} ms</strong></td><td class='num'>{i["workflows.html"]["requests"]}</td><td class='num'>{i["workflows.html"]["html_bytes"] / 1024:.0f} KB</td></tr>
</tbody></table></div>
<div class="chart" style="margin-top:28px">{charts.experiment_bars()}</div>
<div class="split" style="margin-top:32px">
<div class="stack"><h3>看到了什么</h3><p>首页快了 {100 - round(med(i["index.html"]["lcp_ms"]) / med(b["index.html"]["lcp_ms"]) * 100)}%，20 个工作流那一页快了 {100 - round(med(i["workflows.html"]["lcp_ms"]) / med(b["workflows.html"]["lcp_ms"]) * 100)}%。省下的时间比一个往返多，因为样式表不到，后面的解析和渲染都排在后面等。</p>
<p>代价是每个页面的 HTML 多了 25 KB 左右，而且换页时样式表不再走缓存。GitHub Pages 会做压缩，实际传输量小得多，这一点没有在线上量。</p></div>
<div class="stack"><h3>它说明了什么</h3><p>一次改动就拿到了两倍多，说明基线离下限并不远。内联之后的 384 毫秒里，150 毫秒是往返，剩下的主要是四倍降速下的解析和渲染。从这里到下限，最多再提 1.5 倍。</p>
<p class="muted">所以「加载快 100 倍」这个目标，在物理上不成立。把它换成「找到要找的东西快 100 倍」，才成立。</p></div>
</div>
</div></section>

<section class="section section--dark"><div class="wrap">
<h2>哪些工作其实可以不做</h2>
<div class="split" style="margin-top:32px">
<div class="stack"><h3>流程里</h3><p>27 组关键词扫描：前十组之后的产出接近零。</p><p>第 8 名以后的 13 个项目，每个都写了同样长的条目。它们的信息量撑不起这个长度。</p><p>对话和网站各讲了一遍同样的内容。</p></div>
<div class="stack"><h3>页面上</h3><p>每个项目 13 个字段里有 5 个写着「没核到」。默认应该折叠，想看的人再展开。</p><p>20 个项目的小节里嵌着 20 张机制图，是 DOM 节点数的主要来源（2333 个）。改成进入视口再画，首屏能少一部分工作。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap wrap--narrow">
<h2>方案：三件事，各配一个验证办法</h2>
<ol class="stack-l" style="margin-top:28px">
<li><p><strong>样式表内联。</strong>收益：首页的最大内容绘制从 808 毫秒降到约 384 毫秒。验证：部署后在线上用同一个脚本再量一次，三次取中位数，看是否低于 450 毫秒。</p></li>
<li><p><strong>页面内索引（已实现）。</strong>20 个项目加各页小节，共 103 条，压成 9 KB 的 JSON，随页面加载，不联网。⌘K 或点导航右侧的「查找」打开，输入即筛，回车跳转。</p>
<p class="small">实测：从按下快捷键到面板可见 <strong>7 毫秒</strong>（一帧），输入「退回」到出 3 条结果 <strong>57 毫秒</strong>。这两个数字由无头 Chrome 量得，脚本在 <code>research/</code> 同一套里。</p>
<p class="small muted">还没验证的是人的那一侧：定位一条结论从「一两分钟」降到多少，需要找五个没看过的人各提三个问题来计时。这一步没有做，所以「100 倍」目前只证明了机器侧的时间，没证明人的时间。</p></li>
<li><p><strong>定时刷新。</strong>收益：星数、版本、许可从「做完就不变」变成每天更新一次，失效的链接当天就能发现。做法是用仓库的抓取脚本加一个定时任务，差异超过阈值才重新生成页面。验证：连续跑七天，看每天的差异日志和页面是否仍然可构建。</p></li>
</ol>
<h3 style="margin-top:48px">不建议做的</h3>
<ul class="stack" style="margin-top:14px">
<li><p><strong>换成前端框架。</strong>多出来的运行时只会增加字节和请求数，而现在瓶颈是往返次数。</p></li>
<li><p><strong>加离线缓存。</strong>多一套要维护的版本逻辑，换来的是第二次访问快一点。静态页面本身已经被浏览器缓存。</p></li>
<li><p><strong>把 20 个工作流那一页拆成 20 个子页。</strong>节点数多一点不影响绘制，拆了反而要多点很多次。</p></li>
</ul>
<p class="small muted" style="margin-top:24px">复现：仓库里的 <code>research/measure.cjs</code> 量页面，实验副本是把样式表写进 HTML 之后放到另一个目录再量一遍。两份原始数据在 <code>research/raw/perf_local.json</code> 和 <code>perf_experiment.json</code>。</p>
</div></section>
"""
    return {"performance.html": g["page"]("性能分析", "这个站的真实运行数据：限速条件下的绘制时间、请求数、DOM 节点，样式表内联的对照实验，以及从第一性原理算出的五项能力的下限。", body, "performance.html")}


# ───────────────────────── 设计依据 ─────────────────────────

ROUNDS = [
    ("第一轮", "文案", "清掉模型腔的句式和词",
     "按 taste-skill 的 copy-tells 换成中文清单，写了 research/lint_copy.py 扫全站。首轮报 27 处。",
     "27 处里 24 处是误报：「助力比例」是康复术语，日志里的箭头是数据。真正改了 2 处——一个「18 次，0 次」的数字对标题，把「凭感觉」换成了可量化的说法。",
     "命中 2 处（1 句对比句保留在需求页，因为那里确实在讲取舍）"),
    ("第二轮", "触屏与键盘", "手指点得到，键盘进得去",
     "按 Apple HIG 的 44×44 点按时长改触屏样式；加了「跳到主要内容」的跳转链接和 main 地标。",
     "手机宽度下七个页面都没有横向溢出；每个页面都有 main、nav 和跳转链接；按钮都有可读名字。",
     "小目标从 9 个降到 3 个（剩下的三个是页内正文链接，不是控件）"),
    ("第三轮", "动效", "只留一个有作者感的动效",
     "按 impeccable 的 animate 表定时长：反馈 100–150ms、状态 150–300ms、布局 300–500ms。删掉滚动淡入，只保留播放器的逐步揭示和首屏手臂那一条描线。",
     "播放器切一步实测 24 毫秒；减弱动效下日志立即全部显示，视频退回原生控件，首屏描线动画时长降到 0.001 秒。",
     "动效数量从 6 处降到 2 处；切一步 24ms（阈值 400ms）"),
    ("第四轮", "信息结构", "先给入口，再给全集",
     "20 个项目那一页加了筛选框和「不知道先试哪一个」的提示；每个项目标出 11 项事实里有几项没核到，「没核到」的字段改成灰色。",
     "筛选按名称、步骤和机制匹配，输入即筛。没核到 5 项以上的项目会提示「只能当线索」。",
     "20 个条目都能筛；每条的未核实数量写在标题下方"),
    ("第五轮", "可达性收尾", "标题层级、对比度、跳转路径",
     "h2 直接跳到 h4 的地方全部改掉；12 组前景背景配色逐对算对比度；补了三处跳转路径（页脚、筛选、回首页看流程）。",
     "对比度最低 4.66:1（阈值 4.5），十二组全部通过；标题跳跃从 2–3 处降到 0；七个页面都是单一 h1。",
     "对比度 12/12 通过；标题跳跃 0；h1 每页 1 个"),
]


def page_design(g):
    d = g["load"]("design_top50.json")
    top = d["top50"]
    rows = "".join(
        f'<tr><td class="num">{i}</td><td><a href="https://github.com/{e(r["repo"])}" target="_blank" rel="noopener">{e(r["repo"])}</a></td>'
        f'<td class="small">{e(r["kind"])}</td><td class="num">{r["stars"]:,}</td><td class="small muted" data-lint="skip">{e(r["desc"][:62])}</td></tr>'
        for i, r in enumerate(top, 1))
    rounds = "".join(
        f'<div class="iter"><div class="iter__v">{e(v)}<small>{e(t)}</small></div><div class="stack"><p><strong>{e(goal)}</strong></p>'
        f'<p class="small">{e(did)}</p><p class="small muted">{e(found)}</p><p class="small"><span class="badge badge--ok">{e(res)}</span></p></div></div>'
        for v, t, goal, did, found, res in ROUNDS)
    applied = [
        ("字号", "Apple 的 Dynamic Type 点数按 1pt = 1px 换算：大标题 34、标题一 28、标题二 22、标题三 20、正文 17、说明 13。", "dickwu/apple-design-skill 的 tokens.md"),
        ("点击区", "触屏上按钮和链接不小于 44×44。", "同上，accessibility › Mobility"),
        ("对比度", "正文 4.5:1 起，本轮实测最低 4.66:1。", "Apple HIG 与 impeccable 的 craft-floor 一致"),
        ("毛玻璃", "只用在导航这一层控件上，内容层不用。", "同上，Liquid Glass 是控件层，不是内容层"),
        ("动效时长", "反馈 100–150ms，状态 150–300ms，布局 300–500ms，离场比入场快。", "pbakaus/impeccable 的 animate.md"),
        ("动效数量", "一个页面只留一个有作者感的动效，其余用状态变化代替。", "同上"),
        ("排版细节", "正文行宽 65–75 字符，标题字距下限 -0.04em，标题下方留白小于上方。", "impeccable 的 craft-floor"),
        ("不做的事", "不用渐变文字、不用零偏移的彩色光晕、不用单侧色条、不用 emoji 当图标、不用等宽字体装技术感。", "同上「Refuse」清单"),
    ]
    applied_rows = "".join(f"<tr><td><strong>{e(a)}</strong></td><td>{e(b)}</td><td class='small muted'>{e(c)}</td></tr>" for a, b, c in applied)
    body = f"""
<header class="hero"><div class="wrap">
<h1 style="font-size:clamp(36px,5.4vw,64px)">设计依据</h1>
<p class="lead">视觉不是凭感觉调的。下面先说参照了哪些公开的规则，再说五轮各改了什么、量到了什么。每一轮都有对应的脚本或数据，可以重跑。</p>
</div></header>

<section class="section"><div class="wrap">
<h2>参照的规则，逐条落地</h2>
<p class="lead">来源是三个仓库里的规则文件，不是我的偏好。</p>
<div class="tbl-wrap" style="margin-top:32px"><table class="tbl"><thead><tr><th>条目</th><th>怎么做的</th><th>出处</th></tr></thead><tbody>{applied_rows}</tbody></table></div>
</div></section>

<section class="section section--alt"><div class="wrap">
<h2>五轮优化，每轮量到了什么</h2>
<p class="lead">每轮都先量、再改、再量。数字全部来自脚本输出，脚本在仓库里。</p>
<div style="margin-top:32px">{rounds}</div>
</div></section>

<section class="section"><div class="wrap">
<h2>界面实拍</h2>
<p class="lead">两张都是这台机器上跑出来的，不是渲染图：左边是流程播放器切到「模型超时」并走了两步，右边是 ⌘K 索引输入「效应」的即时结果。</p>
<div class="split" style="margin-top:36px">
<figure class="figure figure--light">
<img src="assets/shots/player.png" alt="流程播放器截图：切到模型超时路径，第 3 步，处方生成节点高亮，日志显示 OpenAITimeoutError 后回退本地模型">
<figcaption><b>流程播放器 · 模型超时路径。</b>黄框是回退后的处方生成，两条虚线是「规则核对退回」和「治疗师退回」的回路。下方日志是 T3 的真实输出：<code>OpenAITimeoutError，超过 4.0s → 回退本地模型</code>。</figcaption>
</figure>
<figure class="figure figure--light">
<img src="assets/shots/palette.png" alt="页面内索引截图：输入「效应」后列出结果">
<figcaption><b>⌘K 页面内索引。</b>103 条压成 9 KB 随页面加载。输入两个字就筛出相关条目，回车跳转。实测打开 5–13 ms，出结果 55–74 ms。</figcaption>
</figure>
</div>
</div></section>

<section class="section section--alt"><div class="wrap">
<h2>设计系统前 50</h2>
<p class="lead">按 Star 排序，检索于 {e(d["retrieved"])}。{e(d["method"])}。查询词：{e("、".join(d["queries"]))}。</p>
<div class="tbl-wrap" style="margin-top:28px"><table class="tbl tbl--compact"><thead><tr><th class="num">#</th><th>仓库</th><th>类型</th><th class="num">Star</th><th>说明</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small muted" style="margin-top:16px">这份名单的作用是查证：站上每一条视觉规则，都能指回其中的某个仓库或它的文档。名单本身不构成推荐——排在前面的几个是「给编码代理的设计技能」，和组件库不是一类东西，混在一起排只是因为都按 Star 排。</p>
</div></section>

<section class="section section--dark"><div class="wrap">
<h2>刻意没做的</h2>
<div class="split" style="margin-top:32px">
<div class="stack"><h3 class="small-t">视觉上</h3><p>没有做滚动进场的批量淡入。每条都淡入一次，读起来像幻灯片。</p><p>没有用大号渐变数字做「关键指标展示」。这类版式在哪都能套。</p><p>没有给每个项目配卡片栅格。清单就该像清单。</p></div>
<div class="stack"><h3 class="small-t">内容上</h3><p>没有为了排版好看而补全「没核到」的字段。</p><p>没有把三个代理没跑完的部分写得像跑完了一样。监管和产业那两组，页面上就是「未核实」。</p><p>没有给结论加形容词。数字是数字，判断是判断，分开写。</p></div>
</div>
</div></section>

<section class="section"><div class="wrap wrap--narrow">
<h2>怎么复核这些说法</h2>
<div class="stack" style="margin-top:24px">
{cmd("python3 research/lint_copy.py                    # 文案：数模型腔的句式和词")}
{cmd("python3 research/check_contrast.py               # 对比度：12 组前景背景逐对算")}
{cmd("NODE_PATH=$(npm root -g) node research/check_site.cjs <网址> out.json   # 手机宽度、减弱动效、无障碍")}
{cmd("NODE_PATH=$(npm root -g) node research/measure.cjs . out.json            # 绘制时间、请求数、DOM 节点")}
</div>
<p class="small muted" style="margin-top:20px">需要本机装了 Chrome 和 Playwright。原始输出在 <code>research/raw/</code> 下：<code>lint_copy.json</code>、<code>contrast.json</code>、<code>site_checks.json</code>、<code>perf_local.json</code>。</p>
</div></section>
"""
    return {"design.html": g["page"]("设计依据", "参照的公开设计规则逐条落地：Apple HIG 字号与点击区、impeccable 的动效时长与排版下限、taste-skill 的文案检查；五轮优化各自的改动和实测数字。", body, "design.html")}
