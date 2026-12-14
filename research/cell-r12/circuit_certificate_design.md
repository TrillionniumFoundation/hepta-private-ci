# 复用 HIA row4：全回路证书仍需哪些前提

2026-12-13，America/New_York。本文是源码绑定的数学与接口设计，**不是新网络实验、生产接入或全输入机器码证明**。复用已有原生核，不另造同功能 HIA 程序。

## 1. 已有实现及证据边界

固定头 [`5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b) 的 [`row4.hia`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hia_circuit_row4/row4.hia)，Git blob 为 `9cd8fdd98b183acd6d715440f102c6013a62b10b`，源 SHA-256 为 `7ddf35a51a2d66888d0bbcc2a60a86f1a25db17c400332e899c9eeb30a8c0a25`。

该核接受十二个 u16 参数 `a0,w0,...,a3,w3,own,scale,qnum,qden`，要求五个权重与 scale 为正、qnum 小于 qden，返回：

\[
(\sum_{j=0}^{3}a_jw_j)q_{den}\le q_{num}\,scale\,own.
\]

u16 保证 a 非负。乘加在扩展为 u64 后执行；全部输入域的左侧不超过 `4*65535^3 < 2^50`，右侧不超过 `65535^3 < 2^48`，故源级表达式无溢出。

[历史记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/hia_circuit_row4/README.zh-CN.md) 包含 24 个输入、各自 baseline/candidate 的 48 次 VM 与 48 次 native 执行。两者使用同一个 13,712 字节 ELF，unchanged、adopted=false。独立 Safe Core profile 未覆盖该核的乘法、u16 与十二参数 ABI；源级算术界和有限原生案例都不等于全输入 Core→machine refinement。

共同加权范数、切换、有界延迟、新增 Cell、维度/范数与初始历史的条件推导已经存在于同头 [circuit_gain_certificates/CERTIFICATE.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/circuit_gain_certificates/CERTIFICATE.zh-CN.md)，并有 [certificate_study.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b/qualification/decentralized_learning_20261206/circuit_gain_certificates/certificate_study.py) 的精确有理数计算器。本文复用这些已有理论与原 row4，细化实际图/增益/量化/迁移的宿主绑定；不将已有定理或计算器重新计为本轮新增成果。该计算器检查固定矩阵案例，未调用 row4，也未绑定真实网络；同头 Automation circuit host 的现有图和持久 owner 与数值证书仍是不同层，详见 [执行链补审](hia_branch_followup/native_execution_review.md)。

## 2. 从真实增益保守量化到整数证书

[主报告的充分条件](README.zh-CN.md) 要求实际转移满足非负增益界、共同正权重 w、统一 `0 <= rho < 1` 与有限驱动 D。单行核既不产生真实 M，也不验证全图、异步调度或生命周期。

令 `b_ij >= M_ij >= 0` 为已获证明的有理上界，取整数 `1 <= S <= 65535`，定义 `a_ij=ceil(S*b_ij)`。该上取整应使用精确分子/分母；有限样本最大值不构成全域上界。若 a 超出 u16，必须拒绝或另选显式格式，不能截断、wrap 或饱和后继续认证。

选定 `1 <= w_i <= 65535`、`0 <= qnum < qden <= 65535`。每行全部非零边至多四条时，host 从完整图取对应全局 w_j，传入 `own=w_i` 和共同 S/qnum/qden；仅以 a=0、w=1 补足真正不存在的项。第五条真实边不能被零填充隐藏。

全部行接受时，逐行有：

\[
\sum_jM_{ij}w_j\le\sum_jb_{ij}w_j
\le\sum_j(a_{ij}/S)w_j\le(q_{num}/q_{den})w_i.
\]

认证后采用的整数 w 本身定义所证明的范数，无须假定它精确量化了某个实数特征向量。w 的候选求解器可使用启发式，但输出必须经过精确检查。找不到这种证书不证明网络不稳定。

对非空一行，上取整造成的加权增益额外量小于 `sum_j w_j/(S*w_i)`，实际值可为零；空行额外量为零。裕度不足时，证书可能拒绝真实稳定的回路。不能通过向下取整获得接受。

## 3. Host 需要绑定的实际材料

以下是待实现契约，不是当前生产 API。

| 材料 | 必须核验的内容 |
|---|---|
| 状态与调度 | 全部状态块、维度、单位、范数、一次转移定义、允许的调度及消息延迟模型 |
| 实际计算 | 源码、模型、参数、encoder、normalization、量化规则和误差上界身份 |
| 完整图 | 每目标恰好一行、全部边无遗漏/重复、节点全覆盖；提交图与真实执行图相同 |
| 增益证据 | 每个 b 的独立推导、适用状态/参数域、时变范围与驱动界 |
| 整数关系 | 共同 w/S/qnum/qden、own=w_i、按同规则向上量化；逐行权重不能私自改变 |
| 生命周期 | 初始状态在域内，版本切换、reset/split/merge 的实际映射及其界 |
| 后端 | 原程序集、Core、ELF、ABI、compiler/worker 身份；证明覆盖按实际登记 |
| 输出 | 条件明确的全图 acceptance receipt；缺真实增益证据时不得登记全网络已认证 |

哈希证明身份关联，不能使错误的 M 变真。异步更新用到旧消息时，须将消息缓存/延迟状态纳入模型，或另给适用定理；同步行和条件不能直接替代通信公平性和时序约束。

## 4. 迁移、数值有界与记忆分别处理

迁移若发生在普通计算步之外，须另证 `V_new <= kappa V_old + b`，把该因子纳入实际转移序列。仅认证 split 前后两套普通更新矩阵不够。无限多次放大迁移可能抵消普通步的收缩。

固定最大维度并对未激活 cell 零填充可以统一维度，仍需认证实际迁移映射。等权最大范数下复制状态可以不增大数值范数，却会增加实例、通信、常驻内存和评价成本；数值证书不提供这些资源界。

还须区分三种性质：

- **数值有界：** 截断到固定区间的转移可以已有不变集，不要求严格收缩。
- **历史敏感性：** 若另证两轨迹差值的共同 Lipschitz 界并严格收缩，同未来输入下历史差异会指数衰减。单轨迹范数界本身不是差值定理。
- **任务记忆：** 长期可检索信息、慢巩固和多稳态存储可能不适用严格收缩。快递归状态、慢参数、可撤回记忆宜分别建模，采用各自的不变集、访问和资源约束。

量化有离散跳变；连续算子的导数界不能直接当成量化映射的精确差值收缩系数。应加入量化误差，或直接证明格点映射。统一 rho<1 是保守的足够条件，不能变成抹去有用记忆的硬设计目标。

## 5. 与已有 temporal Q24 的对应

固定头 [`f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb) 的 [`cell_temporal_q24.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8e54c63700c8ffc40c9ddaec4e3fd44817da0fb/codex-rs/hepta-agentd/src/cell_temporal_q24.rs) 使用 Rust i128 乘加、Q24 向零截断。`forward` 把隐藏状态限制到 `[-8Q,8Q]`，解码检查有界状态；取消、超时或拒绝的返回提案复用前驱状态并清空输出。worker 直接返回 `Err` 时不产生新提案，持久状态保留仍是原 owner 的责任，不能把该错误分支称为 worker 独立完成回滚。因此从已准入初态开始、经原 owner 接受该 profile 的有效转移，可证明隐藏向量的区间不变性。计数、prefix 与资源另有容量约束。

对角系数没有要求绝对值小于 1，故区间有界不等于无截断时线性稳定，也不证明两条历史收敛。其 `CellLearningBindingV2::Frozen` 明确绑定固定权重；递归状态不等于在线神经学习。本轮只读此源码，没有重跑其历史 Rust 测试。

本轮已针对一个真实固定 HCSN 参数集补充[精确证书研究](hcsn_certificate_followup.md)：原两条路径范数的正权重一步收缩在原全单纯形目标下被严格排除；同一固定被动 A(0) 的 16 步 TV 收缩被证明；另有包含真实初态的凸不变域 K，排除原纯 age 反例。这三项都只覆盖精确实数参考，尚不构成 self-feedback、跨 Cell 图或逐操作 FP32 的完整增益上界。

负证书使用 `0<=L<=|P A(0) B|` 的**下界**证明某范数类不可能；稳定性 row4 则要求 `b>=M` 的**上界**。两者方向相反，不能直接把 L 当作 row4 输入来登记稳定。[后续实际检查](hcsn_invariant_domain_followup.md)现已在 K 内的真实初态、独立 u=0 处处理完整反馈 Jacobian，48 self blocks × 两条原路径的 96 份整数反证全部通过。这排除该放宽目标下两类范数继续调正权重的路线，仍不证明真实联合可达轨迹不稳定。下一切口应改变范数类、处理多步或更精确的联合可达域；只有得到真实增益及误差上界后，才进入完整图 host 的原 row4 认证。

## 6. 后续实现的可证伪验收

至少拒绝：遗漏非零边、重复行、实际图与提交图不符、每行偷换 w、own 不符、只验切换矩阵中的一个、向下量化、u16 截断、未计迁移放大、错误延迟模型。保留通过案例及被保守条件拒绝但实际稳定的案例，不能只测已知成立的不等式。

源级关系、真实转移上界、全图/生命周期绑定、指定编译器/ABI 原生正确性、生产 owner 准入及独立任务净收益，分别需要自己的证据。row4 通过不能自动关闭其中任何尚缺一层。
