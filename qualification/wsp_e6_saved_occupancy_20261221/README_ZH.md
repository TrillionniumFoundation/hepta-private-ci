# e6 实际 Checkpoint：完整占用归因与双 law 安全修复要求

日期：2026-12-21。本目录是已曝光 fixed177 的新诊断与目标分析，不是一次新模型训练或独立质量测试。

## 已完成的实质增量

固定 e6 候选相对 R3 改变了 979 个状态的动作。每条冻结 law 各发现 225 个负真实优势切换；两个集合交集 223，**并集为 227**。全部 11 个负根/law 结果都可由一个到达的错误动作切换完整解释，且这些根没有正贡献抵消。OOD 每条 law 的 128 个负值状态全部从其各自原根不可达。因此，OOD 根值全部不降与全状态保留不是同一个性质。

新增的 354 次前向占用递推已真实执行，307,936 个保存值 Bellman 行、153,968 个局部恒等式、153,968 个流守恒方程和 354 个根性能差恒等式均精确通过。没有新 Actor、argmax、价值 DP、训练或权重候选。该执行真实成本为 CPU 10.683945 秒、wall 30.886122 秒。此前一次 schema 错误失败及其成本完整保留。[结果与成本](RESULT_PUBLIC.json)、[分层结果](STRATIFIED_SUMMARY_PUBLIC.json)、[失败记录](V1_FAILED_RESULT_PUBLIC.json)。

## 比较对象和数据边界

| 项目 | 固定身份或范围 |
|---|---|
| R3 checkpoint SHA256 | `90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff` |
| e6 checkpoint SHA256 | `e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4` |
| 世界 / 状态 | 177 / 76,984 |
| 原 49 世界 | old33 的 13,452 状态，加已曝光 16 世界的 7,140 状态 |
| 扩展 128 世界 | IID 27,768 状态，OOD 28,624 状态 |
| 两 law | `independent`、`learned`，沿用原冻结输入 |
| 新占用诊断 job | `1a2971f0d72-d253-2716` |
| 原 e6 值执行 | `wsp601614-support1-actual-value-fixed177-20261220-v1`，已完成，未重复 |

所有支持数据和原 e6 质量结果均已曝光。Fresh6 本次没有读取；不把历史 Fresh6 称为未曝光。原 e6/R3 的参数身份、前向分数、动作和值来自已完成且 SHA 绑定的原执行。本文不将固定 law 当作重新计算的候选自身 law，也不据此主张当前 Pocket4 Trader 实盘收益。

## 1. 根均值掩盖了什么

下表正、负贡献是完整的 `sum d*A` 分解；两 law 分开报告，未将其当作独立抽样。

| 支持 / law | 根增 / 平 / 降 | 负值状态 | 负一步优势 | 其中根可达 | 平均正贡献 | 平均负贡献 | 平均根值差 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 扩展 IID / independent | 21 / 37 / 6 | 318 | 143 | 9 | +0.05220028 | -0.00756630 | +0.04463398 |
| 扩展 IID / learned | 22 / 37 / 5 | 312 | 143 | 8 | +0.05293841 | -0.00776303 | +0.04517538 |
| 扩展 OOD / independent | 5 / 59 / 0 | 128 | 82 | 0 | +0.01641126 | 0 | +0.01641126 |
| 扩展 OOD / learned | 5 / 59 / 0 | 128 | 82 | 0 | +0.01693016 | 0 | +0.01693016 |

原 49 世界的负一步优势和负值状态均为零。扩大支持后，IID 的负值状态中既有局部错误，也有局部动作未变或优势非负、但继承下游损失的状态。independent 的 318 个负值状态分为：6 个可达局部负优势、132 个不可达局部负优势、22 个可达下游损失和 158 个不可达下游损失。learned 的对应数为 5、133、20、154。OOD 的对应数为 0、82、0、46。[完整分层统计](STRATIFIED_SUMMARY_PUBLIC.json)。

这闭合了一个具体机制问题：原 49 世界的局部门没有证明扩展支持上的真实 action advantage；根值门又看不到当前根不可达的损失。它不能推出解析算子实现错误。相反，本次保存值残差与流方程都为零，错误表现在已保存 Q 排序与冻结真实 continuation 价值之间。

## 2. 六处负根来源及实际分数错位

动作顺序为 STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1。每个下列负根/law 的完整负贡献只有表中这一项；这是本次全占用结果，不是单路径存在性见证。

| IID 世界 : 状态 | e6 改动作 | e6 新动作相对旧动作的保存 Q 优势 | 根损失 independent | 根损失 learned |
|---|---|---:|---:|---:|
| 17 : 251 | SUBMIT_0 → WAIT | +0.0034258751 | -0.0058301100 | -0.0058629154 |
| 26 : 117 | SUBMIT_1 → REPAIR | +0.0035493239 | -0.0013919713 | -0.0013845132 |
| 31 : 20 | WAIT → READ | +0.0000515624 | -0.1188647209 | -0.1364441124 |
| 41 : 8 | READ → WAIT | +0.0134297372 | -0.0044859180 | 无负根，优势为正 |
| 55 : 116 | WAIT → READ | +0.0048584270 | -0.0156924064 | -0.0016024982 |
| 63 : 30 | WAIT → READ | +0.0066568624 | -0.0900000000 | -0.0900000000 |

IID31 的状态 20 在两 law 下占用都为 1。只看新旧 Q 分差，READ 以约 `5.16e-5` 胜出；实际对 R3 continuation 的一步优势却是 -0.11886 / -0.13644。该尺度错位不能由“分数 margin 变正”自动修复。IID17 和 IID26 则在 tick5 将终止改成继续，分别引入真实 -0.0125 和 -0.03625 的一步损失，再由到达质量映射为根损失。

这些定位指向 continuation/terminal 决策和价值目标约束。它们没有识别唯一坏神经元，也没有证明通过恢复这六个动作即可保护其他状态或其他分布。完整逐状态有理数、原二元分差和所有负贡献在私有证据中。

## 3. 已有研究与本轮新增边界

安全 action advantage 编译并非本轮新发明。提交 `a185b38e6c9b59c9c451638eaa6b07588addcb6b` 已对 old33 的 13,452 状态、8,202 个共享 hidden/mask 组做全合法动作、双 law 交集诊断，得到 3,220 个共同安全严格机会，其中 114 个有首次进入正概率见证；后继 Q147 构造已保留目标/路径约束和数值 guard。[原优势证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a185b38e6c9b59c9c451638eaa6b07588addcb6b/qualification/wsp_reference_advantage_q147_20261220_4e1f_r1/01_reference_advantage/PROOF_AND_SCOPE_ZH.md)、[原 Q147 编译证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a185b38e6c9b59c9c451638eaa6b07588addcb6b/qualification/wsp_reference_advantage_q147_20261220_4e1f_r1/03_q147_construction/PROOF_AND_SCOPE_ZH.md)。

后续 6016 理论文档也已有负优势路径、固定 DAG 的安全充分条件和共享权重切割要求。[原路径到权重约束文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_value_potential_theory_20261220_6016/Hepta_Negative_Advantage_Path_To_Weight_Constraints_20261220_ZH.md)。

本轮增量是 e6 在全部 177 世界上的实际完整占用证书、两个 law 的不同负切换集合、不可达损失的量化，以及从已保存分差导出的 227 条下一协议修复要求。未重跑旧优势搜索、旧 Actor 或旧候选价值 DP。

## 4. 可证明的最小修复目标

[安全修复证明](SAFE_REPAIR_PROOF_ZH.md) 区分全状态、候选可达状态和仅根条件。结论是：对同一冻结有限 DAG，候选所选动作的一步 R3 优势在要求保护的可达区域逐点非负，足以使该范围起点的值非降；保护全状态时，应在每个状态对两 law 的安全集取交。

两条 law 的负切换分别有 225 个，但只有 223 个共同成员。independent 独有 IID35:124、IID41:8；learned 独有 IID53:42、IID53:61。因此要求全状态双 law 的修复集合是并集 227，不能仅按相同计数合并。

在“每个状态保留 e6 动作，或恢复 R3 动作”的抽象二选一族内，恢复这 227 个负集合成员是满足逐点优势门的最少动作回退数；另外 752 个相对 R3 的动作改动可在该抽象目标中保留。此命题不证明共享 Q147/F32 权重能实现该动作表，也不证明它是最少参数改动或最大 NDU 价值方案。[修复要求汇总](REPAIR_REQUIREMENTS_PUBLIC.json)。

实际保存 Q 分差给出 95 条非严格、132 条严格的二元 score 条件；严格性由原低序号 tie 规则决定。另计算了满足这些分差阈值的最小非负 F32 **后分数补偿量**，只用于显示精确边界。它不是 F32 参数改动证书：权重共享、hidden 系数、存储舍入及实际 F64 求值误差仍须由原编译器处理。

## 5. 失败、资源与复核

| 事件 | 实际 CPU 秒 | wall 秒 | 结果 |
|---|---:|---:|---|
| v1 保存值 schema 准入 | 0.125878 | 0.571793 | 失败，0 占用 / 0 Bellman；原件保留 |
| v2 完整占用 | 10.683945 | 30.886122 | 354 次新占用、全部恒等式通过 |
| 已保存结果的修复要求推导 | 1.276716 | 1.289012 | 227 条要求，7,037 次 F32 阈值二分步骤 |

v1 错把文件前缀 `candidate_*` 当作 JSON arm；原 writer 实际保存 `support1_candidate`。v2 仅修复该明确映射并增加拒绝测试，数值核心逐字节不变。没有覆盖 v1 或自动重试旧 key。[差分](V1_TO_V2.diff)、[原冻结方法](METHOD_FROZEN_ZH.md)。

v2 在 ai395 原 Python 3.14.4 上运行；主代理的 HeptaRuntime T4 evaluate 已确认当时 6 个 Colab/Kaggle 候选 0 ready，Kaggle 为 HTTP_ERROR，Colab 为 AUTH_KEYRING_LOCKED。没有修改凭据。子进程单核、nice15、CPU 90/91 秒上限、地址空间 1 GiB、独立父 watchdog240 秒；运行结果远低于限制。公开成本不包括未计为科学 CPU 的准备、传输与哈希核对，不能据此宣称与训练候选的总成本已匹配。

v2 的 9 项功能测试覆盖精确占用、终止、费用、不可达、抵消、汇合、REPAIR、错误残差/时钟及真实保存格式；修复阈值另有 4 项边界测试。源码、协议、原输入和输出均绑定 SHA256；使用原输入后完整再验。新证据 ZIP 594 个成员在本地逐一核验。观测到的规范化有理数分子/分母最大为 707/711 bits；未测量未约分的内部临时整数，也未证明一般 HIA 固定容量安全。

## 6. 仍未闭合的实际质量问题

下一执行应复用已有安全 action compiler，在新冻结协议中明确选择全状态还是根目标，并对双 law、共享表示/合法 mask、原保护路径、实际 F32 参数及 F64 分数误差联合验收。本轮 177 数据须作为已曝光校准数据；需要另行封存独立支持才能报告新泛化。仅修复当前 e6 到达的 9/8 个坏状态不能自动保护修改后的新到达区域。

本轮没有修改任何 checkpoint，也没有把 B49/Adam 或当前 Pocket4 训练问题重新归类。它完成了失败来源的精确量化与下一修复要求，尚未证明 227 条要求能在现有共享 Q147 参数域中同时实现。原 49 世界的严格收益、参数范数/信赖域、NDU 目标及完整支持保护必须继续保留，不能为使新问题可解而删减旧门。

六模块的模型映射、代码依据和未证范围另见 [SIX_MODULE_AUDIT_ZH.md](SIX_MODULE_AUDIT_ZH.md)。

## 交付与重现

- 公开代码：`source/`、`run_once.py`、`derive_safe_repair_requirements.py`。
- 公开测试：`functional/test_attribution.py`、`test_repair_score_thresholds.py`；用 Python 3 运行，不消耗实际模型数据。
- 原冻结协议保留原机器绝对路径和单次 key。重现实验需取得所有被 SHA 绑定的原输入，并另立执行身份；不能重发已终止的原 key。
- 全部新增逐状态证据与 v1/v2 原件已保存：[Hepta_E6_Fixed177_Exact_Occupancy_20261221.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-b5fc8d1f2e148191bfeb8ff49801eae7_8da960a3c0b48191a74898256d846263&account_id=personal)。SHA256 `18bf8e07972d60f225094c40d30e3954806b1e9a370519cf9e0cad5fcb218f69`，1,361,662 bytes。
- 全部 227 条私有精确要求：[Hepta_E6_Dual_Law_227_Repair_Requirements_20261221.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-c04e06f5434c8191ad4de7fe7b9d1e40_8da960a3c0b48191a74898256d846263&account_id=personal)。SHA256 `b8719dd29b99beb1aeac51e4675019d685d8f4dc02a8b1fd0df150a3c4ea524a`，69,631 bytes。

新增证据包不复制全部历史模型/世界原件；这些原件仍按协议和 INPUTS_READ_AND_REVERIFIED 的完整清单定位。公开 Git 不包含逐状态 raw 输入、完整前向结果、权重或逐状态归因表。
