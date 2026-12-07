# 原生 26+2 HCSN 子步：精确误差契约与来源审查

## 结论和范围

本次新增一个明确独立的原生 profile：`hepta.hcsn.population-step26-age2.native-f32.v1`。它把固定 Python FP32 实现中的 Thomas 线性求解、底端 escape、双 age 延迟和 reset 注入移植到实际 `codex-hepta-neuron`，并输出真实运行中间值。不是对旧规划枚举加一份模拟 trace。

编译、原生轨迹、精确检查器已经实际执行。3,840 个子步全部与原 Python 的 before / solved / after 逐位相同；439 个原生测试全部通过。完整后验误差界在全部实际子步上成立。只计算 Thomas solve 残差、漏掉后续 escape/reset/写回误差的简化界，在其中 1,098 个子步低估真实误差。全部 3,840 个子步的精确总质量漂移均非零。

这些是该固定工作负载的可重放结果，不是所有输入的编译器验证，也不是整个非线性 HCSN 的稳定性证明。内核接受实际 binary32 rates；它们与连续 Bernoulli / tanh 速率律之间的误差 ν 尚未证明。原生回放每一步使用原模型记录的 rates，推进自己的状态；它没有重新计算反馈输入，也没有实现全原生模型 forward。

## 1. 冻结来源

原生基线是 hepta-private-ci commit `19abea1ce8eada2716361c87f8113f1af3b7c227`，codex-rs tree `97921812e7b0c4b595ad429f4a0441500a7efc5b`。独立工作目录从 immutable projection tree `1b0a9db07c36c7c7b7862951082b0e5aef8b9846` 导出，未复制另一个任务的 working tree；本地 baseline commit `6ea8dadd498c6c8dd54734a0817dead62ef94450` 的上述两棵 tree 均逐值核对一致。

实际新增代码、测试和示例先格式化，再在本地 commit `aec74d46050227e60b9cbfc11abf8af452cc9784` 冻结；codex-rs tree 为 `f1a5d29c2a0acb0e228fac4e8c5cd24ed13fe662`。之后实际执行的 just fix / just fmt 均 exit 0，git diff 为零，因而不存在“格式化后源码被冒充为已测试源码”的混淆。

原 Python 算术文件来自 commit `951e6f06b6b5a0595a3714df7767426f8e71c546`：

- [backend.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py)，SHA256 `fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696`。
- [dynamic_network/model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/model.py)，SHA256 `e24dd3073101785d361a573b9d548a0c766089c867789483696e960e0ea4193a`。
- 固定 TABLES 来自研究 commit `2f5f76f7d1acc38b8ebd408b25da8241c8e51673` 下 `qualification/decentralized_learning_20261206/hcsn_interval_gain/export-attempt-01/TABLES.json`，SHA256 `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79`。这是之前明确重新导出的固定 binary32 表，不声称恢复旧进程 RAM。

已有 parent 是原 task_run 的 65201、65203、65209 三个 NPZ，使用 selected_* 参数及各自原 train_x 前四行、全部 40 ticks、全部 8 cells；不是旧 ingress_edit 的 12 个 parent。工作负载在运行前固定，未读目标数组、未拟合、未选择 fresh case。

原 backend 的 forward / rate32 / step32 / solve32 算术源码原样执行。适配器通过已固定 TABLES 初始化几何，避免重新构造几何；复制式观察 wrapper 记录 rates / solved / state，不修改返回值。每个 seed 分别运行无观察器和有观察器版本，对 features / prediction / final_state 比较 u32 views，全部一致。

实际编译在项目目录由 rust-toolchain.toml 固定为 rustc/cargo 1.96.0、LLVM 22.1.2；Nextest 0.9.143。目录外默认 rustc 1.95.0 不是本轮实际编译器。Nextest run ID c7adf917-305c-46de-9dc5-4d6a7a610c37。二进制 SHA256 68ab10e469d7961cffd037cffd55533cd604cb50c5153f88c035b9507f0c3979。

本轮 Python 是 macOS arm64 的 /usr/bin/python3（3.9.6）、NumPy 2.0.2、SciPy 1.13.1。尝试隔离安装旧版本的 job `1a24e7b59f0-e37d-15fdc` 超时 exit 124，完整失败回执保留；随后只改变采样器的 runtime 版本前提，数值源码及已冻结工作负载不变。不声称与旧 Linux/Python 3.12/NumPy 2.3.5/SciPy 1.17 的完整 forward 逐位等价。

## 2. 实际 ABI 与拒绝规则

固定 N=26 个 active 网格、2 个 age 状态。dt 的 binary32 位模式为 0x3ccccccd，即精确有理数 13421773 / 2^29；它不是实数 1/40。reset 仅在 0-based 下标 2、7、12 非零，分别为 1/4、1/2、1/4，精确和为 1。

输入状态由私有字段结构构造，要求全部有限、非负，并用 binary64 向上舍入求和证明实数质量不大于 2。rates 的私有构造器要求每个 binary32 值有限且位于 [0,4096]，并要求 up[25]=0。负零按实数零处理；原 Python/native 的位比较仍保持严格。

每个返回状态再次通过同样的状态构造器。Thomas 的 pivot 非正、非有限中间值、负求解输出，或输出状态的保守质量界不能成立时，函数返回错误。无 clipping、无归一化、无 silent fallback。reset() 是已知精确质量 1 的 dyadic 常量构造器。

“每个成功返回值属于定义域”由代码检查保证；并没有声称全部合法输入都一定成功，也没有用实数随机核的质量守恒来证明浮点状态永远位于 simplex。严格数学域与实际数值域因此分别处理。

内核固定数组，没有依赖输入规模的分配；207 个 f32 trace 字段的实际 sizeof 为 828 B。这不是编译器栈空间或进程 RSS 的完整上界。383 次标量 f32 舍入操作组成一次子步；输出质量的 f64 加法/next_up、检查、复制、调度和计时开销另计。返回 AuthorityPosture::DENY_ALL。

## 3. 精确实数参考核

以下论证适用于任意非负有限 rates 和 h>0，要求顶端 up[N-1]=0。定义 u_i=up[i]、d_i=down[i]。K=I-hQ 为三对角矩阵：

- K_ii = 1+h(u_i+d_i)；
- K_(i+1,i) = -h u_i，i<N-1；
- K_(i-1,i) = -h d_i，i>0。

底端 d_0 表示离开 active 网格、进入 age 的吸收通量；顶端没有出域通量。这里的 K 由实际 native rate / dt bit pattern 作为精确有理数构造，**不使用已舍入的 native diagonal / lower / upper 作为数学定义**。

令 D=diag(K)，E=D-K≥0。逐列有

    sum_i E_ij / D_jj < 1.

所以 ∥E D^-1∥_1<1，且

    R=K^-1=D^-1 Σ_(m≥0) (E D^-1)^m ≥0.

该论证给出可逆性和非负性，无需以抽样替代 M-matrix 条件。列和恒等式为

    1ᵀ K = 1ᵀ + h d_0 e_0ᵀ,
    1ᵀ R + h d_0 e_0ᵀR = 1ᵀ.

因此 C=[R; h d_0 e_0ᵀR] 非负且各列和为 1，∥C∥_1=1。

对 x=(p,a0,a1)，精确扩展一步是

    A x = (R p + r a0, a1, h d_0 e_0ᵀR p).

reset 向量 r 非负且和为 1，因此 A 非负且列随机。它在全部有符号差分上满足 ∥Az∥_1≤∥z∥_1；这一步不需要强行假设 z 的总和为零。

在全扩展状态空间中不能声明统一一步严格收缩：x 为 age0 的单位质量、y 为 age1 的单位质量时，Ax 支持在 reset active 网格，Ay 支持在 age0，二者仍不相交，half-L1 距离保持 1。新增原生测试直接执行这一反例。它不推出多步收缩不存在，也不推出实际网络发散。

## 4. 完整实际舍入残差

实际内核的求解向量记为 v̂，成功返回值记为 x̂+。全部符号解释为相应 bit pattern 的精确实数值。定义

    ρ  = p - K v̂
    qp = x̂+_active - (v̂ + r a0)
    q0 = x̂+_age0 - a1
    q1 = x̂+_age1 - h d_0 v̂_0.

ρ 自动包括 K 的浮点构造、前消元、回代所有偏差；qp 包括 reset product 及 active 写回加法偏差；q1 包括两次 escape 乘法偏差。当前 age-copy 精确，但保留 q0 使契约的作用域明确。

将 actual 与 exact 相减：

    x̂+ - A x̂ = (-Rρ+qp, q0, -h d_0 e_0ᵀRρ+q1).

利用 ∥C∥_1=1 得到

    d_half(x̂+, A x̂)
    ≤ η := (∥ρ∥_1 + ∥qp∥_1 + |q0| + |q1|)/2.

其中 d_half(x,y)=∥x-y∥_1/2。在质量不同的实际浮点状态上，这里称 half-L1，不把它冒称两个概率分布之间的 TV。

还存在精确有符号质量恒等式

    m+ - m = -1ᵀρ + 1ᵀqp + q0 + q1.

oracle 独立检查每一个实际 step 的这一恒等式。任意后续误差，例如 counterfactual 的写回损坏，都必须进入 q，而不能假装属于 Thomas solve。

## 5. 固定 rate tape 的多步误差

给定同一实际 rate tape，令 x_(t+1)=A_t x_t 是数学参考轨迹，x̂_(t+1) 是该 native 回放。若两者从同一 reset 开始，则

    d_half(x̂_t,x_t) ≤ Σ_(s<t) η_s,
    |1ᵀx̂_t-1| ≤ 2 Σ_(s<t) η_s.

这由每个 A_t 的 1-范数不扩张和上一节局部残差直接归纳得到，允许不同 t 的 rates。oracle 检查所有实际前缀的质量包络并保留逐步 η。

该累计 half-L1 上界是对固定 tape 的定理应用；并没有另行求解 96 条长链的全局精确有理轨迹。每一步的局部精确参考则确实通过独立 Fraction Thomas 求解得到，并与实际输出计算精确 half-L1。

若 native feedback 改变了 u，从而改变了后续 rates，上述 tape 不能直接覆盖这个差异。需要额外的 rate / state Lipschitz、ν 与通信误差项，以及已证明的不变域，才能建立闭环递推。这些仍开放。

## 6. Cell 消息中的质量项

对任意有限线性 observable c，令 mid(c)=(max c+min c)/2、osc(c)=max c-min c。对任何有符号差分 z：

    |cᵀz|
    ≤ osc(c) ∥z∥_1/2 + |mid(c)| |1ᵀz|.

理由是把 c 分解为 c-mid(c)1 与常数项，并使用 ∥c-mid(c)1∥∞=osc(c)/2。局部 z=x̂+−A x̂ 时，以 η 替代 half-L1 得到本次核验的消息界。

全部 3,840 个实际子步的质量漂移非零。取 c≡1，osc(c)=0；若删掉质量项便错误得到输出误差为零。第一个实际子步 (seed 65201, episode 0, cell 0, tick 0) 的常数 observable 误差约 1.5036936014e-8，精确分数保存在 NEGATIVE_CONTROLS.json。这个反例来自实际 native 轨迹，不是人工构造浮点算例。

## 7. 精确检查器与可证范围

独立 oracle 只使用 Python Fraction、整数位运算、结构化读取；不依赖 NumPy、native pivot 或 native 残差。它：

1. 把 binary32 的 normal / subnormal / sign 解成精确有理数；
2. 以整数商余数实现 round-to-nearest/ties-to-even，覆盖正常数边界、最小 subnormal、非零下溢和 tie；
3. 按原算术顺序重放构造、前消元、回代、reset、escape 和 age-copy；
4. 核对实际记录值和原 Python 位模式；
5. 从精确 K 另行求解每个局部实数参考，检查完整 η、质量恒等式与三个原 feature 的质量修正消息界；
6. 保留省略 postsolve 项的自然失败、常数消息反例，以及明确标为 counterfactual 的 1/4 写回损坏负控。

正常 3,840 steps 的舍入操作数为 1,470,720，实际记录值核对数为 898,560。ORACLE_RESULT 的原始总数还包含人工损坏负控在拒绝前执行的 331 次舍入及 181 个值核对，分别为 1,471,051 / 898,741；不得将多出的部分称为正常 native 数据。

检查器代码及上述数学推导仍属于可信计算基。对这批 finite traces 的精确 Fraction 检查不是完整 compiler proof，也不是通用任意输入定理。定理的适用前提写在第 2–6 节；可执行 checker 的成功证明该批输入满足相应的具体关系。

## 8. 实际结果

| 项目 | 实际结果 |
|---|---:|
| 固定已有 parent / 原训练序列 | 3 / 12 |
| 原 Python forward 调用 | 6（plain / observed 各 3） |
| 原始与观察器位不变 | 全部通过 |
| 原生 Cell 子步 / chains | 3,840 / 96 |
| 每 chain 步数 | 40 |
| native / Python before、solved、after 位差 | 0 |
| Nextest | 439 passed，0 skipped |
| 新增原生测试 | 3 passed |
| 正常 RN32 操作重放 | 1,470,720 |
| 正常实际记录值核对 | 898,560 |
| 完整局部误差界失败 | 0 |
| 原 feature 的消息界核对 / 失败 | 11,520 / 0 |
| 只算 solve 残差的自然低估 | 1,098 / 3,840 |
| 精确单步质量漂移非零 | 3,840 / 3,840 |
| 精确累计状态质量漂移非零 | 3,840 / 3,840 |
| 最大 η | 6.102410222813063e-8 |
| 最大实际局部 half-L1 | 5.333284332197301e-8 |
| 最大单步绝对质量漂移 | 1.0290652775151467e-7 |
| 最大状态绝对质量漂移 | 5.23232835310845e-7 |
| 最大 40-step 累计 η | 1.3906744142284757e-6 |

不同最大值不一定来自同一步，不能将其相除当作统一紧致度证明。以上十进制只用于阅读，资格检查使用结果文件中的精确整数分数。

自然 solve-only 低估的首例是 (65201, episode 0, cell 1, tick 2)：solve-only 界约 3.0792521888e-8，真实 half-L1 约 3.0839187805e-8，完整 η 约 3.3907352775e-8。

实际计时：全 just test 命令约 23.942 s；Nextest 执行阶段 9.508 s；独立例子 build 命令约 0.261 s；trace 子进程约 0.807 s；其内部 kernel 计时和 8.491 ms、含解析与写 trace 的循环 309.921 ms；Fraction oracle 子进程约 27.631 s。这里是 debug native 实验，不是训练加速或端到端速度优势结论。Python 完整 forward 包含其他工作，不能与 kernel 片段直接作 speedup 比较。

本轮保留的 warning 包括既有 imbl patch 未参与图、Nextest scoped metadata 警告，以及 just fix 中原有四处测试 lint。没有新核 compiler error。完整 stdout / stderr 都归档，未隐藏非零失败尝试。

## 9. 已闭合与仍开放

已闭合的是：固定原核的来源追踪；独立 bounded native 子步；真实 state / intermediate trace；固定工作负载逐位对照；完整后验误差与质量修正的实际验证；自然反例和原生 invalid-input 拒绝；旧测试兼容；可重放来源绑定。

仍开放的是：连续 rate / tanh / expm1 的严格 ν；完整全原生闭环 forward；全局非线性稳定、通信年龄/丢包进入闭环的独立界；任意域 compiler correctness；新的学习效果、fresh 泛化或训练速度优势；模型发布、数据来源/同意及 Chain reward 权限。此 profile 无权因轨迹 hash 或成功测试而授予 PoUW。
