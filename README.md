# 康复器械 × AI 工作流手册

2026 年 12 月 13 日做的一次调查。围绕一件具体的活——给脑卒中偏瘫患者开一次上肢康复训练处方——核验了 GitHub 上 20 个自动化工作台，在本机把处方生成、规则核对、超时回退和人工退回各跑了一遍，最后回到第一性原理审了七个问题。

站点地址：https://wulinjun007.github.io/rehab-device-workbench/

## 打不开线上站点时

`github.io` 在国内经常被代理拦掉。三个替代办法：

1. **单文件离线版**：直接双击仓库根目录的 `全站单文件.html`。样式、脚本内联，七个页面按锚点切换，视频走同目录的 `assets/handbook.mp4`，不需要服务器也不需要联网。
2. **本机服务器**：`python3 -m http.server 8788`，然后开 http://127.0.0.1:8788/index.html
3. **重新生成单文件版**：`python3 build_standalone.py`

## 页面

| 页面 | 内容 |
|---|---|
| `index.html` | 统一样题、八站流程播放器（正常 / 超时 / 退回三条路径）、实测要点 |
| `workflows.html` | 20 个项目的排名总表、逐项图解、试跑命令、合并与落选说明 |
| `trials.html` | 18 次单模型基线、五轮修改、三条路径的原始审计日志与 16 项检查 |
| `strategy.html` | 行家会多做什么、原始素材、两篇 Cochrane 的效应量、重写后的需求、七个问题 |
| `risks.html` | 20 个风险各配检测信号；20 个思维模型核对结果 + 补的 6 个 |
| `performance.html` | 限速下的真实绘制数据、样式表内联对照实验、五项能力的物理下限 |
| `design.html` | 参照的公开设计规则、五轮优化记录、设计系统前 50 |
| `全站单文件.html` | 上面七页合并成一个离线文件，双击即看 |

## 目录

```
build.py                 生成静态站点（只用标准库）
pages_extra.py           除首页外的页面
src/                     样式与脚本
data/                    curation.py（人工判断与评分）、projects.json、design_top50.json
assets/                  styles.css、app.js、handbook.mp4（自制视频）
research/
  fetch_github.py        抓仓库元数据、发布记录、README
  fetch_github_2.py      领域与设计系统的关键词检索
  build_projects.py      把人工判断与 API 原始数据合并成 projects.json
  build_design_top50.py  设计系统前 50 名单
  ev.py                  取证：返回源码永久链接与原文行
  lint_copy.py           文案检查（模型腔句式）
  check_contrast.py      对比度计算
  check_site.cjs         手机宽度、减弱动效、无障碍
  measure.cjs            绘制时间、请求数、DOM 节点
  shot.cjs               截图
  trials/                实测代码与原始日志
  raw/                   所有抓取结果与测量原始数据
media/                   视频源（逐帧渲染脚本 + 动画页）
```

## 重新构建

```bash
python3 research/build_projects.py     # 从 raw 数据重建 projects.json
python3 build.py                       # 生成七个页面
```

## 实测

需要 Ollama 与两个本地模型。

```bash
cd research/trials
uv venv --python 3.12 .venv && . .venv/bin/activate
uv pip install langgraph==1.3.3 langgraph-checkpoint-sqlite==3.2.0 langchain-ollama==1.2.0 langchain-openai==1.8.9 jsonschema pydantic
ollama pull qwen3:4b && ollama pull qwen2.5-coder:7b

python run_trial.py run T2 T3 T4       # 跑三条路径，约 10 分钟
python run_trial.py verify             # 只读日志，重新判一遍
```

## 边界

- 病例是编的，安全规则是演示用示例规则，**没有经过临床审核**。文中的「治疗师」由操作者扮演。
- 远程模型一栏接的是协议桩，只能证明超时与回退机制，不能证明远程模型的质量。本机没有任何模型凭据。
- 监管文号、医保价格、岗位薪资**未核实**，网站上标的就是「未核实」。
- 临床效应量已核实，来自两篇 Cochrane 综述的摘要（PMID 30175845、40537150）。

详细的一手资料核验记录见 `research/raw/sources/clinical_and_regulatory.md`。
