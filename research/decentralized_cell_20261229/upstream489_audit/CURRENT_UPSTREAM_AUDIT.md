# main489 新增 NDU、HCSN 与直接权重构造审计

## 固定范围与证据层级

本次增量固定为 Hepta `380dc7fabb66e6516cfb79bb6a2a55d2039009fe` → `489409ae14c07c2c8cded4b9ecb9719625cb45ad`。完整提交清单记录 44 commits、350 paths；不能用默认最多 300 paths 的 compare 响应代替完整清单。本审计专门覆盖新增的 general NDU、finite HCSN bridge、moment risk、analytic-target 与 stochastic-renewal 数学/实现/已有证据；Rust、typed history、Temporal V2 与真实文本试验由其他审阅任务负责。

本次取回 54 个固定 Git 文件并逐一重算对象身份；其中两个实际 Torch 上游依赖按桥接明确要求固定于 `1466940fc26191200410096cf40a2a9f9c02e963`，其他文件按 main489 固定。`SOURCE_IDENTITIES.json` 给出路径、Git blob、SHA-256 与原始链接。原始源文件保存在 `source/`。没有执行任何上述科学求解器、训练任务或云作业。

本次实际执行的是只读 `verify_recorded_evidence.py`：**101/101 项源文件、原回执和保存结果汇总的一致性检查通过**。这些不能称为新跑了 101 项科学实验。9 个历史 NPZ/日志未取回重算，明确列于 `RECORDED_EVIDENCE_CHECKS.json`；本次没有独立回放这些数组。下文数值都标明为源仓库已有执行记录。本次源码审阅、原作者独立 oracle、后续同算法回放和真正的新执行分别记账。

## 1. 未知非线性 NDU 的有限控制参考已经存在

[`general_ndu_control_20261229/THEORY_ZH.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md) 与 [`solver.py`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py) 的实际问题是周期一维状态、三动作、有限时间网格。求解器只读取固定终值、状态转移和 `r+alpha*u+kappa*tanh(u)+beta*link(z)`，没有拿解析 U/Z 当输入。

源码与推导一致的关键点是：三点创新先按实际概率中心化，Z 除以真实协方差 `Sigma=dt-b²dt²/sigma²`；正交余项不被假装为零。根以区间保护 Newton/二分求解，并返回实际残差。`make_grid` 逐项拒绝不合法概率、非正隐式唯一性余量、奇异协方差和违反 Z 单调性的 profile。固定 driver/law 下的偏导公式和 `dt*L_u<1`、`dt*L_z*max|xi|/Sigma<1` 足以支撑所写有限 Bellman 单调性与历史策略支配证明。

原 ROG v2 记录包含：256 个独立 Brent 根，最大差 `9.2815e-14`；432 个坐标导数比较，最大差 `2.2058e-11`；独立完整树 6,560 节点/2,184 根，最大价值差 `2.5535e-15`；9 个线性配置共 36 次网格求解。源码审阅确认独立树自行构造转移/协方差并调用独立 Brent；固定策略回放则复用主算子，属于一致性检查。[原始资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/general_ndu_control_20261229/results_rog_v2/QUALIFICATION.json)

**缩小的 blocker：** 已有一个未知非线性效用的可检查小型控制 oracle，后续神经控制器不必仅以自我回放作参照。**仍未闭合：** N512 只是同算法细网格，不是独立连续真解；`2E0` 只预算精确聚合下的根残差，不包含全部 F64 舍入、连续离散化或神经近似误差。一般 profile 的 Lipschitz 上界 `(1-dt*L_u)^-1` 可大于 1，不能据此声称整个 Cell Circuit 严格收缩。

## 2. HCSN 与 NDU 的真实实现桥接已有历史执行

[`finite_ndu_hcsn_bridge_20261229`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229) 定义两日期、四个固定 HCSN 服务过程、八个 `(deadline,target)` 事件、七维完整创新，以及带 carry 的整数预算。主 driver 为 `r-rho*u-lambda*logcosh(u)-beta*(sqrt(1+||z||²)-1)`。其参数 `rho>lambda>=0` 给出固定 law 下 `C<=1/[1+dt*(rho-lambda)]<1`。单调门、固定策略凹性、有限预算全枚举与连续份额 O(1/K) 近似的条件均明示。

`torch_bridge.py` 不是手写闭式替身：它先验证两件原模型源码 SHA，然后实际调用 `affine_coefficients`、`renewal_scan` 生成每个整数计数的输出表，检查所有两阶段服务组合和 sequential/parallel 关系，再以该表重新求解未知 NDU。闭式只作对照。五组 `(K,B)=(4,.25),(8,1),(12,1),(12,2),(24,1)` 的历史 Torch 记录与源码身份一致，执行 `trained_parameters=0`，原回执 exit 0。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/torch_bridge.py) [原 Torch 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/TORCH_QUALIFICATION.json)

原 NumPy 资格的 256 个 Brent 根、3,072 个坐标导数、384 组凹性检查及 K2/3/4 独立动作树可与这次实际 Torch 流区分。后续 ROG 对冻结 Colab 输出的五组回放报告明示 **same Bellman algorithm**；它补跨环境结果复现，不能再次计为独立 DP oracle。[独立回放说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/INDEPENDENT_REVIEW.json)

应保留不支持夸大收益的结果：K2/3/4/6/8 的等待策略就是整数最优，增益全为 0；K12 的等待增益只有 `0.0007509087`。deadline-only 消融在共同主目标下选到相同策略，增益也为 0。跨预算的输出各自重新校准，预算单位是逻辑服务，不能把其效用相除当作时延、MAC 或能耗优势。

**缩小的 blocker：** 从实际 HCSN 固定流到有限事件效用与预算分配的链路已有执行记录。**仍未闭合：** 只有指定的固定流程和收益定义；没有 encoder/decoder 学习、真实 agent 轨迹效用或去中心化异步 Cell 执行。`solve(output_table=...)` 仅检查形状和有限值，并不为任意外部读出自动证明 `[0,1]` 的校准范围。新的读出、服务时钟或事件 law 必须重新满足模型条件。

## 3. 完整创新的双矩表示有精确条件

[`moment_ndu_risk_20261229/THEORY_ZH.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/THEORY_ZH.md) 的关键等式 `Var(Y)=Z Sigma Z^T` 需要完整中心化创新。对于该特定径向风险 driver，单步值精确变为

\[
H^{-1}\{m+\Delta r-\beta\Delta[\sqrt{1+v/\Delta}-1]\}.
\]

这能省去仅为该值显式建立 N−1 个创新坐标及协方差求逆，实际 `from_moments` 正在做该计算。它不要求训练一张新网络，也不证明双矩足以表达任意 NDU。若创新不完整，`Var(Y)=Z Sigma Z^T+E[R²]`，替换会增加余项惩罚，改变原目标；不能用来无损替换前节 general scalar Z-driver。

我独立核对了全域和 `osc(Y)<=D` 域上的 sharp 单调条件、`H^-1` 的凹/Lipschitz 性及矩误差传播。`rho=lambda` 允许 `C=1`，不能改称严格收缩。`evaluate` 能返回数值并不等于 admission；实际代码把两个 factor 检查留给调用者。[实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk.py)

原固定种子 29471、128 案例的 ROG CPU/F64 记录全部通过。矩表示与独立非正交协方差/Brent 根最大差 `5.7732e-15`，梯度最大差 `7.0430e-11`；本次从全部原案例重新汇总 maxima 与最小误差预算余量，均与 SUMMARY 精确一致。β=.45 的保留反例满足全局 factor `1.027566>1`、D=4 factor `.871135<1`，范围 20 的高收益事件改善反而降低效用；这是必要的域外反例，不应删去。[协议与原始资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229)

**剩余工程条件：** 接入 Cell 时必须携带固定 law、收益幅度/振幅界、矩误差、reward 误差、根残差和 greedy 缺口；样本内回归误差不能替代全域矩误差。有限固定 contexts 内的独立有界抽样允许 Hoeffding 并集界，自适应训练 critic、未见连续状态和原始无界计数不满足这一前提。

## 4. 变基接口必须携带风险度量

初次对角缩放资格只改变归一化，不能冒称非正交基资格。新增 `basis_change_check.py` 确实使用带超对角项的非正交 A。`Xi'=Xi A` 时，`Sigma'=A^T Sigma A`、`Z'=Z A^-T`；应使用 `||Z'A^T||` 或相同内在协方差度量。保存的 128 案例中，修正度量后的价值差约 `1.11e-16`，直接沿用新坐标欧氏范数造成的价值差约 `.110685`。[源码与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229)

这对原目标是实质接口约束：共享 encoder 或跨 Cell latent 不只是向量形状兼容。基变换、噪声协方差、校准和风险目标必须一起绑定；否则即使能连接、能反序列化，也已改变评价目标。typed circuitry/HIA 可以携带并检查这些身份，但类型本身不会证明矩误差、共享收缩或任务有用性。

## 5. 已知正谱目标可直接编译权重，尚不能替换通用 BP

[`analytic_target_20261229/compiler.py`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/tools/hcsn/analytic_target_20261229/compiler.py) 对一个显式给定正 Laplace 密度，直接构造固定 151-rate 的正权重并以两个固定节点质量转移保持旧锚点。代码没有拟合、SVD、候选搜索、自动微分或梯度更新。正性来自解析下界，保持性在实际 materialized F64 候选上检查，而不是仅检查理想增量。

R2 修复输入身份问题：先验证冻结 JSON 全字节 SHA，再对其中 F64 rates/weights 做精确相等；重新执行指数公式的派生结果另用明确数值容差比较。固定输入身份与派生数值的一致性被正确分开。新两锚点保持门仍为 `1e-12`。原 R1 云端输入身份失败保留；main489 的 R2 清单明示是本地 **41/41**，不能从它推定已完成 R2 跨环境运行。[版本说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/tools/hcsn/analytic_target_20261229/README.md)

本次核对 R2 三个科学源及完整结果与清单 SHA 一致，41 个谓词都为真。2,002 点最大绝对误差约 `1.1951e-7`，理论全时间 C0 界约 `1.4244e-6`，后者是理想实数界。有限库在极长时间相对误差趋近 1，起点一阶导数不能匹配目标奇性。这些失败方向完整保留。

**缩小的 blocker：** 对可解析目标与已固定特征，确有可执行的直接权重构造，并不必然需要 BP。**未闭合：** 如何从未知 agent 行为/语义得到目标谱、如何维护 nonlinear backbone、任意旧输入保持、同预算大模型质量或训练速度优势。两锚点的保持不能推广为整个旧能力集合保持。[独立推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/ANALYTIC_TARGET_POSITIVITY_ZH.md)

## 6. 随机 renewal 的均值闭合与 nonlinear risk 必须分开

新 [`STOCHASTIC_RENEWAL_LIFT_ZH.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md) 给出 ready/inactive 的真实重复点过程及非爆炸构造。固定外生输入下，旧连续方程精确给出 `E[R], E[B], E[N]`；原实际 qualifier 用矩阵指数、强度积分及等待时间积分做了 1,195/1,195 次 F64 比较，本次核对两件旧模型及资格源码身份一致。它没有生成采样轨迹，也不是新的随机训练执行。

对原目标有两个不能绕过的缺口：互联后一般 `E[h_i R_i] != E[h_i] E[R_i]`；一般非线性读出也不等于把均值代进去。Poisson 路径支配给 `E[N_T]<=T`，不提供 `N_T<=T` 的确定性界。正计数收益无界；β>0 的全方差效用沿足够高的计数尾事件可失去单调性，不能套用 D=4 或以 M=T 使用有界 Hoeffding。[main489 新增域条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/LATEST_MOMENT_NDU_DELTA_ZH.md)

后续可定义有界任务读出，或者预先固定截断并把整个尾概率合并到末状态，再独立计入目标偏差；当前已有研究没有实现这条 renewal→moment 集成。不能删尾重归一化却称目标不变。常率 entropic 计数公式只是另外一个已定义非线性指标，新增说明尚未实现/资格其小 T 消减与极大 η 分支，不沿用原仅 z∈[0,1] 的 PGF 数值资格。[entropic 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md)

随机指数记忆的共同 Brownian 推导也明确了新约束：精确一步的不同模态创新具有稠密联合协方差；每模态独立噪声或一个标量 normal 分别缩放均不等价。有限时域均方误差不能升级为 `E sup` 或无限时域方差保持，原确定性 O(K) step 也不等于新的随机采样器。[随机记忆说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/STOCHASTIC_MEMORY_BOUND_ZH.md)

## 7. 对 R2 剩余 blockers 的具体影响

| R2 问题 | main489 带来的实际缩小 | 仍需独立成立的条件 |
|---|---|---|
| 有用的 Cell 调度/预算分配 | 有限状态与两日期事件模型已有未知值/策略求解、独立小树 oracle 与实际 HCSN 桥接 | 真实 agent 任务效用、合法可用轨迹、实际资源成本与反馈信息结构 |
| 高效跨 Cell Neural Circuit | 完整创新可在指定 driver 下化为两个矩；有限服务控制器给出固定 law 的 Lipschitz 常数 | 联合闭域、路由耦合矩阵、共同版本/量化误差、真实公平性/延迟；不得将局部常数当成全网证明 |
| 共享 encoder/head/latent | 明确非正交基下协方差与风险度量的变换规则 | 校准、语义及收益域契约，改变 encoder 后重新验证 retained/head 合同 |
| 用直接编辑代替 BP | 显式正谱标量目标有直接可执行构造 | 未知语义目标、backbone 更新、全能力保持与相同预算基准 |
| PoUW 的统计用处 | 矩误差可传播为条件效用误差；固定有界 contexts 有概率界 | 未泄漏的评价、适应性控制、全局候选风险预算、真实多用户和 settlement；这批研究不替代这些门 |
| 随机脉冲/组织结构 | 外生输入下有点过程与精确均值解释 | 随机互联相关性、状态压缩、非线性效用、自然生长与泛化证据 |

这些成果适合为下一轮 trace/readout 研究提供固定 oracle 与明确的接口约束。当前文件中没有建立“用户越多便必然涌现更强 foundation model”的证明或实验，也没有把 HIA 语法等同于这些数学条件的自动证明。

## 8. Chain 候选精确刷新：没有新的合法 publication 路径

2026-12-29 **04:26:46 America/New_York**（原取证时间 09:26:46 UTC），GitHub 原 ref 返回候选 `fix/chain-rust-consolidation-v6-20261226` 仍为 `1537e4bf38af4a87c8039b297b7e465dbbd2f37c`，main 仍为 `660e56ddb933c9a30740599d86ea932d07dc6f5e`。精确比较结果 `identical`、ahead=behind=0、0 commits、0 files；原回复留在 `CHAIN_REF_REFRESH.json`、`CHAIN_NO_CHANGE_COMPARE.json`。

因此先前已读 publication 有限 profile 没有发生源码变化：固定 V10 父、八路径/645 项、只含两件 metadata 的 direct child 与拒绝未知版本的约束仍是同一阻塞。这里没有重新审查任何密码算法，也没有运行或变更其门禁。独立审阅本轮 40 文件 patch 不能自行改掉该有限准入集合；合法路径仍是按项目受控流程建立明确覆盖实际 delta 的后继发布合同，再以真实独立 review/测试证明满足它。没有发现或杜撰强制某个人签名的字段。原完整解释继续以先前交付的 `PUBLICATION_FLOW.md` 为准。

**本轮新增交付**是该固定增量的来源审计与证据核验；没有 Chain push，没有将历史 HOLD/NO-GO 改成通过，没有把这些研究的历史资格说成本轮重新执行。
