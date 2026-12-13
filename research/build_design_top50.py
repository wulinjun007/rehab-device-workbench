#!/usr/bin/env python3
"""从已落盘的 GitHub 原始数据里生成「设计系统 / 组件库 / 设计规范」前 50 名单。

规则：只看 topic 与名称检索（不含 README 匹配），再按人工纳入名单过滤——
排除「system design」（架构面试类）、框架本体、纯图标集、模板。
星数取自 2026-12-13 的 GitHub API 响应，不在脚本里写死。
"""
import glob, json, pathlib
RAW = pathlib.Path(__file__).resolve().parent / "raw" / "github"
META = {m["full_name"].lower(): m for m in json.loads((RAW / "_meta.json").read_text()) if m.get("full_name")}
pool = {}
for f in glob.glob(str(RAW / "search2" / "dsq_*.json")) + glob.glob(str(RAW / "search2" / "dsg_*.json")):
    q = json.load(open(f))
    for it in q["items"]:
        k = it["full_name"].lower()
        d = pool.setdefault(k, dict(it, queries=[]))
        if q["q"] not in d["queries"]:
            d["queries"].append(q["q"])
for k, m in META.items():
    if m.get("group") == "design":
        d = pool.setdefault(k, {"full_name": m["full_name"], "stars": 0, "desc": m.get("description") or "", "pushed_at": (m.get("pushed_at") or "")[:10], "license": m.get("license"), "queries": []})
        d.update(stars=max(d["stars"], m["stargazers_count"]), license=d.get("license") or m.get("license"))

INCLUDE = {
 # 组件库 / 设计系统
 "mui/material-ui":"组件库", "ant-design/ant-design":"设计系统", "shadcn-ui/ui":"组件集", "ionic-team/ionic-framework":"UI 工具包",
 "semantic-org/semantic-ui":"UI 框架", "saadeghi/daisyui":"组件库", "tabler/tabler":"后台 UI 套件", "vuetifyjs/vuetify":"组件框架",
 "chakra-ui/chakra-ui":"组件系统", "heroui-inc/heroui":"组件库", "layui/layui":"组件库", "element-plus/element-plus":"组件库",
 "radix-ui/primitives":"无样式组件", "radix-ui/themes":"组件库", "tusen-ai/naive-ui":"组件库", "adobe/react-spectrum":"组件库",
 "tencent/qmui_android":"UI 库", "tamagui/tamagui":"组件框架", "mdbootstrap/mdb-ui-kit":"UI 套件", "react-native-elements/react-native-elements":"UI 工具包",
 "mdbootstrap/tw-elements":"组件库", "semantic-org/semantic-ui-react":"组件库", "primer/css":"设计系统", "segmentio/evergreen":"组件框架",
 "markmead/hyperui":"组件集", "mui/base-ui":"无样式组件", "material-components/material-web":"设计系统", "cosscom/ui":"设计系统",
 "unovue/shadcn-vue":"组件集", "douyinfe/semi-design":"设计系统", "mudblazor/mudblazor":"组件库", "akveo/react-native-ui-kitten":"UI 库",
 "microsoft/fast":"设计系统", "carbon-design-system/carbon":"设计系统", "themesberg/flowbite":"组件库", "ng-zorro/ng-zorro-antd":"组件库",
 "uber/baseweb":"设计系统", "radix-ui/colors":"色板", "grommet/grommet":"组件库", "primefaces/primereact":"组件库", "akveo/nebular":"UI 库",
 "uswds/uswds":"设计系统", "tencent/qmui_ios":"UI 库", "ibelick/motion-primitives":"动效组件", "react95-io/react95":"组件库",
 "olton/metroui":"UI 框架", "unovue/reka-ui":"无样式组件", "elastic/eui":"设计系统", "shopify/polaris-react-archive":"设计系统",
 "tailwindlabs/tailwindcss":"样式系统", "framework7io/framework7":"UI 框架", "konstaui/konsta":"组件库", "quasarframework/quasar":"UI 框架",
 "youzan/vant":"组件库", "arco-design/arco-design":"设计系统", "tencent/tdesign-vue-next":"设计系统", "microsoft/fluentui":"设计系统",
 "tremorlabs/tremor":"组件库", "davidhdev/react-bits":"动效组件", "bilalgursen/liquid-glass":"组件库", "charts-css/charts.css":"图表样式",
 "htmlstreamofficial/preline":"组件库", "alex pate/awesome-design-systems":"索引",
 # 设计规范 / 评审准则 / 设计技能
 "voltagent/awesome-design-md":"设计规范集", "google-labs-code/design.md":"规范格式", "pbakaus/impeccable":"评审准则", "leonxlnx/taste-skill":"评审准则",
 "emilkowalski/skills":"动效准则", "dickwu/apple-design-skill":"Apple HIG 准则", "nextlevelbuilder/ui-ux-pro-max-skill":"设计知识库",
 "nateherkai/scroll-craft":"滚动动效准则", "cathrynlavery/diagram-design":"图示准则", "nexu-io/open-design":"设计工具", "meta/astryx":"设计系统",
 "alexpate/awesome-design-systems":"索引", "gztchan/awesome-design":"索引", "thedaviddias/front-end-checklist":"检查清单",
}
rows = []
for k, d in pool.items():
    kind = INCLUDE.get(k)
    if kind:
        rows.append({"repo": d["full_name"], "stars": d["stars"], "kind": kind, "desc": d["desc"][:110], "pushed_at": d["pushed_at"], "license": d.get("license")})
rows.sort(key=lambda r: -r["stars"])
top = rows[:50]
missing = sorted(set(INCLUDE) - {r["repo"].lower() for r in rows})
out = {"retrieved": "2026-12-13", "method": "topic 与名称检索（不含 README 匹配）+ 人工纳入名单，按 Star 排序取前 50", "queries": sorted({q for d in pool.values() for q in d["queries"]}), "top50": top, "included_total": len(rows), "not_found_in_results": missing}
pathlib.Path("data/design_top50.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
print(len(rows), "included;", len(top), "in top50; missing:", missing)
for i, r in enumerate(top, 1):
    print(f"{i:2} {r['stars']:>7} {r['kind']:7} {r['repo']}")
