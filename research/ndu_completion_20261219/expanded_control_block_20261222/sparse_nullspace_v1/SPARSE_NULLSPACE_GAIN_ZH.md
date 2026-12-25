# E96：稀疏零空间增益与严格裕量组合

## 1. 目的和范围

已发表的扩块理论以全部旧最优对偶面上的 Gamma 判断新块是否提高线性参考最优值。本补充给出可直接构造参数方向的充分条件：新增根梯度不在新增三约束行的张成空间时，最多四个新增坐标即可提供正参考增益，同时对三个参考约束贡献精确为零。

三个约束统一按非减方向写为 quality、negative pixel error、negative physical MAC。系数属于同一固定数据、模型和参考图，按精确有理数解释。E96 新梯度尚未执行；本文没有预填秩、方向、收益或运行费用。原完整判定见[Gamma 与全部旧最优对偶面](../strict_gain_v1/)。

## 2. 稀疏方向定理与证明

设 \(B\in\mathbb Q^{m\times n}\)、\(b_0\in\mathbb Q^n\)，\(r_B=\operatorname{rank}B\)。若
\[
\operatorname{rank}\begin{pmatrix}B\\b_0^\top\end{pmatrix}=r_B+1,
\]
则存在有理向量 z 满足
\[
Bz=0,\quad \|z\|_\infty=1,\quad
\gamma_z=b_0^\top z>0,\quad
|\operatorname{supp}z|\le r_B+1.
\]
E96 的 \(m=3,n=32\)，故至多四个新增坐标非零。

若 \(r_B=0\)，取一个 \(b_{0j}\ne0\)，令 \(z=\operatorname{sign}(b_{0j})e_j\) 即得结论。以下设 \(r_B>0\)。

选列集合 I，使 \(B_I\) 的 \(r_B\) 列构成列空间基；选 \(r_B\) 行 J，使 \(B_{J,I}\) 可逆。对每个 \(j\notin I\)，解 \(B_{J,I}c_j=B_{J,j}\)。因为 \(B_j\) 属于 \(B_I\) 的列空间且 J 上限制可逆，完整等式 \(B_Ic_j=B_j\) 成立。置
\[
w_j=e_j-\sum_{i\in I}(c_j)_i e_i,\qquad
\tau_j=b_{0j}-b_{0,I}^{\top}c_j.
\]
于是 \(Bw_j=0\)、\(b_0^\top w_j=\tau_j\)，且支持集大小至多 \(r_B+1\)。

若全部 \(\tau_j=0\)，取 \(\lambda^\top=b_{0,I}^{\top}(B_{J,I})^{-1}\)。在 I 列及其余所有列，均有 \(b_0^\top=\lambda^\top B_{J,:}\)。这说明 \(b_0^\top\) 属于 B 的行空间，与增秩前提矛盾。因此存在 \(\tau_j\ne0\)。令
\[
M_j=\max(1,\|c_j\|_\infty),\qquad
z=\operatorname{sign}(\tau_j)w_j/M_j.
\]
它满足全部要求，且 \(\gamma_z=|\tau_j|/M_j>0\)。证毕。

## 3. 算法与费用

依原坐标次序作精确消元，固定 I、J，再解至多 \(n-r_B\) 个至多 \(3\times3\) 系统。可预先规定选第一个正方向，或按精确 \(|\tau_j|/M_j\) 选最大方向；不能查看端点表现后修改选择规则。

有理算术操作复杂度为 \(O(m^2n+m^3)\)。这不是 bit complexity、墙钟或实际 Fraction 返回次数；分子分母增长须单独计量。位数、运算或时间额度耗尽应返回 incomplete，不得记为零残差或无增益。

保存全部枢轴、I/J、\(c_j,\tau_j,M_j,z\)。独立检查直接在完整 B 上重算 \(Bz\)、根内积和盒范数。它无需重新执行模型、反向传播或 LP。

## 4. 扩块最优值的全半径下界

沿用旧问题与扩块问题：
\[
V=\max_{\|d\|_\infty\le r,\ Ad\ge0}a_0^\top d,
\]
\[
V_{\rm ext}(\rho)=
\max_{\|d\|_\infty\le r,\ \|u\|_\infty\le\rho,\ Ad+Bu\ge0}
(a_0^\top d+b_0^\top u).
\]
旧可行集含零向量且紧，存在最优点 \(d_*\)。对每个 \(\rho>0\)，\((d_*,\rho z)\) 可行，因此
\[
V_{\rm ext}(\rho)\ge V+\rho\gamma_z>V.
\]
这是一阶参考 LP 的全半径下界，前提是系数不随 \(\rho\) 改变。

对任何非负对偶 \(\mu\)，
\[
\|b_0+B^\top\mu\|_1
\ge (b_0+B^\top\mu)^\top z
=\gamma_z.
\]
故 \(\Gamma=\min_{\mu\in\Lambda_*}\|b_0+B^\top\mu\|_1\ge\gamma_z>0\)。此构造给出正下界，无需将单个保存对偶的非零残差当作完整结论。

增秩失败仅表示此零空间方法没有正方向，不推出 \(\Gamma=0\)。例如旧一维问题 \(a_0=1,A=0,r=1\)，新增 \(B=1,b_0=1\)。B 无非零零空间，但 \(u\ge0\) 给出 \(V_{\rm ext}(\rho)=1+\rho\)，\(\Gamma=1\)。这种情况仍须完整旧对偶面或一般切锥方法。

## 5. 与严格裕量方向组合

设旧方向 \(d_m\) 满足旧盒界，且 \(Ad_m=m>0,\ a_0^\top d_m=g_m>0\)。固定 \(0<\alpha\le\rho\)、\(0<\varepsilon\le1\)，令
\[
\delta_o=\varepsilon d_m,\qquad \delta_n=\varepsilon\alpha z.
\]
两块仍满足各自盒界，而
\[
A\delta_o+B\delta_n=\varepsilon m,\qquad
a_0^\top\delta_o+b_0^\top\delta_n
=\varepsilon(g_m+\alpha\gamma_z).
\]
新增块不消耗原三项一阶裕量，根预测比同一旧步增加 \(\varepsilon\alpha\gamma_z\)。正约束裕量来自 \(d_m\)；零空间块本身没有提供新约束裕量。增加新坐标会改变高阶项和量化路径，不能直接扩大旧已通过步长或继承旧五门结论。

## 6. 实际存储步与五门

从原参数字值计算 binary64 候选的真实增量 \(\widehat\delta\)，以精确有理数保存
\[
e_o=\widehat\delta_o-\delta_o,\qquad e_n=\widehat\delta_n-\delta_n.
\]
对每个约束 i，
\[
A_i\widehat\delta_o+B_i\widehat\delta_n
\ge\varepsilon m_i-\|A_i\|_1\|e_o\|_\infty-\|B_i\|_1\|e_n\|_\infty.
\]
根参考增益同理不低于
\[
\varepsilon(g_m+\alpha\gamma_z)
-\|a_0\|_1\|e_o\|_\infty-\|b_0\|_1\|e_n\|_\infty.
\]
实际字值能精确转成有理数，因此执行时优先直接核完整参考内积与两块盒界；范数下界用于解释舍入影响。理想零空间等式不能覆盖实际舍入后的拒绝。

q+ 后端仍需完整根 NDU、quality、pixel、物理 MAC 和原参考 Armijo 五门。平滑参考二阶余项、保存 AD 字值误差及候选相对基线的实现桥变化分别处理；没有已核上界时不置零。

## 7. 实现衔接

先完成已冻结的 E96 同图梯度、原64切片与 hidden/W 复现。本推导不追加到该次运行的算术或时间额度。随后以独立固定请求读取已保存新32列，做消元和稀疏检查；失败时保留实际秩与残差，并按完整 Gamma 方法继续。

下一候选需登记旧64与新增最多4个坐标的实际字值、两块半径、完整21角色身份、费用和回滚。现有 HIA 实测事务只覆盖一个64字区间；涉及两个参数角色的后继候选须扩展为相应两区间合同并实际验证。

本文是推导和实现规格。所有真实秩、\(\gamma_z\)、新方向、端点收益与费用均待实际结果，不因代数构造成立而预记成功。
