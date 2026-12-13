#!/usr/bin/env python3
"""文案检查：扫描生成后的页面，数一数模型腔的句式和词。

依据 Leonxlnx/taste-skill 的 references/copy-tells.md（2026 年 11 月版），
换成中文的对应说法。中文清单是本项目自己定的，不是那份文件的原文。

    python3 research/lint_copy.py            # 扫全部页面，打印计数
    python3 research/lint_copy.py --lines    # 连命中的行一起打印

每命中一处记 1。标题类问题（双片段标题、数字对标题）单独计。
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

# (名字, 正则, 说明)
RULES = [
    ("空词", r"赋能|解锁|无缝|全方位|一站式|助力(?!比例|在)|重塑|引领|深度融合|极致|匠心|开创新|打造|闭环思维|强大的|强大的功能|强大功能|全面提升|极大地|显著提升|大幅提升", "用一个响亮的词替掉了一个事实"),
    ("套话", r"在当今|随着[^。]{{0,12}}的发展|不仅?仅?是[^。]{{1,20}}更是|值得注意的是|总而言之|综上所述|让我们|首先[^。]{{1,30}}其次|既[^。]{{1,12}}又[^。]{{1,12}}又", "放在哪个网站都成立的句子"),
    ("对比句", r"不是[^。；，]{{1,18}}[，,]?\s*而是|并非[^。；，]{{1,18}}而是|而不是", "「不是…而是…」，整站最多两处"),
    ("自夸", r"我们?诚?实|可信的?手册|严谨地|真正地|事实上|毫无疑问|显而易见", "说自己好，不如把事做对"),
    ("死比喻", r"生态(系统)?|版图|版图|蓝海|赛道|抓手|赋能|护城河(?!.{0,40}抄不走)", "生态、赛道这类词"),
    ("口号式收尾", r"让我们一起|未来可期|敬请期待|拭目以待|开启.{0,6}之旅", "结尾喊口号"),
    ("感叹", r"[^0-9A-Za-z]!(?![=\[])|[！](?![！])", "正文里的感叹号"),
    ("表情当图标", r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "表情符号"),
    ("箭头当装饰", r"(?<![-=])→(?![-=])", "正文里的箭头，只许出现在命令、日志和示意里"),
]

HEADING_RULES = [
    ("双片段标题", r"^[^。：:]{2,14}。\S{2,20}。?$", "「X。Y。」两段式标题"),
    ("数字对标题", r"^\D{0,6}\d+\s*\S{1,8}[，,]\s*\d+\s", "「四个项目，四种做法」"),
    ("眉题", r"^(第[一二三四五六七八九十\d]+[章节部分]|CHAPTER|PART)", "标题上方的小标签"),
]


def text_of(html):
    html = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html)
    html = re.sub(r"<pre[\s\S]*?</pre>", " ", html)          # 命令块不查
    html = re.sub(r'<ol class="log"[\s\S]*?</ol>', " ", html)   # 审计日志是数据，原样保留
    html = re.sub(r'<[^>]+data-lint="skip"[^>]*>[\s\S]*?</[a-z]+>', " ", html)   # 引用的别人原文不改
    return re.sub(r"<[^>]+>", " ", html)


def main():
    show = "--lines" in sys.argv
    total, per_page, report = {}, {}, []
    for f in sorted(ROOT.glob("*.html")):
        if f.name == "全站单文件.html":
            continue          # 单文件版是上面七页的合并，重复计数没有意义
        html = f.read_text(encoding="utf-8")
        body = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html)
        text = text_of(html)
        counts = {}
        for name, pat, why in RULES:
            hits = list(re.finditer(pat, text))
            if hits:
                counts[name] = len(hits)
                total[name] = total.get(name, 0) + len(hits)
                for m in hits:
                    report.append((f.name, name, text[max(0, m.start() - 18):m.end() + 18].replace("\n", " ")))
        for m in re.finditer(r"<(h[1-4])[^>]*>([\s\S]*?)</\1>", body):
            h = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            for name, pat, why in HEADING_RULES:
                if re.search(pat, h):
                    counts[name] = counts.get(name, 0) + 1
                    total[name] = total.get(name, 0) + 1
                    report.append((f.name, name, "标题：" + h[:50]))
        per_page[f.name] = counts
    if show:
        for r in report:
            print(f"{r[0]:16} {r[1]:8} {r[2]}")
    print(json.dumps({"total": total, "per_page": per_page}, ensure_ascii=False))
    (ROOT / "research" / "raw" / "lint_copy.json").write_text(json.dumps({"total": total, "hits": report}, ensure_ascii=False, indent=2), encoding="utf-8")
    return sum(total.values())


if __name__ == "__main__":
    sys.exit(0 if main() == 0 else 1)
