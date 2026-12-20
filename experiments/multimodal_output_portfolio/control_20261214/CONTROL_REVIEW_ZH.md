# 有限生成控制器的独立审阅与实验记录

报告日期：2026-12-14。仓库基线为 `7f467abbd6d64bf4c939010d2f0863499f3fd09c`；本报告同时审阅本次工作区新增的 `codex-rs/hepta-ndu/src/generation_control.rs`，不是声称该文件已存在于基线提交。审阅版本 SHA-256 为 `b5f960e189ce8e7bfa3821c6cce874a1b3b547b7676dc11cffb8c7be81998bbb`。后续源文件变更须重跑对应检查。

## 1. 当前结论与证据级别

现有实现是一个有明确适用范围的有限状态、整数预算、有限时域 Bellman 求解器。独立参考程序采用**完整条件策略树枚举**，将每个策略展开为完整终端分布，直接计算期望或 80 位 Decimal entropic certainty equivalent；它没有复制 Rust 的 Bellman 表递推，也没有复刻 Rust 的中心化 `exp_m1` / log-sum-exp 数值计算。

本次实际执行的 Python 测试为 **12 个，全部通过**，结果与命令、源码哈希在 `REFERENCE_RESULTS.json`。已生成 **35 个模型、1224 个全表查询**的 `CONTROL_CASES.json`，包含两个 entropic 数值分支、极小概率、保守预算准入及随机模型。`differential_control.py` 已接好 `native_control.rs` 的文本协议。

**Rust 原生执行与 Cargo integration test 尚未通过。** 本次实际尝试 `just fmt` 和 `just test -p codex-hepta-ndu --test generation_control_feedback` 均因 `just: command not found` 返回 127；检查时 `rustc/cargo/rustfmt` 也不在 PATH。调用原生 differential runner 的结果为 `BLOCKED`、执行查询数 0，见 `DIFFERENTIAL_RESULTS.json`。不能把 Python 12/12 写成 Rust 编译或集成测试已通过。原生编译与复核指令见 `NATIVE_VALIDATION.md`，反馈测试尝试见 `RUST_FEEDBACK_STATUS.json`。

## 2. 求解器逐项审阅

### 预算与可行策略

初版 Rust 用递归可行性判断：每个正概率子节点至少存在一条合法后续路径。该定义可以允许一个中间状态暂时付不起立即输出，但先细化到更便宜的状态后再输出。它仍可满足终端路径总预算，和“任何时候都能停止并输出”的保守约束不同。

本次主线程将接口明确收紧为 **每个访问状态都保留立即完成联合输出的预算**：当前状态的 `emit_units` 超预算则没有动作；每个后继状态必须立即可输出才允许 refinement。文档也已注明这是所有预算可行策略的一个子集。独立 oracle 和 `test_anytime_reserve_is_stronger_than_eventual_terminal_affordability` 已同步这个定义。

反例：初始可输出成本 1，细化成本 1 后进入立即输出成本 4 的中间态，再细化成本 1 进入输出成本 1 的终态。总预算 3 可承受“两次细化再输出”的总成本，但中间态剩余 2 不足以立即输出，所以当前 profile 拒绝首个细化。这是显式产品约束，不是一般动态规划的必要条件。

稀有分支检查正确：不能用平均成本代替逐路径预算。本次例子中，99.9% 的路径总成本 2，0.1% 的路径总成本 4，平均为 2.002，小于预算 3；控制器仍必须拒绝，因为罕见路径不足以完成输出。没有零概率边，所有显式边都必须有合法续行。

### 目标、时域与数值

1. `ExpectedValue` 和固定正参数 `Entropic` 是两个明确 profile；它们不能代表任意学习到的递归 NDU 或已求解 FBSDE。
2. 固定 risk aversion 的 entropic CE 具有单调性和现金平移不变性，因此把确定性 refinement charge 每步减一次，并按条件分布向后递推，与对一条完整策略的累计终端收益计算 CE 相容。时变或状态依赖 risk aversion 需要另外定义递归偏好，不能直接套用完整终端分布等价性。
3. `emit_utility` 没有默认为零。负收益下仍可能必须输出；不可行状态返回空值，不是一次“零收益成功 abstain”。独立测试覆盖了最优值 -0.7 和预算 0 无解。
4. 审阅未发现表索引、有限时域顺序或正整数成本导致的明显预算下溢。边数与表格大小有硬上限；此结论是静态审阅，尚待 Rust 原生运行支持。
5. entropic CE 的小参数分支使用中心化 `exp_m1`/`ln_1p`，大参数分支使用平移后的指数和。这避免了直接取指数带来的常见溢出/精度损失。独立 Decimal fixture 包含 `eta = 1e-9, 1, 1000`、终端概率 `1e-300`；目前这些只是已准备的原生比对输入，不能提前声称实现已与 oracle 一致。
6. 输入概率总和允许误差 `1e-12`，计算时再除以总质量。严格而言求解的是**归一化之后的输入分布**。建议在接口说明中写清该约定；不要把容差内但未归一化的输入称为字面上的同一概率律。
7. 精确浮点 `>` 决定动作，精确相等按 Emit、输入动作顺序择优。微小数值差可能改变近似相同动作之间的选择。报告最优性时应给数值容差和 action gap；不得把计算机浮点排序提升为解析唯一最优证明。

### 状态充分性与训练接口

求解器拥有模型，查询不能替换转移，但 API 无法验证状态是否包含决策所需信息。编码器需要保留的状态至少可能包括用户偏好/任务、全部输出进度、各模态联合潜变量、剩余约束、观察历史的充分统计量、模型不确定性的 belief，以及控制过程实际需要的时间信息。只有 `(steps, budget, state)` 足够 Markov 时，有限模型的最优性才可以迁移到真实生成过程。

独立状态混叠例子中，有两个等概率隐藏状态，两个动作的奖励分别为 `(1,0)` 与 `(0,1)`。看不见隐藏状态的最优值为 0.5，能看见时为 1。多运行 Bellman 不会消除表示丢失造成的 0.5 差距。该例是状态充分性的反证，不是实际模型的测量。

此外，`GenerationControlSolutionV1` 的状态编号与 `FeedbackGenerationSessionV1` 的 latent digest 之间没有自动映射。真实推理闭环还需要明确：哪段实际前向执行产生新观测，如何从观测确定受绑定的模型状态，如何处理不在表内的状态、分布漂移与代价偏差。当前测试使用的是可核对的有限模型状态和确定性测试反馈。

## 3. 与既有 feedback owner 的兼容范围

新增 `codex-rs/hepta-ndu/tests/generation_control_feedback.rs` 直接使用公开 solver API 产生候选值，再交给已有 owner 逐步扣费。设计覆盖：

- 两步互补使完整时域选择细化，而一步贪心选择 Emit。
- 起始预算 22、两次细化各 6、联合输出 10，实际扣款序列为 `22 → 16 → 10 → 0`。
- 细化后进入等待阶段，未确认反馈时拒绝下一次选择；确认带新 digest 的观测后，旧 snapshot 被拒绝。
- 最终绑定 text/audio/image/video 四个 digest 并封存；封存后不可继续选择。

这属于**真实库接口之间的集成测试源码**，其中的反馈字节和输出字节是测试数据，尚未执行编译。它不是神经核执行、真实图像/声音/视频生成或认证证明。

兼容限制不能忽略：owner 只支持固定 emit/refine 成本和一个 refinement 候选；solver 支持每个状态不同的输出成本及多个 refinement。owner 采用 `refine.value > emit.value + 1e-12`，solver 采用严格 `>`。因此并不存在无需适配的全接口等价性。此测试有意采用共同支持的固定成本、单一 refinement、明显正 action gap 的子集。一般场景须新增显式、经审阅的动作映射和成本绑定；不能把多个 refinement 无区别地压成同一个 `Refine`。

owner 的 fresh feedback 语义主要是会话、版本、深度与当前状态约束。caller-supplied digest 不是模型执行 attestation；即使哈希非零，也不证明模型真实运行或输出质量。真实执行证据应单独由 runtime receipt、artifact bytes 和适当的 provenance 形成。

## 4. 已执行的关键数值与对原方案的含义

| 检查 | 实际 Python 结果 | 能支持的结论 |
|---|---:|---|
| 两步互补 | 完整策略 0.8，一步策略 0.2 | 动作价值必须包含后续细化收益 |
| 稀有超支分支 | 仅 Emit 可行，值 0.1 | 期望成本可行不等于路径预算安全 |
| 相同模态边缘分布、不同联合依赖 | 联合效用 0.5 与 0 | 联合输出目标不能只从模态边缘分数恢复 |
| 条件分支的 entropic 策略 | 一支继续细化、一支输出，CE 0.75 | 条件反馈策略可优于固定动作序列 |
| 极小概率 entropic 检查 | 概率 `1e-300`、eta 1000 的 CE 约 0.0907755278982 | 强风险厌恶下小概率尾部仍可影响决策 |
| 隐状态混叠 | 0.5 对 1 | 表示错误不是控制器迭代可自动补救 |
| 128 个有限模型误差样本 | 最大真实 policy gap `0.010253331227092821` | 在给定共同策略类假设下未违反推导的界 |
| 同组误差检查 | 最大 gap/bound `0.04586053844883818` | 该界保守；样本检验不是定理证明 |
| 同组最优值误差 | 最大 `0.05932920882275619` | 估计模型误差与真实决策差距应分开报告 |

### 时间分配与 Merton 的 covariance 不能混用

取时间份额 `(1/4,3/4)`、噪声标准差 `(1,2)`：按互斥时间区间轮流运行两个生成器时，每单位时间方差是 `sum(alpha_i sigma_i^2) = 3.25`。若是在同一时段同时加权两个独立噪声驱动，方差为 `sum(alpha_i^2 sigma_i^2) = 2.3125`；若完全共用同一个驱动，方差为 `(sum(alpha_i sigma_i))^2 = 3.0625`。

三个值都正确，但对应不同控制语义。把 compute time share 直接塞入 Merton 的连续持仓二次方差项，会改变实际被优化的过程。全模态多输出控制首先应明确动作是时间切换、同时耦合输出、噪声控制、解码调度还是参数更新，再推导相应 generator 和预算动态。

### 单独保持目标分布的 generator，状态依赖选择后也可能改变分布

两个连续时间 Markov generator 分别为 `Q1=[[-1,1],[1,-1]]`、`Q2=[[-2,2],[2,-2]]`，都保持均匀分布。若状态 0 选 Q1、状态 1 选 Q2，合成的 `Q=[[-1,1],[2,-2]]` 不再保持均匀分布，原分布乘 Q 等于 `(0.5,-0.5)`，新的平稳分布为 `(2/3,1/3)`。

因此“所有单独的生成过程各自分布正确”不足以证明动态 portfolio policy 保留目标生成分布。状态依赖控制需要针对组合过程证明正确性或明确承认并校准分布变化。

### Policy KL 与风险厌恶 CE 是不同对象

对于 `J(p)=sum p_i r_i - tau KL(p||q)`，有限动作下解析解为 `p*_i ∝ q_i exp(r_i/tau)`。独立脚本检验了 simplex 上 231 个候选以及恒等式 `J(p*)-J(p)=tau KL(p||p*)`，并检查零 prior 概率不能被最优策略新增支持。

实际例子 `r=(0.1,0.7,-0.4)`、`q=(0.6,0.3,0.1)`、`tau=0.3` 的最优策略为约 `(0.2115951,0.7817440,0.00666086)`，最优目标值约 `0.4126765309473`。这可以用于受 reference policy 约束的控制学习，但它和 Rust 的 `-eta^-1 log E exp(-eta X)` 风险厌恶 CE 的符号、概率对象和优化变量都不同，不应只因出现 log/exp 就合并成同一“NDU”。

## 5. 有限模型误差界：推导与严格前提

仅考虑期望 profile，最多 H 次细化。真实与估计模型必须有相同状态、动作、路径成本和正概率后继支持，因此共享同一个保守可行策略类。设终端效用差至多 `e_g`，每步 utility charge 差至多 `e_c`，每个转移分布的 total variation 距离至多 `delta`；两模型均满足 `|g|≤G`、`0≤charge≤C`。

对任意固定完整策略，剩余 k 步收益绝对值不超过 `G+kC`。概率扰动对其期望的影响不超过 `2 delta (G+kC)`。逐步添加终端误差、charge 误差和转移误差，可以归纳得到统一策略值误差：

`E_H = e_g + H e_c + 2 delta [H G + C H(H-1)/2]`。

取真实最优策略 pi* 与估计模型最优策略 pi_hat，在两端分别加入并减去估计模型的策略值，利用估计模型最优性得：

`V_true(pi*) - V_true(pi_hat) ≤ 2 E_H`。

如果估计模型的规划误差为 epsilon，再加 epsilon。这是有限模型的确定性 perturbation bound，不是已得到真实训练误差界。它不包含状态混叠、缺失罕见后继、错误成本导致的可行策略变化，也没有自动扩展到 entropic CE。上述量应由独立估计、覆盖条件与置信界支持；不能直接从训练集拟合误差替代。

## 6. 尚待闭合的具体事项

1. 恢复可用 Rust 工具链并实际执行 native differential、crate integration test 和格式化；保留实际执行结果与源码哈希。当前三个 status 文件都没有声称这些已通过。
2. 接入真实 encoder/生成器/解码器的反馈，观测值和 model-state 更新绑定到真实 artifact；用实测成本校准单位预算，明确失败/超时和未见状态处理。
3. 对多 refinement、状态依赖 decoder 成本设计与 owner 相容的动作协议，不隐式丢失动作身份。
4. 在注册的 held-out 任务上测量模型误差、分布变化、联合输出质量、预算违约与成本匹配基线，并保留历史失败结果。小型有限模型通过不能关闭这些研究 blocker。
5. 建议按“求解器及其 crate 测试”“独立 oracle、native driver 与结果”“研究说明与实验协议”三个可审阅阶段组织后续提交，避免把大批研究文档和源码当成一个难以检查的原子变更。

复现 Python：在本目录执行 `python reference_control.py --output REFERENCE_RESULTS.json --cases CONTROL_CASES.json`。原生 driver 编译后再执行 `python differential_control.py --binary /tmp/ndu-native-3179/native_control --cases CONTROL_CASES.json --output DIFFERENTIAL_RESULTS.json`。后者在 binary 不存在时明确返回 BLOCKED，绝不回退成 Python 假运行。
