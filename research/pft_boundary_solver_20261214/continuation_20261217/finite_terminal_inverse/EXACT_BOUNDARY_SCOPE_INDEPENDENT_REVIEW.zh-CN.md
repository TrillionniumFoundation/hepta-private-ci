# 精确边界计算范围：独立归约审阅

## 审阅对象与结论

已逐节读取 EXACT_BOUNDARY_COMPUTATIONAL_SCOPE.zh-CN.md。审阅时原件为 6869 bytes，本地 Git object ID **47357f95631fb089e3c63b788cac9e178b5edbfe**，SHA256 **1ed7b3076e7c28c2f25b15555aec54d13d741a04a7805821bd57fbe2b383e748**。未修改原件，没有进行速度实验。

**没有数学阻断。** 该文正确限定紧凑描述、精确控制概率求值与多项式总工作；没有声称 P≠NP 已获证明，没有把这个有限离散子类等同于当前自然文本 readout 实验。以下把必要的表示条件和常数写开，供后续引用。

## 1. 硬／软归一化的计数嵌入

d 个公平二值 Cell 按固定次序各写一次，参考终端均匀于 \(\{0,1\}^d\)。过程由 O(d) 个已知局部规则给定，时间为 d；扩展成完整联合 Markov 表确实需要指数状态数。参考独立性与完整状态表小是不同假设。

给定已知 CNF \(\phi\)，令 \(N_\phi\) 为满足赋值数：

\[
p_1=N_\phi/2^d,\qquad
Z=\tfrac12+\tfrac12N_\phi/2^d.
\]

因此精确概率／软分区函数给出 \(N_\phi=2^dp_1=2^d(2Z-1)\)。软 likelihood 仅用两个固定有理值 \(\{1/2,1\}\)，不依赖无界权重、奇异分母或任意实数精度输入。若写成 cost，其值为 \(\{0,\log2\}\)；归约可以直接把有理 likelihood 作为输入，毋须假设一个超越数 oracle。

硬目标 \(\phi=1\) 的不可达情况由不可满足实例引起；第 4 节 selector 构造恰好排除了这项技术分支。因此不能把整个结论误读为仅对会拒绝的输入成立。

## 2. 首步概率：一次控制求值足以计数

加入首先写入的公平 bit b，取 \(\psi=(b=0)\lor\phi\)。若 \(\phi=\bigwedge_a C_a\)，则

\[
\psi=\bigwedge_a(\neg b\lor C_a),
\]

仍是多项式长度 CNF，没有改变问题表示族。b=0 时 likelihood 恒为 1，b=1 时其期望为 \(1/2+N_\phi/2^{d+1}\)。故

\[
q_0=Q^*(b=0)
=\frac1{3/2+N_\phi/2^{d+1}}
=\frac{2^{d+1}}{3\cdot2^d+N_\phi},
\quad \frac12\le q_0\le\frac23.
\]

反解为

\[
N_\phi=2^d(2/q_0-3).
\]

分子分母均有 O(d+1) 个二进制位，约分只会减小表示；反解是多项式 bit 运算。任意一个从该紧凑输入精确给出首步概率的统一算法，若其总工作是多项式，就通过一次调用给出 #SAT 的精确计数。

严谨的输出约定应是**给出可读的二进制有理分子／分母，或在多项式工作内能实际求值的等价精确表示**。仅返回含未求和指数枚举、#SAT 符号或黑盒 partition function 的公式，不属于这里已计算出首步概率的算法。该澄清与原稿要区分“闭式表述”和“实际求解”的目的相同。

此处 #P-hard 是关于多项式时间 oracle／函数归约的陈述，不等于证明不存在多项式算法，更不等于证明每一个具体模型实例都困难。

## 3. ReLU 布尔嵌入

在固定常量输入 1 上，把 d 个可写权重限制为 \(\{0,1\}\)，其余网络参数固定。正／负文字为 \(\theta_j\) 与 \(1-\theta_j\)，其值都为 0 或 1。一个子句的文字和 s 是非负整数：

\[
c=s-\operatorname{ReLU}(s-1)
=\begin{cases}0&s=0,\\1&s\ge1.\end{cases}
\]

若需要没有 skip connection 的标准层状实现，可以把 s 写成 \(\operatorname{ReLU}(s)\)，再线性组合两路；结果 c 非负，后接 ReLU 也不改变值。对 m 个子句，

\[
\operatorname{ReLU}\!\left(\sum_a c_a-(m-1)\right)
\]

恰为其 AND。空子句、重复文字、正反文字并存都不会破坏该二值域恒等式；m=0 时空 CNF 输出 1。大小、连边数和固定整数权重的编码位数都是公式长度的多项式。

这个构造明确包含离散可写权重和已知参考 bit 更新。它不自动嵌入当前 Pythia 的连续强凸 readout，不对一般 continuous-prior Transformer 宣称相同下界，也不证明每种近似训练都困难。原稿的范围限制正确。

## 4. 可选的精度推论，不涉及常数精度下界

原稿正确没有把精确困难直接外推为任何近似困难。还可精确区分两种近似要求。

设有一个确定保证的有理近似 \(\widehat q\)，满足
\(|\widehat q-q_0|<2^{-d-4}\)。先把它截到 \([1/2,2/3]\)，不增加误差，记结果为 \(\widetilde q\)。在该区间，

\[
\left|\frac{d}{dq}\,2^d(2/q-3)\right|
=\frac{2^{d+1}}{q^2}\le2^{d+3}.
\]

故由 \(\widetilde q\) 反解的实数 \(\widehat N=2^d(2/\widetilde q-3)\) 满足
\(|\widehat N-N_\phi|<1/2\)，取最近整数就精确恢复计数。

所以若一个算法对所有这类输入都以多项式于输入长度和 \(\log(1/\delta)\) 的工作、带确定性误差保证，计算任意精度 \(\delta\) 的首步概率，那么取 \(\delta<2^{-d-4}\) 同样给出精确计数。这里所需绝对误差随 d 指数缩小，虽然表示精度只需 O(d) 位。**这不是常数精度的困难证明**；也没有自动得到随机近似、相对误差或平均情形的下界。该段是本审阅的直接算术推论，不是一次数值实验。

## 5. 方法归属与可复核来源

独立打开并核读了 Valiant 的正式论文原排版 PDF，第 2 节给出 #P、FP 和 oracle reducibility，第 3 节定义其 SAT 为计数 CNF 满足赋值，并给出 Fact 1–2 的计数保留归约。出版社页也核对了卷期、页码与 DOI：

Leslie G. Valiant, *The Complexity of Enumeration and Reliability Problems*, SIAM Journal on Computing 8(3), 410–421 (1979), [DOI 10.1137/0208032](https://epubs.siam.org/doi/10.1137/0208032)，[大学提供的原论文](https://www.math.cmu.edu/~af1p/Teaching/MCC17/Papers/enumerate.pdf)。

Cell selector、正 likelihood、首步有理反解与 ReLU 子类是对已有计数背景的直接归约展开；不应标为新的通用复杂性发现。本审阅没有把原稿的高层结论升级为任何未证明的类分离，也没有制造训练成本观察。
