# Q147 单次 IPM：99 行精确原合同障碍、来源组成与完整成本

## 1. 已完成的结论

新 key `wsp601614-q147-multirow-ipm-farkas-20261221-v1` 的唯一实际请求正常完成，科学结果为 **EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION**。这次得到的结论超过了前一轮“未找到一、二行障碍”和 dual-simplex 的迭代上限未决：保存的原始支持经过一次精确消元及独立原字后验，证明固定原线性合同中的一个99行子系统不相容。

证据链为：唯一数值 IPM 返回99个严格正分量；一次固定首次非零 pivot 的精确恢复得到99个正有理权重；独立 verifier 重新解码原始行与精确权重，得到归一化和为1、全部147个伴随坐标为0，且原始 O、精确储存裕量 E、F64 保守包围 D 三层的加权 RHS 均严格为正。原始 O 层已经成立，因而本证据不是仅证明新增 RN32 cushion 的保守子域为空。完整原返回和证明状态见 [RESULT.json](../actual/RESULT.json)、[PRIMARY_EXACT_REFINEMENT_RESULT.json](../actual/PRIMARY_EXACT_REFINEMENT_RESULT.json) 与 [INDEPENDENT_FARKAS_RESULT.json](../actual/INDEPENDENT_FARKAS_RESULT.json)。

**99行支持中没有盒行。** 因此，保持这99条同一固定 exact-linear 条件时，单纯扩大或删除本次 Q147 盒域不能解除矛盾。这个结论限定于保存特征、固定 B49/非Q条件以及固定动作比较语义；不等价于完整 F64 Actor、允许换动作的价值目标、body 编辑或任意 NDU 修复不可行。

本次没有生成新参数候选，没有 RN32、Actor、forward、DP、训练或新 H/B 点积。after-only 阶段只核字节、保存 JSON 字段、来源标签和费用；没有重新求解、消元、计算权重、伴随或 gap。

## 2. 数学对象和证明的准确含义

令 q 为147个实数读出参数。原始 O 层的行写成
\[
a_i^\top q\ \triangleright_i\ c_i^O,
\]
其中旧保护行仍保留其原定义的 margin/RHS，新 first-legal 比较分为严格与非严格行。E 层加入本轮冻结的精确 RN32 储存裕量，D 层再使用保守方向的 F64 RHS：
\[
c_i^O\le c_i^E\le c_i^D.
\]
这里移除的是本轮联合 LP 新增的 cushion/向外 RHS 转换，不是删除旧合同本来就含有的比较 margin 或条件。

保存的99个精确权重满足
\[
\lambda_i>0,\qquad \sum_i\lambda_i=1,\qquad
\sum_i\lambda_i a_i=0.
\]
独立后验保存的
\[
g_O=\sum_i\lambda_i c_i^O
\]
符号为正。如果 q 满足这些原行，则将行按权重相加得到 \(0\ge g_O>0\)，矛盾。因为这里 \(g_O>0\)，即使把该支撑里的新严格行放松为闭条件，矛盾仍然存在；不需要靠一个数值近似的正 tau 或仅靠 strict_mass 的边界情况。E/D 的相应正 gap 也完整保留，但不拿其大小代替 O 层证明。

数值 LP 的 status0 不是这项证明。发挥证明作用的是原字有理后验。after-only 本次检查了保存的147份伴随文件均逐字段为 numerator_hex=0x0、denominator_hex=0x1，99份精确权重均有正分子/正分母，主恢复与独立解码的原行记录一致，且相关 ordinal/支持位置/贡献记录完全对齐；没有再次执行这些有理乘加。

主精确过程保存了增强矩阵 \([A_S^\top;1^\top]\) 的99列满秩迹，以及固定支持内唯一正归一化解。结合独立伴随和正 gap，该99行子系统具有**包含最小性**：不能从这个子系统删掉一行而仍保持同一不相容子系统。但它不是全18545行中“行数最少”的矛盾，也不证明只删全问题的一行就能使全问题可行。独立 verifier 没有重新计算 rank；主 rank 迹与独立伴随的职责分别保留，不混称两次独立 rank 证明。

## 3. 99 行实际来源组成

以下计数来自保存的 support_identity_references、62份原 GROUP 文件及 ORIGINAL_CASE_AXIS，未按 H 相似性猜测状态。完整逐行表、全部别名成员和 world pins 见 [SUPPORT_99_SEMANTIC_COMPOSITION.json](../afteronly/SUPPORT_99_SEMANTIC_COMPOSITION.json)。

| 原行角色 | 支持行数 | 状态/世界范围 |
|---|---:|---|
| 旧 original active 保护 | 62 | 62个保存 group，92个不同 world-state 身份，31个世界 |
| 其中 old33 来源 | 50 | 原 old33 轴及完整 group 成员 |
| 其中新增16世界来源 | 12 | 原49世界中的后16个，仍属于旧 original 合同 |
| 新 root-closure 动作比较 | 37 | 37个不同状态，34个世界 |
| 原 Q147 盒约束 | **0** | 本支撑不使用盒行 |
| 合计 | **99** | 129个不同 world-state 身份，合并61个世界 |

一个旧 group 可以代表多个状态或世界，所以99行不能写成99个状态。原62组完整对应92个成员；与37个新行状态在当前支撑内没有重叠。所有这些世界均为此前已曝光开发支持，没有新 holdout，没有读 Fresh6。

新37行进一步分成：

- **4条预注册六点恢复行**；
- **33条保留原 E6 闭包动作的比较行**。

| 属于六点的实际支撑 | world ordinal | state | 原 E6 → 指定目标 | 本支持的 opponent | O 层 |
|---|---:|---:|---:|---:|---|
| exposed128_iid_31 | 80 | 20 | 2 → 1 | 2 | 非严格 |
| exposed128_iid_41 | 90 | 8 | 1 → 2 | 1 | 严格 |
| exposed128_iid_55 | 104 | 116 | 2 → 1 | 2 | 非严格 |
| exposed128_iid_63 | 112 | 30 | 2 → 1 | 2 | 非严格 |

这四条都是 continuation 目标。另两个预注册终止目标——iid17/state251 的 action4、iid26/state117 的 action5——**没有进入本99行支持**。它们之前的固定终止通道必要门通过仍然保留；本证明既不重新评估它们，也不说明其单独可行性。

新行有12条严格、25条非严格。旧62行的 original_strict 字段为 false，但它们是保留原 margin 的闭比较，不能误写成62条零裕量弱标签。

### 动作比较组成

“目标/旧 witness → opponent”只表示这条比较的方向，不表示本次做了任何动作推理或策略执行。

| 比较方向 | 旧 original 行 | 新 root-closure 行 |
|---|---:|---:|
| 1 → 2 | 11 | 15 |
| 1 → 4 | 3 | 4 |
| 1 → 5 | 2 | 5 |
| 2 → 1 | 15 | 7 |
| 2 → 4 | 4 | 1 |
| 2 → 5 | 3 | 0 |
| 4 → 1 | 10 | 1 |
| 4 → 2 | 2 | 0 |
| 5 → 1 | 11 | 4 |
| 5 → 2 | 1 | 0 |
| 合计 | 62 | 37 |

### 动作0–5完整覆盖及独立读出限制

另按99条原身份逐条计数，得到下表；合计每条行恰有一个 target/witness 与一个 opponent。

| action | target/witness 行数 | opponent 行数 | 任一角色出现的行数 |
|---|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 40 | 48 | 88 |
| 2 | 30 | 29 | 59 |
| 3 | 0 | 0 | 0 |
| 4 | 13 | 12 | 25 |
| 5 | 16 | 10 | 26 |

原编译布局的三个 continuation head 对应 actions1、2、3。因此 **action3 完全没有参与本99行支持**；action0同样未出现。在保持特征、其他动作输出及原目标比较不变的线性合同中，只改变 action3 的独立读出，甚至只为这个动作增加独立特征，都不会改变上述99条矛盾行。这个结论不包括共享 body 变化、改变 target、完整 F64 Actor 或重新定义 NDU 目标。

完整原行索引计数见 [SUPPORT_ACTION_COVERAGE.json](../afteronly/SUPPORT_ACTION_COVERAGE.json)；只读标签，没有新增系数/乘子/gap/rank 运算。新编辑方向的纸面推导另有 [独立静态审阅](../afteronly/DUAL_WEIGHT_REPAIR_THEOREM_STATIC_REVIEW_ZH.md)。

在这些映射中，真正的原 root=0 身份共4个：old33_11_train_10、exposed128_iid_40、exposed128_ood_00、exposed128_ood_28；其余支撑是非根状态。这里的“根”是原保存的 root0，不是重选根，也没有计算这些行对根价值的贡献。

本支撑共同证明的是“62条旧保护 + 33条 E6 闭包保护 + 4条恢复比较”的不相容。不能据此宣称四个恢复动作各自都不可实现，也不能直接把所列状态当成下一步应删除的最优保护集合。任何改变目标动作、放宽旧 margin、改变 B49、改变特征或改变机器语义，都是新的合同。

## 4. DS 与 IPM：同题、不同迭代语义

两臂的实际数值问题是同一个 D-dual：18545个非负 lambda 变量、148个等式，包含原18251条行为行和294个盒行；归一化为 sum(lambda)=1。求解前，新臂实际核对了与已完成 DS 臂相同的150个数组 descriptor/SHA，共22,106,824字节，包括全部148个等式行、目标和 RHS。该门在唯一 IPM 调用之前完成，见 [SAME_DUAL_NUMERICAL_WORDS.json](../actual/SAME_DUAL_NUMERICAL_WORDS.json)。

| 项目 | 已完成 highs-ds | 本次 highs-ipm |
|---|---:|---:|
| 唯一数值调用 | 1 | 1 |
| public status | 1，迭代上限 | 0，成功 |
| public nit | 1000 | 42 |
| public crossover_nit | 0 | 29 |
| 完整 lambda 返回 | 无，x=null | 18545个F64字 |
| 严格正 / 零 / 负 / 非有限 | 未能分类，不当作全零 | 99 / 18446 / 0 / 0 |
| 精确支持恢复 | 0 | 1 |
| 独立原字 Farkas 后验 | 0 | 1 |
| 科学结论 | UNRESOLVED | 原 O 合同精确障碍 |

公共 nit 和 crossover_nit 按实际原字段保存。当前 SciPy 1.17.0 的公开转换只返回其选定的 nit，不同时保留独立的内部 simplex_nit 与 ipm_nit；本报告没有推断这些隐藏字段。crossover_nit 的官方单位是 primal/dual pushes，也不把42+29冒称与71次 simplex 迭代等价。安装源与官方接口依据见[冻结接口核查](../preparation/SCIPY_OFFICIAL_INTERFACE_AUDIT.json)及[完整原源 pins](../preparation/OFFICIAL_SOURCE_BYTE_PINS.json)。

maxiter=1000 不包含 crossover。固定20秒 solver time_limit 与整流程42 CPU秒 cooperative、45/46 CPU秒、60秒 wall 的上限覆盖新臂；没有提高旧 DS 的迭代数，没有重发旧 key，没有未返回末点探取或 monkeypatch。IPM 独立冻结 ipm_optimality_tolerance=1e-8、run_crossover=on，其他公共选项与 DS 相同；该默认值不是经实际结果调参选出的。

本次结果说明这个明确 IPM+crossover 臂在固定预算内提供了可精确化的支持，旧 DS 臂没有提供。单个同题对照不构成普遍 solver 性能结论，也不能只看数值 LP 时间忽略后面的精确恢复成本。

## 5. 完整阶段与费用

实际科学计数全部来自保存原件：

| 阶段 | CPU 秒 | wall 秒 |
|---|---:|---:|
| runtime/source 资格 | 1.511722925 | 1.517331433 |
| 原行与身份绑定 | 0.839210558 | 0.842268904 |
| 同一 dual 数组装配及保留 | 0.331143729 | 0.334125905 |
| 唯一 IPM 调用 | 3.239643067 | 3.246421943 |
| 唯一返回对象保留 | 0.008013538 | 0.007480468 |
| 一次精确支持恢复 | 7.915385011 | 7.942076575 |
| 独立原字后验 | 3.443245294 | 3.452840664 |

七个命名阶段 CPU 共17.288364122秒；worker 总 CPU18.258292736秒、wall18.311639129秒。阶段费用包含在 worker/child 内，不能再次相加。

主消元完成99个 pivot、565950次 Bareiss 更新及整除、1131900个更新乘积、4851个回代乘积、99次 pivot 除法。独立后验重新读取99行，解码14553个系数字、执行14553个伴随乘积和297个 O/E/D RHS 乘积，保留147个确为零的坐标记录。没有从前一轮残差或近似 solver marginals 直接复用结论。

| 不重叠成本边界 | 本次 IPM | 已保留 DS |
|---|---:|---:|
| child wait4 CPU | 18.410607000 s | 6.268090000 s |
| parent START 后、含归档 CPU 增量 | 1.266078957 s | 0.906303206 s |
| child + parent | **19.676685957 s** | **7.174393206 s** |

两次明确方法臂合计26.851079163 CPU秒。这不是前面共同 primal LP、单/双行扫描、环境恢复、准备、传输和整个研究的累计总成本。两臂原始费用均未重置或覆盖。

本次 parent 归档后 wall 为19.633061635秒。保存的 parent initial/final rusage 另有较早的收据时间边界，不能用其差额替换含归档增量，也不能再加到上述 parent 成本。after-only 字节检查和 Library 运输发生在科学封套之外，本报告没有将它们冒称0成本或计入 solver 计时。

全部阶段未超限；errors、denied_events、phase_overruns 为空。科学目录881件，完整 work883件，共25,681,239字节，低于原上限。所有状态和费用详见 [COST_AND_COUNTS.json](../actual/COST_AND_COUNTS.json)、[PROCESS_RECEIPT.json](../actual/PROCESS_RECEIPT.json) 和 [SAVED_PROOF_COUNTS_AND_COST_REVIEW.json](../afteronly/SAVED_PROOF_COUNTS_AND_COST_REVIEW.json)。

## 6. 完整原件与 after-only 核验

根节点唯一实际调用为 d7d621/session45453，终态 cecace/exit0；没有自动重试。当前结果不是旧 DS 或旧 primal 结果的替换。

完整归档有1284个成员，逐个验证原清单、CRC、长度、SHA及对应本地原件；完整 work883件与父收据 retained_outputs 精确一致；scientific OUTPUT_INDEX、RESULT、ENTRY 的引用相互闭合。公开包保留必要源、协议、完整控制收据、数值数组 pins、证明摘要与全部99行语义映射。完整矩阵、系数、权重、pivot 迹与私有原件留在下列完整 Library 归档，不把公开摘要冒称独立重算。

- [OUTPUTS(20261221-225539).zip](https://chatgpt.com/library?file_id=libfile_fde3_f-0b6c93972f388191ae035e54858cb499_8da960a3c0b48191a74898256d846263&account_id=personal)：62,784,052 B，SHA256 e7f86f94600c27ada047d5b9092ab8a1d26b374e3bd5493b11e8cc5ecbd55795。
- [PROCESS_RECEIPT(20261221-225540).json](https://chatgpt.com/library?file_id=libfile_fde3_f-a16e88e934408191b50631ca694701f7_8da960a3c0b48191a74898256d846263&account_id=personal)：159,037 B，SHA256 7afc83766e93a5abe7d11dbe5cde7087ada05a3cfdb904f8968c971bc6a8e82a。

两件均为 Library v0，返回 xattrs 与 whole bytes 已核。after-only 全字节审阅为 COMPLETE_BYTE_REVIEW.json，583 B / a6e5c01299019a7742d37ceb3b3ffe192648d88d85ba3c833f5167303fd6c901；保存字段/费用审阅为 SAVED_PROOF_COUNTS_AND_COST_REVIEW.json，53,347 B / cb6bcf5b3f043a9b4cf7b40e94b76da916554d346d6c64f8ba6c7f3d8d9a9f0d；支持来源表为 SUPPORT_99_SEMANTIC_COMPOSITION.json，140,394 B / 9421bbaaf9e1c36c47115a9e6a545e7322243c37f80c0b71f30415398adffaba。

## 7. 对后继研究的限制

在原固定线性合同内，原始 O 层的正 gap 和0盒支持已经排除了“只把半径/盒放大、重复换 solver 或再试邻点就能同时满足这些行”的方向。接下来有意义的新问题应先明确哪些条件允许改变：旧行为 margin、保留 E6 的具体动作、允许动作集合、固定 B49、表示或精确读出语义。改变其中任一项都需要独立来源和新的目标说明，不能静默删除原保护后沿用本次资格。

这项障碍不证明原环境的 root floor 无可行策略，不证明只有增加表示才能修复，不证明真实 F64 舍入后的 Actor 一定遵从同一精确线性判定，也不证明需要多少神经参数改动。它没有产生新的 NDU、风险、成本或价值改善。此前实际候选的拒绝、DS 未决和全部既有费用继续保持原状。

