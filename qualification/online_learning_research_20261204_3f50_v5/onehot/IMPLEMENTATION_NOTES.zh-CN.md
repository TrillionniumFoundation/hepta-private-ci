# 单位权重 one-hot 形成优化：源级冻结 V1

状态：**SOURCE_ONLY_NOT_FORMATTED_NOT_COMPILED_NOT_RUN**。原始父提交固定 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`。独立目录中的 `original/` 与 `source/` 是精确两文件审阅材料，不冒称完整 Git checkout；没有修改原 165 文件恢复基线、A/B 冻结候选或 sole runner 的 10270 输入。没有运行 Cargo、rustfmt、项目测试或模型。

## 1. 具体差异与保留门

仅修改 `codex-rs/hepta-neuron/src/cell_head_ridge.rs` 与其既有 action-only 测试文件。形成变化在原 `fit_with_objective` 的 Gram/RHS 循环：

- `ActionOnlyOneHot` 只累计原下三角，逐元素保留原样本累加顺序与乘加表达式。全部样本结束后，将下三角复制到上三角。
- 仍遍历原 target 顺序；仅目标为整数零时跳过其内层 RHS 乘加，非零目标保持原表达式。
- `Parent` / `Retained` 的原完整形成语句放入 `else`，仅增加缩进，原 weight、循环次序、表达式逐字保留。
- 原 validation 与错误顺序、预算公式/接受范围、分配边界、ridge/prior、唯一 Cholesky 与完整诊断、Q24 冻结、profile/所有摘要、holdout 和更新保持流程均未修改。没有新增公共 API、参数或依赖。

`STATIC_BOUNDARY_READBACK.json` 通过逆变换把修改后的整个生产文件恢复为原父文件字节：只需替换本次形成段和两处字段注释。它还逐字核对 `else` 中的原形成（去掉新增加的一层缩进）、原测试文件作为新文件完整前缀。该检查是静态文本与身份核验，不是编译或运行测试。

实际差异为 226 行新增、8 行删除；生产文件 502 行，其中末尾是原 `cfg(test)` 模块声明；测试文件 302 行。没有压缩布局规避规模指导，未修改原测试断言。原 selected formatter 和 Neuron package 门仍待唯一 runner。

## 2. 预算字段合同

原计划把 `maximum_solver_multiply_adds` 定义为 dot-product/prior 预算，且明确不是总 FLOPs 或 wall time；原 update 公开方法名为 `steps_bound`，其 candidate 中 `executed_steps` 直接填这个静态预算。固定 Neuron 内的 `cell_update.rs` 与 training completion 只核它为正且不超过请求预算，未在这些已读路径中执行计费。这里没有声称已搜索所有外部仓库或所有未来消费者。

本片保留所有这些数值、输入摘要、请求接受集合和原错误边界；只把 ridge 计划及 receipt 注释明确为**旧完整形成公式下的保守预算单位**。它不是实测已执行指令，也不是新的计费、credit 或奖励凭据。没有改变任何计费代码，也不授权其他消费者把省下的工作换算为奖励。

作为实际行为回归，新的最大形状测试使用原 `n=256,p=65,k=16` 所对应的完整形成预算 `2,073,825`、payload `86,320 B`：恰好预算必须可拟合，任一预算少 1 必须仍被原 Budget 门拒绝。这个检查调用真实 fitter；不是只断言两个静态常量相等。若未来要降低 admission 或改公开预算/计费解释，必须另开明确变更，不能在本片静默处理。

已读消费边界为固定 Neuron 的 `cell_head_ridge.rs`、`cell_head_update_data.rs`、`cell_head_update.rs`、`cell_update.rs`、`cell_head_training_completion.rs` 及库内同字段命中；B adapter 是独立冻结 SOURCE_ONLY 上下文。未对未知外部消费者作阴性覆盖承诺。

## 3. Bit-equivalence 的条件与证明

这里证明的是**相同原合法输入、相同支持的 native binary64 运算语义下形成矩阵/RHS 的等价方向**，不把有限测试称为所有机器上的形式化编译证明。

### 3.1 Gram

原 action-only weight 必为 `1.0`。每个对称元素对的单样本贡献是 `(1 * zi) * zj` 与 `(1 * zj) * zi`。乘 1 精确；两个有限 binary64 操作数交换后的乘积具有相同精确实数值和舍入结果。两边从相同 `+0.0` 开始，原算法按同一样本顺序累加同一贡献序列。因此原形成结果的上下三角位模式相同；新算法逐字保留下三角过程，然后复制其结果。

Gram 本身不必精确：最大 Q24 ticks 的乘积及其和可超过 FP64 的精确整数范围。本片没有把这一点隐藏成“整数输入所以所有浮点都精确”。关键是保留每个元素的原操作顺序，而非任意重排、并行归约、BLAS 或新 FMA/reassociation 策略。

### 3.2 RHS

原 one-hot 验证恰好允许一个 `Q=2^24`，其余是整数零。非零贡献正好为原 feature tick/Q。全部合法 fitter 输入至多 256 行、每个 tick 绝对值不超过 `8Q`；任意 RHS 部分和 tick 的绝对值至多 `256×8Q=2^35`，可被 binary64 精确表示。零目标不提供非零贡献。

在原通常的 round-to-nearest native 语义中，原初值 `+0.0`、整数零以及这些不会下溢的精确 Q24 非零值，不会要求通过省略零目标而改变有意义的负零状态。对外部修改的浮点环境不作无条件保证；不能引入不同 fast-math 或重新定义支持平台。解析测试包含零、一 tick、正负抵消和 `±8Q`；源码证明仍保留这一平台条件。

### 3.3 排除非单位权重

一般 `weight` 下 `(weight * zi) * zj` 与 `(weight * zj) * zi` 可能因为先乘哪一个坐标而产生不同中间舍入。故 weighted retention 必须沿原完整循环。现代码的独立 `else` 原路径和静态逆变换核验保证未将实数对称性误作全 FP64 profile 的位等价。

由于验证、预算、加 prior 与之后 solver/freeze 未变，在这些条件下，合法输入的数值结果/拒绝类型以及 artifact/上下文摘要应保持；运行时间字段本来就是实时观测，不能要求它们相同。原独立 ModelUpdate/来源/撤回/持久 owner 门没有进入本片。

## 4. 两个新测试的独立预期

原 `one_hot_fit_freezes_nonzero_readouts_and_cold_scores_only_actions` 的全部字节仍在。新增两个定义，均尚未运行：

### 最大直接 fitter 形状与真实旧预算

`one_hot_maximum_profile_matches_analytic_cold_model_and_legacy_budget` 使用真实原 `SharedEncoderOwnerV1`/IdentityEncoder 测试 helper 构造样本，不从冷 JSON 伪造 batch。

- 64 维、256 行、16 个动作；这是直接 fitter 的最大形状，而不是把 update 的 15 动作或 B 的 32 行总量误作全调用域。
- 256 行为 128 对平衡正负输入。变化坐标为 `v=(1,1/Q,8)`，另一个固定 feature 与 bias 为 `c=(1,1)`；其余坐标为零。包含最大幅度、一 tick、负数、零和跨坐标乘积。
- 负输入标动作 0，正输入标动作 15；中间动作 7 没有任何标签，但有原父 prior：固定 feature 权重 `1/2`、bias `1/4`，另一个永远为零的坐标有原 Q24 prior `floor(Q/7)`。value/uncertainty 也为非零冻结参数。
- 选择原合法 `λ=n=256`。除去共同 `n`，变化坐标的矩阵为 `I+vvᵀ`，两个有标签动作的 RHS 是 `±v/2`；固定 feature/bias 的矩阵为 `I+ccᵀ`，RHS 为 `c/2`。所以两个动作的解是 `±v/[2(1+||v||²)]` 与固定部分 `c/6`。
- 因 `||v||²=65+1/Q²`，第一个变化坐标与最大坐标的 Q24 ticks 由有理数 `Q³/(132Q²+2)` 和 `8Q³/(132Q²+2)` 的整数四舍五入得到；一 tick 坐标舍入为零。测试使用 i128 有理数预期，没有第二份 Gram/Cholesky 或新镜像算法作 oracle。
- 无标签动作的 prior 解为固定权重 `1/4`、bias `0`；从未出现的坐标保持原 prior。整份 expected head 独立重算 canonical digest，再与实际 fit artifact 冷解码后的完整 head 比较。
- 另经真实下一代 batch 做 heldout integer inference，比较 parent/candidate 的冻结 value、uncertainty、abstain；原预算恰好与少 1 两类门也实际调用 fitter。

### 零、最小 tick 与最大幅度

`one_hot_zero_tick_and_maximum_features_match_independent_rational_solution` 对 `a_tick∈{0,1,8Q}` 构造两行 `x=±a_tick/Q`、两个 one-hot 动作，使用 `λ=1`。真实解为

\[
w=\pm\frac{a}{1+2a^2},\quad b=\frac13.
\]

Q24 权重使用独立整数有理数

\[
\frac{a_{tick}Q^2}{Q^2+2a_{tick}^2}
\]

舍入得到，bias 是 `floor(Q/3)`（此处余数小于半 tick）。全部实际 cold head 与独立 expected head 深比较。`a=0` 是合法的同输入不同训练行，不宣称这类标签可分；它仅核对该正则化目标的真实解析解。

这两个测试避免复制新优化实现生成预期。它们不是所有浮点输入的穷举 bit 证明，也不是学习效果/训练速度实验。完整旧 package tests 仍须正常发现并执行，包括原 condition、分离 profile、source/moments、更新保持、journal/冷恢复用例。

## 5. 最小后续资格与风险

先由 root/独立 reviewer 读完整 9,685 B patch、两份原始/候选字节及上述推导。若发现静态错误，保留 V1 原件，新 revision 另存。评审完成才由唯一 runner 对精确组合源运行原 `just fmt`、`just test -p codex-hepta-neuron` 及适用原 fix/finalfmt 门；原 ignored/child 合同不得删改，不借旧包资格。此目录没有启动这些命令。

这次没有为 dtype、模型、teacher 或网络质量提供新证明。主成本稿的形成项差只是原预算式的静态差，不能称 9%/10.5% 实测性能，更不能用于奖励结算。当前完整逆诊断仍保留，Dual solve/低秩更新/不同 certificate profile 另属待审设计。
