# 一手资料核验结果

核验日期：2026-12-13。只记录**实际读到**的内容。走不通的路线写在最后。

抓取方式：`curl` + NCBI E-utilities API（`eutils.ncbi.nlm.nih.gov`，无鉴权，可复现）。命令示例：

```bash
curl -s "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=40537150&retmode=json"
curl -s "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=40537150&retmode=text&rettype=abstract"
```

## 临床证据

| # | 事实 | 出处 | 日期 | 标识 | 原文短引 | 状态 |
|---|---|---|---|---|---|---|
| C1 | 机器人辅助上肢训练改善日常生活能力、上肢功能和肌力，证据质量高，退出率未增加，不良事件罕见 | Mehrholz 等，Cochrane Database Syst Rev | 2018-09-03 | PMID 30175845；DOI 10.1002/14651858.CD006876.pub5 | "We included 45 trials (involving 1619 participants)… improved activities of daily living scores (SMD 0.31, 95% CI 0.09 to 0.52…high-quality evidence), arm function (SMD 0.32…), and arm muscle strength (SMD 0.46…)" | 已核实 |
| C2 | 同一综述的结论带保留条件：试验之间在强度、时长、训练量、人群和测量上差异很大 | 同上 | 2018 | 同上 | "the results must be interpreted with caution although the quality of the evidence was high, because there were variations between the trials in: the intensity, duration, and amount of training" | 已核实 |
| C3 | 虚拟现实**替代**其他疗法时，上肢功能仅有小幅改善，证据确定性低 | Laver 等，Cochrane Database Syst Rev | 2025-06-20 | PMID 40537150；DOI 10.1002/14651858.CD008349.pub5 | "virtual reality may be beneficial in slightly improving upper limb function and activity (SMD 0.20, 95% CI 0.12 to 0.28; 67 studies, 2830 participants; low-certainty evidence)" | 已核实 |
| C4 | 虚拟现实**加在**常规治疗之外（等于多练了时间）时，上肢功能改善更大 | 同上 | 2025 | 同上 | "The addition of virtual reality to usual care or rehabilitation (resulting in an increased amount of time spent in therapy…) probably increases upper limb function and activity…(SMD 0.42, 95% CI 0.26 to 0.58; 21 studies, 689 participants; moderate-certainty evidence)" | 已核实 |
| C5 | 该综述纳入 190 项试验、7188 人；多数试验很小，只有 36 项（19%）超过 50 人 | 同上 | 2025 | 同上 | "We included 190 trials involving a total of 7188 participants…only 36 (19%) studies involving more than 50 participants" | 已核实 |
| C6 | 虚拟现实对步速几乎没有作用，且证据极不确定 | 同上 | 2025 | 同上 | "virtual reality may have little to no effect on gait speed, but the evidence is very uncertain (10 studies, 304 participants; very low-certainty evidence)" | 已核实 |
| C7 | Fugl-Meyer 评估法发表于 1975 年，用累计数值评分描述偏瘫患者运动功能 | Fugl-Meyer AR 等，Scand J Rehabil Med | 1975 | PMID 1135616 | "A system for evaluation of motor function, balance, some sensation qualities and joint function in hemiplegic patients…The system applies a cumulative numerical score." | 已核实 |
| C8 | 机器人辅助行走训练（下肢）另有综述，2025 年更新 | Mehrholz 等，Cochrane Database Syst Rev | 2025-05-14 | PMID 40365867 | 标题 "Electromechanical-assisted training for walking after stroke." | 已核实（仅题录） |

### 从 C1–C6 能直接读出的两件事

1. **效应量都是小到中等**（SMD 0.20–0.46）。器械和游戏化的价值不在于「疗效更好」，而在于能不能让人多练、练对、坚持练。
2. **C3 和 C4 的差距（0.20 对 0.42）说明**：游戏化单独用，效果接近「换了个形式」；加在原有训练量之上才有明显收益。所以评价一个康复交互方案，第一问应该是「它增加了有效训练量吗」，而不是「它好不好玩」。

## 量表

| # | 事实 | 状态 |
|---|---|---|
| S1 | Fugl-Meyer 上肢部分满分 66 分 | 临床通用标准；1975 年原始摘要未写具体满分，**未在原始文献中核到** |
| S2 | Brunnstrom 分 6 期（I–VI） | 教科书通用；本次未核到原始文献 |
| S3 | Barthel 指数 0–100 分 | 教科书通用；本次未核到原始文献 |
| S4 | Berg 平衡量表 0–56 分 | 教科书通用；本次未核到原始文献 |
| S5 | MoCA 满分 30，常用分界 26 | 教科书通用；本次未核到原始文献 |

这五条是样题里的用例，不影响机制结论。网站上凡用到它们的地方，都按「通行标准」表述，不冒充已核文献。

## 走不通的路线

| 目标 | 试过的地址 | 返回 | 结论 |
|---|---|---|---|
| 国家药监局官网 | https://www.nmpa.gov.cn/ | HTTP 412 | 被反爬拦截，本次未核到监管文号 |
| AHA 期刊（卒中康复指南） | https://www.ahajournals.org/doi/10.1161/STR.0000000000000098 | HTTP 403 | 拒绝访问，指南推荐级别未核到 |
| Cochrane Library 网页 | https://www.cochranelibrary.com/cdsr/doi/10.1002/14651858.CD006876.pub4/full | HTTP 419 | 拒绝访问；改走 PubMed 拿到摘要，见 C1–C6 |
| PubMed 网页检索 | https://pubmed.ncbi.nlm.nih.gov/?term=... | 只返回 cookie 提示 | 改走 E-utilities API 成功 |
| 中国脑卒中早期康复治疗指南 | PubMed 检索 | 未命中该中文指南 | 期刊卷期未核到 |
| 医疗器械分类目录、医保价格项目 | 未取得可用入口 | — | 未核到 |

因此网站上「监管与支付」那一组全部标为**待核验**，没有写任何文号、日期或价格数字。
