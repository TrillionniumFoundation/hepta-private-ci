# 实际 fit53 的 85 维输入与 48 维隐藏层：完整 belief 保留在哪里

## 1. 需要据此修正的结论

**实际 fit53 的 85 维输入没有把 belief 缩成几项 READ 统计：它原样包含完整的 33 维 mass，并另带 9 项未来预测 bank。** 第 83 号输入坐标（以下均零起算）就是 `bank[7]`，即当前 checkpoint 对实际公开 schedule 下 deadline6 的正 endpoint 预测。[S1][S2]

进一步，预封存的纯参数检查给出了一个更强结果：实际第一层权重中的

\[
N=[W_{\rm mass},W_{\rm bank}]\in\mathbb Q^{48\times42}
\]

**具有精确列秩 42**。因此给定完整 43 维 public feature 向量，在理想实数运算和精确 tanh 下，第一层的 48 维隐藏向量对完整 mass 与 bank 是单射；不必假定 bank 是 mass 的线性函数，甚至不必假定 mass 恰好归一化。

所以，之前 12 个受控单次 READ law 的 rank-7 反例，**不能用来说明这个实际 85 维输入丢失 belief，也不能在上述条件下用来说明第一层 48 维表征必然丢失自身 belief。** 这两个接口不是同一件事。本轮保留原 READ 证书不变，并把其适用边界进一步明确。

同样不能反过来声称所有问题已经解决：checkpoint 自身的 belief 不自动等于独立 reference posterior；隐藏层单射不保证 binary64 不饱和、不保证后续四输出保留信息、不保证固定仿射 Q 头能表示所需策略，也不提供训练或任务信用。本轮完全没有运行一次模型 forward。

## 2. 固定来源和审查方法

使用 #8028 固定头 `57655b024867fc861f0d7d82a2d930265c5e69ee` 的原 `TRAINED_MODEL.json.gz` 与完整 `lib.rs`、`policy_reference.rs`、`policy.rs`。解压模型 SHA-256 为

`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`，384440 字节。

原 gzip 为 162370 字节，SHA-256 为 `f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd`。来源路径、SHA-256 和 Git blob SHA-1 见 [SOURCES.json](SOURCES.json)。[CONTRACT_AUDIT.json](CONTRACT_AUDIT.json)核对模型 metadata 与源码的 bank/target 字符串一致，并核对实际矩阵形状。

在任何秩矩阵、modular pivot 或奇异值计算前，封存 [PROTOCOL.md](PROTOCOL.md) 与 [FROZEN.json](FROZEN.json)。协议 SHA-256 为 `cc30dc1373698b702e3c77ca1b6162c35788767c82d374ba444172111214bfca`。本轮不构造新观察接口、不枚举新场景、不读取 blind，不进行 policy/owner、训练或参数修改。

## 3. 85 维输入的完整组成

源码顺序明确为

```text
input = public_features (43) + mass (33) + bank (9)
hidden = tanh(W1 * input + b1)       # 48 维
out = W2 * hidden + b2              # 4 维
```

这只是原代码结构说明，没有执行它。`head_dimensions=[85,48,4]`，W1 为 48×85，W2 为 4×48；没有在这三块输入之间加入降维层。逐项机器可读表见 [INPUT_LAYOUT.json](INPUT_LAYOUT.json)，共 85 项。[S1][S2]

### 3.1 Public block：索引 0–42

| 输入索引 | 原源码值 | 信息性质 |
|---|---|---|
| 0 | tick / 6 | 当前边界 |
| 1 | budget / 3 | 剩余 READ 预算 |
| 2 | elapsed / 9 | 已经过的物理时间 |
| 3 | charges | 已实际发生的费用 |
| 4 | broken 的 0/1 值 | 当前设备故障状态 |
| 5 | pending 是否存在的 0/1 值 | 请求是否在途 |
| 6 | 若 pending 存在则 (due_tick−tick)/2，否则 0 | 剩余等待边界 |
| 7 | last_symbol；初始 0，成功后为 −1 或 +1 | 最近成功 decoded symbol 摘要 |
| 8 | last_reliability；初始 .5 | 最近成功到期 tick 的可靠度 |
| 9 | latency_price | 公开成本 |
| 10 | repair_price | 公开成本 |
| 11 | failure_probability | 公开失败概率 |
| 12–15 | duration[0]/2、reliability[0]、read_price[0]、read_delay[0]/2 | 第 1 个公开边界 |
| 16–19 | duration[1]/2、reliability[1]、read_price[1]、read_delay[1]/2 | 第 2 个公开边界 |
| 20–23 | duration[2]/2、reliability[2]、read_price[2]、read_delay[2]/2 | 第 3 个公开边界 |
| 24–27 | duration[3]/2、reliability[3]、read_price[3]、read_delay[3]/2 | 第 4 个公开边界 |
| 28–31 | duration[4]/2、reliability[4]、read_price[4]、read_delay[4]/2 | 第 5 个公开边界 |
| 32–35 | duration[5]/2、reliability[5]、read_price[5]、read_delay[5]/2 | 第 6 个公开边界 |
| 36–41 | drive[0] 至 drive[5] | 完整六步公开 drive |
| 42 | prior_distance | 原始先验间距 |

这些除法是固定缩放，不是 clipping。当前 public feature 向量包含状态摘要，**不仅仅是六步公开 schedule**。后文隐藏层单射条件中的“给定 public”必须理解为给定全部这 43 项；只固定 schedule，而允许 tick、budget、charges、pending 等变化，不足以直接套用该证书。

### 3.2 Mass block：索引 43–75

`input.extend(&mass)` 原样保留全部 33 个 F64 mass 分量：

| 输入索引 | mass 索引 | 状态 |
|---|---|---|
| 43–73 | 0–30 | 31 个活动节点，坐标依次为 −15/16、−14/16、…、0、…、15/16 |
| 74 | 31 | lower refractory，坐标 −1 |
| 75 | 32 | upper refractory，坐标 +1 |

坐标零为 mass[15]、总输入第 58 项；`coordinate > 0` 的标签规则把它归入非正类。没有只保留均值、正质量、两价格或单个 safety margin，也没有丢掉两个 refractory 质量。[S1]

mass 的计算从 ±prior_distance 最近活动节点各 .5 的初始质量开始，逐 tick 使用**当前 checkpoint 自身的 raw 转移表**传播；若该 tick 有成功观察，则逐状态乘发射似然再归一化。它使用全部成功观察的 `(observation_tick, observation)` 序列，而非只用最近 symbol。source_tick 不进入 latent filtering；这是 current-at-due 合同下的选择，不等同于截掉了此前成功观察。

失败不向 mass 添一个状态相关似然，因为合同规定 failure 概率与隐状态独立；失败会更新 broken/public 状态。每次成功更新时归一化；无观察的 raw-table 传播不额外执行精确归一化。源码只验证最终 mass 和与 1 相差小于 1e−8。因此不能把每个原生 F64 mass 都当作严格属于有理 simplex；本轮增加 42 列测试就是为了避免这个不必要假设。

### 3.3 Bank block：索引 76–84

令当前 tick 为 t，h1=min(t+1,6)、h2=min(t+2,6)。每个预测均假定未来不再收到新观察，使用实际 schedule 中后续每个 drive 和 duration，并采用当前 checkpoint 的表：

| 输入索引 | bank 索引 | horizon | 目标 |
|---:|---:|---|---|
| 76 | 0 | h1 | coordinate > −.5 |
| 77 | 1 | h1 | coordinate > 0 |
| 78 | 2 | h1 | coordinate > +.5 |
| 79 | 3 | h2 | coordinate > −.5 |
| 80 | 4 | h2 | coordinate > 0 |
| 81 | 5 | h2 | coordinate > +.5 |
| 82 | 6 | deadline tick 6 | coordinate > −.5 |
| 83 | 7 | deadline tick 6 | coordinate > 0 |
| 84 | 8 | deadline tick 6 | coordinate > +.5 |

所有阈值都是 strict `>`；阈值等号上的坐标不计入。horizon 在 tick 6 截止；例如 tick 5 时三组 horizon 都为 6，出现重复预测，不能把 9 项当作始终独立的 9 个动态自由度。这里的 rank(W_bank)=9 是**参数列的秩**，不是实际 bank 统计在数据上的秩。[S1][S2]

给定 t 和 schedule，理想算术下每个 bank 是 mass 的线性功能：

\[
b_{h,\theta}=m^T\left(P_tP_{t+1}\cdots P_{h-1}\right)s_\theta,
\qquad (s_\theta)_i=\mathbf1\{x_i>\theta\}.
\]

但 bank 的生成路径使用 raw F64 表和原生浮点 reduction；这个代数式不宣称其每个 bit 与某个重新排序的 dot 完全一致。实际代码直接报告 `analytic_endpoint_belief=bank[7]`。同模型 `teacher_posterior` 用另一种 contiguous reduction，可能有舍入差异；不能把浮点输出的数学等价错误提升成逐字一致。

## 4. 非线性、截断和 history 的边界

| 环节 | 源码行为 | 本轮能说明的范围 |
|---|---|---|
| history→mass | 逐步传播、乘观察似然、除以总质量 | 对 history 非线性；完整成功观察参与过滤 |
| mass→bank | 给定 schedule 的未来传播与 strict-threshold 求和 | 理想算术下对 mass 线性；没有新观察 Bayes 更新 |
| public summary | 保留当前 tick/预算/费用/故障/pending/最近成功摘要 | 不逐项输出整个 history 或 pending source_tick |
| horizon | 用 min(t+1,6)、min(t+2,6) | 时间截到任务终点；bank 可能重复 |
| first hidden | tanh(W1 input+b1) | 理想 tanh 单射；F64 可饱和 |
| belief output | sigmoid(out[3])，sigmoid 内部 clamp 到 [−700,700] | 非线性及数值保护发生在输出侧，不是输入 mass 截断 |
| other outputs | out[0:3] 对应 WAIT/READ/REPAIR 分数 | 当前是仿射隐藏读出 |

最终六动作分数为 `[0, out[0], out[1], out[2], 1−2sigmoid(out[3]), 2sigmoid(out[3])−1]`。deadline endpoint 虽然已经作为第 83 项输入提供，`learned_belief` 仍由隐藏层和独立第四输出计算；代码并没有强制它等于 bank[7]。[S1]

完整 mass 是同一 checkpoint 模型下未来 latent 状态的过滤摘要；这不表示它能唯一重建历史文本。对于独立 reference 下的目标，是否需要历史中的额外信息是另一个问题，见下一节。

## 5. 从实际 85 维能否恢复之前的 18 个目标？

**对输入实际保存的同一个 mass 向量：可以，且不需要数值 rank 实验。** 令 S 为选择第 43–75 项的 33×85 矩阵，则 S input=m。任意已知固定行 r 都满足

\[
r^Tm=r^T S\,input.
\]

把此前 18 个 r 堆成 R 后，全部目标一次写为 R S input。这个身份成立不依赖 bank 是否重复、是不是只含 9 项，也不依赖 public 是否固定。它直接由真实输入中的单位块证明。

但是需要区分不同目标的 belief 参数：

| 目标表述 | 本轮结论 |
|---|---|
| checkpoint 自身模型下、给定其 mass 的未来线性预测 | 完整 mass 保留，已知算子时可唯一计算；实际 schedule 的 deadline 正目标更已在第 83 项 |
| 将此前固定 reference 的 18 个 r 作用于当前 checkpoint mass，即 \(r_{ref}^Tm_{model}\) | 可以按同一选择矩阵计算；这是 plug-in 值 |
| reference 对实际同一观察历史的目标，即 \(r_{ref}^Tm_{ref}(history)\) | **不能仅凭保存了 m_model 就自动推出可以恢复** |

最后一行的区别由实际 reference evaluator 明确要求：policy 保持各自 raw-table encoder，独立 environment 计算 reference posterior，**不把 reference posterior 喂给任一网络**。`policy.rs` 也分别计算 `before.bank[7]` 与 environment endpoint。[S3][S4]

若模型和过滤合同与 reference 完全一致，或另证给定公开状态下 m_model 足以重建 m_ref，则可进一步得出 reference 目标可恢复。目前这项只读审计没有证明这些前提，也没有枚举实际 TRAIN 可达 histories。它排除的是“输入把自身 33 维 mass 压没了”的解释；模型失配和外部校准问题仍需独立证据。

原 A 证书中的 p+、p−是不同的 33 维信念，只是 A p 相同。假设把它们作为完整 mass 输入，这两个 85 维向量必然不同；因此不能把“相同 A”改写成“相同实际 85 输入”。这项逻辑区分不需要运行网络。

## 6. 第一层 48 维是否还会把 mass 丢掉？精确参数证书

按照真实列排布，定义

\[
W_m=W_1[:,43:76],\quad W_b=W_1[:,76:85],\quad
D=\begin{bmatrix}I_{32}\\-\mathbf1^T\end{bmatrix}.
\]

在查看秩之前固定检查两项：

\[
C=[W_mD,W_b]\in\mathbb Q^{48\times41},\qquad
N=[W_m,W_b]\in\mathbb Q^{48\times42}.
\]

C 的列满秩是 simplex belief 情形的充分条件。N 的列满秩更强，允许任意 33 维 mass，适配原生 raw-table 数值不一定恰好和为 1 的合同。

原始 binary64 权重逐项转为精确 dyadic rational。C 的差先在精确有理数中形成，不先做一次 F64 减法。使用唯一预定 prime \(p=2^{31}-1=2147483647\)，每个二幂分母在该域中可逆。模 p 的非零 pivot minor 说明原有理 minor 非零，因此给出真正的列满秩证书。没有扫描不同 prime 寻找成功值。

| 矩阵 | 形状 | 模 p 秩 | 归档 pivot minor 的模行列式 | 有理列满秩 |
|---|---|---:|---:|---|
| C | 48×41 | 41 | 591360904 | 已证 |
| N | 48×42 | 42 | 1661573229 | 已证 |
| W_bank | 48×9 | 9 | 1754410484 | 已证 |

完整行/列 pivot、有限域子式、逆和 determinant 见 [RANK_CERTIFICATES.json](RANK_CERTIFICATES.json)。Producer 做 Lucas–Lehmer 检查；独立 checker 不导入 producer，仅用标准库，对 p 试除至整数平方根 46340，直接验证质数，然后从原 gzip 的 `as_integer_ratio()` 重建有限域矩阵，检查子式乘其逆恰为单位阵，并另行重算 determinant。全部通过，详见 [RANK_VERIFICATION.json](RANK_VERIFICATION.json)。

**有限域中的逆只是满秩证据，不是可直接用作实数神经解码器的权重。** 实数恢复需要在相应有理/实数域取左逆，本轮没有执行隐藏解码或模型 forward。

### 单射性证明

固定完整 public feature 向量 c，令 \(a(c)=W_{public}c+b_1\)。则第一层为

\[
h=\tanh\left(a(c)+N\begin{bmatrix}m\\b\end{bmatrix}\right).
\]

若同一 c 下两组 (m,b) 给出相同理想实数 h，由 tanh 的逐坐标严格单调性，二者 preactivation 相同。于是

\[
N\begin{bmatrix}m_1-m_2\\b_1-b_2\end{bmatrix}=0.
\]

N 列满秩推出 m1=m2 且 b1=b2。证明甚至不要求 bank 是 mass 的函数，因此也不需要枚举 schedule 或证明 bank 各行独立。先前只针对 simplex 的 C 条件同时成立，但更强 N 证书已经覆盖它所需的结论。

理想域中可写出一个存在性的恢复公式：若 L 是 N 的实数左逆，则

\[
\begin{bmatrix}m\\b\end{bmatrix}
=L\big[\operatorname{atanh}(h)-a(c)\big].
\]

这说明信息保留，并不说明当前四输出的仿射头已经实现了这个非线性逆。

## 7. 条件数与没有得到的保证

本轮另外报告浮点 SVD，**只作数值诊断，不作秩证书**：

| 矩阵 | 最大奇异值 | 最小奇异值 | 2 范数条件数 |
|---|---:|---:|---:|
| C | 8.0223282542 | 0.03868618717 | 207.3693181 |
| N | 3.9981628670 | 0.03360620214 | 118.9709819 |
| W_bank | 2.6213697623 | 0.32455479550 | 8.0768172 |

C 的精确元素转 F64 的最大舍入为约 1.11e−16；N 和 W_bank 本来就是原 F64 元素，没有这项额外差分舍入。[RANK_RESULTS.json](RANK_RESULTS.json)保留全部奇异值。

这些有限的矩阵条件数不控制完整逆的条件数，因为 atanh 导数为 \(1/(1-h_i^2)\)，在 h_i 接近 ±1 时可任意大。实际 F64 tanh 还可能直接饱和为 ±1，不同实数 preactivation 经舍入可能碰撞。本轮没有计算任何真实 hidden activation，因而没有给出饱和率或有限精度可恢复性的结论。

另有四个明确限制：

- 单射只条件于完整 43 维 public feature 向量；不是跨不同公开状态或全部 85 维的单射。若只知道 schedule，不知道当前 public 摘要，不能直接使用上式消去 a(c)。
- 结论到 W1 后的这一个 48 维 tanh 层为止。后面的 W2 四输出及 sigmoid/clamp 不在信息保留证明内。
- 实际权重固定。证书不自动覆盖之后任意更新过的 W1，也不是所有同宽架构的定理。
- 单射允许一般非线性解码，不保证固定 affine Q 头能表示所需动作分界。这与此前固定 Q 类的表达性证书并不矛盾。

## 8. 对当前 blocker 的更新

**当前证据不支持把实际 fit53 的问题归因为“85 输入没有完整 belief”或“48 隐藏维度必然压掉 belief”。** 第一项由代码合同直接排除；第二项在固定 public、当前参数、理想实数算术范围内由精确证书排除。

应保留并分别研究的，是 checkpoint 物理/过滤 law 与独立环境的失配，public 变化时的信息混合，实际激活的有限精度与条件数，现有输出头对目标的表达能力，以及如何获得外部任务信用。这里没有把这些未检验事项说成已经发生的故障。特别是，完整保存了自身 belief 不等于它是正确 belief；保存了输入中的 endpoint 预测，也不等于该预测已校准到外部 reference。

原 READ 研究仍说明一种较贫乏观察接口可能不足以提供未来信用，但它的作用现在更加明确：是对观察契约的局部数学反例，不是对这个实际 encoder 的失败证明。已有有限 TRAIN 安全 Q 编辑正例、固定 Q 表达性证书及物理干预结果，应继续按各自 scope 判断。

本轮没有由单射性推导免 BP、全网可训练性、优化收敛速度、策略最优、规模优势或全模态性能。得到的是一个针对真实参数快照、足以排除某项错误机制解释的强判据。

## 9. 复现与审查范围

新程序 `rank_audit.py` 140 行，`verify_rank.py` 84 行，合计 224 行，均无 `from __future__`。Producer 约 0.081 秒，标准库独立 checker 约 0.067 秒。这个时间仅为矩阵证书成本，不与任何训练流程比较。两程序的模型 forward、训练、owner、新观察和 blind 调用均为零。

在新复制的目录中可复算：

```bash
python rank_audit.py
python verify_rank.py
```

Producer 需要 NumPy 计算诊断性 SVD；独立 verifier 只需 Python 标准库。脚本从原 gzip 重载模型并校验协议和来源 SHA，不需要下载新数据。原有 READ、reset、transient 和 phase 实验均未修改。

另有并行审稿只读核对了“有限域非零 minor→有理满秩→固定 public 下理想 tanh 单射”的逻辑及范围，未把这项审稿称作第三次独立数值执行。

## 固定来源

[S1] [#8028 固定头 lib.rs：public_features、mass、future、encode_prediction、sigmoid 和输出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/reader-stage/src/mcp/weight_semantic/lib.rs)。完整副本 `source/lib.rs`。

[S2] [#8028 固定头原模型输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/inputs/TRAINED_MODEL.json.gz)。原 gzip 字节副本、解压 SHA 与矩阵证书均在本档。

[S3] [#8028 固定头 reference adapter：独立环境 posterior 不供给 policy](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/reader-stage/src/mcp/weight_semantic/policy_reference.rs)。完整副本 `source/policy_reference.rs`。

[S4] [#8028 固定头 policy evaluator：policy features 与 environment endpoint 分开计算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/reader-stage/src/mcp/weight_semantic/policy.rs)。完整副本 `source/policy.rs`。
