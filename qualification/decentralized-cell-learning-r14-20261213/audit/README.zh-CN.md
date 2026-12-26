# 两仓核查边界与实现差距

2026 年 12 月 13 日纽约时间约 02:26，冻结远端可见的所有 heads，随后按 Git 对象取数。包含不同分支名字指向同一提交的情形。未写入任何 HIA 分支。没有把历史包中的源码总数当成本次读取量。

|指标|[Hepta main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a3f57d140d50f3c5d6f75b666c196f5c54443a)|[Chain main](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)|
|---|---:|---:|
|可见分支引用|6,903|192|
|不同提交 / 根树|6,723 / 6,681|190 / 190|
|遍历的不同树对象|80,649|8,367|
|所有头按名称累计文件出现次数|95,145,684|8,179,682|
|仓内不同文件对象|234,125|43,521|
|实际重读、校验 Git 标识并计算 SHA-256|103,323|13,514|
|读取字节|2,113,415,942|428,764,016|
|主干读取路径 / 主干路径|12,531 / 12,531|12,331 / 41,834|
|归入 Rust / Python 版本|47,121 / 29,954|2,961 / 4,741|
|选定文本行数|34,825,351|5,767,273|
|相对 R13 引用增加 / 消失 / 改指|21 / 356 / 18|1 / 0 / 1|

全量是指分支头与目录树。以主干优先、其余引用按名排序遍历，每个不可变对象取第一个路径。重读 [scan.py](scan.py) 列出的源代码、Markdown 和 TOML 后缀，另纳入 Hepta 主干全部文件及 Chain 主干 evidence 之外的文件。文件跨路径复用时后缀以首个路径为准，跨仓不去重。其他大体量输出、归档及非主干二进制只登记 Git 身份。没有逐行人工审阅每段历史版本，也没有全分支编译。关键词命中可能来自注释或同名词，不作为功能上线依据。

两份结果中的 digest 按对象标识排序，每行拼接 Git 标识、一个空格、内容 SHA-256 和换行，再取整流 SHA-256。[分支清单](hepta_tips.csv)与 [Chain 清单](chain_tips.csv)含全部分支、提交、根树和文件计数。独立汇总见 [Hepta](hepta.json)、[Chain](chain.json)。检查期间两条研究分支更新，二次核对时主干未变。后续另读 [HCSN 混合精度通信](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b1f56dbfc96e6ce7b30b949cb862097c4a07df56/experiments/hcsn_rollover_flow/distributed/MIXED.md) 和 [NDU 多模态组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3cd0a30fdf7770771adfb5ea996aa0c5ca4fcde5/experiments/multimodal_output_portfolio/v9/README.md) 的变化。前者依赖已知站序和标定，后者把 HIA 选择与宿主高维估值分开。二次阅读不混进冻结统计。

## 功能能否在同一版本连起来

[links.py](links.py) 在每个不同头提交逐级解析固定路径，避免用不同分支的文件凑一个系统。[结果](links.json)列出有序路径、存在组合和各版本数。Hepta 主干具备前七项，单一提交最多 8/11。Chain 主干具备前三项，只有一个提交同时具备全部 7 项。这是对精确路径的判断，不能排除改名、内联或同等替代实现。

|环节|观察与影响|
|---|---|
|宿主输入|[当前终局持有者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/native_terminal_capture.rs#L36-L105)准备时绑定原决策和运行状态，提交时重读来源。[重放绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs#L31-L75)区分来源关系。第三方必须通过受信宿主提供签署和用途，迁移历史会话不是训练授权。|
|运行接线|[学习宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/603f6f3b63d2685fa9eb180a985c78b3966652d7/codex-rs/hepta-agentd/src/intelligence_learning_host.rs#L1-L6)明确未安装到 State。[输入预留](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/38143da88ae75f76c24aff25f157cb1c63431d00/codex-rs/hepta-learning-ledger/src/input_reservation_writer.rs#L1-L5)与实际进入工作进程分开。两个路径各见于 2 和 190 个头提交，精确路径没有同时出现。|
|神经元|[学习合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/head_learning_contract.rs#L120-L197)约束矩、样本身份和可合并性。[定点读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-neuron/src/cell_head.rs#L143-L209)逐头核对编码和代次。[参数持有者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs#L66-L212)另管追加与恢复。本次直接法读出与授权版本需分别对接。|
|组织|[主干执行图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-automation/src/circuit_v2.rs#L1-L9)和[路由器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98a3f57d140d50f3c5d6f75b666c196f5c54443a/codex-rs/hepta-intelligence/src/cell_circuit_route.rs#L178-L236)有执行和弃权语义。[分支边选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f9d12ea8137e4291d64299cb3911c139e224413a/codex-rs/hepta-neuron/src/cell_edge_selection.rs#L1-L3)仅比较直接和一条上游边。[结构评估](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/552cafd6ec4c172fe3ea93513fedbb37a1736927/codex-rs/hepta-intelligence-eval/src/structural_comparison.rs#L1-L6)需要外部提供测量。|
|贡献和结算|[Chain 预算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/formal/pon-nakamoto-v1/reward_budget_oracle.py#L351-L361)明确额外链权重为零。开发账本与撤回测试同在 [c8cdaf30](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/c8cdaf300e5d690c890e6811e90ad783f03c8763)。本轮用原 V2 实现和独立读取器做了[运行核对](../chain/README.zh-CN.md)，未修改 Chain。|

[57 项核对表](obligations.csv)保留原验收条件与历史状态。16 项已有局部结果，11 项组件限定结果、17 项协议、7 项集成、6 项科学问题仍需原始目标证据。13 项共识问题是 17 项协议的子集，不能同联合产品复核的 7 组 28 个条件直接相加。

## 复核方法

在含名为 hepta 和 chain 的两个本地 Git 副本的父目录下运行。脚本按本次清单读取对象，需要相应的提交和树，历史分支消失后单靠新主干无法复原。先把清单指向的对象取到本地。rebuild.py 默认离线，附加 --fetch 可在具备该对象访问权的副本按对象标识取缺失内容。复验会再生成两份摘要 JSON，建议在干净副本运行。

~~~bash
D=hepta/qualification/decentralized-cell-learning-r14-20261213/audit
python3 -B "$D/links.py" | diff -u "$D/links.json" -
python3 -B "$D/rebuild.py"
~~~
