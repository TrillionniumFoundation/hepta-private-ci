# 33 维 mass 与 deadline Belief 的可观察性：源码静审

本记录只读固定源文件并推导接口含义。没有导入 NumPy/Torch，没有读取新世界，没有计算 H、头、teacher、图或 DP；没有建立新候选。完整源 SHA 见 SOURCE_MAP.json。

## 结论与范围

在这条 **renewal、current-at-due、固定 deadline6** 任务链中，33 维 mass 是 checkpoint 自身有限 CTMC 模型在合法已观察历史条件下的完整当前状态分布。它由公开先验、公开时长/驱动、已完成传感器观察和 checkpoint 内的 transition/confusion 计算，并非把 evaluator 的真实标签作为输入。

它不是不带条件的“真实世界完整后验”。这里的完整性限定为给定 checkpoint 所声明的 31 个内部格点及 lower/upper 两个 refractory 状态。它也不是 first-ever-hit、任意持续时间 refractory age、未知参数或任意路径事件的联合后验。

对当前任务的终值 sign(X6)，当前 mass 还需要按已知未来驱动和时长传播至第 6 个边界。原 9 维 bank 已经包含这个量：**bank[7]** 是 deadline6、严格阈值 coordinate>0 的预测概率；在原 85 维拼接输入中它是零基索引 83。这个结构化概率读取已有历史代码 `WorldPolicy.scores(structural="P")`，不能作为新发现的方法。

## 1. 哪些信息进入 mass

[joint_task.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_task.py) 明确将目标定义为 X6 的符号，即使策略提前提交也不改目标时间。READ 在 completion boundary 观察当时符号；`successor` 只把已完成的 observation、observation_tick 和对应公开 reliability 放入 history。未完成的 pending 不提供观察，失败不提供符号。公开 future drives、durations 和初始 prior 是共同信息。

[joint_deploy.py::NumpyPolicy.represent](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_deploy.py) 的非 GRU 路径只读取：

- artifact 的已有 transition tables、coordinates、TRAIN-fitted confusion；
- public prior_distance、duration、drive；
- state 的 tick 以及已完成 history 中的 observation/reliability。

它从两个对称先验位置各 1/2 开始。每步先乘该公开时长/驱动对应的 checkpoint 转移矩阵，再在该边界已有观察时乘 emission likelihood 并归一化。public_features 与 mass、bank 最后拼接；真实 deadline label、graph.posterior、teacher Q 不在这条表示函数的输入中。

以实数记号，若 K_i 是同一 checkpoint 的转移，e_i(y) 是由 reliability 与 confusion 构造的似然，则

\[
p^-_{i+1}=p_i K_i,\qquad
p_{i+1}=\frac{p^-_{i+1}\odot e_i(y)}{\langle p^-_{i+1},e_i(y)\rangle}
\]

（无观察时只使用第一式）。这说明 p_t 是该模型的过滤分布。传感器 failure_probability 在任务中独立于隐藏物理状态，因此单独观察到失败不需要另乘依赖隐藏状态的似然；若换成状态依赖丢包模型，这一充分性说明就不再直接成立。

## 2. 33 维覆盖了什么

[joint_model.py::Policy](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/joint_model.py) 硬限定 n_grid=31，模型头结构为 43 public + 33 mass + 9 bank → 48 tanh → 4 heads。33 个坐标是 31 个内部节点及两个边界 refractory 模式。

[joint_kernel.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/joint_kernel.py) 与独立的 [joint_law.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/joint_law.py) 都明确：这是有限空间 CTMC，包含边界进入、指数恢复及截断 Gaussian 再注入；指数恢复的无记忆性使两个 refractory 状态足够描述当前有限 Markov 模型。矩阵指数在外部时间间隔内包含反复 boundary/recovery/reset。

因此，mass 包含这里的当前 refractory 状态概率，不能再把它称为“只保内部粒子、丢失全部 reset 状态”。但一次 reset 以后是否曾经命中过某边界属于路径变量；当前 33 态本身不承诺保存这一历史。first-ever-hit 目标需要另行证明/增加联合事件状态，而不是把当前 sign 的预测概率改一个名称。

## 3. 为什么 bank[7] 是合法的模型内 deadline posterior

`represent` 中 horizons 固定为

\[
(\min(t+1,6),\min(t+2,6),6)
\]

每个 horizon 的 thresholds 固定为 (-.5,0,.5)，按 horizon-major 拼接。故第三组的中间分量，即 bank[7]，等于

\[
\Pr_{\text{checkpoint}}(X_6>0\mid\mathcal I_t)
=
p_t K_t K_{t+1}\cdots K_5,\mathbf1_{u>0}.
\]

它无需未来未观察的传感器值；这是“no-new-observation”预测。原 model export 的 bank_semantics 与 target 也明确写出这个含义。t=6 时未来矩阵乘积为空，退化为当前 mass 在正坐标上的总量。仅在 t=6，直接取当前 mass 的正侧和才与 deadline 概率相同；在更早时刻不能省去未来传播。

[planning.py::OwnTableLaw](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/planning.py) 从同一 policy 取 tables、coordinates 和 confusion，不读取 nominal/raw 真值参数。`Oracle.belief/future_mass/posterior` 采用同一先验、观测更新和未来转移。因此在实数算术、合法历史及同模型条件下，bank[7] 与该 OwnTableLaw 的 deadline posterior 是同一个函数。

[value_graph.py::build](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py) 正是用 `Oracle(public, OwnTableLaw(model,ctx), model.confusion)` 构造本研究 graph.posterior。这里的“oracle”表示该声明模型的参考求值器；这不把模型内概率升级为外部未知环境的真实后验。

## 4. 必须保留的浮点边界

两个源码路径不是同一 F64 归约：

- deployment bank 使用完整 33 维 mass 对 3 列 threshold mask 的乘加；
- Oracle.posterior 使用正坐标子集的 `.sum()`；
- own_context 的 AST transformation 将矩阵乘法接到原 checked arithmetic，但不会把这两种归约改成同一个操作序列。

因此这里只证明实数函数相同，不证明 bank[7] 与旧 graph.posterior 每个 F64 word 相等，也不证明在 0.5 附近符号判断永远相同。把 bank 概率接成新结构化策略时，任何逐字或策略质量结论仍需要该固定来源和数值路径的独立资格；本静审没有做这一新运算。

原 strict head 的 sigmoid/clip 路径、CALL/PUT 的两个最终分数字、masked argmax 的最低索引 tie 都仍有各自的 F64 语义。不能用一个实数 posterior 等式跳过这些门。

## 5. 可部署接口与 B49 权重修复不是同一个命题

原 `planning.py::WorldPolicy.feature` 已返回 `(H49, float(bank[7]))`；`scores(..., structural="P")` 已将后者写入 belief 及两个 terminal scores。这是已有结构化 readout，使用合法的模型内信息，不需要 evaluator truth。

但是：

1. bank[7] 在进入 85→48 tanh 之前对应零基索引 83（第 84 个输入分量）。它可计算、可观察，不意味着它经过压缩后一定能由固定 H49 上的单个线性 B49 精确恢复。相同 H 的冲突不存在也不是线性可表示性的证明。
2. 直接复用 bank 绕过 B49 是策略执行路径/假设族变化，并不是只改已有 B49 tensor。当前固定 H、保护 Q147 的 B49 筛查仍有独立意义。
3. 把完整 posterior 作为 terminal confidence 会改变 terminal 与 continuation 的相对大小，不能仅凭其更准就推出 NDU 不降。SIGN 的“只交换原终止分数字、保留原幅度”与 FULL posterior readout 是不同干预；本静审不新增任何质量结论。
4. 原 OwnTableLaw 指标内的概率合法可用，不等于真实交易环境的漂移、传感器混淆、价格/收益过程已经被校准。有限 DAG NDU 与实盘收益仍分开。

## 6. 后续最小依赖（本记录不执行）

- 若问题仍是原强 B49 cell：继续已冻结来源的 support1/support2 只读证书筛查，不因 bank 可用而改标签、margin 或球。
- 若问题改成结构化 readout：先复用历史 P 方法的源与结果，明确属于原模型内策略程序变体；只验证真实剩余的接口/数值门，不能把它重新包装成首次发现 Bayes 信息。
- 若问题是 first-passage/reset 事件：先固定事件语义与联合状态，再证明可观察性和过滤递推；当前33态充分性只针对这里的 Markov current-state/fixed-deadline 目标。

**状态：SOURCE_ONLY。没有新 teacher、模型、DP、候选、训练或实验。**

