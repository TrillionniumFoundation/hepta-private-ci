# 原 mean–sqrtvariance profile 的精确适用范围

状态：SOURCE_ONLY。本补充保留 v1.1 robust 主稿，证明原 kernel 的单节点值误差也有同一耦合界，并明确动态结论何时不能迁移。没有执行候选或新模型。

## O1. 两个目标先分开

本稿原 kernel 是
\[
R_0(P,Y)=E_PY-\beta\delta
\{\sqrt{1+\operatorname{Var}_P(Y)/\delta}-1\},
\qquad \beta\ge0,\ \delta>0.
\]
β/δ 的单位同主稿：β 为效用倒数、δ 为效用平方，归一后可作无量纲数。当前 actual head 使用 β=1/8、δ=1、cost=0、identity outer h，训练聚合为固定 context 权重的 mean conditional NDU。

主稿 R̃ 是增加非负概率约束的 χ²-simplex 扩展。在未截断 tilt 为负的区域，两者值可以不同。下文首先直接证明 R₀ 的值误差，不借“它等于 R̃”这一前提。

## O2. 原 kernel 的完整耦合值误差定理

P、P′ 是任意可耦合的概率律，Γ 为完整 joint 对象的耦合。Y∈L²(P)、Y′∈L²(P′)，两侧同 β、δ。在 Γ 的 L² 空间令 C X=X−EΓX，D=Y−Y′、m=EΓD。

**定理 O1。**
\[
\left|[R_0(P,Y)-R_0(P',Y')]-m\right|
\le\beta\sqrt\delta\,\|CD\|_2.
\]
所以同样有
\[
m-\beta\sqrt\delta\,{\rm sd}(D)
\le R_0(P,Y)-R_0(P',Y')
\le m+\beta\sqrt\delta\,{\rm sd}(D),
\]
\[
|R_0(P,Y)-R_0(P',Y')|
\le\sqrt{1+\beta^2\delta}\,\|D\|_2.
\]

**证明。** Γ 的边际保持两侧均值/方差。直接重写
\[
R_0(P,Y)=EY-\beta\sqrt\delta
\{\sqrt{\delta+\|CY\|_2^2}-\sqrt\delta\}.
\]
在 Hilbert 直和 R⊕L² 中取向量 (√δ,CY)、(√δ,CY′)。范数反三角不等式给
\[
|\sqrt{\delta+\|CY\|_2^2}-\sqrt{\delta+\|CY'\|_2^2}|
\le\|C(Y-Y')\|_2.
\]
代入即得第一式；最后一步是主稿同一个二维 Cauchy。β=0 自动退化为精确均值差。证毕。

这条定理无需正概率 floor、相同支持、tilt 非负或 optimizer 内点。因此 new fixed menu 将对所有 pair 同时保存原 kernel 的值差区间与上述界；两种目标即使不同也不混合。对于共同 Polish 度量和相同 L-Lipschitz readout，照样得到 √(1+β²δ)L W₂ 界。语义阈值不连续、仅边际匹配、费用时钟相关性与真实总体覆盖的限制全部保留。

## O3. 值稳定不等于全域单调

原 kernel 对有限正支持 payoff 的导数为
\[
\partial_{Y_i}R_0=p_i
\left[1-\frac{\beta(Y_i-\mu)}
{\sqrt{1+\operatorname{Var}(Y)/\delta}}\right].
\]
权重可为负，尽管其和为 1。O1 对这种区域仍成立，但不能据此使用子策略替换的单调 Bellman 论证或主稿的 continuation 误差系数 1。

充分单调条件是在全部相关的凸 payoff 域中 β·span(Y)≤1；或者直接逐分量验证上述括号非负。域必须覆盖真 continuation、参考 baseline、所需比较插值/误差移位及全部相关动作，不能只检查旧训练点。STOP 自身仍单列，不因 continue 单调而取得额外光滑性。

没有这条条件时，**固定完整策略**的有限递归值仍可作绝对误差传播；O1 与 ||D||₂≤||D||∞ 给保守 continuation 系数
\[
\alpha_k\bar\gamma_k\sqrt{1+\beta_k^2\delta_k}.
\]
但不能由逐子节点最大化自动构造全历史最优策略。若想无单调性地比较最优值，应对完整计划类另作分析，不能直接复用主稿定理 3 的 greedy Bellman 结论。

## O4. 当前实际四原子 head 可怎样使用

其固定每 context payoff 为 (0,−1/2,−1/2,−1)，β=1/8、δ=1。对任意合法 nominal p（零质量可删），Y−EY≤1，因此相对 tilt 至少为
\(1-\beta=7/8>0\)；这不是 p_i 的绝对概率 floor。故在**该单节点目标** R₀=R̃，且 O1 或主稿耦合界都合法，L² 因子为 √65/8。

这不把四原子自动变成真实多模态联合生成过程：
- payoff 是固定人工定义；
- 真实变化必须是同一个 context 下完整 p 或合法 readout 的变化；
- 机器 logits/decoder 与解析 law 的差仍单列；
- 多 context 用原固定非负权重逐 context 加权界，不能换成混合 law 的一次风险；
- 增加随机成本或递归 continuation 后重新建立跨度、h、clock 与可行域；
- 基于有限参数端点的真实改善仍不证明网络全局最优。

对这个 tiny head，已有精确 logit/端点界可能比通用 W2 界更紧。新界的主要作用是扩展连续 state/joint-law 近似接口，不承诺替代所有已有最紧特例。

## O5. 固定菜单保留的 profile 差异

C02 使用 p=(1/4,3/4)、β=1、δ=4/9，左 Y=(4,0)、右 Y′=(3,0)。
两边 robust 风险概率均为 (0,1)，R̃ 差为 0；原 kernel 差却为
\[
R_{0,L}-R_{0,R}=
\frac{9-8\sqrt{31}+2\sqrt{307}}{36}<0.
\]
证明 8√31>9+2√307：平方后等价于 675>36√307，而 (75/4)²>307。于是提高已被风险对手舍弃的高 payoff 原子，原 kernel 反而下降，显示其非单调性。

同 Γ 的 D=(1,0)，m=1/4、Var(D)=3/16，O1 仍给
\(m\pm\sqrt3/6\)；该区间同时包含原负差与 robust 零差。新菜单明确要求这两个结论都成立，且保 original_optimizer_nonnegative=false，不能把同一个误差定理说成两个风险目标相同。

这就是本补充的边界：**原实际 kernel 的单节点值误差可直接扩展；其动态最优控制比较仍需独立单调/完整域条件。**
