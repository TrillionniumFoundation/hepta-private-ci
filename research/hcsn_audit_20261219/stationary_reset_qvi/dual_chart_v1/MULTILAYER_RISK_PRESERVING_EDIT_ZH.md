# 固定多层 log encoder 的风险保持编辑：条件扩展

日期：2026-12-19。纯数学补充，无新科学执行。适用 normalized active log chart；没有证明一般网络可任意编辑，也没有任务性能或速度结果。

## 1. 为什么单层等式不自动传到全网络

单层结构为 q=Bx、v=Dx、xi=h(q)-v、eta=k(q)。固定 B、D<-D-R 可对所有同一个输入 x 保持该层风险，令 xi 增加 Rx。

若下一层使用当前 xi，其输入已经改变。即使下一层参数固定，q_next 仍会改变 B_next,C R x。因此“当前层对所有输入风险不变”并不推出“编辑后全网络各层风险不变”。必须增加下游条件。

## 2. 固定前馈 log 网络中的精确条件

设第 j 层输入为上一层两个内部通道的拼接，输出为

\[
q_j=B_j[\xi_{j-1};\eta_{j-1}]+b_j,\quad
v_j=D_j[\xi_{j-1};\eta_{j-1}]+d_j,
\quad \xi_j=h_j(q_j)-v_j,\quad\eta_j=k_j(q_j).
\]

所有函数逐 cell 求值。将 B_j、D_j 按输入 Call/risk 列块记作 B_j,C、B_j,P、D_j,C、D_j,P。以下编辑只改变第 k 层 D_k；上游和全部下游参数固定。令 x 为第 k 层输入，允许已增加常数坐标来表示可编辑 bias。

定义 G_k=I，递推

\[
G_j=-D_{j,C}G_{j-1},\qquad j=k+1,\ldots,L.
\]

采用 D_k'=D_k-R。如果

\[
B_{j,C}G_{j-1}R=0,\qquad j=k+1,\ldots,L, \tag{1}
\]

则对每个 x、每一层 j>=k，

\[
\Delta q_j=0,\quad\Delta\eta_j=0,\quad
\Delta\xi_j=G_jRx. \tag{2}
\]

这不是一阶近似，而是有限编辑的精确恒等式。

证明：第 k 层有 Delta q_k=0、Delta eta_k=0、Delta xi_k=Rx。若结论在 j-1 成立，下一层 Delta q_j=B_j,C G_j-1 R x=0，故非线性 h_j、k_j 的输入不变；而 Delta v_j=D_j,C G_j-1 R x，所以 Delta xi_j=-Delta v_j=G_j R x。归纳即得。

对任意比例 t，R 换为 tR 保持 (1)，所以整条实际参数直线均满足 (2)。这一结论不依赖有限训练样本，但仍是实数运算和该固定计算图内的结论。

如果只要求给定输入子空间上的保持，可以将 (1) 的右侧乘该子空间的基后置零；它比全域条件弱，不能再称全输入域保持。

## 3. 旧任务保持需要额外的 head 条件

若固定旧 head 作用于 log 通道，

\[
\mathrm{logits}=H_C\xi_L+H_P\eta_L+b,
\]

则编辑引起 Delta logits=H_C G_L R x。保证所有输入旧 logits 不变的充分条件是

\[
H_CG_LR=0. \tag{3}
\]

多个旧 head 或中间层 readout 可以分别增加对应行块。若 head 使用 raw Call、softmax 前的其他非线性特征，(3) 不保证原任务不变，应按其实际函数另证。risk 通道保持与任意旧任务保持不是同一结论。

将 (1) 和需要的 (3) 堆成一个矩阵 A_guard，所有全域保持要求统一为

\[
A_{\rm guard}R=0. \tag{4}
\]

若该矩阵满列秩，则唯一允许的 R 是零。因而此定理提供可核对的条件，不保证总有非平凡编辑空间。

## 4. 同时具有左右保护的闭式平方误差子问题

给定样本输入 X、目标第 k 层 log Call 增量 T、右侧保护基 Q（Q^TQ=I），定义

\[
P_{\rm right}=I-QQ^T,\quad S=P_{\rm right}X,\quad
P_{\rm left}=I-A_{\rm guard}^{\dagger}A_{\rm guard}.
\]

P_left 是 A_guard 零空间上的正交投影。对于 gamma>0，

\[
\min_{A_{\rm guard}R=0,\;RQ=0}
\|RX-T\|_F^2+\gamma\|R\|_F^2
\]

有唯一解

\[
R_\gamma=P_{\rm left}T S^T(SS^T+\gamma I)^{-1}.
\]

理由：约束等价于 R=P_left R P_right。目标分解成

\[
\|RS-P_{\rm left}T\|_F^2+
\|(I-P_{\rm left})T\|_F^2+\gamma\|R\|_F^2.
\]

第二项常数，第一项 ridge 解自动满足两个投影约束。

gamma=0 的最小范数最小二乘解为 R0=P_left T S†。精确实现原 T 的充要条件为

\[
P_{\rm left}T=T,\qquad T=TS^\dagger S.
\]

第一个条件是下游/旧 head 的保持要求与目标相容，第二个条件是共享权重的训练批可达性。任意一个失败都不能靠单 cell 可逆性消除。采用数值截断 SVD 时还须额外区分几何不可达与被截断的非零奇异方向。

## 5. 大幅编辑和数值范围仍须单独控制

所有层 risk 不变不限制所有 Call 幅度。式 (2) 给出

\[
\|\Delta\xi_j\|_F\le\|G_j\|_2\,\|RX\|_F.
\]

下游 D 的乘积可能使 ||G_j|| 很大；没有被保护的任务输出仍可能大幅改变。raw Call 按 exp(Delta xi_j) 变化，还可能在浮点中溢出。

ridge 有粗上界

\[
\|R_\gamma\|_F\le
\frac{\|P_{\rm left}T\|_F}{2\sqrt{\gamma}},
\]

因为 sigma/(sigma²+gamma)<=1/(2sqrt gamma)。这不是自适应性能保证；实际部署仍需端点/数值域、任务接受门和总预算。

数值实现应报告 A_guard R、RQ、目标残差与奇异谱；在浮点中，投影后的“小残差”不是实数的全域严格等式。若要获得逐字相同的 q，须使用能够复用固定 q 的结构化执行方案，而不能只凭相消接近零。

## 6. 研究含义

本补充把“当前层全域风险保持”升级成“固定 log 前馈网络在显式零空间条件下，全层风险及指定 log-linear old head 保持”。关键是非线性输入 q 被逐层精确保住后，剩余 Call 变化递推为线性。零空间与 ridge 本身属于标准线性代数，不宣称首创。

它没有构造未知 T，没有解决 B 的表示学习，没有扩大为任意时变 reset 网络，没有证明泛化或优于 BP。也没有在此新增或执行实验。

