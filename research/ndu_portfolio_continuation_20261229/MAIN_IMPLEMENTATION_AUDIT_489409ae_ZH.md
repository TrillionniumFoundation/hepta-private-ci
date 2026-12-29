# 主线增量审计：Cell、HCSN 与 NDU 接口

## 版本和覆盖

固定提交为 `489409ae14c07c2c8cded4b9ecb9719625cb45ad`。增量清单含304个本轮研究目录以外的变更路径，另有152个本会话研究路径；这是路径数，不是通过测试数。从中对111个源码、测试、文档、工作流建立了不可变 Git blob 快照。本轮已逐行读完 `codex-rs/hepta-neuron/src` 全部32个变更 Rust 文件：19个实现、13个测试，共9765行、343851字节。配套范围清单保存各文件 Git blob、SHA256和长度。

此前全仓清单含22619个路径。全仓清单、关键实现深审、实际测试和科学实验分开记录；没有将清单覆盖冒充全部文件逐行审查。后续成果按各自冻结源与发布回执记录，不把不断移动的 main 当成一个固定受测版本。

## 一、Cell 主线已经实现的能力

### 七类 family 与十一种 role 已有运行绑定

`CellRoleKernelV1` 冻结原始定义、family、typed role、能力描述及指标计划；绑定检查 scope、generation、参数 bundle、state schema、目标及评估身份，拒绝重复绑定。七类 family 为感知、记忆、预测、控制、动作、验证、学习。控制 family 可承载 Value、Decision、Planner、Router；Communication 由任一明确 family 承载，共17个允许配对。

这些绑定已贯通 owner、journal 和 population。新测试覆盖17种配对、七分区独立状态、冷恢复不重复执行、跨角色或指标替换拒绝以及真实队列时间保留。继续称其“只有枚举”不符合当前源码。受控 fixture 的通过也不等于真实任务上的七类学习能力已形成。

来源：[cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell_role.rs)、[role tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell_role_journal_tests.rs)。

### 具体状态类型已能持久化

sealed `CellKernelV1`/`CellCheckpointV1` 保留具体 checkpoint。`CellMixedKernelV1` 当前仅含 Sparse、Temporal V1、Temporal V2；HCSN stem 尚未成为该持久化 kernel。类型不匹配拒绝、role 包装后的原状态保留和冷恢复都有实际实现及测试。

typed history 接受1至64个准确提交查询，按查询顺序返回原类型；读取整个 journal 并检查当前 witness，包含所请求提交之后的后缀。测试比较读取前后文件、witness、游标、snapshot、pending 均不变。材料字节上限不等于实测峰值堆内存。

来源：[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell_kernel.rs)、[cell_mixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell_mixed.rs)、[typed history tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell_journal_typed_history_tests.rs)。

### Temporal V2 保留微小累积，但仍有有限精度死区

V1 是 Q24 隐式 Euler，每步投影会丢失微小变化。V2 用 i128 保存额外37位，即 Q61 内部状态，输出时才投影回 Q24。商余数实现与直接大整数分子向零舍入相符，避免极端 dt 的乘法溢出。

测试明确包含 V1 在8192步持续为0而 V2 投影达到1、正负状态、极端时钟、冷恢复保留低位，以及不止一个量化固定状态。因此 V2 不能被称为有限整数状态上处处严格收缩。约1.629个 Q24 LSB 的界相对未量化隐式 Euler，而非相对连续 ODE 的全部离散误差。

来源：[temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)、[V2 tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/temporal_trace_v2_tests.rs)。

## 二、NDU 仍缺的实际接入

`decide_cell` 仍对通过 calibration 与合法掩码的 activation 做 argmax，生成 one-hot ppm policy。`ndu_snapshot_digest` 绑定输入身份，没有调用新的完整方差 NDU 求根或全局分配。commit 要求选中项为1000000 ppm、总和1000000 ppm；资源数量不能冒充此概率字段。

`hepta-agentd/src/research_joint_portfolio.rs` 则已有 opt-in 四过程研究桥：冻结 MP1、联合模型、动作与固定 entropic target，在 owner mutation 之前计算合法动作表；预测与实际 refine/emission 回执分离。这是可复用接口起点，尚未把非 entropic 未知 U/Z 求解器接入普通 Agentd。

来源：[cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell.rs)、[transition validation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-neuron/src/cell_journal_transition.rs)、[research adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/codex-rs/hepta-agentd/src/research_joint_portfolio.rs)。

下一接口应明确保留：

| 对象 | 内容 | 验证重点 |
|---|---|---|
| Portfolio state | 共同时间、剩余预算、各模态状态、已发内容、任务和必要的 belief/history | 同一世界状态与合法动作域 |
| Portfolio decision | 资源数量、停止/继续动作、冻结 profile/model、观测残差 | 数量守恒、截止时间、数值域、旧状态拒绝 |
| Execution receipt | 实际消耗、实际推进状态、实际输出与独立结果观测 | 预测不充当执行，训练不重复扣费 |

新增 `moment_ndu` Rust 候选是数值层的一步；其通过状态以独立实际资格回执为准，本审计不提前给候选标记通过。

## 三、HCSN 研究与可执行代码

受测 HCSN 固定于 `1466940fc26191200410096cf40a2a9f9c02e963`，model SHA256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，本主线快照未改变该 pin。负 gap 稳定分支修复旧大时间 0×∞；P3小 gap 分支的截断差仍需计入证明。旧本地副本不能替代此源。

主线已有输入条件化的双状态 renewal/affine flow、O(T) affine scan 和手工 adjoint。手工 adjoint 仍是反向传播；解析 flow 不自动给出全部未知 encoder/decoder 权重的闭式训练解。单 cell 在共同外部驱动下的收缩不直接覆盖整个残差网络或同层状态反馈。

仓内 HAR 报告为 HCSN full 87.6485%/112.96s、GRU 87.7616%/39.611s、固定 HCSN+ridge 84.3909%/6.6309s。该历史实验支持可运行，不支持同质量时普遍更快；未计入本会话新增通过次数。

来源：[HCSN implementation audit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/IMPLEMENTATION_AUDIT_ZH.md)。

`hx_opposed_20261229/model.py` 区分互补 Call 坐标与原坐标导数负号，输出 expected count 不是实际观测 spike。`analytic_target_20261229/compiler.py` 为声明的解析目标构造正指数基及固定两权重校正；0拟合/梯度/搜索证明指定目标可编译，不证明任意未知自然任务权重可直接抽取。

来源：[opposed model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/tools/hcsn/hx_opposed_20261229/model.py)、[analytic compiler](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/tools/hcsn/analytic_target_20261229/compiler.py)。

## 四、Merton 型多模态思路的有效形式

各模态 forward process 可视为受控生产过程；剩余计算、时间、带宽进入共同资源状态。encoder 给初值或观测更新，控制器选择资源与停止动作，NDU评价质量、一致性、风险与成本。金融资产权重公式不能直接当成 token、图像步数和音频片段的最优比例。

若转移或质量依赖编码后丢失的历史，初始向量尚非已证明的 Markov 充分状态。已发布 `encoder_abstraction_20261229` 给出受控转移耦合误差、价值及策略提升界，并保留丢失二元上下文后价值下降的例子。

完整条件创新能量必须保留。已发布 `finite_ndu_hcsn_bridge_20261229` 和 `moment_ndu_risk_20261229` 核验七维完整冲击与 Var(Y)/Δ 表述。非正交坐标变换必须相应改变协方差度量，不能使用任意少数 shock 特征的欧氏范数。

固定四过程模型内可把20维控制约化为一维严格凹问题；固定有限MDP在有界NDU条件下有收缩与唯一不动点。这未消除联合学习 encoder、HCSN、decoder、世界模型和偏好模型的非凸性。固定生成器的资源最优分配与全部网络参数的全局最优训练需要分别证明。

## 五、HIA 的可验证作用

已有四数量预算守卫的固定 Core、原生编码、语义比较和283个原生案例。它适合放在分配结果进入执行之前检查整数消耗和剩余预算。这不自动证明 HCSN、log cosh、风险平方根及 NDU 求根均已有 HIA 实现及误差界。

当前可实施分层为：数学与独立数值参考确定算子；Rust承载宿主、状态和回放；HIA承载逐项资格化的算子、资源检查及设备执行。每次替换保持参数、数据、语义、实际输出和误差预算，另测实际端到端成本。语言不会补出尚缺的建模假设或训练信号。

## 六、原目标剩余工作

| 工作 | 当前边界 | 闭合所需证据 |
|---|---|---|
| 自然多模态 | 各自数据源并非同一语义场景 | 同一上下文组合任务、真实输入输出、独立评估 |
| 有用长记忆 | 状态差或非零梯度不足以证明效益 | 正确/错误/无前缀在封存新文本上的收益 |
| 学得世界模型 | 固定law数学解不保证估计正确 | 独立校准、分布外检测、估计误差进入NDU界 |
| 普通Cell接入 | activation argmax与typed HCSN缺口 | 新状态类型、版本/重启回放、资源与输出回执 |
| HIA完整算子 | 小预算守卫已验证 | 其余实际机器执行、数值误差、执行成本 |
| Foundation规模 | 小模型提供机制证据 | 同预算强基线、规模曲线、多seed/任务及失败保留 |
| 全局学习/RSI | 固定模型最优不等于全部参数最优 | 外层目标、可验证改进和独立长期效果 |

其他主线 blocker 仍见 [cell_system_review_20261229/BLOCKERS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/cell_system_review_20261229/BLOCKERS.md)：普通provider/observer/learner、部分HIA lowering、全规模成本和治理门各自验收。仓内他人已有测试报告不混入本轮新运行次数。

