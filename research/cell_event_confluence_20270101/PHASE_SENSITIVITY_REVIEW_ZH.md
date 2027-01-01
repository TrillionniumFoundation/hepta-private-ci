# Phase 17 F32：单步 TV 收缩的合法域复核

日期：2027-01-01。固定源码：`c163eab353dd98356bfe4a7c7d5dd99355f91943`。本文只增加证明与证据，没有修改或重新测试 Rust/HIA 源码。

## 1. 结论与反驳范围

**不能对当前全部合法 Phase 模型、合法可达后验及共同下一观测，声称存在统一的单步 TV 收缩常数 `q<1`。** 一个速率为 1、传感器准确率分别为 `3/4`、`7/8` 的合法模型已经存在严格扩张：两个从均匀初态实际可达的后验，其距离为 `1/8`；共同经过 `1 微秒`传播和同一个观测后，距离约为 `0.1999996133`，增益约 `1.5999969067`。

这反驳的是**全合法域、每一步、TV 距离、相同未来输入下的统一严格收缩**。它不反驳长时滤波遗忘、多步收缩、观测相关局部稳定性或其他度量的收缩，也不意味着 Hepta 架构失败。那些结论需要另定合同、另行证明；本文没有为它们签发资格。

不能用“合法模型允许零似然或速率任意趋零”解释这项失败：实际 Rust/完整 HIA 的参数域禁止零似然，并给速率设了正下界。真正原因是：**一次条件化观测可以放大先验差异，且合法的极短正传播不足以抵消这种放大。**

## 2. 实际参数、时钟与状态合同

| 项目 | Rust owner 的实际规定 | 对证明的影响 |
| --- | --- | --- |
| 速率 | `rate_bits` 解为有限 F32，范围为 `[F32(1e-6), F32(1e6)]` | 不是任意正实数域；下界确为 `8796093/8796093022208 ≈ 9.999999974752427e-7` |
| 观测权重 | 每项在 `[ε,1−ε]`，`ε=2^-24`；正负精确互补，0/1 相位同组、2/3 相位同组并对称 | 零似然不合法；“没有观测”表示不乘因子，而不是乘零 |
| 相邻时间 | 有前态时，整数微秒差在 `[1,max_gap_micros]`；上限不超过 `2^53−1` | 必须使用严格正的合法后继时间步作 owner 反例 |
| 首事件 | 无前态时固定从均匀分布开始，elapsed 为零 | 不能在 Rust 首事件中任意注入两个不同先验 |
| 状态 | 有限、非负、和与 1 相差不超过 `1e-12`；另核对 config、scope、世代和 checkpoint 摘要 | 数值检查允许正零，但 checkpoint 构造私有；不能把任意向量声称为已授权可达状态 |
| 预测读出 | horizon 可以为零；forecast 不推进保存的 posterior | 长 forecast 的混合不能证明保存状态已经收缩 |

依据分别是 `phase_belief_cell.rs:68–96`、`:228–245`、`:278–309`、`:339–376`。[S1]

完整 HIA 17 F32 数值入口使用相同的速率与观测权重边界，但其独立 ABI 允许 `elapsed_micros=0` 和合法输入先验；这比 Rust 后继事件合同宽，不能混为一谈。更通用的 Python `Model` 还允许 1–16 个传感器、任意正有限 F32 速率和非负浮点时间，也不能拿它的宽域替换 Rust 的实际域。[S3]、[S4]

选中两路观测时，联合似然满足

\[
\epsilon^2\le g_j\le(1-\epsilon)^2,
\qquad
\frac{\max_jg_j}{\min_jg_j}\le(2^{24}-1)^2
=281474943156225.
\]

这是有限但很大的比值。正性本身并不使 Bayes 更新在 TV 中成为收缩。两路极端同向观测从均匀初态产生的较小相位概率为

\[
\frac{\epsilon^2}{2((1-\epsilon)^2+\epsilon^2)}>0,
\]

约为 `2^-49`，说明后验可以高度集中；已有极端 emission 测试也明确检查了正且低于 Q24 分辨率的概率。[S2] 本文反例的最小先验分量却为 `1/16`，**不依赖后验退化、零概率或舍入死区**。

## 3. 单模型、可达状态的精确反例

固定以下合法数值模型：rate 为精确 F32 `1.0`，`max_gap_micros=1`，`forecast_horizon_micros=0`。两个传感器的四相位 likelihood 表明确为：

| 传感器与观测 | phase 0 | phase 1 | phase 2 | phase 3 |
| --- | ---: | ---: | ---: | ---: |
| sensor 1，负 | 1/4 | 1/4 | 3/4 | 3/4 |
| sensor 1，正 | 3/4 | 3/4 | 1/4 | 1/4 |
| sensor 2，负 | 1/8 | 1/8 | 7/8 | 7/8 |
| sensor 2，正 | 7/8 | 7/8 | 1/8 | 1/8 |

所有权重都能精确表示为 F32，满足上下界、组内相等、对称和精确互补。完整 17-word 数值配置已保存在结果 JSON 的 `model` 字段，不依赖默认 fixture 的另一组权重。[R1]

两条分别合法的历史都从均匀初态开始，首事件 `sequence=1`、`monotonic_micros=1`：左边仅观察 sensor 1 负，右边仅观察 sensor 2 负。这里按实际 kernel 的首事件规则取 elapsed=0，不能把绝对时刻 1 误当成额外传播；均匀分布本身也是此循环传播的平稳分布。以 `Q=2^24` 表示 drive，分别为 `[-Q,0,0,0]` 与 `[0,-Q,0,0]`。生成的完整后验是

\[
p=(1/8,1/8,3/8,3/8),\qquad
r=(1/16,1/16,7/16,7/16),
\]

且 `TV(p,r)=1/8`。这两次首事件的乘法、求和、除法结果都是精确 binary64；无需构造或导入私有 checkpoint。它们可以解释为两个同模型 owner，或同一合法历史的两个反事实分支；不要求将两条历史同时写入同一个 scope。

共同下一事件使用 `sequence=2`、`monotonic_micros=2`、drive `[Q,0,0,0]`，即经过 **1 微秒**后仅观察 sensor 1 正。因此共同因子确为

\[
g=(3/4,3/4,1/4,1/4).
\]

这个符号方向很重要，不能换成负观测的向量。先把传播置为恒等作为精确比较点，记 `B_g(x)=xg/(xg·1)`，则

\[
B_g(p)=(1/4,1/4,1/4,1/4),\qquad
B_g(r)=(3/20,3/20,7/20,7/20),
\]

所以 `TV(B_g(p),B_g(r))=1/5`。下面加入实际合法的正传播，证明扩张仍然存在，而不是借用零 elapsed 的 ABI 宽域。

### 正时间步的精确界

此时 `a=rate×elapsed_seconds=1/1,000,000≤1/2`，源码进入无 squaring 的 Taylor32 分支。实数语义的循环转移权重为

\[
w_k=\frac{\sum_{0\le n\le32,\,n\bmod4=k}a^n/n!}
{S},\qquad S=\sum_{n=0}^{32}a^n/n!.
\]

因为 `S≤Σ(n≥0)a^n=1/(1−a)` 且 `w0≥1/S`，有 `1−w0≤a`。该矩阵是按 `w` 混合的四个循环位移，故对任意概率向量 `x`，

\[
\operatorname{TV}(xP_a,x)\le1-w_0\le a.
\]

本观测 `max g/min g=3`。由下一节证明的 Bayes Lipschitz 界和三角不等式，

\[
\begin{aligned}
\operatorname{TV}(B_g(pP_a),B_g(rP_a))
&\ge\operatorname{TV}(B_g(p),B_g(r))-3a-3a\\
&\ge\frac15-\frac6{1000000}
=\frac{99997}{500000}
=0.199994
>\frac18.
\end{aligned}
\]

这是实际合法参数和可达先验上的严格反例。精确 Fraction 计算同一 Taylor32 映射得到 `TV≈0.19999961333365424`、增益 `≈1.5999969066692339`；完整分数保留在结果原件中。[R1]

### binary64 参考的范围

小脚本另用 Fraction 对每次加、乘、除执行显式 round-to-nearest、ties-to-even，按当前源代码顺序转写上述固定分支。正时间步所得输出的精确半 L1 距离为

\[
\frac{1801436368167377}{9007199254740992}>\frac18.
\]

由于保存的 binary64 向量允许微小总质量误差，脚本还将其按精确实数重新归一化后计算 TV，结果仍严格大于 `1/8`。零 elapsed 的第二个参考仅验证完整 HIA ABI 中允许的比较点，没有被用作 Rust 后继可达性证明。

**这是一份源顺序的舍入参考，不是本轮新增的 Rust 或 HIA 二进制执行，也不是编译器全输入等价证明。** 本轮只运行一个固定模型、一对可达先验；没有参数扫描、重新训练或重复已有测试。

## 4. 可以成立的单细胞充分条件

对固定 row-stochastic 传播矩阵 `P`，定义 Dobrushin 系数

\[
\tau(P)=\frac12\max_{i,k}\sum_j|P_{ij}-P_{kj}|.
\]

任意 `p−r` 可写为 `TV(p,r)` 乘两个概率分布之差；传播后是矩阵行的两个凸组合，故

\[
\operatorname{TV}(pP,rP)\le\tau(P)\operatorname{TV}(p,r).
\]

若共同似然满足 `0<m≤g_j≤M`，则

\[
\operatorname{TV}(B_g(\mu),B_g(\nu))
\le\frac M m\operatorname{TV}(\mu,\nu).
\]

证明可直接用 TV 的测试函数形式：取 `0≤f≤1`，令 `c=B_g(ν)f`。两后验的函数差为 `(μ−ν)[g(f−c)]/μ(g)`；分子的函数振幅不超过 `M`，分母至少为 `m`，遂得该界。这里不需要额外的系数 2。

因此当前单细胞、相同模型和共同下一观测下，充分条件是

\[
\kappa(P,g)=\tau(P)\frac{\max g}{\min g}\le q_*<1.
\]

`κ≥1` 本身只说明这个充分界没有签发收缩，不能单凭它宣布实际扩张；第 3 节另外给出了真正扩张的状态对。由于 Phase 的观测只区分正负相位组，`max g/min g` 可直接由两个联合组似然计算，无需总是使用约 `2.8×10^14` 的最坏域界。

合法正时间步在实数传播语义中使矩阵严格为正。速率和微秒间隔都有正下界，因此不能说“仅传播也绝无统一严格界”：一个保守的证明可取 `a_min=F32(1e-6)/10^6`；缩放后的 Taylor 参数至少为 `a_min`、最多为 `1/2`，每个 residue 都含 `n=0,1,2,3` 中的一项，归一化和不超过 2，于是每个权重至少为 `a_min^3/12`。循环卷积不会降低这个共同下界，均匀 cutoff 也满足它，故实数传播有 `τ≤1−a_min^3/3<1`。这个界极弱，并不能抵消允许的观测放大；也不能直接作为 binary64 的可用收缩余量。

几个需要分别处理的情况：

- 无观测，或两路观测使联合似然对全部相位相同，则似然比为 1；可以研究传播本身的合同。
- 已冻结模型、时距区间和观测集合，可逐项证明 `τ` 与似然比的上界，再决定是否有统一 `q_*`。
- 当前实现的 `a≥40` 分支直接返回均匀先验，其相同下一观测映射与旧状态无关；这是该固定数值 profile 的分支性质，不是一般连续过程在有限时间精确混合的结论。[S1]
- 某些单步允许扩张，多步组合仍可能稳定；需要对合法事件窗口建立组合增益或其他证明，不能事后挑一段观察序列就声称全域稳定。

## 5. 进入网络稳定性合同前还缺什么

上述 `κ` 仅约束**一个细胞、固定传播、共同输入**。它没有给出邻居状态改变时的输入敏感度，没有处理候选模型切换、来源缺失、离散控制分支、重复计证或迟到重放，也没有证明七族网络的整体收缩。

下一步应让证书明确绑定：模型/后端摘要、rate/emission bits、相邻时间域、允许的观测组合、概率与证据域、传播公式及 cutoff、`τ` 的可证明上界、联合似然比上界，以及 binary64 误差残差。证明不足时返回未认证，不填入研究示例中的 `q=0.5`。

既有遗漏证据 TV guard 检查给定似然范围与误差预算之间的整数关系，不计算此处的传播系数或网络增益。它的机器码验证保持有效，但不能替代实际 Phase 响应常数的证明。

若将各细胞连成网络，需要另证跨细胞输入增益，建立非负增益矩阵 `G`，并在明确范数下证明某个正权重向量 `w` 满足

\[
\max_i\frac{\sum_jG_{ij}w_j}{w_i}\le q<1.
\]

还要保留延迟、公平更新、模式切换及数值误差的合同。单细胞 `κ<1` 不能替代这条网络条件；精确记忆的非衰减状态也不应被无证据塞入严格收缩块。

本反例支持的下一研究方向是观测相关局部增益、合法窗口上的多步滤波稳定性，以及包括 Hilbert/projective metric 在内的其他度量。这里只列研究合同，没有宣称它们已经在 Phase owner 或网络中证明、实现或验收。

## 6. 证据、源身份与复现

复现固定反例：

```sh
python research/cell_event_confluence_20270101/phase_sensitivity_reference.py
```

本轮 exit 0。输出 [PHASE_SENSITIVITY_REFERENCE.json][R1]，代码 [phase_sensitivity_reference.py][R2]；固定源码字节通过 `git show` 读取并逐项核对 Git blob，见 [PHASE_SENSITIVITY_SOURCE.json][R3]。预览副本比 Git 原件多一个末尾空行，本文身份依据 Git 原件，代码行号与语义不受该空行影响。

| 固定源文件 | Git blob | 核对内容 |
| --- | --- | --- |
| `phase_belief_cell.rs` | `bc3725afb1c61390913a7df9aafb7b0d2d975569` | 实际 17 F32、时钟、状态、Taylor32 与 cutoff |
| `phase_belief_cell_tests.rs` | `3e5a00814e620a1d9f31a6ca6a42da5ba2797fe1` | 已有极端 emission 合法性与完整概率保持 |
| `model.py` | `1359527c40dabc4d2aab06b4dd2d1ff5e726154f` | 通用研究模型域与 Rust 域的区别 |
| `native_full_codegen.py` | `690494ddcb379f614e7a591d67be7bc2dd18e6a9` | 完整 HIA 入口的权重、prior、观测与 elapsed 守卫 |

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/phase_belief_cell.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/codex-rs/hepta-neuron/src/phase_belief_cell_tests.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/tools/hcsn/phase_type_stem_20270101/model.py
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/tools/hcsn/phase_type_stem_20270101/native_full_codegen.py
[R1]: PHASE_SENSITIVITY_REFERENCE.json
[R2]: phase_sensitivity_reference.py
[R3]: PHASE_SENSITIVITY_SOURCE.json
