# 本轮新增原始来源与实验含义

检索与整理日期：2026-12-20（America/New_York）。本文件记录原文阅读，不将文献结果记作本项目模型运行。

## Tool Use and Reasoning are Key to Weight Space Programming with Open-Weight LLMs

[原始论文](https://arxiv.org/abs/2612.27474)、[v1全文](https://arxiv.org/html/2612.27474v1)。已读摘要、任务、交互、预算、评分、统计与结果。14个开放模型的结果存在可靠性差距；工具成功项可包含激活访问，需与纯权重分析分开。32K与128K重试分别报告，不能隐去新增推理成本。

本项目据此要求：算术工具、激活、编辑器推理、失败尝试和模型评测分别计数；实际主评分由固定程序从原输出重算。H3已经执行后者，本轮没有重跑该论文的14模型实验。

## Replicating Weight-Space Programming

[Turing原始机构页面](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights)、[机构托管论文](https://www.turing.ac.uk/sites/default/files/2026-11/paper.pdf)。本轮已核对机构摘要、四项发现及论文入口；PDF可访问，不声称已复算完整实验。

报告将程序到权重的翻译和输入层布局读取，与广泛的电路理解分开。本项目由此提出程序基线、输入层简单读出、隐藏支持和功能等价置换四类对照。它们用于识别增益来源；当前已知第14层单元的成功不能替代这些对照。

## 与实际Hepta结果的关系

新资料支持把Agent的假说与独立数值执行相接，而不能替代数据证据。当前直接编辑确有有限收益和清晰失败；原H3完整输出、投影精确拒绝及四约束首次分歧推导均独立保存。下一候选仍需绑定实际参数、信息来源、完整费用和总体风险。
