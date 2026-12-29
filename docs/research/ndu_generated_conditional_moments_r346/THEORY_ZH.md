# 已生成输出的条件矩 NDU：凹性、误差界与两阶段信息约束

状态：SOURCE_ONLY。本文是独立数学证明及实现契约，不运行矩估计、优化、模型、训练、数值包围或 H；不改变任何既有实验、风险参数或费用。当前没有已接入并完成经验验证的条件矩预测头，也没有据本文新增的收益结果。

## 1. 信息、输出、损失与单位

令 \(\mathcal S\) 表示决策时真正可用的公开信息。以下等式在同一条件信息下逐状态成立，条件概率和矩的版本固定；涉及条件 Wasserstein 距离时，目标空间取标准 Borel 空间，使用同一版本的条件律。

基础输出 \(a\) 和已经生成的候选 \(b_1,\ldots,b_n\) 均为 \(\mathcal S\)-可测。目标 \(T\) 尚未揭露；它可以与这些输出相关，不能假设独立。优化混合权重时，目标的条件律保持固定。如果权重本身会改变目标的物理产生机制，本文的固定条件律问题不再适用。

取权重 \(r_k\ge0,\ \sum_k r_k=1\)，定义
\[
\langle x,y\rangle_r=\sum_k r_k x_k y_k,\qquad
\|x\|_r^2=\langle x,x\rangle_r.
\]
可去除 \(r_k=0\) 的坐标，使其成为通常的有限维 Hilbert 范数。令
\[
Q=\{w\in\mathbb R^n:w\ge0,\ \mathbf1^\top w\le1\},\qquad
P_w=a+\sum_i w_i(b_i-a).
\]
因此基础输出的权重为 \(1-\mathbf1^\top w\)，它也是一个合法选项。权重 \(w\) 必须在 \(T\) 揭露前、仅依赖 \(\mathcal S\) 选择。

写 \(d_i=b_i-a\)，并定义
\[
L_0=\|a-T\|_r^2,\quad
B_i=\langle a-T,d_i\rangle_r,\quad
G_{ij}=\langle d_i,d_j\rangle_r.
\]
完整平方损失及终值为
\[
L(w,T)=L_0+2B^\top w+w^\top Gw,\qquad Y(w,T)=-L(w,T).
\tag{1}
\]
这里 \(G\) 是条件确定的 Gram 矩阵，且 \(G\succeq0\)。其交叉项不能删除。

令
\[
Z=(L_0,2B_1,\ldots,2B_n)^\top,\quad
\mu=\mathbb E[Z\mid\mathcal S]=(\mu_0,\mu_b),\quad
\Sigma=\operatorname{Cov}(Z\mid\mathcal S),\quad e(w)=(1,w)^\top.
\tag{2}
\]
要求条件二阶矩有限；后文取输出和目标位于单位立方体时，这一要求自动成立。特别地，\(\mu_b\) 已包含系数 \(2\)。如果误差界定义在裸 \(\mathbb E B\) 上，对应项必须乘 \(2\)。

时间 \(h>0\) 与固定风险率 \(\beta\ge0\) 属于物理/偏好契约：
\[
F_h(Y)=\mathbb E[Y\mid\mathcal S]
-h\beta\left(\sqrt{1+\operatorname{Var}(Y\mid\mathcal S)/h}-1\right).
\tag{3}
\]
费用 \(c\) 在下文表示本阶段完整新增的效用成本；若输入为每单位时间费率 \(\bar c\)，必须先按真实时间形成 \(c=h\bar c\)，不得重复乘 \(h\)。已支付的生成费用须留在原支付阶段，不能因之后 \(w_i=0\) 退款。

## 2. 条件矩公式是原目标的恒等式

由于 \(w^\top Gw\) 在 \(\mathcal S\) 下确定，
\[
\mathbb E L=\mu_0+\mu_b^\top w+w^\top Gw,\qquad
\operatorname{Var}(L)=e^\top\Sigma e.
\]
取负号不改变方差，故
\[
\boxed{\Phi(w)=F_h(Y(w,T))
=-\mu_0-\mu_b^\top w-w^\top Gw
-h\beta\left(\sqrt{1+e^\top\Sigma e/h}-1\right).}
\tag{4}
\]
这不是用矩近似替代原风险函数；在已声明的损失和固定条件律下，它是精确恒等式。若输入的是预测矩，得到的只是该预测矩定义的目标，除非另有真实矩误差界。

\(\Sigma\) 必须包含 \(L_0\) 的方差、它与 \(2B\) 的交叉协方差以及 \(2B\) 的完整协方差。即使某个模型只输出均值，不能据此将遗漏协方差视作零。

## 3. 全域凹性、精确 Hessian 与曲率下界

记
\[
s(w)=\sqrt{1+e^\top\Sigma e/h},\quad
v(w)=(\Sigma e)_b,\quad C=\Sigma_{bb}.
\]
由 \(\Sigma\succeq0\)，有 \(s\ge1\)。逐式微分得到
\[
\nabla\Phi=-\mu_b-2Gw-\beta v/s,
\tag{5}
\]
\[
\boxed{-D^2\Phi=2G+\frac{\beta C}{s}
-\frac{\beta vv^\top}{h s^3}.}
\tag{6}
\]

为证明后两项半正定及更强下界，任取 \(u\in\mathbb R^n\)，令 \(\tilde u=(0,u)\)。半正定矩阵诱导的 Cauchy–Schwarz 不等式给出
\[
(u^\top v)^2=(\tilde u^\top\Sigma e)^2
\le(\tilde u^\top\Sigma\tilde u)(e^\top\Sigma e)
=(u^\top Cu)\,h(s^2-1).
\]
即
\[
vv^\top\preceq h(s^2-1)C.
\]
代回式 (6)：
\[
\boxed{-D^2\Phi\succeq 2G+\frac{\beta C}{s^3}\succeq2G.}
\tag{7}
\]
因此，只要 \(G,\Sigma\succeq0\)，任意 \(\beta\ge0\) 都得到凹目标。这里不要求 \(\beta<1\)。

在 \(Q\) 上，\(\|w\|_2\le\|w\|_1\le1\)，故 \(\|e\|_2^2\le2\)。定义
\[
s_{\max}=\sqrt{1+2\|\Sigma\|_{\mathrm{op}}/h}.
\]
则 \(1\le s(w)\le s_{\max}\)，并且
\[
-D^2\Phi(w)\succeq
2\left(G+\frac{\beta C}{2s_{\max}^3}\right).
\tag{8}
\]
任何满足
\[
0<m\le\lambda_{\min}\left(G+\frac{\beta C}{2s_{\max}^3}\right)
\tag{9}
\]
的已验证数，都是本文约定下的曲率参数：\(-D^2\Phi\succeq2mI\)。一个更粗的充分条件是 \(G\succeq mI\)。

紧 \(Q\) 上的连续目标必取得最大值。若 \(m>0\)，最大权重唯一；若仅半正定，则不能声称唯一。退化情形包括 \(\beta=0\)、\(\Sigma=0\) 或多个完全重复输出，均须保留。若可行集是低维 face，只需在其仿射切空间给正曲率；不能把该相对曲率当作全空间最小特征值。

式 (9) 的真实数值下界仍需独立的谱/包围依据。本文没有实际计算它，也没有借用别的 NDU 域上的 \(\mu\)。

## 4. 精确 SOCP 形式

取任意真实因子
\[
L_G^\top L_G=G,\qquad L_\Sigma^\top L_\Sigma=\Sigma.
\]
允许矩阵奇异及低秩因子。本文旋转二阶锥约定为
\[
\operatorname{Rot}(x,y,z):\quad x\ge0,\ y\ge0,\ 2xy\ge\|z\|_2^2.
\]
最大化式 (4) 等价于
\[
\begin{array}{ll}
\text{最小化}_{w,q,t}
& \mu_b^\top w+q+h\beta t\\
\text{满足}
& w\ge0,\quad \mathbf1^\top w\le1,\\
& \operatorname{Rot}(q,1,\sqrt2 L_Gw),\\
& \left\|\left(1,L_\Sigma e(w)/\sqrt h\right)\right\|_2\le t.
\end{array}
\tag{10}
\]
第一锥约束恰给 \(q\ge w^\top Gw\)，第二个给 \(t\ge s(w)\)。因 \(q\) 的目标系数为 \(1\)，最优时可取等号；\(\beta>0\) 时 \(t\) 也可取等号。因此
\[
\max_Q\Phi=-\mu_0+h\beta-\min(10).
\tag{11}
\]
若另有固定费用 \(c\)，在右端再减 \(c\)。\(\beta=0\) 时可删除 \(t\) 及其约束，得到通常的凸二次问题；不需要人为赋予 \(t\) 唯一值。

不能将第二锥约束平方后写成一个不定二次不等式，便称其是标准凸 QCQP 的凸二次约束。正确的凸性来自上述范数锥及 \(t\ge0\) 的整体几何。

数值分解若只能证明 \(\widehat L_G^\top\widehat L_G\) 近似 \(G\)，就必须将其误差计入矩阵误差预算；同理适用于 \(\Sigma\)。奇异矩阵不允许静默加对角正则后仍声称原问题等价。

## 5. 一阶支持 gap、KKT 与距离界

令 \(g=\nabla\Phi(w)\)。simplex 的精确支持函数为
\[
h_Q(g)=\max\{0,\max_i g_i\}.
\]
定义
\[
\boxed{\Gamma(w)=\max\{0,\max_i g_i\}-g^\top w.}
\tag{12}
\]
对真实可行 \(w\)，有 \(\Gamma\ge0\)。凹性给出
\[
0\le\max_Q\Phi-\Phi(w)\le\Gamma(w).
\tag{13}
\]
这里包括 \(w=0\) 的基础输出，不得把支持函数中的 \(0\) 删去。若只允许某个激活集合，最大值仅遍历该 face 允许的坐标；若可行域另有限制，必须改用那个真实域的支持函数。

KKT 可写为：存在 \(\ell\ge0,\eta_i\ge0\)，满足
\[
g=\ell\mathbf1-\eta,\qquad
\eta_iw_i=0,\qquad
\ell(\mathbf1^\top w-1)=0.
\tag{14}
\]
对本可微凹问题，这与全局最优的一阶变分条件等价；无需从求解器标签推断。

若 \(-D^2\Phi\succeq2mI,\ m>0\)，令 \(w^*\) 为唯一最大点、\(d=w-w^*\)。强反单调性和最优变分不等式分别给
\[
(g(w)-g(w^*))^\top d\le-2m\|d\|^2,\qquad
g(w^*)^\top d\le0.
\]
因此
\[
g(w)^\top(w^*-w)\ge2m\|d\|^2,
\]
又因 \(\Gamma\) 是所有可行方向的最大一阶改善，
\[
\boxed{\|w-w^*\|_2^2\le\Gamma(w)/(2m).}
\tag{15}
\]
若 \(m=0\)，式 (13) 仍可用，式 (15) 不可用。

实际梯度若只有区间 \(g_i\in[g_i^-,g_i^+]\)，利用 \(w_i\ge0\) 可保守取
\[
\Gamma^+=\max\{0,\max_i g_i^+\}-(g^-)^\top w.
\]
还须外向处理点积和可行性；略微违反预算的浮点 \(w\) 不能被当作真正可行点直接套式 (13)。

## 6. 矩误差、完整费用误差与真 NDU regret

在同一信息、输出、可行域和 \(h,\beta\) 下，比较真实矩与预测/数值矩。假定两端 \(G,\widehat G,\Sigma,\widehat\Sigma\) 都半正定，并有
\[
|\mu_0-\widehat\mu_0|\le e_0,\quad
\|\mu_b-\widehat\mu_b\|_\infty\le e_b,\quad
\|G-\widehat G\|_{\mathrm{op}}\le e_G,\quad
\|\Sigma-\widehat\Sigma\|_{\mathrm{op}}\le e_\Sigma.
\]
这里 \(e_b\) 是含 \(2B\) 的线性系数误差；若给的是 \(\|\mathbb EB-\widehat{\mathbb EB}\|_\infty\)，要用 \(2e_b\)。

对任意 \(w\in Q\)，均值项误差至多 \(e_0+e_b\)，Gram 项误差至多 \(e_G\)。记 \(x=e^\top\Sigma e,\hat x=e^\top\widehat\Sigma e\)，两者非负，故
\[
h\beta\left|\sqrt{1+x/h}-\sqrt{1+\hat x/h}\right|
=\frac{\beta|x-\hat x|}
{\sqrt{1+x/h}+\sqrt{1+\hat x/h}}
\le\frac{\beta}{2}e_\Sigma\|e\|^2
\le\beta e_\Sigma.
\]
于是
\[
\boxed{\sup_Q|\Phi-\widehat\Phi|
\le\varepsilon_\Phi:=e_0+e_b+e_G+\beta e_\Sigma.}
\tag{16}
\]
即使已生成输出被认为固定，形成 \(G\) 的数值归约仍可能有误差，不能自动令 \(e_G=0\)。

设真实完整费用 \(c(w)\) 与预测费用满足 \(\sup_Q|c-\hat c|\le e_c\)，令
\[
R=\Phi-c,\qquad\widehat R=\widehat\Phi-\hat c.
\]
若同一真实可行 \(\hat w\) 的预测净目标 gap 有已验证上界
\[
\sup_Q\widehat R-\widehat R(\hat w)\le\delta,
\]
则逐项加减给出
\[
\sup_QR-R(\hat w)\le2(\varepsilon_\Phi+e_c)+\delta.
\tag{17}
\]
此误差论证不要求费用凸；但式 (10)、(12) 用于证明预测净目标 gap 时，费用必须是对应固定常数，或有另行处理的凸成本和梯度。

固定共同 driver
\[
H_h(v)=(1+h\rho)v+h\lambda\log\cosh v,\qquad \rho>\lambda\ge0
\]
满足
\[
H_h'(v)\ge d_H:=1+h(\rho-\lambda)>0.
\]
它严格递增、满射，且逆的全局 Lipschitz 常数不超过 \(1/d_H\)。所以对真 NDU 值
\[
U(w)=H_h^{-1}(R(w))
\]
有
\[
\boxed{\sup_QU-U(\hat w)
\le\frac{2(\varepsilon_\Phi+e_c)+\delta}{1+h(\rho-\lambda)}.}
\tag{18}
\]
费用必须同口径完整计入。改变 \(h,\rho,\lambda,\beta\)、目标条件律或可行集后，不能继续引用式 (18) 而遗漏其变化误差。不同激活动作具有不同 driver 时，须逐动作转换价值，再比较真正价值。

式 (16)–(18) 是条件性数学界。PSD、源 hash、预测 loss 下降、求解器正常退出都不构成 \(e_0,e_b,e_G,e_\Sigma,e_c,\delta\) 已经取得的证据。

## 7. 从目标条件律的 Wasserstein 误差得到统一目标误差

本节额外要求所有 \(a,b_i,T,T'\in[0,1]^d\)，范数归一化如第 1 节。由 \(Q\) 的凸混合结构，\(P_w\in[0,1]^d\)，因此损失在 \([0,1]\)。

对固定 \(P_w\)，
\[
|L(w,T)-L(w,T')|
=|\langle T-T',T+T'-2P_w\rangle_r|
\le2\|T-T'\|_r.
\tag{19}
\]
输出或目标越出这个立方体时，常数 \(2\) 必须重新证明，不能继续沿用。

取真实/预测条件目标律的任意同信息耦合。若
\[
\big(\mathbb E[\|T-T'\|_r^2\mid\mathcal S]\big)^{1/2}\le W,
\]
则所有 \(w\in Q\) 同时满足
\[
\|L-L'\|_{L^2(\mathcal S)}\le2W.
\]
均值差不超过该 \(L^2\) 距离。中心化是 Hilbert 空间中到常数正交补的正交投影，因此
\[
|\operatorname{sd}(L)-\operatorname{sd}(L')|
\le\|(L-\mathbb EL)-(L'-\mathbb EL')\|_2
\le\|L-L'\|_2.
\tag{20}
\]
对 \(0\le L\le1\)，
\[
\operatorname{Var}(L)\le\mathbb EL-(\mathbb EL)^2\le1/4,
\]
故两端标准差都不超过 \(1/2\)。

令
\[
\mathcal R(\sigma)=h\beta(\sqrt{1+\sigma^2/h}-1).
\]
其导数非负、递增，并满足
\[
\mathcal R'(\sigma)=\frac{\beta\sigma}{\sqrt{1+\sigma^2/h}}
\le\kappa_h:=\frac{\beta}{2\sqrt{1+1/(4h)}}.
\tag{21}
\]
结合均值与标准差误差：
\[
\boxed{\sup_Q|\Phi-\Phi'|\le2(1+\kappa_h)W.}
\tag{22}
\]
取耦合距离的下确界，式 (22) 适用于同条件律的 \(W_2\) 上界；若最优耦合未显式提供，可先用 \(W_2+\epsilon\) 耦合再令 \(\epsilon\downarrow0\)。

这里 \(G\) 在两边相同，因为输出已固定。若输出、归约或费用另有误差，须另外计入，且不重复计算已经包含在律误差里的均值/协方差误差。本文没有估计任何真实条件 \(W_2\)，没有把有限样本训练误差当作 \(W\)，也没有给任何预测头赋予经验资格。

## 8. 两阶段有限动态问题的严格信息结构

在公开初态 \(S_0\) 下，先从有限合法集合选择激活动作 \(z\)。该动作决定实际生成过程、真实成本 \(c_{0,z}\)、实际时钟 \(h_{0,z}\) 及剩余预算转移。先支付的成本不可由后验混合反抵。

之后观察有限状态 \(S_1^z\)。它包含已生成输出、公开生成状态、已用时间和剩余预算；其状态可观察性须来自实际过程。未知目标 \(T\) 仍未揭露。对每个 \((z,s)\)，权重只能是 \(w_z(s)\in Q_z(s)\)，其中 \(Q_z(s)\) 是合法输出的紧 simplex face。不能根据不可见的目标、隐藏 world label 或未来状态选择权重。

第 1 阶段的矩取同一真实条件律
\[
\mathcal L(T\mid S_0,z,S_1^z=s).
\]
激活可以改变该条件律和输出质量；它们均必须进入此动作自己的模型，不能跨动作复制矩。定义固定公开后续成本 \(c_{1,z}(s)\)、真实时钟及 driver \(H_{1,z,s}\)，则
\[
V_{1,z}(s)=\max_{w\in Q_z(s)}
H_{1,z,s}^{-1}\big(\Phi_{z,s}(w)-c_{1,z}(s)\big).
\tag{23}
\]
因为 driver 递增，这等价于先最大化内部净目标。每个 \(Q_z(s)\) 紧、目标连续，故最大值取得。有限状态下逐状态选一个确定的最大点，就得到合法公开可测策略；非唯一时可采用事先固定、与目标真值无关的 tie 规则。没有使用不可测的跨状态选择。

设 \(p_{z,j}=\Pr(S_1^z=s_j\mid S_0,z)\) 是固定公开转移律。对 continuation 向量 \(y\)，定义原有限风险算子
\[
F_{0,z}(y)=\sum_jp_{z,j}y_j
-h_{0,z}\beta_{0,z}
\left(\sqrt{1+\operatorname{Var}_{p_z}(y)/h_{0,z}}-1\right).
\]
在下面第 9 节的单调性条件下，
\[
V_{0,z}=H_{0,z}^{-1}
\big(F_{0,z}(V_{1,z}(S_1^z))-c_{0,z}\big),\qquad
V_0=\max_zV_{0,z}.
\tag{24}
\]
有限外层最大值同样取得。

证明动态最优替代时，对任何合法后验策略 \(\pi\)，都有
\(V_{1,z}(s_j)\ge U_{1,z}^{\pi}(s_j)\)。
只有当 \(F_{0,z}\) 在包含这些向量的共同区间上坐标单调，才能推出
\[
F_{0,z}(V_{1,z})\ge F_{0,z}(U_{1,z}^{\pi}),
\]
再由 \(H_{0,z}^{-1}\) 递增推出全局两阶段最优。内层式 (4) 对任意高 \(\beta\) 凹，不能代替这个独立的外层单调性前提。

式 (24) 的 \(c_{0,z}\) 是在 \(S_0,z\) 下确定的完整成本；若成本在后续状态中才随机揭露，必须保留它与 continuation 的联合分支，不能只减平均成本。其 \(h_{0,z}\) 也必须是在该初态和动作下固定的真实阶段时钟。若期间时长随机且完成时才公开，不能把它换成平均时长后仍称式 (24) 精确；须另建保留真实 clock 的公共事件/分支递归。额外的随机化策略、连续观察、生成中途控制或跨状态共享参数限制，也须作为明确的可行策略族另外建模，不能由当前有限 deterministic 表自动覆盖。

## 9. 外层单调性、非扩张与误差传播

设所有被比较 continuation 都位于同一公共区间 \(I=[\ell,u]\)，宽 \(R=u-\ell\)。写 \(m_y=\sum p_jy_j\)、\(s_y=\sqrt{1+\operatorname{Var}_p(y)/h}\)。逐项微分：
\[
\frac{\partial F_h}{\partial y_j}
=p_j\left(1-\frac{\beta(y_j-m_y)}{s_y}\right)
\ge p_j(1-\beta R).
\tag{25}
\]
因此 \(\beta R\le1\) 是坐标单调性的充分条件；若严格小于 \(1\)，正质量坐标的边际严格正。零质量状态的边际为零，不需要构造条件在零质量事件上的新信息。

又因为 \(\sum_jp_j(y_j-m_y)=0\)，
\[
\sum_j\frac{\partial F_h}{\partial y_j}=1.
\tag{26}
\]
在同一凸盒 \(I^N\) 内沿线段积分，非负边际和式 (26) 给出
\[
|F_h(y)-F_h(\tilde y)|\le\|y-\tilde y\|_\infty.
\tag{27}
\]
若整个取值域不满足 \(\beta R\le1\)，不能只在某个保存点核正边际就把式 (27) 推到所有策略。

一个可用的共同区间可由原物理上界构造。若第 1 阶段损失在 \([0,1]\)、费用在 \([0,c_{\max}]\)，则
\[
\Phi-c\in[-1-h\beta(\sqrt{1+1/(4h)}-1)-c_{\max},\,0].
\]
利用逆 driver 在零点的 Lipschitz 界，所有值位于
\[
[-M,0],\qquad
M=\frac{1+h\beta(\sqrt{1+1/(4h)}-1)+c_{\max}}{1+h(\rho-\lambda)}.
\tag{28}
\]
对有限状态/动作取真实参数下这些上界的最大值即可形成共同 \(R\)。这可能保守；不能为了满足单调性事后改变风险参数。

若第 1 阶段近似 continuation 与真实 continuation 的统一误差为 \(\epsilon_1\)，且二者都在上述共同区间；外层同目标 backup 本身另有误差 \(\epsilon_{F,0,z}\)、完整费用误差 \(e_{c,0,z}\)，则在同一 outer driver 下
\[
|\widehat V_{0,z}-V_{0,z}|
\le\frac{\epsilon_1+\epsilon_{F,0,z}+e_{c,0,z}}{d_{H,0,z}}.
\tag{29}
\]
有限动作最大值的误差不超过各动作误差的最大值。若最终选择仅在这些近似 value 上达到 \(\delta_{\mathrm{sel}}\) 的 gap，真实最优动作 regret 至多 \(2\epsilon_0+\delta_{\mathrm{sel}}\)，其中 \(\epsilon_0\) 是逐动作统一 value 误差。此处 \(\delta_{\mathrm{sel}}\) 已是 value 单位；不能再随意除一次 driver 常数。

转移律、公开信息、时钟、合法动作或预算若也近似，必须有对应的同目标 backup 误差或精确接合；不能只凭 encoder 重建误差引用式 (29)。

## 10. 四个不可省略的边界

### 10.1 偷看目标会改变可行策略

令一维 \(a=0,b=1\)，目标等概率为 \(0\) 或 \(1\)。合法的 \(w\in[0,1]\) 在目标前选择。期望损失为 \((w^2+(1-w)^2)/2\)，最小为 \(1/4\)，在 \(w=1/2\) 时两种损失相同，风险项也为零。若非法使用 \(w=T\)，损失变为零。这是目标泄漏，不是条件矩方法带来的改善。

### 10.2 随机 Gram 不能用本公式替代

若尚未条件化已生成输出，取 \(a=0\)、\(b\) 等概率为 \(0,1\)、固定 \(T=1\)。此时 \(G=b\) 随机，
\[
L=1+b(-2w+w^2),\qquad
\operatorname{Var}(L)=(-2w+w^2)^2/4.
\]
仅把 \(Z=(1,-2b)\) 的协方差代入式 (4)，会得到错误的方差 \(w^2\)。例如 \(w=1\) 时真实方差为 \(1/4\)，错误表达为 \(1\)。必须先条件化真正已知的输出，或保留随机 Gram 的全部额外矩。

### 10.3 高风险内层凹性不保证动态单调性

取外层 \(h=1,\beta=3,p=(1/2,1/2)\)。两向量
\(y=(-1,-1/2)\)、\(y'=(-1,0)\) 满足 \(y'\ge y\)，但
\[
F(y')-F(y)=\frac{1+3\sqrt{17}-6\sqrt5}{4}<0.
\]
最后一不等式由 \(154+6\sqrt{17}<180\) 得到。故无单调性前提的逐状态“改进替代”不成立。它不否定第 3 节的固定条件矩凹性。

### 10.4 费用、交叉项与预测头都不能自行消失

即使最终 \(w_i=0\)，激活并生成 \(b_i\) 的既有费用和耗时仍须保留。重复输出也不代表 Gram 可对角化：若 \(a=0,b_1=b_2=1\)，则 \(G\) 的全部元素为 \(1\)；在 \(w=(1/2,1/2)\) 处，真实二次项为 \(1\)，删除交叉项后为 \(1/2\)。

任意预测头可以自报较小 \(\widehat\mu_0\) 或错误的线性矩而增加预测目标；PSD 并不阻止这种情形。若真实输出和目标条件律完全未变，只修改报告参数，真实 \(\Phi\) 不变。真实改善需要第 6 或第 7 节的有效误差前提，或实际独立评价；不能把预测目标上升称为真实生成质量提高。

## 11. 实现状态与后续边界

完整字段、阶段和输出规则见 IMPLEMENTATION_CONTRACT_ZH.md 与 CONTRACT.json。本稿不声称已有矩预测头、校准后的矩误差、条件 Wasserstein 上界、SOCP 求解器实际结果或 native 整体实现。

下一实现必须同时绑定公开信息、已生成输出、原图像/视频归一化、完整 Gram/covariance、真实成本、物理 clock、预算和目标律角色。内容 hash 只能固定字节，不能证明数据在该时刻可观察。矩预测器的参数、训练划分和推断输入应独立冻结；真实目标揭露后的诊断与决策输入分开留存。

所有数学等式均为自足推导；没有借用既有负实验改变任何参数，也没有把新的理论条件写成已执行资格。
