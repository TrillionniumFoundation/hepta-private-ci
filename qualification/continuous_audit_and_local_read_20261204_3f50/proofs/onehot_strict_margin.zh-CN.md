# 把 one-hot 排序保证变成有界整数判据

状态：固定源码下的推导与实现规格。没有修改 Neuron，没有运行 Rust、模型或算术实验；没有取得新的训练资格。这份补充仅闭合前一份证明留下的整数宽度问题，不把数值证书变成权限或任务质量证明。

## 1. 所依赖的实际源码与前提

原 `cell_head.rs` 为 11,487 B，SHA256 `2d61547d8d36cbb19a4972435c2a2ca4e070f43cf4069d91c249c436a42b26fd`。实际求值成功才说明各 action logit 属于 `[-8Q,8Q]`，其中 `Q=2^24`；参数各自合法还不足以保证输出合法。

原 `cell_head_ridge_certificate.rs` 为 9,213 B，SHA256 `71e2529ed9f0e991fa3c8c780bed06e514c8b7aef907aacd1d1a571d6b5fde6a`。`CellHeadRidgeGapUpperBoundV1` 的两个字段为 private；构造的非负 bound 采用 canonical `mantissa * 2^binary_exponent`，零表示为 `(0,0)`，非零 mantissa 为奇数。现有 `is_at_most(mantissa, exponent)` 已实现精确二进制比较，内部先用 i64 比较最高有效位的指数，只有最高位阶相等时才移动较短 mantissa。

实际 `cell_head_dual_types.rs` 的 `validate` 把 `ridge_q24=L` 限制在 `1..=1_000_000*Q`。原 `CellHeadRidgeStatisticsV1::certify_affine_gap` 也采用相同系数范围。不能把未验证的任意 u64 系数代入以下宽度结论。

前一份完整 one-hot 证明为 7,956 B，SHA256 `06bd5e5c16fac007b0504c738c392690d98e1574af3c2ade8b1db5841e4e1f79`；独立审查为 8,286 B，SHA256 `a78565ae8eb44044d191347d2a763d58506f223eae6cbc2c53a45eede88c0be2`。它们已证明：对于同一 SUM-ridge 目标、同一真实量化候选的可信上界 `G`，实际 one-hot 输入下的候选唯一赢家 margin 若严格大于 `2*sqrt(G/lambda)`，则该动作与无约束实数最优点一致。这里 `lambda=L/Q`，bias 也正则化；其它执行、range、abstain 与授权检查仍须成立。

## 2. 两个乘法都在 u128 范围内

令 `M` 为实际成功求值后，唯一赢家与第二高 action logit 的正整数差。先用 i128 做相减，验证输出范围及 `M>0`，再转为 u128。由于两个 logit 各在 `[-8Q,8Q]`：

\[
1\le M\le16Q=2^{28},\qquad 1\le L\le10^6Q<2^{44}.
\]

因此

\[
A=L M^2\le 10^6\,2^{80}<2^{100}<2^{128}.
\]

按 `A=(u128(L)*u128(M))*u128(M)` 的顺序计算，第一次乘法小于 `2^72`，第二次小于 `2^100`。两次都不会溢出 u128。实现仍可以用 checked multiplication，并把任何违反已核前提的情况作为错误返回；不能饱和、截断或自动夹紧。

当 `M=0` 时并不存在唯一赢家。即使 `G=0`，也必须返回“没有取得该严格排序保证”，不能由零误差推导唯一动作。

## 3. 不需要构造可能溢出的右边

前一证明的等价条件为

\[
L M^2 >4Q^3G=2^{74}G
\quad\Longleftrightarrow\quad
G<A\,2^{-74}.
\]

因此不应把 `G` 的大 mantissa 乘 `2^74`，也不必计算浮点平方根。可直接调用原精确比较：`G.is_at_most(A, -74)`，再排除数学上相等的情况。

因为 `A>0`，令 `z=A.trailing_zeros()`，其 canonical 阈值是 `(A>>z, z-74)`。`A<2^100` 给出 `0<=z<=99`，故 `-74<=z-74<=25`，安全落在 i32 内。`G` 自身已经 canonical，所以精确相等当且仅当：

\[
G.\mathrm{mantissa}=A/2^z,
\qquad G.\mathrm{binary\_exponent}=z-74.
\]

最终的纯数值判据可以写为下列 Rust 风格规格。它不是已经编译或集成的项目函数：

```rust
// Preconditions checked outside or returned as ordinary validation errors:
// real one-hot input; successful original evaluator; unique action winner;
// 1 <= ridge_q24 <= 1_000_000 * (1_u64 << 24);
// 1 <= margin_ticks <= 1_u64 << 28;
// gap recomputed for this exact candidate and the same original objective.
let m = u128::from(margin_ticks);
let a = u128::from(ridge_q24)
    .checked_mul(m)
    .and_then(|v| v.checked_mul(m))
    .ok_or(NumericalError)?;
let zeros = a.trailing_zeros(); // a is strictly positive
let equal = gap.mantissa() == (a >> zeros)
    && gap.binary_exponent() == i32::try_from(zeros)? - 74;
let certified_strict_margin = gap.is_at_most(a, -74) && !equal;
```

这里可以直接复用原 `is_at_most`，不需增加比较器、任意精度整数依赖、循环除法或新的数值阈值表示。其等阶分支的移位差至多 127，且只移动较短的数，原有宽度证明继续适用；不是先把任意 i32 exponent 强转成移位量。

## 4. 等号与零的边界

`G=0` 且 `M>0` 时，`is_at_most` 返回 true；canonical 的 `G` mantissa 为零而 `A>>z` 非零，所以 equal 为 false，符合任意正 margin 均取得保证的数学结论。

`G=A*2^-74` 时，普通 `is_at_most` 会接受，但 `equal` 恰为 true，最终判据必须拒绝。等号只能证明参考动作差非负，可能出现平局。

将阈值改为 `(A-1)*2^-74` 虽然保守，却会无必要地丢弃原本成立的严格保证。例如 `A=2`、`G=3*2^-75` 严格小于 `2*2^-74`，却大于 `1*2^-74`。因此“减一以后用小于等于”并不与原条件等价。

任意非常大的或非常小的 `G` exponent 由原比较器的最高位阶检查处理。这里没有把 bound 转成 f64，也没有把非零但很小的值下溢为零。

## 5. 该判据没有增加的能力

这个规格消除了整数比较的溢出疑问，只需要常数个 u128 运算和原比较器。它没有消除生成真实可信证书的成本；原 statistics、完整量化候选 residual、completion verification、来源校验和权限读取仍然存在。

`CellHeadRidgeCertificateV1` 的外层字段可公开读取或由调用者构造，单独收到这样的结构不构成可信证书。应用本判据前仍要沿实际 parent-bound statistics 路径重算或验证完整候选与同一目标的 bound。排序一致也不等于教师正确、用户任务成功、输出摘要相同、跨数据集比较有效或可以领取 PoUW 奖励。

机器宽度推导无需占用训练资源。真正增加项目实现时，仍应在原模块中明确其数值用途，沿完整原测试门验证等号、零、极端 exponent 和非法输入；当前没有把这些待运行测试记录为 PASS。
