# 文献如何改变本轮实验

本轮采用正式会议论文与可版本化的上游数据，对照的是可测的具体主张。下面的工作是方法选择依据。实现与重放范围以各实验目录的输入摘要为准，文献中的模型和结论没有移作本项目的实测成绩。

## 直接编辑与微调

- Yang 等，[Fine-tuning Done Right in Model Editing](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html)，ICLR 2026。顺序、批次和修改位置会改变微调基线。[同支持实验](telecom/matched.py)把离散求解所得非零位置直接给梯度法，并允许它使用首次达到完全同一布尔函数的步数。这个控制有利于 BP。它用小型逻辑读出，不能替代对大模型 LocFT-BF 的复现。
- Ma 等，[More Edits, More Stable](https://proceedings.mlr.press/v306/ma26f.html)，ICML 2026。文中以归一化、岭回归和白化讨论多次编辑稳定性。在 Hepta 中须同时控制输入张成空间、旧输出、写回量化和部署的运算次序。[绑定词表重建](transfer/README.zh-CN.md)用归一化偏移、凸包、显式正交化和随机表示做相互独立的控制。[精确距离](radius/README.zh-CN.md)处理权重存储与点积舍入。没有把顺序编辑的渐近稳定性当成单次编辑的无遗忘保证。

## 跨模型共享

- Huang 等，[When Model Merging Breaks Routing](https://proceedings.mlr.press/v306/huang26au.html)，ICML 2026。专家合并会改变路由行为。应分别检查冻结与重校准后的单头、并联、串联、换序、去边和错误连接。[选择性二跳](graph/README.zh-CN.md)以等待校准作强对照，[共享读出](shared/README.zh-CN.md)另看合并后秩、参数数目和首选是否保持。
- Feng 等，[DAG-MoE](https://proceedings.mlr.press/v306/feng26v.html)，ICML 2026。结构化专家聚合提供了一类有向计算的参照。本项目把路由的额外调用、信息通道和终局代价分开。[两比特分组](intent/README.zh-CN.md)只学了一条预设方向的压缩边，[树形实验](organization/README.zh-CN.md)另行检验分裂的可替代性。还需在开放任务中检验边的创建和撤回。
- Qin 等，[Towards Rule-Based Knowledge Sharing in Federated Learning](https://proceedings.mlr.press/v306/qin26g.html)，ICML 2026。在异构模型间分享可解释规则，允许客户端有选择地采用。R20 取更窄的可检验条件，预先固定同一输入语义、同一阈值函数目录和规范次序，传输能排除候选的约束。[规则交集](telecom/THEORY.zh-CN.md)在有限实现域能逐系数验同，不能自动对齐异构编码器。
- Zhang 等，[FedGain](https://proceedings.mlr.press/v306/zhang26jg.html)，ICML 2026。数据异质性与局部负收益要求直接和本地最强方案比较。[四源增量](value/README.zh-CN.md)穷举可用来源，固定清洗条件，再比较每个来源是否有新增效用。当前证据不足以拟合对真实用户的规模律。
- Fang 等，[Federated Sketching LoRA](https://proceedings.mlr.press/v306/fang26e.html)，ICML 2026。低秩子矩阵的选择允许不同端采用不同通信预算。R20 在固定的真实读出上分别测试全分数无损秩和容许改变决策时的存量。两域同名的中间维度不必承担相同功能，低秩更新和低秩合并的证据应分开。

## 原始证据

电信环境、历史对话和版本来自 [τ² 固定提交](https://github.com/sierra-research/tau2-bench/tree/d92229001ad574251e4696545abcae1e74c3edaf)。它提供离线设备控制而非真实服务干预。航空零售公开投影见 [R13](../decentralized-cell-learning-r13-20261212/organic/README.zh-CN.md)。固定的 SCAN 模型、样本划分及复核顺序见 [重放说明](scan/REPLAY.zh-CN.md)。外部 Agent 只作为公开历史动作来源。本研究不要求访问隐藏推理、未经授权的应用记录或服务商权重。
