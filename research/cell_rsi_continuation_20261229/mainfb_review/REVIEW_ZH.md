# 主线 fb36589 增量：因子诊断、完整层区间与 HIA 接入边界

## 结论

固定比较 `81ddffff7980820f6afde14c5afeaceb281fecd4` → `fb36589a2dd7718d23bc1ec648ef469daf5517db`：27 个提交、79 个路径，全部在 `research/`。这次增量增加了两项有真实有界执行记录的数值工作：实际 LoRA 因子放大诊断，以及原 31 个错误 PRICE 目标的严格整数区间排除。它同时更明确地记录了正式 PRICE 接入、浮点执行和跨进程恢复尚缺的合同。它没有改变生产源码、安装能力或普通 Agentd 默认接线，不能将其表述为 RSI 闭环或全 HCSN 原生资格。

本次独立复核只读取固定 GitHub 源及公开原件，重新核对公开哈希、有理数和区间端点。没有导入或运行上游科研代码，没有重新读取私有因子、特征或模型，没有模型、HIA、native mutation、训练、云任务或 CI 执行。57 个 Git blob 的身份全部匹配；5 份包清单的 52 个成员、412,227 字节全部匹配声明 SHA-256。5 个实际因子比值、31 行区间三项乘积/总界/剩余 margin/比值和原 progress 逐行一致。详细记录见本目录 `READ_ONLY_CHECKS.json` 与 `SOURCE_IDENTITIES.json`。

## 1. 实际因子诊断：排除了错误归因，未证明浮点安全

原件报告在 pocket4 上仅启动一次有界 stdlib 任务，成功且输出持久化；读取原 parent/child adapter 及来源承诺，对 5 对实际因子计算精确实数 Frobenius 量。定义为

\[
\kappa_F^2=\frac{\|A\|_F^2\|B\|_F^2}{\|BA\|_F^2}.
\]

| 原件 | 层 | 精确比值的向下 18 位十进制表示 |
|---|---|---:|
| parent | scorer.1，rank 2 | 1.949296986705940096 |
| child | scorer.1，rank 2 | 1.498079403238238316 |
| parent | scorer.3，rank 1 | 1.000000000000000000 |
| child | scorer.3，rank 1 | 1.000000000000000000 |
| child | act_head.2，rank 1 | 1.000000000000000000 |

parent 没有 ACT adapter，不能补成一个零值比率。五个实际乘积均非零，不属于“非零因子、精确零乘积”的合成 rank-2 反例。三项 rank-1 比值为 1 是非零外积的恒等式。它们是 Frobenius 放大量，既不是谱条件数，也未使用任何“安全/病态”阈值。

本复核从公开的三个平方范数分数重新计算各比值，并核对形状与累计次数。没有重算私有矩阵。原任务处理 4,692 个因子标量、7,808 个乘积输出标量和 13,952 次精确乘法；没有 SVD、重平衡、候选、模型 forward 或权重编辑。任务记录 wall 0.006959988 秒、CPU 0.006699338 秒、cgroup peak 22,773,760 字节；这些不是包含来源准备、传输和审阅的端到端成本。原工具会话丢失后按原 durable receipt 恢复证据，没有再次启动任务。

**可采纳的决策变化**：不能再把合成精确抵消直接归因于该实际 checkpoint。仍不能据此认证原生舍入、完整模型质量或原有更新预算。这里的实数 `BA` 既不是完整 base+adapter 权重，也不是 child−parent 差；尤其不能用 ACT 的实数 `BA` 范数替换既有 merged-F32 更新支出。

来源：[原协议、结果与数学包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/factor_amplification_diagnostic)。RESULT SHA-256：`398a650653e2f46ece74b7ebab10903078eacd6734bdc636d8518a39a1c67ea6`。

## 2. 完整层区间：真实加强了不可达性证据，质量没有提高

新任务对原 32 条训练已暴露历史行的同一 31 个错误类别配对，在完整 768 行第一层扰动与完整线性 head 扰动的实数外包族上求严格区间。实际执行得到 31/31 严格排除、0 不确定；最小剩余 margin 下界是 **0.075233257550892956**（第 14 行），最小 margin/变化上界比值下界是 **1.863912185215015339**（第 0 行）。因此在所声明族内，这 32 行**至多 1/32 正确**；原唯一正确行可能变错，不能写成“所有候选恰好 1/32”。

这比此前 F64 的完整层数值界更强：现在确实执行了向外舍入整数区间，而不只是以浮点近似声称正 margin。它没有产生更好的候选。它也不是新一批未见任务结果：`h1[32,7,768]`、标签、原 child argmax 配对和 parent merged-F32 权重来自原训练已暴露捕获。固定原行、错误类与预算后才执行；没有从结果中挑易排除行。

### 本复核确认的数学与实现范围

令第一层扰动为 D、head 扰动为 v，其上界半径为 R1、R3。对于固定错误类 j 和真类 y，原实数 GELU margin 为 m。源码的变化上界保留了三项：

\[
U=R_1 C_w+R_3\|h_j-h_y\|_2+R_1R_3 C_u.
\]

其中 `Cu` 同时取全局 Lipschitz 三角界和成对输入界的较小者；`Cw` 使用实际 head 与逐坐标 preactivation 差的加权范数。交叉项没有遗漏。全局导数上界 `|g'|≤1.13`、`|g''|≤0.8`，以及积分展开、Mills 尾界的范围与源码一致；证明不要求 GELU 全域单调，也不要求 Taylor 各项从起点即递减。

源码把 F16/F32 位值精确读为整数 dyadic；Q128 区间的乘法、平方根、加减均向外取整。非线性积分用固定 128 次多项式与显式余项，`|x|≥8` 使用保守尾界；分支由精确输入值决定。固定 ACT 的预算支出单独采用 128 次 RNE32 乘法、128 次独立 RNE32 加法，再算 merged 差的精确实数范数。它没有把独立乘加冒充任意 GEMM/FMA 实现。

原预算 `.005`、`.0025` 保留的是原 Python binary64 字面量对应的精确有理数，而不是换成十进制理想值。全局剩余预算扣除固定 ACT 支出后，对 R1、R3 分别取每层与全局上界；这是耦合预算球的外包矩形，并不声称两个最大值能由同一候选同时取得。完整层外包又包含低秩/支持限制族；证明在更大族内排除有意义，但外包中的点不必能编码成实际 LoRA。

本复核只用公开端点重算 31 行的三项区间乘积、相加、相减、比值及最小值，并核对 31 行 progress 与 RESULT、原配对身份和预算等式。没有重跑 36,569,088 次私有输入仿射乘法或 GELU 计算，不能将公开分数回读说成另一场独立模型实验。

### 实际成本和未覆盖内容

原执行为一次 pocket4 Python 3.14.4 stdlib 任务，1 CPU、512 MiB、180 秒上限、nice 15；79 项预声明边界控制通过。实际有 47,616 个 768 项仿射点积、47,616 个 GELU 区间、36,569,088 次精确乘法及 5,538,486 次多项式项递推。脚本 wall 8.763472758 秒、CPU 8.718686863 秒，cgroup peak 107,069,440 字节；公开 created→terminal 时间差为 9.326 秒。后者也不包含先前训练/特征捕获、源包准备、传输与审阅，不能作为完整研究成本。

这里确有数值求值工作；“完整模型调用为 0”并不等于“没有算术工作”。没有调用 encoder/ACT/完整模型模块，没有 GPU、优化步骤、候选、新观察或生产写入。31 个不等式与 79 项边界控制不加入旧训练臂数，也不加入本轮 Rust 工程用例数。

初始 v1 的 manifest 读取上限 131,072 小于真实 219,353 字节，是执行前只读检查发现并修到 262,144；旧 v1 源与协议保留，**其控制和科学执行数均为 0**。不得将它重写成一次失败实验，或丢掉原件。

该结论限于固定捕获输入和实数 merged-weight 图，不覆盖任意原生 FP32 因子嵌套、BLAS 积累次序、native GELU、端到端新捕获 h1、ACT 真值、未见分布或 NDU 实际回报。对该固定域，继续增加优化时长或随机种子并不能越过已证明的可达性界。下一协议应首先明确要改变的是输入表示/状态、被允许的编辑族或任务域，并保留旧负结果；不能仅放宽旧门后称原门通过。

来源：[完整层严格区间包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval)。RESULT SHA-256：`2b1e1fa11b678c6045dff5a7d5ac3e416e82e1e98a91b9c20db20896bfe8624b`；PROTOCOL SHA-256：`74102a343cc5ecfe5ccbfbf451914eac398c9dea53588a1316a2a78205dd1ab3`。

## 3. 三份只读合同审计说明哪些工程问题仍未闭合

| 主题 | 源码/原件实际支持 | 仍需实现并执行验证 |
|---|---|---|
| 正式 PRICE gate | Runtime `0d1ca654…` 的线性 forward 宽度上限 4096，A3 的 1×768 形状符合；既有 ActionValue 能比较真实多输出线性 head 的输出列；工件层可按实际 ID 生成不可变恢复工件 | A3 单因子不是完整七候选 PRICE 图。需要固定全图/分组语义、可信生产者和模型/输入/输出绑定、正式 HIA catalog/profile/ABI 路由，以及独立版本的质量事务与恢复 journal。拟议 `weight_guarded_price_patch` 尚不是已存在接口 |
| 已使用 HIA numeric profile | `hepta.hia.program.direct-linux-x86_64.v1` 的整数、布尔、受控内存能力；PRICE 用 u64 搬运 F32 位型并按有限值/次序比较 | 该固定 profile 没有 f32/f64 类型、浮点 add/mul/FMA 或数值 int/float cast。软件 binary64 输入输出转换不提供完整 FP32 点积。若采用软件 IEEE 算术或新增浮点 Core/backend，均需新语义、舍入次序、源闭包与执行资格 |
| 新进程恢复 | `restore_with_state` 从持久候选 ID/manifest 和实际字节鉴定、恢复；不依赖旧 stdio 内存。工件发布有文件同步、跨进程 flock 和不覆盖 rename | 已成功 v2 仅在同一 native 进程内 patch→拒绝→restore。harness 没有 resume 入口；pending 变量不持久；收到 RPC envelope 不等于效果鉴定。新进程交接、RPC 丢失、协调器被杀、断电、目录项持久性与唯一 owner 均需另立协议和真实故障验证 |

正式线性 guard 不接受外部 logits/metrics 来替代其真实 forward。将完整 PRICE 质量挂到它上面必须有明确的 typed 生产者合同，不能以 caller count 或外部脚本收据代替。当前源码中的 effect owner fence 是可选准入设施，本次只读包没有观察或修改部署配置；store 的单操作锁也不等于整个质量事务的唯一 owner。

需要特别区分两个不同范围：PRICE 历史 research direct profile 可有受控 buffer 操作；当前已安装、被选择的**独立机器检查能力**仍受主代理阶段末 live manifest 的 unsigned scalar/acyclic/no-borrowed/no-foreign/64-op 边界限制。前者的源支持不能消除后者的证明缺口，也不能把 readme 中的整数类型集合解读成全 HCSN 浮点与资源流程已经合格。

来源：[正式接入差距](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/native_price_gate_integration_gap)、[实际所选 numeric profile](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/selected_hia_numeric_profile_readonly)、[新进程恢复合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb36589a2dd7718d23bc1ec648ef469daf5517db/research/wsp_checkpoint_bridge_20261229_c072/fresh_process_recovery_contract_readonly)。三包均明确 0 新执行。

## 4. 对既有结论与下一工程阶段的影响

旧条件恢复 v1 失败和 v2 成功包没有出现在本次 79 路径差分中。前次已认证的 RESULT 身份分别保持 `458bd39b2b6d0e07aaa8f1b3d2b27e33204974b30522742d35fbd064816f67f8` 与 `7ccf5b7488124bc456b0f59187178ba99c24cafc5ea6cbcee8fd75fb1fd743e1`。v1 的 parser 限额前置拒绝仍保留；v2 仍是已知三行 0/3→0/3、真实质量拒绝后恢复实际候选的受控同进程重放，不能升级为新质量收益或已执行的跨进程恢复。

这次增量支持继续采用已冻结的七族 HIA 计划，优先级更具体：

1. 先闭合普通 Agentd 的真实 producer→当前 evaluation owner→被授权 adoption→持久 successor→普通请求消费；已通过的 ranker currentness/ledger 修复并不自动装配默认 `None` 路径。
2. 先为真实数值图声明可执行合同。Q61 仍需 borrowed+bounded-loop 的独立 refinement 证据；HCSN 仍需让实际输入依赖的 readiness/state 算子与证明、dtype、状态布局和完整成本对齐。
3. PRICE 若继续推进，先做可审查的全图 producer/分组合同与 native 数值语义，再增加支持的 HIA 路由及版本化恢复事务。恢复中的未知效果必须先按原请求/原 owner/实际工件对账，不能根据缺失 RESULT 盲目重试。
4. 新质量实验应有未见评估、强基线、累计完整成本和多代后继；负面可达性证据用于约束实验，不计作质量提升。七族标签、数值证明、工件恢复、owner 授权和改善能力分别有自己的退出条件。

本目录是独立补充，不改写已冻结 HIA 计划、科研原件、生产源码或 Git refs；不宣称所有 blocker 已闭合。
