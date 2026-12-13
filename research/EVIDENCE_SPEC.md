# 证据规范（每个仓库都按这个格式核）

日期：2026-12-13。`gh` 已登录，用 `gh api` 读源码和文件；官方文档站用 WebFetch。

## 核验背景：统一样题

脑卒中偏瘫患者**一次上肢康复训练处方**的生成流程：

```
评估卡(脱敏) → 脱敏闸口 → 处方生成(模型) → 规则核对(确定性代码) → 治疗师审查 → 训练报告
                                      ↑ 超时/退回时从这里重跑，前面的步骤不许重跑
```

每个仓库要回答：它承接这条流水线的哪一步，以及下面 8 项事实。

## 每个仓库必须给出的 8 项

| 字段 | 要回答的问题 | 证据要求 |
|---|---|---|
| `client_runs` | 客户端在哪运行：浏览器 / 桌面应用 / IDE / 只有 SDK·CLI | 官方文档或 README 原文 |
| `inference_where` | 推理在哪发生：支持哪些本地后端（Ollama、llama.cpp、LM Studio、内置）、哪些远程供应商；是否有完全离线模式 | 文档/源码原文，列出具体 provider 名 |
| `model_selection` | **手动切换** / **按任务自动选模型** / **多智能体协作** 三种各是否支持 | 每种给证据；不支持就写「未见」 |
| `handoff` | 智能体如何交接：机制名、API/类/函数名、源码路径 | 源码永久链接 + 代码原文 ≤6 行 |
| `storage` | 原始输入和产物存在哪：数据库类型、表/集合名、默认目录或卷 | 源码/文档原文 |
| `tracing_recovery` | 运行追踪与恢复：有没有逐步运行日志、重试、断点恢复、恢复时是否不重复执行已完成步骤、人工审核/中断机制 | 源码永久链接 + 原文；**「恢复不重跑」必须有代码级证据才能写「有」** |
| `license` | LICENSE 文件的确切名称、是否有附加限制（品牌、商用、托管限制） | LICENSE 文件永久链接 + 限制条款原文 |
| `maintenance` | 最新发布版本与日期、近 3 个月发布节奏 | releases 页 URL |

另加 3 项展示用：

| 字段 | 要求 |
|---|---|
| `screenshot` | **官方**仓库或官方文档里最能说明工作方式的 1 张图（模型配置 / 任务编排 / 执行日志 / 人工审核）。给图片直链、所在页面 URL、图里能确认什么。只收官方来源，不要第三方博客 |
| `video` | 官方演示视频（YouTube / B 站 / 官网），没有就写「未见官方视频」 |
| `borrowable` | 一句话：这个项目最值得移植到「康复训练处方工作台」的一个机制 |

## 证据等级（只能填其中一个，按你实际做到的填）

- `源码或文档可见`：你读到了源码或官方文档原文（默认等级）
- `官方演示可见`：你打开了官方在线 demo 或官方视频页并确认其内容
- `待核验`：关键事实找不到证据

`实测通过 / 实测受限` 只能由主项目实测后填写，**你不要填这两项**。

## 铁律

1. 每条事实必须带 URL；源码证据用**永久链接**：`gh api repos/{owner}/{repo}/contents/{path}` 返回的 `html_url` 里带的 ref 就是 blob 的永久 SHA，直接用它。
2. 引用原文照抄，不改写，不翻译后冒充原文。每条引用 ≤6 行。
3. 找不到就写 `null` 并把 `level` 降为 `待核验`，把找过的路径写进 `searched`。**绝对不要凭记忆补功能。**
4. 不要 clone 仓库，不要安装任何东西，不要改仓库以外的文件。

## 输出

写入指定的 JSON 文件（UTF-8，数组，每个仓库一个对象）：

```json
[{"repo": "owner/name", "ref": "标签或提交", "step": "承接样题的哪一步", "client_runs": {"fact": "", "url": "", "quote": ""},
  "inference_where": {"local_backends": [], "remote": [], "fact": "", "url": "", "quote": ""},
  "model_selection": {"manual": {"supported": true, "fact": "", "url": "", "quote": ""},
                      "auto_route": {"supported": false, "fact": "", "url": "", "quote": ""},
                      "multi_agent": {"supported": true, "fact": "", "url": "", "quote": ""}},
  "handoff": {"mechanism": "", "api": "", "url": "", "quote": ""},
  "storage": {"fact": "", "url": "", "quote": ""},
  "tracing_recovery": {"run_log": "", "retry": "", "resume_no_rerun": "", "human_review": "", "url": "", "quote": ""},
  "license": {"name": "", "url": "", "restriction": ""},
  "maintenance": {"latest_release": "", "date": "", "url": ""},
  "screenshot": {"image_url": "", "page_url": "", "shows": ""},
  "video": {"url": "", "source": ""},
  "borrowable": "", "level": "源码或文档可见", "searched": []}]
```

最终回复里：每个仓库 2 行（承接哪一步 / 最重要的一个发现），再列出所有 `待核验` 项。不要写分析建议。
