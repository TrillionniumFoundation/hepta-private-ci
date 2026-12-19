# 原 coarse 输出的 TTT 末次 count 联合界收紧

状态：源码候选；未 AST、未 import、未执行新计算。原 coarse v2 的 16 个 prompt 已实际完成，本页只设计对其不可变原件的一次后处理。它不改变候选、cohort、原训练或接受字段。

## 1. 原件与明确问题

原结果 Git blob：`593ab9a193a92cf5ab392d3dba66e5f9f3592d18`。
原 80 文件 inventory：`80955dc549b63dbb2815e045ecf37361a82a7ee6`；
原 transport manifest：`fad3a81029b35e79b93d54991fefce78bcce9804`。
新输入 index 从该 inventory 原样提取 result 和 16 个 prompt 的 bytes/SHA256/Git blob，共 17 项、5,202,602 B；它不重新生成原件。

原结果 finite-lambda ratio 区间约为 [0.851555, 1.148537]，结论为 inconclusive。
prompt 00 原 TTT 二维分量为 [0.0753674, 0.445717]；原一维分量为 [0.106588, 0.243734]。
同一首个 gap bin 的末次 target 权重分开包络时，M0 上界约 .583537，Mplus 上界约 .883315，和约 1.466852。
这些各自有效区间相加仍是有效上界，但丢失了共享概率质量，因而可以超过真实总期望的上界 1。

这不是对原计算失败的重试，也不是搜索新 policy。本次只处理唯一 TTT 骨架的末次 zero/plus 配对，原 0D 和 1D 分量全部保留。没有新 CDF、mesh、quadrature、actor、RNG；明确仍有 exp/ln、区间四则和 exact Fraction LP 计算。

## 2. 固定 estimand 与原 source

原风险 eta=7/10、barrier b=39/40、候选 lambda=500、heldout 16 个确定 prompt 均不变。
先对原 pi-infinity 的 retained estimand 收紧，再使用原统一截尾和有限 lambda 转移。
它不是本轮 SGD candidate，也不是对整个 85 维神经策略类求 Bellman 最优。

固定依赖：

| 角色 | Git blob |
| --- | --- |
| 有向区间 primitive | 44ce191bc6aa9abd3ad7816218f32cae67a0b1bc |
| 原 row/boxed-mass LP | c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8 |
| 原 28 骨架 / 129 grouped terms | 97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d |
| 原 evaluator，仅身份保留，不调用 | 6d45baf28faa556c60bdc0cc00a6ddf8f29735ad |
| 原构造证明 | 3736c521fb499dacdf4317bab1a2a0044112aadb |
| 原候选 | e0c7e6ba4d206f49d80087a2fd2826401fa26883 |

输入原始 SHA 必须来自外部已核 manifest；函数中的 source pin 常量不自证执行身份。
运行器需同一次读取、核字节、compile 对应三依赖与新模块，不执行归档中的原 evaluator。

## 3. 末次八 count 的共享质量

对固定当前 gap g，记原 joint count-gap law 的 count 概率为 p_n(g)，n=0,...,7；
原截断外 count 仍保留在统一尾项中，不把这些概率重新归一化。
记 F7(g)=P(N>=8|g)。由原反射公式，

F7 = D(-7b) + exp(2m(g+7b)/q) [1-C(7b)]，
其中 m=mu*h，q=sigma^2*h。

每个原 row 已保存 C(7b)、D(-7b) 以及 g,m,q 的有效区间。
只重算 image exponential 和区间四则，就得到 F7 与 m8=1-F7 的包络，不请求新的 Phi 值。
实际八个概率共同满足 p_n 在各原盒内，且 sum(p_n)=m8。

末次 TEXT 为 target 时，w0=1，wn=exp(-eta*quality_advantage_n) 在 (0,1]。
为 wrong channel 时，wn=exp(eta*quality_harm_n)>0，不能强行截为 1。
定义 Mtotal(g)=sum(n=0..7) p_n(g)*wn。
原 separate M0+Mplus 与新八 count boxed-row LP 均覆盖同一 Mtotal；两区间交仍有效。
target 情形有 Mtotal<=m8<=1，代码同时要求新上界不超过 1。

LP 使用原 positive_row：所有概率和权重端点转 exact Fraction，先分配最低质量到最小权重以求下界，再分配最高质量到最大权重以求上界，最后有向转换。
真实概率向量对每个 g 都在可行集合中；不要求不同 g 能同时取到盒端点。
质量约束是未加权概率约束，不能用 payoff-weighted M 当概率替代。

## 4. TTT 的合法配对与正算子

固定 first/second count flags rho1,rho2∈{0,+}。
第三次 TEXT 后余预算不足以再次调用 policy，故原同一 pair 的末次 flag 0/+：

- 三个 policy 因子逐项相同；
- 已付额外 fee 为 .09，exp 因子 exp(.063) 相同；
- 首两段 joint count-gap kernel、gap 截断域、计费时点完全相同；
- 只有末次 retained count 的 payoff 权重不同。

令 K1,K2 为原 first/second positive integral operators，则

K1 K2 M0 + K1 K2 Mplus = K1 K2 (M0+Mplus)。

这是线性算子对同一真实被积函数的等式，不是把两次独立采样合并。
源在使用等式前核原 129 项顺序、actions、flags、termination、精确两个 kernel dict、policy factors 及 fee 的相等。
第一个 output gap 仍在 [epsilon,15]；第二个仍在 [epsilon,29]；epsilon=1/1000000。
这些段中被覆盖的旧 count 不再次加入终端质量，最近 count 仍是 overwrite 语义。

新代码依次：

1. 对 9 个原 gap rows 形成联合 Mtotal。
2. 对 rho2 的两个值，在 8 个 first-gap bins 用原 bin boxes / retained group mass 求 16 个内层 LP。
3. 对 (rho1,rho2) 的四个组合，在原 initial row 求 4 个外层 LP。
4. 每个层级分别与原 M0+Mplus、原 inner0+innerplus、原 J0+Jplus 作同量交。
5. 乘四个共同正系数，求和后与原 TTT 分量交；然后加入未变 0D/1D，与原 retained prompt 交。

共 29 LP/prompt、16 prompt、464 LP。计数是固定上限和成功判据，不因区间好坏改 cohort 或细分。
不额外合并 second flag，不替换原完整正算子，也不把 129 项误称全策略 Bellman 展开。

## 5. 单调性、尾项和根目标

交集采用 max(lower)、min(upper)。只有同一 candidate、风险、prompt、截断域和归一化的同一 estimand 才可相交。
若交集为空，立即失败并保留已发出的前缀原件；不能丢弃该 prompt 或选更有利一侧。
新 retained prompt 区间必包含于原区间；根 retained 平均再与原平均交。

固定原尾项 tau=118747308534183/10995116277760000000000。
若新的 retained mixture 为 [L,U]，full pi-infinity 用 [L,U+tau]，统一尾项只加一次。
末次 8-count 已是 retained estimand 的一部分，不能另加一次 count 尾，也不能从原 tau 减去未证明的量。
固定 alpha=9/2^55；finite lambda 用 [(1-alpha)L,(U+tau)/(1-alpha)]。
full 与 finite 区间再与各自原同量区间交，保证报告显式单调收紧。

若 finite 下界正，则 CE gain 属于 -log(finite)/eta。
上界<1 才能报告此理想候选相对共同 static baseline 的严格正增益；
下界>1 才是该候选严格劣于 static；否则仍 inconclusive。
无改善也是完整有效结果，不能据此自动追加计算。

原 static return 对全部 16 prompt 相同，故原无权 ratio 平均对应同一声明 joint-root 目标。
本算法不把该目标改成平均 conditional CE，也不评价自然 MUNI 质量。

## 6. 首次执行合同

拟目录：bounded_class_partition/ttt_pair_tightening/。
模块提供 tighten_original(result_raw, tuple(prompt_raws), index_raw, trusted_index_sha256, emit_prompt, local_deadline)。
调用者逐 prompt create-only 保存诊断；完整 16 个成功返回前，任何前缀都不是完整 mixture。
新报告保留输入身份、每层旧/新/交区间、系数、464 LP、tail/alpha 和所有 scope 字段。
accepted、statistical_acceptance、original_training_trial_modified 始终 false。

父进程独占全阶段 60 秒 deadline；子进程只收有限正 remaining-seconds，在自己的 monotonic 原点重建局部 deadline。
父仍按原 deadline 等待并检查最终发布，子进程重基准不延长父成功窗口。
CPU soft/hard 30/31 秒，Core0，nice15；RSS256 MiB 是观察验收阈值，不是 AS 或独占 cgroup 保证。
退出后检查拥有进程组；发现残留标失败并在同一 2 秒 cleanup 窗口终止、回收，不把 leader 退出当全组消失。
新输出至多 2 MiB，原 17 输入 5,202,602 B 单列身份与输入占用，不冒称也包含在 2 MiB 输出内。
所有源码核验、输入核验、模块加载、计算、hash、结果与 receipt 发布计入父 60 秒成功窗口。

任何数值、身份、空交、资源或 I/O 异常均为完整失败；保留原件，不重采、不 drop、不调精度/mesh/阈值。
本候选尚未运行；原 coarse v2 成功与 inconclusive 数学结论原样保留。
