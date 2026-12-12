# 对 Q24 特征域、robust LP 与模型身份的独立复核

本复核使用现有真实 3,072 维 parent、LP/SLSQP candidate 和两个 child 文件，核对 `cell_head.rs` 的实际实现与 root 的推导/脚本。未重新调用 teacher、encoder、native CellHead 或优化器。源码及输入 hash 见本目录的 controls JSON。

## 1. 原生数值合同与逐行区间

原生参数、bias、feature 和最终输出均在 ±8Q 范围，Q=2^24；input width 最大 4096。每行先形成整数共同累加器 A=bQ+Σwx，再对 A/Q 向零截断。第 a 行在裁剪整数 cube 上的极值由权重符号选择每个坐标的端点，因此逐行 accumulator 上下界是精确的。向零截断单调，端点截断所得输出上下界亦为该行的精确范围。

对不同行独立取最坏值会损失相关性。因此 `lower(action)−upper(other)≥m` 是充分条件，最大 passing radius 只是这个规则的最大半径。相邻更大半径未通过不代表必有实际反例。所有输出行的原生 range、U 非负及 U≤threshold 都必须一起检查，不能只证明 argmax。

Guard 的完整 Circuit 保持依赖 parent router、candidate router 和共同选中的未修改 child 在同一 feature 域上的 winner 均满足条件。Target 只要求 candidate 和其新选择的 child；parent 原本选择其他分支，不能将两者当成相同。这里固定 encoder/generation、完整 head、路由 roster 与语义版本；不能推断原文字空间的相似性或未知 encoder 的稳定性。

数值溢出有独立上界：|A|≤(8+64d)Q²，在 d≤4096 下远小于 i128 上限。输出合法性仍要单独验证。

## 2. 发现并修复模型身份替换

原 envelope v1 调用的 `validate_head` 检查了 shape/type/range，但未重算 canonical head digest。若改一个合法权重并保留旧 `expected_head_digest`，仅比较自报字段和 native result 会把不同参数当作同一模型。重新对当前 JSON 文件算 SHA 也不能自动证明它就是之前实际执行的那份 artifact。

新增 `cell_head_identity.py` 重现实际 Rust canonical preimage：domain、带 u64 长度的 ASCII StableId、generation、encoder、维数、threshold、带 u64 长度的完整 i64BE weights/bias，然后 SHA256。Rust 来源是 3ffe commit 的 `codex-rs/hepta-neuron/src/cell_head.rs`，源码 SHA256 `1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7`。helper 本次 controls 版本 SHA256 `f884d851bb01a467684c9f3661fe15f13fcbf028d29eee9b077a5e5eb564d5d9`。

helper 严格拒绝 bool/float 代整数、非原生 ID、零/错误格式 digest、越界/错误 shape、未知 head 字段。JSON loader 有读入上限，拒绝重复键与 NaN/Infinity。对实际 LP 和 SLSQP 分别验证 parent/candidate/两个 child 后，每个 head 做了 12 个保留旧 claimed digest 的替换控制，共 96 个全部拒绝。真实未修改对象的 canonical digest 与先前 native 原件相同。

此修复强化 checker 的对象身份，不撤销先前已由实际来源 SHA 固定的两份 native 执行结果。它也不认证 source permission、observer 判断或模型效用。

## 3. robust LP 余量核对

设 feature 整数半径 r，对应实数半径 ρ=r/Q；mask 中 F 个 feature 坐标与可能的 bias 分开计数。每个被编辑参数实数增量满足 |δ_j|≤t。由于 bias 不随 x 改变，单行 masked perturbation 的最坏变化不超过 Fρt；两 action 行差的变化不超过 2Fρt。全 3,072 维原 parent 的变化分别用 ρ||w_a||₁ 和 ρ||w_a−w_b||₁，不能只算 mask 内旧权重。

nearest-even Q24 参数量化的每参数误差不超过 1/(2Q)。整域 feature 下单行最大误差为

Emax=(||φ(c)||₁+Fρ)/(2Q)，

其中 bias 的 φ 坐标为 1，但不计入 Fρ。pair 约束保留 2Emax，range/drift 保留 Emax；另保留的 2/Q 或 1/Q 截断余量是保守项。代码对 target/other 的中心线性方向、全维 parent variation 和 t 系数的符号正确。

这构成新 robust 多面体；旧 point LP 的目标值或 dual 证书不能直接证明此处最优。HiGHS 返回值仅是该数值问题的求解结果，最终仍需对量化后的整数参数检查，并以实际 native materialization 判定具体模型可执行。新半径条件不能被表述为原 point 合同的相同难度比较。

## 4. 整数 pair 与 drift 条件

对任意整数 A，令 T(A)=trunc₀(A/Q)，其余数满足 |A−QT(A)|≤Q−1。因此若整域的 action accumulator 差下界为 Dmin，实际整数 margin 至少为

ceil((Dmin−2(Q−1))/Q)。

若 candidate/parent 的某一行 accumulator 差最大绝对值为 M，则其整数 logit 漂移不超过

floor((M+2(Q−1))/Q)。

这两个公式跨零仍成立。取 A=Q−1、B=−Q+1 时，A−B≥Q 但两个 logits 都是零，说明直接用一个 Q 的 accumulator gap 不足。代码使用 joint pair bound 与独立行 interval bound 的较大者；二者都有效，取最大仍有效。range/U 继续按各行精确 interval 检查；原未编辑的 value/U rows 不因 action-only 改动而改变。

## 5. 独立有限控制

[review_q24_robust_controls.py](review_q24_robust_controls.py) 对不同正负倍数 Q、Q−1 余数及整除附近构造 529 对 accumulator，使用精确 Fraction 的独立 trunc/ceil/floor 对照上下界。它还枚举 174 个二维整数 feature 点，包含混合符号权重、不同中心以及 ±8Q 边界裁剪，逐点验证 interval、pair margin 下界和 candidate/parent drift 上界。

另外使用实际 15 guards+1 target 请求构造 point LP 和 r=0 robust LP，将系数向量分组为多重集合并比较右侧。两者均为 65 变量、268 约束，目标、参数 bounds、全部系数/重复次数相同；实际 RHS 浮点差最大为 0。测试合同显式保留 1e−14 容差，以免未来仅有减法结合顺序导致无意义的逐 bit 要求。此项验证 r=0 退化为原多面体，不证明 r=32 的数值最优，也没有运行第二个 solver。

这些有限控制与上述一般推导互相补充。它们不是对 3,072 维 cube 的穷举，不构成新任务测试，未提供 prompt 泛化、用户效用、竞争性训练速度或 source authorization 结论。
