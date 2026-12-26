# shared TI 实际结果的共同输入关联补证

## 结论与范围

固定 actual ref `54d62c5ea30401c4866f2b94a6f96ed4f5685018` 下，两条已曝光训练 context 为 P[0]/ID1059/label0 与 P[1]/ID205/label2。第 3、4、5 列的真实数学 moment 在这两条输入上逐点相等，故任何同一 μ 下的 moment 差为 0、moment ratio 为 1、CE gain 为 0。这来自逐 atom 相同概率和相同 reward 参数，**不是**重叠区间，也不是仅均值 reward 相同。

这是对原 `unresolved` 的独立补证；不改原 RESULT、COMPARISON_SUMMARY 或比较器。第 3 列因此通过本两点的四项非增门，但没有严格 NDU 增益；第 5 列仍因 pixel 严格变差而不通过。所有结论仍限已保存的 exact-dyadic / linear-MAC reward profile；不补全装载、驻留、非线性运算、采样、decoder 或交付费用。

## 1. 实际源码与数据接合

完整读取 ROOT_REVIEW（5,010 B）与 COMPARISON_SUMMARY（13,365 B），按 OUTPUT_TRANSPORT 重组 STUDY 五个原字节分片，得到 2,297,708 B / SHA256 `3c06c5eee9a548eea1db38c5e50125b08404c9e894ae89e21b740c5415cdc1a8`。语义检查范围是两组固定 catalog/构造接合、40 条 alternative score、18 个列分数与比较，未冒称独立重审完整宿主执行链。

v2 MATERIALIZATION_MAP 将四个数学/生成核心绑定到原 v1 同字节文件。特别：

- `shared_ti_state.py::suffix_choice`（68–71）：仅用已生成 token j 的 `j<5 / j>=5` 分区；不接 target、label 或 ID。
- `shared_ti_catalog.py::original_mean / compare_probe / build_catalog`：原 mean600 的完整 Q52 节点、概率质量和非 TI 图像沿用；每 context 的 10×10 个 TI 缓存/原控制图像逐字接合。所选 refiner 使用同一真实 mean 前缀的 context/base logits，不使用另一模型自己的 on-policy 叶。
- `shared_ti_score.py::score_catalog`（63–70、87–125）：TI 终值对原 initial-token i 无差；九列保留原每叶概率质量，只在 TI 槽替换图像 score。第 4 列与原 mean 完整 fold 相等。
- `canonical_reward_math.py` 与 `canonical_reward_fold.py::exact_leaf_score`：η=5，κ=5902958103587057/2^70（原二进制 5e-6 字值，非改成十进制精确 1/200000），Q=1{token=label}(1−pixel)，r=Q−κ·linear_MAC。

实际各组的 `observed_context_pairs=100`、全 TI 缓存检查、原节点字值接合为真；alternative 的 40 组精确整数均满足上述 reward 公式。本次仅对保存整数做约分/四则运算，没有调用模型或 exp/log。完整 pins 见 READS.json。

## 2. 第 3/4/5 列为什么严格相等

记原 mean 的 320 叶空间为 Ω_x，原概率质量 p_x(ω)>0。三列表为：

| 列 | j<5 的 refiner | j>=5 的 refiner |
|---|---|---|
| 3 | mean600 | initial_baseline |
| 4 | mean600 | mean600 |
| 5 | mean600 | full_root600 |

这里 initial_baseline/full_root600 只表示其 image_refiner 在共同 mean 缓存上运行，不是换成完整另一策略。

对每个 ω 分三类。非 TI 叶的输出与成本不变；TI 且 j<5 时三列选择同一 mean refiner；TI 且 j>=5 时，两条真实标签均小于 5，故三列 Q=0，原观测 linear_MAC 都为 14496。于是每叶 r 相同，指数参数均为

`−5r = 5κ·14496 = 13370200104624684105 / 36893488147419103232`

（仅最后这一类使用该常数）。三列每叶 p 也完全相同，因此

`M_3(x)=Σω p_x(ω)exp(−5r_3(ω))=M_4(x)=M_5(x)`。

对所有同 μ，μ·M_3=μ·M_4=μ·M_5>0，故 `−log(μ·M)/5` 相等，无须算新指数或对数。相同推理也给出本两点上的 moment 等价类 {0,1,2}、{3,4,5}、{6,7,8}。这不表示图像或 pixel 等价，更不推广到 label>=5 的未观察输入。

原区间比较将两次同一量当成独立区间相减，保留约 ±6.39e−46 的 moment 外包是保守而非不可靠。新的零宽证据基于完整共同表达式。不能用“两个 interval 相同/相交”替代这项依据。

用原保存 pixel 有理数重算两点 W_ε，ε=1/512：

`h_ε(d)=511(d0+d1)/1024 + max(d0,d1)/512`。

| 相对第 4 列 | exact moment / −Q / normalized MAC / raw MAC | pixel 同 μ support |
|---|---|---|
| 第 3 列 | 全部精确 0 | 约 −2.535048232676802227e−7 |
| 第 5 列 | 全部精确 0 | 约 +4.419550638061116083e−8 |

所以第 3 列是本两点的无 NDU 损失、pixel 改善列；不能改称严格 NDU 改善。第 5 列的失败保留。精确分数均在 DERIVED.json。

## 3. 稀有 TI 且正确 token 的质量系数

令 Q52 分母 q=2^52、D=q^4=2^208；n0、nA0、nPT、nAT 为原已固定 mean 的节点整数 counts。对标签 y，

`τ_x = Pr_x(TI, j=y) = Σ_{i=0}^9 n0(i)nA0(i,T)nPT(i,y)nAT(i,y,I) / D`。

这是条件概率链的联合质量，不假定各路由独立。共同缓存与 scorer 的 i 无关接合给出：对只改最后 TI refiner 的 A/B，

`E[Q_A]−E[Q_B] = τ_x · (q_A(x,y)−q_B(x,y))`。

错误 token 的质量恒为 0；非 TI 叶完全抵消。用保存第 0/6 列的 exact quality 差，除以保存 initial/full refiner 在 j=y 的非零 exact quality 差，可唯一恢复 τ。此次没有重新读取并加总旧 law 的十项 counts；恢复结果与 ROOT_REVIEW 的原整数质量完全相同：

| ID / label | τ 的精确分子（共同分母 2^207） | τ 近似 | conditional Q_initial−Q_full |
|---|---:|---:|---:|
| 1059 / 0 | 2736246933552956273077774465295018061808597284835977 | 1.330289568085995870e−11 | −0.002559663416681654239 |
| 205 / 2 | 1233703280887259956384034370789098842512655924949959 | 5.997933097897526697e−12 | +0.015949486403050858261 |

对应 D 分母的原整数质量分别为 5472493867105912546155548930590036123617194569671954 与 2467406561774519912768068741578197685025311849899918。由此得到期望质量差分别约 −3.405093541022962292e−14、+9.566395239132531439e−14；符号相反，不能宣称某个 refiner 对所有 context 最优。

在同一前缀/最终 token/计费不变且质量仍在 [0,1] 时，任意两种末端 refiner 的 |ΔE Q_x|≤τ_x。因此两点 uniform 的质量差绝对值最多 9.650414389378742697e−12；同 W_ε 任一 μ 的绝对值最多 h_ε(τ)=9.657548141901166947e−12。这只是该候选类的质量容量，不是 pixel 或 CE 的数值界。

对应 moment 有精确因式：

`ΔM_x = τ_x [ exp(−5(q_A−κ·14496)) − exp(−5(q_B−κ·14496)) ]`。

由单位质量可得符号界 `|ΔM_x|≤τ_x exp(5κ·14496)(1−exp(−5))`；本次没有数值执行该 exp。对现有两 refiner 可直接消费已保存两项 exponent160 外包，并先消去共同项；不必重算 320 个指数。

## 4. 最小后续可检验工作

先执行纯保存值的关联测试，见 TEST_PLAN.json 与两个小 Python 源。八项有限反例覆盖：同参数但区间宽度不同、重叠区间但参数不同、仅平均参数相同、概率质量改变、scope/fee 改变、缺失或重复 atom、质量零但 pixel 变化、稀有系数与同 μ 支持。新 Python 与这八项未执行；本次已执行的只有上面保存整数的 JS 有理代数。源码不添 Owner，也无 I/O 或模型入口。

下一项最少的机制诊断是从已存原 mean Q52 节点计算：
`t_x=Pr(A0=T)`、`ρ_x=Pr(A0=T,j=y)`、`τ_x/ρ_x=Pr(AT=I|A0=T,j=y)`（仅分母正时），并报告 τ=t·(ρ/t)·(τ/ρ)。仅 τ 很小不能判断瓶颈具体在哪一层，也不能证明训练为何形成它。两份旧 law 的精确 pins 已在 READS 中，但本次未重新读取它们。

若要扩大可检验候选类，应显式改变更早的停止/续行动作，而非继续只换稀有末端 refiner。一个有限后继是原 generate 的 `at` 已计算、尚未 `last=choose(...)` 的真实共同状态，菜单为 Emit / 保留原 aT law / 固定 image 续行，仍只按已生成 j<5/j>=5 分区。完整新 law 必须记录有效 Q52 counts、原前缀概率质量与 T/TI 输出，不能沿用旧 branch 概率质量又声称改变了路由。保留原 at 运算与全局预算，所选续行只运行一次；新增 selector/抽签/装载等费用另记。完整 pair 权重为 `b_ij(1−α'_ij)` 与 `b_ij α'_ij`，其中 b 是真实三段前缀概率质量；完整成本与四个同 μ 门需重新验收，可能失败。

这段是后续设计，不是已实现/已运行的新策略。不能用 target/label 或任务 ID 查表作部署 gate，也不能把两训练点或已曝光外域称 holdout。原几十个输出/H 记录不变。
