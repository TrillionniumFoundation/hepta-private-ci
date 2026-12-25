# Renewal 索引、积分与采样的独立静态审阅

## 结论与范围

只读审查 transport、event sampler、qualifier 和协议，并读取已保存结果；没有
重跑数值工作，没有修改这些源码。cohort 行/日历列、延迟卷积、梯形端点、质量
恒等式、逆高斯稳定混合与条件 killed endpoint 拒绝采样均与下述定义一致，未
发现偏移一格或漏掉半权重的问题。

已保留的 v1 有四项时间精化失败；v2 的 hump 仍为 2.02296064149e−4，高于
原门槛 2e−4。[run_v3.json](run_v3.json) 的新增 hump 精化得到 7.08874196513e−5，
原门槛未变，综合五个 case 通过且 `source_unchanged=true`。其余四项复用 v2
已有通过结果，全部 Monte Carlo 复用原样本，不能算作新的独立重复实验。

v3 源提交为 `b7d7fa95f92a038b104462935f447a751f457817`，transport SHA256 为
`18129521aafd041b8988bbc0cc84861dd0ae88ab61f0e880f57d5ab3645e2484`。
下述代数审查针对确定性折线、固定正重置距离和不应期；没有 recurrent VJP、
随机反馈边界或大模型训练结论。

## Cohort 与释放时间

活跃安全距离满足 dX=(μ−b′)dt+σdW。触边后等待 r>0，在**释放时刻**把安全
距离置为 x_r>0，不应期内不演化活跃扩散。这不等于在等待期固定绝对位置。
变化斜率边界需要逐释放时刻的 cohort law。

均匀网格 t_i=ih 上，density[0] 是初始 x_0 cohort；density[r+1] 是 t_r 释放
的 x_r cohort；reset_flux[r,i] 则是该 cohort 在 t_i 的首达密度。第 i 段有
i+1 个旧 cohort 加一个新 cohort。`flux[1:] → reset_flux[:i+1,i+1]` 正确。
旧 density 先乘空间权重，新增行使用解析首段核。最后 reset survival 对角元
为 1、hit/flux 对角元为 0，正确表示尚未经历正时间的刚释放状态。

空间尾界按每个 cohort 的无条件高斯位置累加实际截断的中间时点。首段解析
概率在构造截断密度前检查，末段生存/首达直接积分解析局部函数，截断次数一致。

## Volterra 端点与质量

令 J 为事件强度，f(s,t) 是 s 释放后于 t 首达的密度，则

\[
J(t)=f_0(t)+\int_0^{t-r}J(s)f(s+r,t)ds,
\quad
J_i=f_{0,i}+h\sum_{j=0}^{i-L-1}J_j f_{j+L,i},\quad r=Lh.
\]

代码切片逐项对应 j 与 j+L。梯形两端 J_0=0、f(i,i)=0，所以被省略的半权重
项均为零；这里需要正初始和重置距离。每段 kernel 的解析正确性不能消除时间
积分误差。当前面板所有边界转折点均与精化网格对齐，没有额外改动边界路径。

期限 T 的量为

\[
M=\int_0^TJ(s)ds,\quad
A=S_0(T)+\int_0^{T-r}J(s)S(s+r,T)ds,\quad
R=\int_{\max(0,T-r)}^TJ(s)ds,
\]

\[
M_{\rm CDF}=H_0(T)+\int_0^{T-r}J(s)H(s+r,T)ds.
\]

active 上端 S(T,T)=1 的半权重与 refractory 下端半权重正确拼接；CDF 上端
H(T,T)=0。r≥T 时不存在提前释放。两个残差不是独立证据：若
δ_0=1−H_0−S_0，δ(s)=1−H(s,T)−S(s,T)，同一梯形规则给出

\[
[A+R-1]-[M-M_{\rm CDF}]
=-\delta_0-\operatorname{Trap}_{[0,T-r]}[J(s)\delta(s+r)].
\]

因此空间缺口很小时两残差自然接近。`mass_tolerance` 是 cohort 空间门槛，
整体 renewal 误差另由时间精化资格约束，不是自动具有同一个严格误差界。

## 事件采样与仿射计数参考

令 v=|a|、c=σ²Z²/(2x)，代码使用

\[
d=v+c+\sqrt c\sqrt{2v+c},\quad t_s=x/d,\quad p_s=d/(d+v),\quad t_l=xd/v^2.
\]

按 p_s 选小根，否则选大根，是逆高斯公式的有理化；a=0 连续退化到
x²/(σ²Z²) 的 Lévy 时长。a>0 按 exp(−2ax/σ²) 的最终触达概率混合，其余时长
为无穷。若本段存活，从自由高斯端点提案，对 Y>0 用
`1−exp(−2xY/(σ²h))` 接受，所得密度为 killed kernel / survival。下一段按
Markov 性重新抽样正确；无需保留之前拟议时长在本段之后的潜在值。

这不是 Euler 模拟，也不会只看节点而漏掉区间内触达。精确性是实数模型下的
分布构造，浮点与 RNG 仍是数值实现。被拒绝的是提案而非轨迹；预算耗尽报错。
已审采样器对派生方差、斜率、提案尺度尚缺完整的有限性拒绝；已交 owner 处理，
温和面板没有触及该问题，修复时须保留合法首达无穷分支。

仿射模型的首达 Laplace 变换相乘等于距离相加，包括正漂移缺陷分布。因此

\[
Q_n=\Pr(N_T\ge n)=F_{x_0+(n-1)x_r}(T-(n-1)r),\quad Q_0=1.
\]

非正剩余时间对应零，概率为 Q_n−Q_{n+1}，均值为 ΣQ_n，二阶矩为 Σ(2n−1)Q_n。
100 位参考按此计算，没有将首个事件也延迟 r。`1+floor(T/r)` 是安全事件数
上界，最上端可以是零概率箱。

仿射直方图按全部箱进行 Bonferroni/Clopper–Pearson 检查，箱间不必独立。
五均值的 Hoeffding 半径约 0.0782315，明显粗于 2e−4 确定性门槛，不能声称
Monte Carlo 独立证明了 2e−4 精度。两种证据也不构成全参数域总误差界。

## 源码与复用证据

独立读取 GitHub 中完整 v1/v2 transport 后，确认仅长度上限 257→513 与对应
错误文案 256→512 两处变化，替换后全文完全一致。见
[INDEPENDENT_CAP_DIFF_REVIEW.json](INDEPENDENT_CAP_DIFF_REVIEW.json)。因此 v2
复用旧 256 段网格有具体数值公式等价依据。采样器散列未变，重复使用相同
327,680 条已记录样本合理，但样本量不增加。

本审阅提出的复用源码绑定与结束散列问题，已在 v3 qualifier/protocol 中增加
旧/新 operator SHA 对以及前后源散列比较，历史结果保持原样。新源码绑定不应
被回写成 v1/v2 当时已执行的内部检查。

下一步仅为固定网格、固定 r 的有限求积建立手工 VJP 与最小 Torch 桥：逆序
传播 J，再通过 cohort kernel 回传，显式预算保存的状态。r/时间节点梯度、
随机反馈及大模型训练仍在该实现范围之外。
