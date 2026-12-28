# 共享控制场的无 QR 假设有理数后验验证

状态：独立数学审阅通过。本稿证明一种小维度、精确 Fraction 后验验证器，不把它称为快速求解器或 native 部署。本稿不改已冻结浮点求解器；实际实现与测试应另有源码及回执。

依据：近恒等收缩定理 blob 4ba9b26ad14d7eb7416ec196e38e088e092d49cf；共享控制全局刻画 blob 810b170d2b6687aab018d8e48568f00a3bfe1909。

## 1. 精确输入与不依赖 QR 的空间

对真实、对齐且同坐标的行对，先用已有精确参考验证共享端点可达性。令
\[
S=XX^\top,\quad B=YX^\top,\quad e=\|Y\|_F^2,\quad
P=SS^\dagger,\quad D=BS^\dagger-P.
\]
此时 P 是秩 r 的对称正交投影，D=DP，且
\[
F(T)X=Y\iff F(T)P=P+D.
\]
必须先检查原始 S/B/e 的配对残差、秩与取向；小 D 本身不能代替这些条件。特别是相同 S/B 而不同 e 的反例仍要被拒绝。

定义实线性空间
\[
\mathcal E=\{N\in\mathbb R^{d\times d}:NP=N\}
\]
以及
\[
H(N)=(\Phi(N)-I)P,\qquad
\Phi(N)=e^{N-N^\top}e^{N^\top}.
\]
H(N) 也在 \(\mathcal E\)，且在 \(\mathcal E\) 上 \(DH_0[E]=EP=E\)。右乘 P 的谱范数至多为 1，因此原 Fréchet 界直接给出
\[
\|DH_N-I\|_{\mathcal E,F\to F}\le
3(e^{3\rho}-1)\le \bar q:=585/1984<1,
\quad \rho=1/32,\quad\|N\|_F\le\rho. \tag{1}
\]
该导数界没有额外 sqrt(r) 因子。sqrt(r) 只在之后的指数截断误差右乘 P 时出现。

若 \(\|D\|_F^2\le49/102400\)，映射
\[
\mathcal T(N)=N+D-H(N)
\]
保持 \(\mathcal E\cap\{\|N\|_F\le\rho\}\)，并严格收缩。唯一固定点 \(N_*\) 是该端点约束的唯一全局最小能量控制的时间归一化初值。这里可以在证明中选取任一正交 U 将 N 与 Gamma U^T 对应，但验证器完全不需要计算 U。

## 2. 证书针对精确投影后的候选

把任意有限 binary64 候选矩阵逐元素用 Fraction.from_float 转成精确有理数矩阵 \(N_{\rm raw}\)，再用精确 P 构造
\[
\widehat N=N_{\rm raw}P.
\]
于是 \(\widehat NP=\widehat N\) 是精确恒等式，不依赖数值 QR 或其正交性误差。该右投影也是 Frobenius 正交投影，故不会增大范数。但仍须实际检查
\[
\boxed{\|\widehat N\|_F^2\le1/1024.} \tag{2}
\]
如果 (2) 不成立，当前局部后验界不适用；不能把此失败改写成端点不可达。

证书描述的是 \(\widehat N\) 所生成的场，未必是原始浮点 \(N_{\rm raw}\) 的场。必须保存和绑定 \(\widehat N\) 的规范有理数表示。如果仍执行原 raw 候选，至少应报告精确投影距离 \(\|N_{\rm raw}-\widehat N\|_F\)，并另外推导其作用。若 raw 也位于同一范数球内，可用三角不等式把投影距离加到参数误差界；不能悄悄把两个候选当成相同。

## 3. 八次多项式残差与严格尾界

所有下式中的 N 都必须是已投影且通过 (2) 的 \(\widehat N\)。令
\[
Q_8(Z)=\sum_{j=0}^8Z^j/j!,\qquad
L_8=Q_8(\widehat N-\widehat N^\top)Q_8(\widehat N^\top),
\]
并使用精确有理数运算计算
\[
R_8=D-(L_8-I)P,\qquad
s_R=\sum_{i,j}(R_8)_{ij}^2. \tag{3}
\]
先前的纯截断界已严格证明
\[
\|\Phi(\widehat N)-L_8\|_2<2^{-54}. \tag{4}
\]
因此真实端点算子残差满足
\[
\|D-H(\widehat N)\|_F
\le\sqrt{s_R}+\sqrt r\,2^{-54}. \tag{5}
\]
这里使用 \(\|P\|_F=\sqrt r\)。没有使用浮点残差、数值 QR、数值矩阵指数或数值 rank 作为证明前提。

闭球内 H 的下 Lipschitz 界由 (1) 给出：
\[
(1-\bar q)\|\widehat N-N_*\|_F
\le\|H(\widehat N)-H(N_*)\|_F.
\]
结合 H(N*)=D：
\[
\boxed{\|\widehat N-N_*\|_F
\le\frac{\sqrt{s_R}+\sqrt r\,2^{-54}}{1-585/1984}.} \tag{6}
\]
这是精确参数误差证书；它不声称一般有理候选已精确满足超越端点方程。

## 4. 只用整数 isqrt 得到有理数上界

给定非负有理数 \(s=a/b\)（a>=0,b>0）及精度整数 k>=0，要返回
\(u\ge\sqrt s\)，可取：

1. \(t=a\,2^{2k}\)；
2. \(m=\operatorname{isqrt}(t\mathbin{//}b)\)；
3. 若 \(m^2b<t\)，令 \(m\leftarrow m+1\)；
4. 返回 \(u=m/2^k\)。

因为 \(\lfloor\sqrt{\lfloor t/b\rfloor}\rfloor
=\lfloor\sqrt{t/b}\rfloor\)，此算法满足
\[
u^2\ge s,\qquad 0\le u-\sqrt s<2^{-k}
\]
（遇到精确平方根时误差为零）。全部比较和除法都是整数/有理数运算；不得先调用 float sqrt 再向上取整。

分别求 \(\bar r_R\ge\sqrt{s_R}\)、
\(\bar r_{\rm rank}\ge\sqrt r\)，即可返回完全有理的
\[
\varepsilon_N=
\frac{1984}{1399}
\bigl(\bar r_R+\bar r_{\rm rank}2^{-54}\bigr). \tag{7}
\]
可以使用 k=96 或 128 等明确固定精度。较小 k 仍保证正确，只会给较松的界。也可以用 ceil(sqrt(r)) 作为整数秩因子上界，但必须如实接受其保守程度。

“证书有效”与“达到请求精度”是两个状态。任何通过前提的球内候选都能获得有效界，但一个较差候选的 \(\varepsilon_N\) 可能很大。只有精确比较 \(\varepsilon_N\le\varepsilon_{\rm requested}\) 后，才能称所请求的精度已获证。

r=0 时，P=D=widehat N=0，精确最优场为零，可直接返回零误差。对其他 r 的 identity 情形，若 widehat N=D=0，也可以用 Phi(0)=I 的解析特例返回零误差。一般固定八次尾界会产生保守的非零精度底限；要认证更高精度，应增加次数并重新使用明确尾界，不能把固定尾界忽略。

## 5. 从初始矩阵证书到整个连续参数场

令正时间 T 为证书所绑定的精确有理数，或明确绑定的 finite float 的精确 Fraction 值。候选场和最优场都按已证明 geodesic 公式定义。对于 \(s=t/T\in[0,1]\)，有
\[
\|\widehat F(t)-F_*(t)\|_F
\le s(1+\bar q)\varepsilon_N. \tag{8}
\]
这是对精确实矩阵指数所定义的流的界；实际浮点指数求值误差仍须另加。

还可以直接认证整个控制场。令
\(Q_N(s)=e^{s(N-N^\top)}\)。因为两个指数的生成元均反对称，Duhamel 恒等式给出
\[
\|Q_N(s)-Q_{\widetilde N}(s)\|_2
\le2s\|N-\widetilde N\|_F.
\]
分解 \(Q_NNQ_N^\top-Q_{\widetilde N}\widetilde NQ_{\widetilde N}^\top\)，使用两者正交性和 \(\|\widetilde N\|_F\le\rho\)，得到
\[
\boxed{\|\widehat A(t)-A_*(t)\|_F
\le\frac{1+4s\rho}{T}\varepsilon_N
\le\frac{9}{8T}\varepsilon_N.} \tag{9}
\]
这使“参数场误差”具有明确的、全时间区间有效的数学含义，而非只检查一个终态矩阵。

候选 geodesic 的能量是有理数
\(\widehat E=\|\widehat N\|_F^2/(2T)\)，并且
\[
|\,\widehat E-E_*\,|\le\frac{\rho}{T}\varepsilon_N. \tag{10}
\]
由于近似候选未必严格满足端点，不能无条件称 \(\widehat E\) 是最优能量上界。有效区间为
\[
E_*\in
[\max(0,\widehat E-\rho\varepsilon_N/T),
 \widehat E+\rho\varepsilon_N/T].
\]

## 6. 可进一步认证原行端点误差，无需原行重新传输

在真实配对行的前提下，PX=X，且 \((P+D)X=Y\)。因此
\[
\|\widehat F(T)X-Y\|_F
\le \|R_8X\|_F+2^{-54}\|X\|_F.
\]
两个平方范数都由精确 S 决定：
\[
\|R_8X\|_F^2=\operatorname{tr}(R_8SR_8^\top),\qquad
\|X\|_F^2=\operatorname{tr}S.
\]
于是同一个 isqrt 上界函数给出有理数证书
\[
\boxed{
\|\widehat F(T)X-Y\|_F
\le
\operatorname{upperSqrt}(\operatorname{tr}(R_8SR_8^\top))
+2^{-54}\operatorname{upperSqrt}(\operatorname{tr}S).
} \tag{11}
\]
这个行端点误差界的尾项不再带 sqrt(r)，因为直接用谱范数尾界作用于 X。它能把参数误差证书与具体行集合的尺度连接起来，但仍不能认证行来源、身份、重叠或 LLM 实际非线性 forward。

## 7. 需要保留的边界和实现验收

实现应把下列状态分开：

- 原始真实行模型的可达性条件失败。
- 可达但超出已证明的局部 D 范围。
- 当前候选投影后超出 N 范数球。
- 合法候选得到有效误差界，但未达到请求精度。
- 有理运算的内存、位宽或时间预算不足，验证 unresolved。
- 请求精度得到严格有理数上界认证。

小维度后验验证器无需借用 float sqrt、数值正交基或数值指数；但其 Fraction 分子分母和矩阵乘法成本可能很大。有限工作量/内存预算只能作为明确工程限制；达到限制不证明数学不可行。

建议至少保留这些有意义的回归：

1. isqrt 上界在零、精确平方、一般非平方和逼近平方边界时的整数不等式。
2. identity 与 r=0 的精确零结果。
3. 合法但错误的零候选：有有效大误差界，不能标成请求的高精度已认证。
4. rank<d 时故意给 raw 候选加入很大的右补空间分量，检查证书绑定投影后的 widehat N，且不会把大投影距离忽略。
5. 精确矩门通过、已知数值候选来自独立解析/ODE oracle，完整证书按有理数生成。
6. 篡改或超范数候选、超局部范围数据、资源预算不足，分别给正确状态。
7. 从同一精确 S 推导的行端点界使用 tr(R8 S R8^T)，不能把负值随手 clamp 为零掩盖输入或算术错误。

当前稿只给数学证明和实现接口；没有宣称上述验证器已经落地或测试通过。本证书缩小的是声明过的共享线性控制模型的计算误差。它不会恢复未知训练历史，也不把 PFT utility/cost 或随机终端条件等同于观测答案，更不自动给出非线性 LLM 的任务收益。

## 8. 审阅结论

根代理提出的无 irrational-U 后验方案在给定条件下成立。关键条件是：S/B/e 前提和精确局部门先通过；每个浮点字确切转换为有理数；候选右乘精确 P；所有多项式残差运算作用于该投影候选；检查其范数球；平方根只取可证明的有理上界；认证对象、请求精度和后续执行误差分别陈述。

式 (6)、(9)、(10)、(11) 分别给出初始参数、整个控制场、最优能量和原行端点的可验证误差接口。数学计算不需要任何关于数值 QR 精度的假设。
