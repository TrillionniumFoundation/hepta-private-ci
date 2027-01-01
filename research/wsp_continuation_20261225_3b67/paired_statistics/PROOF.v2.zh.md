# 五比较配对统计：冻结阈值、源支撑与有限样本边界

## 1. 当前范围与执行状态

本文件为未来实验的数值组件证明与旧数据资格设计。当前仅保存源码、核对来源和语法；没有新熵、世界、模型调用、策略 PMF、训练、LP 或 native 调用。旧完整 PMF 流尚未取得原字节，故旧数据资格尚未执行。D 与 A 的最终 1,272 B 参数也仍缺原件，禁止重拟合代替。

四个固定工件为 E6、zero159、teacher_occupancy_direct__budget_bias（D）、teacher_occupancy_adam__budget_bias（A）。D 的既有拟合含解析梯度及导数线搜索，不能称为完全无梯度优化；A 是同 159 坐标的一阶 Adam 优化，model-backward=0 不表示没有梯度。4,287 参数 encoder-BP 不进入本配对主合同。

代码 pair_gate.py 只接受外部给定的完整条件分布，不生成动作或 PMF，也不授权采用。其报告永远保持 current_population_qualification=false 和 production_adoption=false。未来人口声明还需完整抽样、工件、生成器与成本的外层资格。旧 256 对曝光样本只验证数值实现，不构成新的独立 holdout。

## 2. 信息合同、样本单位与端点

对每个固定 law 分别评价，不能混合 learned 与 independent 两个 law。固定比较为 D/E6、D/zero159、A/E6、A/zero159、D/A；每个比较的分子是 candidate，分母是 parent。

未来抽样单位 i 为独立同分布的一对 (W_i^I,W_i^O)，其中两分量按已冻结 IID 与 OOD 生成器独立抽取。跨 pair 独立。保留抽到的重复，不按 known-history overlap 或结果筛除；“独立新抽样”与“从未见过且全球无重叠”是不同结论。未来 2,048 对含 4,096 世界，但 IID、OOD、pooled 各自的独立样本数均为 2,048。

每个世界中，对工件 p 和 law l 已有完整有限条件 PMF。损失 L 为终端净收益的相反数；μ 是净收益均值；C 是逻辑调用次数。总体 PMF 为对随机世界的条件 PMF 取期望。CVaR 作用于这个总体 PMF，不平均 world CVaR。

定义 tail mass β=1/20，H_p^l(w,t)=t+20 E[(L_p^l-t)_+ | w]。对 cohort c，candidate 阈值 η_(c,l,p) 在新数据之前固定。每个 parent grid g 对应一个观察
X_risk(w,g)=H_parent(w,g)-H_candidate(w,η)。
另两个观察为 X_mean(w)=μ_candidate(w)-μ_parent(w)、
X_calls(w)=C_parent(w)-C_candidate(w)。

pooled 的观察为 Y_i=(X(W_i^I)+X(W_i^O))/2；两半必须使用 pooled 的同一个 grid g、同一个 η。不能平均分别以 IID/OOD 各自 grid 或 η 计算的向量，也不能平均两 cohort 的 CVaR。pooled 方差必须来自实际 Y_i²=(X_I²+2 X_I X_O+X_O²)/4；仅平均两组 sumsq 会遗漏交叉项且给出错误样本方差。

最终评价函数保持 J=μ-CVaR/4-C/100，因此同一比较的 J 改善等于 mean 改善 + risk 改善/4 + calls 改善/100。

## 3. 为什么旧完整源网格覆盖 A 作为 parent

引用的原源提交为 67221fa3731fb8c7ab0ac6faf2f7efea988533da，目录 research/wsp_action_programming_20261225_e16e。numeric_core/alphabet.py 的 SHA256 为 ae23f81a593edc5347d678bfd41215786973506af7a7b595db0d19d76410de2e。原支撑推导 domain_support_audit/DERIVATION.zh.md 的 SHA256 为 864634a3995b92b71a9a811f80c66ed1bd4a0e6d06fa9788294982ff5492f591。它们枚举全部合法 continuation/read/repair 次数的上集，不以 E6 或 zero159 实际出现的原子作为网格。

continuation 次数 t∈{0,…,6}，read 次数 r≤min(3,t)，repair 次数 k≤min(r,t-r)。全部 nominal fee 由 t 次允许 duration×latency、r 次允许 read price 和 k 次 repair price 构成。终端原收益 z∈{-1,0,1}，所以 nominal loss 为 fee-z。IID fee 集有 160 个元素、loss 集 480 个；OOD fee 集有 102 个元素、loss 集 300 个；两 loss 集并集有 729 个元素。

原生成器 binary64 常数的精确有理值与其 nominal 十进制值的输入偏差，加上原费用计算的 24·2^-52 包围，严格小于 e=2^-39。每个实际合法 loss 位于某 nominal loss ±e。网格以每个 nominal loss 加 e 构造，因此每个实际原子都有一个右侧网格点，距离不超过 ε=2e=2^-38。这些是单侧覆盖阈值，并非每个实际原子恰好落在格点，也不是以最大相邻网格间距作误差界。

A 仅改变合法动作选择；在同一 fee、payoff、deadline、mask 和观察合同下，其终端原子仍在该全部合法支撑包围内。因而将 A 加为 parent 不要求额外 loss envelope。此结论不适用于修改费用、payoff、期限或 decoder 观察的其他算法。

令 F(t)=t+20 E[(L-t)_+]。任意 d≥0 满足 F(t+d)-F(t)≤d。有限支撑分布的 CVaR 最小值可在某支撑点取得；将该点移到右侧覆盖网格后增加至多 ε。故
CVaR ≤ min_(g∈grid) F(g) ≤ CVaR+ε。
相同结论适用于世界总体混合和 IID/OOD 等权混合，因为它们仍落在相同全源支撑并集内。

## 4. 不依赖 D/A 结果的确定性坐标范围

由原 binary64 生成器常数的精确 Fraction 定义
U=1+3 max(read_price)+3 repair_price+6 latency_price·max(duration)+2^-40。
原资格结果与源码分别绑定：
IID U=219775661815811275/144115188075855872；
OOD U=295436135555635609/144115188075855872；
pooled U=max(U_I,U_O)。
所有合法策略 loss∈[-1,U]、calls∈[1,7]。不能用某旧工件观察到的最大 loss 代替该源包络。

对固定 g、η，
g-η-20(U-η)_+ ≤ X_risk ≤ g-η+20(U-g)_+。
所以风险坐标宽度为 20[(U-g)_+ +(U-η)_+]；mean 坐标宽度为 2(U+1)，calls 坐标宽度为 12。D-A 同样使用这些源范围。pooled 用两域 U 的最大值，虽可保守，但覆盖两半平均的确定性范围。代码也验证风险坐标上下界在 (-127,127)，并要求实际浮点外包在 [-128,128]。

## 5. 预先冻结 candidate η

以下值原字来自 design_source/RESULT.public.json（SHA b3d28db85d373d53584bbeb77cf541f68be38abd2d4d5b7a2581fd7eb8413b23）。D/A 的 η 不从未来数据重选。D-A 使用 D 的同一 η；A 的 parent 一侧使用完整 grid。

| cohort | law | D η | A η |
|---|---|---|---|
| pooled | learned | 20964256265409659/18014398509481984 | 41793404541998203/36028797018963968 |
| pooled | independent | 20964256265409659/18014398509481984 | 166813330197803173/144115188075855872 |
| iid | learned | 84757744987112733/72057594037927936 | 84307385024375687/72057594037927936 |
| iid | independent | 84757744987112733/72057594037927936 | 84307385024375687/72057594037927936 |
| ood | learned | 582225359826457723/576460752303423488 | 582225359826457723/576460752303423488 |
| ood | independent | 1 | 582225359826457723/576460752303423488 |

固定 η 只提供 candidate CVaR 的上界，不要求它仍是未来总体的最优 VaR。不能借旧 pilot 的最优 η 把这个上界说成未来 CVaR 的精确值。

## 6. 向外区间与真实配对平方

原 intervals.py SHA d5b672d6f8a55eea12d7c8ece7befe008658b8b3324b8885463c4d42cf784d45 以精确 Fraction 输入及 nextafter 包围每个 functional。差值用 [parent_low-candidate_high,parent_high-candidate_low] 的向外舍入。mean/calls 用 Fraction→binary64 的双向包围。

pooled 先对两个已经使用 pooled g/η 的区间端点相加并 nextafter，再乘 1/2 并 nextafter。每对完成所有三个 cohort 的坐标资格后才各调用一次 MomentBounds.update。异常将该实例标记 poisoned，不能继续输出成功报告。

令 s=2^32。对每个精确观察 X_i，整数 l_i=floor(s·low_i)、u_i=ceil(s·high_i) 满足 l_i≤s X_i≤u_i。令 m_i=max(|l_i|,|u_i|)，则 s²X_i²≤m_i²。累加 L=Σl_i、U_s=Σu_i、T=Σm_i²。ΣX_i 的平方下界由区间 [L,U_s] 上平方的最小值取得；区间含零时为零，否则为 min(L²,U_s²)。

于是 sample mean 下界 L/(ns)，sample variance 上界为
[n T-min_(z∈[L,U_s]) z²]/[n(n-1)s²]。
这在 pooled 中确实包围 Y_i²，保留配对交叉项。原组件以两 u64 字累计平方，n≤2^20、|X|≤128：有符号一阶和不超过 2^59，平方和不超过 2^98，均在相应整数宽度内。scale 为 2 的幂，其有限 binary64 乘法在该范围不改变数值精度；向外 floor/ceil 保留包围。

旧数据资格将另用 Python 整数逐坐标累加返回的 Q32 端点，与原 NumPy int64/u128 累积全部比对；并在预声明 8 对 ×15,150 坐标上以独立 Fraction functional 重算语义值及配对平方包围。此处只是计划，不是已通过事实。

## 7. 同时置信族与严格 risk/J 下界

共有 5 比较×2 law=10 组，每个 cohort 的每组为 |grid| 个 risk functional 加 mean/calls 两个坐标。总数
M=10[(480+2)+(300+2)+(729+2)]=15,150。
原 8 组/12,120 族不能直接套用。不同组、law、cohort 之间共享世界而相关，不影响 union bound；独立性要求是在各坐标跨 pair 的观测序列之间。

置信失败概率 α=1/20，与 CVaR tail mass β=1/20 分别列出；两者数值偶合不表示同一参数。每坐标只要求一个单侧 LCB，分配 δ=α/M=1/303000；所需 log(2/δ)=log606000<14。这里的 2 来自单侧定理本身，不表示同时双侧覆盖；如另要双侧事件，必须重新分配失败概率。代码用 exp(14) 的前 25 项正 Taylor 有理部分和大于 606000 作确定性证明，无浮点 log 近似。

依据 Maurer–Pontil (COLT 2009), [Empirical Bernstein Bounds and Sample Variance Penalization, Theorem 4 及 §1.2 的方差定义](https://www.learningtheory.org/colt2009/papers/012.pdf)，对有界观察 X∈[a,b] 作反射归一化 Z=(b-X)/(b-a)，将原定理的 E[Z]−mean(Z) 单侧上界转为 E[X] 的单侧下界。宽度为零时观察为常量，公式直接退化为常量下界。其样本方差 V_n=Σ_(i<j)(X_i−X_j)^2/[n(n−1)]，由恒等式 Σ_(i<j)(X_i−X_j)^2=nΣ_i X_i²−(Σ_i X_i)²，正是第 6 节采用的无偏样本方差；故区间均值和方差替入方向一致。

对宽度 B、n≥2，原经验 Bernstein 下界为
LCB=mean_lower-sqrt_upper(2 variance_upper·14/n)-7 B·14/[3(n-1)]。
sqrt_upper 为原有 80-bit dyadic 向上整数平方根包围。因此 mean 下界及 variance 上界替入只会保守地降低 LCB。

在全 M 个真实期望同时被各 LCB 覆盖时，对某比较
risk_LCB=min_g LCB_g-ε
≤min_g E H_parent(g)-E H_candidate(η)-ε
≤CVaR_parent-CVaR_candidate。
第二步用源网格误差与 candidate 固定 η 上界。mean_LCB 与 calls_LCB 方向对应第 2 节。J_LCB=mean_LCB+risk_LCB/4+calls_LCB/100；这个线性组合不新增选参坐标。每组仅报告预声明 gate：mean≥0、risk≥0、calls≥0、J>0。全部 30 组均报告，无按结果删组。

这不承诺未来样本数足以过门。即使真实改善为正，固定 2,048 对仍可能无法取得非负置信下界；不能以此结果扩大预算、换 η、换参数或删世界。

## 8. 有界旧流资格与尚未关闭的物料阻断

资格只读取原 EXACT_STREAM.private.jsonl.gz，422,639 B，SHA256 4312807b67fec8f2afa6d8e82490a148803381c3b0b21a8bec742826c8ea037f。其 512 行按原 split 分成各 256 行并保持原 index 顺序，确定性配为 256 对。原字段只解析，不重新执行任何策略或求其 PMF。该流原件目前缺失，资格入口应保持不执行。

资格会测量每行原 UTF-8 字节、总逻辑字节、原子数与有理数位宽，确认未来每世界 262,144 B、总逻辑 256 MiB、32768 augmented 状态上限等预算是否至少覆盖曝光流。观测尺寸不能证明新世界最坏尺寸；未来仍需按冻结 fail-closed 上限处理，不能中途扩大。尚不能给出“4096 世界实际存储/CPU 已被测量证明”的结论。

E6 gzip 原件已从旧固定包恢复为 172,222 B / da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。D 原件应为 1,272 B / cb3a6044e66ebe014aae7c3714bf1991d392c84a815dba68c7dcd19e01694d57；A 原件应为 1,272 B / 0020bf0da32de09d2fb4960dd169c97fffcf56d108b6721213895485299e025e；后两项尚未恢复。当前云只读 readiness 为三个 Colab AUTH_KEYRING_LOCKED、三个 Kaggle HTTP_ERROR、0 ready，不擅改凭据或绑定。

任何后续执行必须先获得所需原输入、冻结源码/协议并完成独立审阅。此统计证明与组件资格不等同于完整 HeptaTrader/Laya 交易效果，不替代真实 encoder、First-Passage/Reset、Call/Put、Belief、Continuation Q 或 NDU 的端到端验收。
