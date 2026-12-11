# 固定特征下的可逆正核直接编辑：可达性、精确保留与解析反例

日期：2026-12-04（America/New_York）。本报告独立推导一个有限而可执行的子问题；没有开始训练、生成 GPU 任务或把解析反例计为实验。基础线性代数来自 Moore–Penrose 逆与正交投影，本文不主张这些恒等式本身新颖。

## 1. 必须先确定反函数的定义域

固定正核
\[
\tau(u)=\int_{[0,1]}e^{-uq}\,\mu(dq),\qquad
z(u)=\frac h{h+\tau(u)},\qquad h>0,
\]
其中 \(\mu\) 为有限非负 active measure，且 \(\mu((0,1])>0\)。由
\[
z'(u)=z(u)(1-z(u))\,\mathbb E_{\mu,u}[q]
\]
得 \(z'(u)>0\) 与 \(z'(u)\le1/4\)。这里 \(\mathbb E_{\mu,u}\) 只对归一化后的 active tilted measure 取期望。

严格单调并不单独保证值域为整个 \((0,1)\)。准确值域是
\[
z(\mathbb R)=\left(0,\frac h{h+\mu(\{0\})}\right).
\]
证明：\(u\to-\infty\) 时，正 \(q\) 质量令 \(\tau\to\infty\)；\(u\to+\infty\) 时，dominated convergence 给 \(\tau\to\mu(\{0\})\)。只有 active measure 没有 \(q=0\) 原子时才得到 \((0,1)\)。

当前连续 occupation kernel 的对角集合为零 Lebesgue measure，符合没有 active \(q=0\) 原子的情况。有限正求积若含额外 active 零点权重 \(c_0>0\)，即使仍严格单调，其上限也只是 \(h/(h+c_0)\)。

如果物理或数值合同只认证 \(u\in[a,b]\)，目标还须位于 \(z([a,b])\)。仅验证少数输入点不等于给整个区间的均匀误差证明。以下定理要求每个目标的反像存在，并明确采用无量纲 preactivation \(u\)；若直接编辑 physical drive \(I\)，相应 Lipschitz 常数变成 \(M/(4D)\)。

## 2. 精确可达性与两种不同的最小范数

约定训练特征矩阵 \(X\in\mathbb R^{d\times n}\)，每列一个样本；目标 \(Y\in z(\mathbb R)^{m\times n}\)，按元素定义
\[
U=z^{-1}(Y).
\]
权重 \(W\in\mathbb R^{m\times d}\) 不受符号、稀疏、量化或范数限制，且本次编辑期间 \(X\) 固定、独立于 \(W\)。bias 若可训练，须明确把常数行并入 \(X\)；此时最小 Frobenius 范数也会按同样权重惩罚 bias。

**定理 1：可达性。**
\[
z(WX)=Y
\quad\Longleftrightarrow\quad
WX=U
\]
由严格单调性成立。而线性方程可解的充要条件为
\[
U=UX^+X,
\]
即 \(U\) 的每行属于 \(X\) 的 rowspace。可解时全部解为
\[
W=UX^++B(I_d-XX^+).
\]

证明充分性只需代入；必要性来自 \(X=X X^+X\)。任一解的差满足 \((W-UX^+)X=0\)，故恰有上述零空间形式。两个部分在 Frobenius 内积下正交，因此唯一最小 Frobenius 权重范数解为
\[
W_{\rm min}=UX^+.
\]

**定理 2：最小改动编辑。** 若已有 \(W_0\)，目标是最小化 \(\|W-W_0\|_F\)，则可达时
\[
W_{\rm edit}
=W_0+(U-W_0X)X^+
=UX^++W_0(I_d-XX^+).
\]
这保留 \(W_0\) 在训练特征没有约束的子空间上的原作用。直接把 \(W_0\) 换成 \(UX^+\) 会抹去这部分作用，不能称为最小 edit。

这两条定理完全以固定 \(X\)、已知 \(U\)、无额外权重约束为前提。例如限制 \(W\ge0\) 后，即使 \(X=[1]\) 且 \(U=[-1]\) 满足 rowspace 条件，精确解 \(W=-1\) 仍不允许。对低秩、稀疏、量化或受限范数更新，也要加入真实约束。

有一个明确正面特例：若真实 teacher 确为同一固定 link 的 \(z(W^\dagger x)\)，目标无误差且 \(\operatorname{rank}X=d\)，则唯一解恢复 \(W^\dagger\)，因而在所有特征向量上与该 teacher 一致。这个结论依赖指定的 teacher class 和正确目标，不能由训练集拟合本身推出。

## 3. 不精确时的误差界与原任务目标

令 \(P=X^+X\)。不满足精确可达性时，
\[
\widehat W=UX^+,\qquad \widehat U=UP
\]
仍是 preactivation least-squares 的最小权重范数解，残差为
\[
E=U-\widehat U=U(I_n-P).
\]
坐标 Lipschitz 给出
\[
|\widehat Y_{ij}-Y_{ij}|\le\frac14|E_{ij}|,
\qquad
\|\widehat Y-Y\|_F\le\frac14\|U(I_n-P)\|_F.
\]
同样适用于向量 \(p\)-norm 和逐元素 max norm。这里没有无条件声称非线性逐元素映射保持矩阵 spectral norm 的同一个界。

这只是输出误差的上界。它没有证明 \(\widehat W\) 最小化 output MSE 或 CE。

**反例 1：inverse least squares 不等于 output MSE/CE 最优。** 取合法的单原子正核 \(h=c=1,q=1\)，即 \(z(u)=1/(1+e^{-u})\)。令 \(X=[1,1]\)、\(Y=[1/2,3/4]\)。inverse targets 为 \(U=[0,\log3]\)，所以
\[
w_{\rm inverse-LS}=\tfrac12\log3,\qquad
p_{\rm inverse-LS}=\frac{\sqrt3}{1+\sqrt3}.
\]
output MSE 的最佳常数预测为均值 \(p_{\rm MSE}=5/8\)，对应 \(w=\log(5/3)\)。这也恰为使用这两个 soft labels 的 binary CE 最优常数。两者不相等：\(3\sqrt3>5\)。

此问题并非只属于 logistic。任一非仿射单调 link 都存在 \(a,b\)，使 \(z((a+b)/2)\ne[z(a)+z(b)]/2\)，同一两样本构造即成立；当前有界非恒定正核不可能在整条实线上仿射。

可以把 inverse-link squared error 明确选为独立 surrogate，它确有解析线性解；必须按这个真实 objective 比较，不能把它写成已解原 CE。

**反例 2：投影不保持已认证输入范围。** 令
\[
X=\begin{bmatrix}1&1&1\\0&1&2\end{bmatrix},\qquad U=[0,0,1].
\]
所有 inverse targets 均在 \([0,1]\)，但 affine least-squares 的预测为
\[
\widehat U=[-1/6,\ 1/3,\ 5/6].
\]
所以预先限制 targets 在认证区间，并不保证投影后的 \(WX\) 留在区间。加上 \(a\le WX\le b\) 形成额外约束；后续 clipping 会改变模型与目标，不能静默插入并仍称为原闭式解。

## 4. 精确保留旧输出的投影定理

设 \(A\in\mathbb R^{d\times r}\) 是待保留 anchor 特征，要求
\[
z((W_0+\Delta W)A)=z(W_0A).
\]
由 link 的严格单调，这等价于 \(\Delta W A=0\)。设
\[
N_A=I_d-AA^+,\quad Z=N_AX,\quad T=U-W_0X.
\]

**定理 3：保留约束下的直接编辑。** 同时满足
\[
\Delta W A=0,\qquad \Delta W X=T
\]
的充要条件为
\[
T=TZ^+Z.
\]
可行时唯一最小 Frobenius 更新为
\[
\Delta W_{\rm min}=TZ^+.
\]

证明：\(\Delta WA=0\) 等价于 \(\Delta W=\Delta WN_A\)，所以 edit 方程化为 \(\Delta WZ=T\)。又 \(\operatorname{col}Z\subseteq\operatorname{range}N_A\)，因此 \(Z^+N_A=Z^+\)，最小范数解自动满足保留约束。全部解可写为
\[
\Delta W=TZ^++B(N_A-ZZ^+).
\]
两个部分正交，故得最小性。

若 anchor 特征张成整个 \(\mathbb R^d\)，则 \(N_A=0\)，只有 \(T=0\) 可行。inverse link 没有凭空产生编辑自由度。此结论与已有 full-rank retention 观察一致，不能作为新跑出的实验。

**反例 3：可行不代表稳定或低成本。** 取 \(d=2\)、\(A=e_1\)、\(X=e_1+\varepsilon e_2\)、\(W_0=0\)、目标 \(U=1\)。对任意 \(\varepsilon>0\)，精确保留 anchor 且达到目标的最小更新是
\[
\Delta W=[0,1/\varepsilon].
\]
它虽然可行，范数却在 \(\varepsilon\downarrow0\) 时发散。需要的是 anchor-null feature 的真实分辨方向及条件数；仅 rowspace 可行性不能保证 locality、数值稳定或其他输入的保留。

若 \(z\) 是三通道 \(F(u)=(z,y_A,y_B)\) 的第一坐标，anchor 上精确保留 \(z\) 会固定同一 \(u\)，从而保留另外两个固定通道。但这仍要求 anchor 输入特征本身在 edit 后保持固定；recurrent network 的 \(X(W)\) 不满足这一前提。

## 5. 分类、深层目标与泛化的边界

**反例 4：有限内点目标也可能不可达。** 带 bias 的
\[
X=\begin{bmatrix}1&1&1\\0&1&2\end{bmatrix},\qquad U=[0,1,0]
\]
要求一个 affine 函数在三个等距点上取 \(0,1,0\)，矛盾。三个 \(Y=z(U)\) 都是合法内点；可逆性没有解决特征表达不足。

精确 soft-target 可达又比分类正确更强。对相同的三个特征点，指定 inverse targets \([-1,1,1]\) 不可由 affine 函数精确达到，但分类标签 \(0,1,1\) 可由 \(u(x)=1.5x-1\) 正确区分。不得把任意指定概率 targets 的 rowspace 失败扩大为整个架构不能分类。

若对各类别使用**同一个**严格递增 \(z\) 作为 score link，
\[
\arg\max_c z(w_c^\top x)=\arg\max_c w_c^\top x.
\]
因此在固定特征上，它的 argmax hypothesis class 仍与线性头相同。各类若用不同 links，此等式不成立，需要另做 calibration/判别分析。

exact one-hot 的 0、1 通常没有有限反像。label smoothing 能提供内点 targets，却选择了新的 surrogate 与 margin，而非自动求得原 hard-label CE 的有限全局解。逐类 \(z\) 也没有天然的 simplex normalization；若输出合同是 softmax probabilities，须保留其真实定义。

对有 winner margin \(\gamma>0\) 的目标 scores，\(\|\widehat Y-Y\|_\infty<\gamma/2\) 足以保持 argmax。上述 \(1/4\) bound 可提供一个充分条件，但它只适用于有已知 margin 的被检查输入，没有自动的全分布结论。

**反例 5：训练集精确插值不确定 unseen 输入。** 训练仅有 \(x=e_1\)、inverse target 为 1，则 \(W_+=(1,B)\) 与 \(W_-=(1,-B)\) 都精确拟合。对 \(x=e_2\)，两者输出分别为 \(z(B)\)、\(z(-B)\)，当 \(B\) 大时接近两个不同端点。最小范数的选择是一个归纳偏好；没有独立数据或 teacher/distribution 假设，就无法确定真实 unseen target。

对完整网络，深层目标 assignment 仍是核心：只有最终监督目标已知，并不意味着每层的 \(Y_\ell\) 已知。编辑前层还会改变后层输入 \(X_\ell\)，使本定理的 frozen-feature 假设失效。若指定完整三通道 targets，每列还必须先落在一维曲线 \(F(\mathbb R)\) 上；由 \(z^{-1}\) 决定的同一个 \(u\) 同时决定 \(y_A,y_B\)，不能独立设置三个通道后逐个求逆。

## 6. 反演条件数与物理核的尾部

由
\[
(z^{-1})'(y)=1/z'(z^{-1}(y))
\]
可见 forward 导数上界 \(1/4\) 不给 inverse 稳定上界。若某认证区间满足 \(z'(u)\ge\eta>0\)，inverse 在其像上才有 \(1/\eta\)-Lipschitz。固定 \(X\) 时，
\[
\|\delta W_{\rm min}\|_F
\le \|\delta U\|_F\|X^+\|_2
\le \eta^{-1}\|\delta Y\|_F\|X^+\|_2
\]
适用于对应内点 perturbations。保留约束下把 \(X^+\) 换成 \(Z^+\)，可能更病态。

finite kernel 若全部 active \(q\ge q_{\min}>0\)，且 \(y\in[\varepsilon,1-\varepsilon]\)，则
\[
z'(u)\ge q_{\min}\varepsilon(1-\varepsilon).
\]
连续 occupation kernel 的 \(q\) 可任意接近 0，不能直接给它套一个不存在的正 \(q_{\min}\)；须在实际输入区间计算或认证下界。

对当前固定有限区间、bounded \(H\) 与内部 reset，强负 drive \(u\to+\infty\) 时，
\[
\tau(u)\sim \frac{M\mathbb E_\kappa[r]}{Du},\qquad
1-z(u)\sim\frac{M\mathbb E_\kappa[r]}{Dh\,u}.
\]
因此真实连续模型的 inverse 满足
\[
z^{-1}(y)\sim
\frac{M\mathbb E_\kappa[r]}{Dh(1-y)}
\quad(y\uparrow1).
\]
这里的系数按给定理论参数为 2600；这是渐近系数，未被当作新实测点或区间误差证书。

若固定有限正求积的 \(q_{\min}>0\)，其 active tail 却按 \(e^{-uq_{\min}}\) 衰减，inverse 对 \(1-y\) 呈对数尺度。于是 finite kernel 与连续模型在极端 target 的 inverse 可严重不同，即使有限已检查输入点的 forward 和 derivative 都相符。根本要求是目标反像留在已验证域，且 inverse 条件数可控。

## 7. 反演算法与成本归属

一般多 \(q\) 的正核尚未由本推导给出解析反函数；写 \(z^{-1}\) 不能算完成反演计算。single-\(q\) 情形有
\[
z^{-1}(y)=\frac{\log(c/h)+\log(y/(1-y))}{q}.
\]
对 finite 多点核，可在认证区间上解单调方程
\[
\operatorname{LSE}_j(\log c_j-uq_j)
=\log h+\log(1-y)-\log y.
\]
有 bracket 时可用 bisection 或 safeguarded Newton；其计算和误差应计入总成本。这里没有开始执行这些求解或训练。

dense pseudoinverse 通常需要 \(O(nd\min(n,d))\) 量级的分解工作及 \(O(nd)\) 特征存储，另有 \(UX^+\) 的乘法、target 反演、retention 投影、输入/特征生成和验证成本。共享一次分解可以帮助多次相同特征编辑，但没有自动证明相对于已优化 SGD/CE solver 或整个 encoder 的 wall-clock 优势。浮点 SVD 的 numerical-rank 截断也须报告，不能混同精确 rowspace 定理。

可明确交付的 non-BP 子问题是：固定特征、固定单调 link、可行的直接 targets 与明示 retention 合同下的线性逆问题，或明示 inverse-link least-squares surrogate。它没有同时求解语义特征、深层 targets、recurrent feedback 和全分布泛化。

## 8. 学术来源与新颖性范围

1. R. Penrose, *A generalized inverse for matrices*, *Proceedings of the Cambridge Philosophical Society* 51(3):406–413, July 1955, [DOI:10.1017/S0305004100030401](https://doi.org/10.1017/S0305004100030401)。[Cambridge 正式记录](https://www.cambridge.org/core/journals/mathematical-proceedings-of-the-cambridge-philosophical-society/article/generalized-inverse-for-matrices/5F4516D6B9989BB6563A4B267CC7D615) 给出矩形矩阵广义逆和线性矩阵方程的基本来源；2008 的 online 日期不是原研究年份。
2. Guang-Bin Huang, Qin-Yu Zhu, Chee-Kheong Siew, *Extreme learning machine: Theory and applications*, *Neurocomputing* 70(1–3):489–501, December 2006, [DOI:10.1016/j.neucom.2005.12.126](https://doi.org/10.1016/j.neucom.2005.12.126)。[正式论文页](https://www.sciencedirect.com/science/article/pii/S0925231206000385) 明确讨论固定随机 hidden nodes 后用 generalized inverse 求 output weights。它是固定特征解析读出已有历史的例子；文中历史 benchmark 的速度主张不构成当前 HCSN、Transformer 或多模态训练的证据。

本报告将这些标准工具专门用于当前正核的值域、三通道兼容性、保留约束和物理 inverse 条件数。所列五个反例、projection-range 例子和公式均为此处解析构造，没有冒充新增测量。当前没有完成足以宣布该整体学习方案普遍新颖的文献优先权论证。
