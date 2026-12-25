# Fresh512 配对均值与调用次数：次级经验 Bernstein 下界

## 分析身份与原始来源

这是在主实验完成后、只读取其冻结输出的次级分析，不替代预注册的 Hoeffding 推断。公式、96 项 family、常数和舍入方式写在 `FRESH_SECONDARY_PLAN.json`；该文件在本侧读取 per-world PMF 数值或最终比较数值之前建立。它不是熵获取前的预注册。

原始文献：Andreas Maurer 与 Massimiliano Pontil，*Empirical Bernstein Bounds and Sample Variance Penalization*，2009-07-21，arXiv:0907.3740v1。[摘要](https://arxiv.org/abs/0907.3740)、[原文 PDF](https://arxiv.org/pdf/0907.3740)。使用 PDF 第 4 页的 Theorem 11；第 3 页 §1.2 给出样本方差定义，§2 明确允许独立但非同分布的观测。

该定理对相互独立、取值于 [0,1] 的观测给出单侧均值上界，方差项常数为 2，线性项为 7/[3(n−1)]，对数为 log(2/δ)。本分析先反向缩放配对差值，再使用定理得到下界。没有将未知总体方差直接替换成经验方差的未经证明步骤。

## 随机变量、配对与分层目标

条件于已经冻结的源码、历史排除集、15 个 label 和 12 个编辑参数。对一个固定的 law、候选和 baseline，将每个独立生成的世界看成一次观测。每个观测值来自保存的完整 PMF 的精确期望，而不是从 PMF 再抽一条轨迹。

- mean 差值：候选的期望 payoff 减去 baseline 的期望 payoff，正值表示更好。
- calls 差值：baseline 的期望 calls 减去候选的期望 calls，正值表示减少调用。

每个世界内两策略以及两 laws 可以相关；这正是配对分析。不同比较可以高度相关，联合界不要求它们彼此独立。所需独立性是同一固定比较在不同生成世界之间的独立性。固定历史排除集不因新接受世界而增长，peer duplicates 保留，因此不会引入不放回抽样的依赖。

固定 256 个 IID 世界、256 个 OOD 世界，令各世界差值为 X_i，n=512。目标为

\[
\mu=\frac1n\sum_{i=1}^n\mathbb E X_i
=\tfrac12\mathbb E_{\mathrm{IID}\mid\mathrm{fixed\ history}}X
+\tfrac12\mathbb E_{\mathrm{OOD}\mid\mathrm{fixed\ history}}X.
\]

观测不必具有相同均值或分布，故可以直接应用 Theorem 11。不能删去域间差异后仍直接套用本公式。实现使用完整 pooled 样本方差：

\[
V_n(X)=\frac{\sum_i(X_i-\bar X)^2}{n-1}
=\frac{\sum_{i<j}(X_i-X_j)^2}{n(n-1)}.
\]

独立非同分布时，令各均值为 \(\mu_i\)，则

\[
\mathbb E V_n=\frac1n\sum_i\operatorname{Var}(X_i)
+\frac1{n-1}\sum_i(\mu_i-\bar\mu)^2.
\]

后面的非负项说明 pooled 方差允许域间均值异质性；它不是分层后忽略组间差异的方差估计。由于直接使用独立非同分布定理，本分析不需要拆成 192 个域内推断后平均，也不作域内总体结论。

## 同时覆盖与保守常数

预声明生成器给出所有允许策略的 payoff 范围 [−3,1]、calls 范围 [1,7]。因此配对差值范围分别为 [−4,4] 与 [−6,6]，宽度分别是 8 与 12。范围来自熵前保存的支持界，不从本批数据的最小值或最大值估计。

若一个差值位于 [a,b]，令宽度 \(L=b-a\)，把 \((b-X_i)/L\) 代入 Theorem 11，可得以至少 \(1-\delta\) 的概率：

\[
\mu\ge\bar X
-\sqrt{\frac{2V_n(X)\log(2/\delta)}{n}}
-\frac{7L\log(2/\delta)}{3(n-1)}.
\]

family 固定为 12 候选 × 2 laws × 2 baselines × 2 指标 = 96。取 \(\alpha=1/20\)、\(\delta=\alpha/96=1/1920\)，因此对数参数是 3840，不是原 Hoeffding 使用的 1920。union bound 给出这 96 个次级下界同时成立的概率至少为 0.95。

实现固定采用 \(\ell=83/10\) 替代 \(\log 3840\)。它用精确有理算术验证

\[
\sum_{k=0}^{32}\frac{(83/10)^k}{k!}>3840,
\]

因指数级数其余项为正，严格保证 \(\ell>\log 3840\)。增大对数只会增大半径。即使样本方差为零，线性惩罚仍存在；不能用小方差将它删掉。

## 有限精度实现的单向误差

每个保存的 mean/calls 字符串按 `Fraction` 精确读取并先做精确配对减法。为避免 512 个异分母分数累加导致巨大中间整数，取固定尺度 \(S=2^{80}\)，定义 \(z_i=\lfloor SX_i\rfloor\)、\(q_i=z_i/S\)、\(\varepsilon=S^{-1}\)。负数同样使用数学上的向下取整。

由 \(q_i\le X_i<q_i+\varepsilon\)，\(\bar q\) 是样本均值下界；实现还记录非精确取整的行数，给出更窄的样本均值上包络。没有输出任何 per-world 数值。

整数累加得到精确网格方差：

\[
V_n(q)=\frac{n\sum_i z_i^2-(\sum_i z_i)^2}{n(n-1)S^2}.
\]

写 \(e_i=X_i-q_i\)，则 \(0\le e_i<\varepsilon\)。任意一对的真实差值 \(d=X_i-X_j\) 满足 \(|d|\le L\)，误差差值 \(h=e_i-e_j\) 满足 \(|h|<\varepsilon\)。于是

\[
d^2-(d-h)^2=2dh-h^2\le2L\varepsilon.
\]

把所有无序对求和并除以 \(n(n-1)\)，得到确定性界

\[
V_n(X)\le V_n(q)+L\varepsilon=:V^+.
\]

实现对 \(2V^+\ell/n\) 使用整数平方根，再向上取一个 80-bit dyadic 步长。设所得上界为 \(r^+\)，最终保存的下界是精确有理数

\[
B=\bar q-r^+-\frac{7L\ell}{3(n-1)}.
\]

每个数值改动都只会使下界更保守；判定 B>0 使用精确分数。JSON 中 `display` 仅用于阅读，`exact` 才是判断依据。原 Hoeffding 的半径按其既有向上舍入算法核对；它的样本均值与下界外包络与新结果进行一致性核对，没有改写原统计结果。

## 解释边界

这是一套单独具有 95% family 覆盖的次级下界。原预注册 Hoeffding 也保留其原来的 family 保证；没有把两者逐项取最大后声称共同 95% 覆盖。观察到 96 项均变紧只是对固定输出的描述，不用于改变方法、候选、世界、统计方向或显著性阈值。

保证针对冻结生成器及固定历史条件下的两个域等权混合总体。它不是市场收益保证。没有由本下界推出总体 CVaR、总体 J/NDU、四预算同时通过、域内总体优势或全参数空间最优。具体调用次数减少也不能单独证明 NDU 提升。
