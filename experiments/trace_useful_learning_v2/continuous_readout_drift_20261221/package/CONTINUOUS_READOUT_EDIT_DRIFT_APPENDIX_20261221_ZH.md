# 固定连续特征块的权重编辑：算子漂移预算附录

日期上下文：2026-12-21，America/New_York。状态：独立条件性推导，0 模拟、0 数值资格、0 求解、0 模型、0 训练。本附录不修改已冻结的跟踪合同七文件，也不为现有 HCSN/Hepta 取得新的全域资格。

## 1. 精确适用对象

沿用主合同固定完整乘积域 \(X=\prod_iX_i\) 及共同度量
\[
\|x-y\|_w=\max_i\frac{\|x_i-y_i\|_i}{w_i},\qquad w_i>0.
\]
所有参考版本还必须保持原自映射、共同收缩率 \(0\le\alpha<1\)、有效更新和延迟条件。

这里另加一个具体模型类条件：块 \(i\) 的实际完整一步变化恰可写为
\[
F_i^{s+1}(x)-F_i^s(x)=\Delta W_i^s\phi_i(x)+\Delta b_i^s,
\tag{A1}
\]
其中 \(\phi_i:X\to\mathbb R^{n_i}\) 是部署中固定的特征映射；其 schema、编码、归一化和所有固定参数不随此次编辑变化。特征可以依赖当前状态 \(x\)，但不是随版本变化的另一套 encoder。

须已有对整个允许域的证明：
\[
|\phi_{ij}(x)|\le m_{ij}<\infty,\quad x\in X,\quad m_{ij}\ge0.
\tag{A2}
\]
该域包括所有允许的异步混合输入。有限数据、teacher-forced 行、32条保存轨迹或当前运行中观测到的最大值都不能代替式(A2)。

式(A1)必须对应定理中的完整状态块；如果它只描述一个中间 readout/drive，后面还有状态迁移、反馈、分支或 reset，就不能直接把该 readout 的界称为整个 Circuit 的 \(\delta\)。

## 2. 任意列范数与明确的维度因子

由三角不等式，对任意 \(x\in X\)，
\[
\|\Delta W_i\phi_i(x)+\Delta b_i\|_i
\le\sum_{j=1}^{n_i}\|\Delta W_i[:,j]\|_i\,m_{ij}
+\|\Delta b_i\|_i.
\]
故共同算子漂移可取
\[
\boxed{\widehat\delta=
\max_i\frac{\sum_j\|\Delta W_i[:,j]\|_i m_{ij}
+\|\Delta b_i\|_i}{w_i}.}
\tag{A3}
\]
这保留所有列的贡献，没有把各个坐标的上界直接当成向量范数而丢失维度代价。

若块内范数是 \(\ell_\infty\)，可使用更紧的行和：
\[
\boxed{\widehat\delta_\infty=
\max_{i,a}\frac{\sum_j|\Delta W_i[a,j]|m_{ij}
+|\Delta b_i[a]|}{w_i}.}
\tag{A4}
\]
对独立盒域 \(|z_j|\le m_{ij}\)，每行的最大绝对值是相应绝对行和加 \(|\Delta b_i[a]|\)。实际 \(\phi_i(X)\) 可能只是盒域的子集，因此(A4)一般仍是保守上界，不声称每个符号角点在真实系统中都可实现。

bias 也可用一列固定常数特征1表示，令其 \(m=1\)；不能在公式和实际向量中重复计入 bias。

不同块在同一逻辑步变化时使用块间最大值。若在同一块叠加多个编辑，须先合并其实际 \(\Delta W_i,\Delta b_i\)，或对各编辑上界相加；不能只取同块多个编辑的最大值。

## 3. 低秩编辑与单特征列

若实际最终矩阵差确有分解
\[
\Delta W_i=U_iV_i^\top,\quad
U_i\in\mathbb R^{d_i\times k_i},\
V_i\in\mathbb R^{n_i\times k_i},
\]
定义
\[
\beta_{i\ell}=\sum_j |V_i[j,\ell]|m_{ij}.
\]
由于 \(|(V_i^\top\phi_i(x))_\ell|\le\beta_{i\ell}\)，
\[
\boxed{
\widehat\delta_i^{\rm lr}
=\frac{\sum_\ell\|U_i[:,\ell]\|_i\beta_{i\ell}
+\|\Delta b_i\|_i}{w_i}}
\tag{A5}
\]
是有效的块漂移预算。块内为 \(\ell_\infty\) 时，可用
\[
\frac{\max_a\{\sum_\ell |U_i[a,\ell]|\beta_{i\ell}
+|\Delta b_i[a]|\}}{w_i}.
\]
因子界可以不显式形成完整 \(\Delta W_i\)，但可能丢失列/秩项之间的抵消；它不必比直接检查(A4)更紧。若两个计算都具有有效上界，可以取较小者。

若只编辑一个特征列，\(\Delta W_i=a_i e_j^\top\)，其无 bias 块界简化为
\[
\widehat\delta_i=\|a_i\|_i m_{ij}/w_i.
\tag{A6}
\]
这里“单列”明确指特征矩阵的一列；与下节“单个观测的 RLS 更新”不是同一个说法。

## 4. 单观测 RLS 的秩1漂移界

以下只讨论数学上确实采用该更新式的无约束加权线性读出。固定先验只加入一次，当前正定正常矩阵为 \(A\)，\(P=A^{-1}\)。令新观测特征为 \(z\in\mathbb R^{n_i}\)，非负权重 \(\omega\)，目标为 \(y\in\mathbb R^{d_i}\)，当前读出为 \(W_i\)。定义
\[
h=Pz,\quad
a=1+\omega z^\top Pz,\quad
k=\omega/a,\quad
r=y-W_i z.
\]
因为 \(P\succ0,\omega\ge0\)，有 \(a\ge1\)。同一固定先验目标的标准单行更新为
\[
W_i'=W_i+k\,r h^\top.
\tag{A7}
\]
将它代入低秩界，
\[
\boxed{\widehat\delta_i^{\rm RLS}
=\frac{|k|\,\|r\|_i\sum_j|h_j|m_{ij}}{w_i}.}
\tag{A8}
\]
标量输出写成列向量 \(\theta_i\) 时，
\(\Delta\theta_i=khr\)，故界为
\(|kr|\sum_j|h_j|m_{ij}/w_i\)。
若只更新一个输出坐标，可令 \(r\) 的其他分量为0，并仍按实际块范数计量。若 bias 已包括在 \(z,\phi_i\) 的常数列中，它已在(A8)内。

可直接验证逆更新 \(P'=P-khh^\top\)：将 \((A+\omega zz^\top)P'\) 展开，剩余项的系数为 \(\omega-k-\omega k z^\top Pz=0\)。若当前响应矩阵为 \(M_y\) 且 \(W_i=M_yP\)，则
\[
(M_y+\omega yz^\top)P'
=W_i-kW_i z h^\top+(\omega-\omega k z^\top Pz)yh^\top
=W_i+k(y-W_i z)h^\top,
\]
其中 \(\omega-\omega k z^\top Pz=k\)。这就证明了(A7)。它不重新加入 prior，也不把 g2 权重重新当作固定原始 anchor。这里的 \(z,y\) 是该更新所用观测，不能把目标 \(y\) 当作部署时特征。

这不是对本项目所有 Schur/受约束 readout 更新的自动描述。两 gain 约束重选活动面、投影、截断、辅助行冻结、量化或其他约束都可能改变最终矩阵差。只有**最终实际安装坐标中的差**仍等于式(A7)时，才直接使用(A8)；否则使用(A3)/(A4)检查实际差，或为实际差另给正确分解。固定缩放下的 Gram 坐标必须换回部署坐标，不能漏掉单位换算。

\(\omega=0\) 时该数值更新为零，不表示来源成员、观测记录或撤销义务可以删除。本附录不取代任何实际来源或 owner 合同；负权重 downdate 也不包含在上述正定论证中。

## 5. 代入已有跟踪预算

设已另行证明状态消息误差和实现误差预算，记
\[
\eta_0=\epsilon_{\rm impl}+\alpha\epsilon_{\rm msg}.
\]
若旧算子属于同一参考序列且年龄不超过 \(V\)，每步真实算子漂移不超过 \(\delta\)，可以使用
\(\eta=\eta_0+V\delta\)。
在主合同的历史延拓条件也成立时，跟踪半径上界为
\[
R_\delta=\frac{\eta_0}{1-\alpha}
+\left[\frac{V}{1-\alpha}
+\frac{\alpha D+B}{(1-\alpha)^2}\right]\delta.
\tag{A9}
\]
因为 \(B\ge1\)，分母 \(V(1-\alpha)+\alpha D+B>0\)。因此对给定的预算半径，要求 \(R_\delta<\epsilon\) 等价于分子为正并且
\[
\boxed{
\delta<
\delta_{\rm budget}
:=\frac{(1-\alpha)^2\epsilon-(1-\alpha)\eta_0}
{V(1-\alpha)+\alpha D+B}.}
\tag{A10}
\]
若由(A3)–(A8)得到有效上界 \(\delta\le\widehat\delta\)，则检查
\(\widehat\delta<\delta_{\rm budget}\) 是一个足够的漂移条件。它不是实际误差达到目标的必要条件，也不是任务质量或参数范数的阈值。

即便半径严格小于 \(\epsilon\)，初始误差还须按主合同的 warmup/窗口界衰减，才能获得有限逻辑时间的 \(E(t)\le\epsilon\)。\(\limsup E\le R_\delta\) 不能被改成从更新当刻起已处于该球中。

## 6. 漂移检查不能代替收缩与 regime 检查

小 \(\widehat\delta\) 不自动保证新映射继续具有原共同 \(\alpha\)。若固定特征另有全域块 Lipschitz 界
\[
|\phi_{ij}(x)-\phi_{ij}(y)|
\le\sum_k\ell_{ijk}\|x_k-y_k\|_k,
\]
则可给出编辑附加的非负界
\[
G_{ik}=\sum_j\|\Delta W_i[:,j]\|_i\ell_{ijk}.
\]
已有旧算子块界为 \(L\) 时，\(L+G\) 是一种保守的新算子块界；需重新检查 \((L+G)w\le\alpha w\) 或另外提供更紧的证明。没有余量时，漂移检查本身不能授权继续沿用原 \(\alpha\)。bias 不增加此 Lipschitz 项，但仍需证明自映射与有效域不变。

若(A1)只是中间读出，且之后固定映射对该读出有全域 Lipschitz 常数 \(K_i\)，可以在完整组合合同中传播相应 \(K_i\) 倍误差。没有这种组合界，不能把中间变化等同于整个状态算子变化。

特别地，HCSN/spiking 的 reset 跨阈值问题仍未解决。即便阈值参数没有编辑，连续 drive 的小变化也可能使后续分支跨过固定阈值。需要覆盖整个允许域和所有混合输入的共同 regime margin、独立 hybrid 合同或 barrier；保存轨迹上的 margin 不足。本附录既不新增该证明，也不以低秩形式绕开它。

## 7. 实现边界与来源

实际实现需要绑定所用域、特征含义、度量、最终 effective 权重差及数值舍入规则。用普通 binary64 算出一个名义行和，不能自动声称它是向外舍入的上界；应另有精确计算、区间或有效舍入误差处理。此前有限数据 SSE 区间资格也不等于整个输入域的算子漂移资格。

若此次同时改变外部输入条件或 encoder，它们产生的算子变化必须另行计入总漂移；不能只预算权重项。HIA 可以承载已经证明的这些条件，但本附录没有新建运行时授权接口，没有修改任何真实 owner/slot，也没有证明当前代码自动输出可靠的 \(\delta\) 预算。当前交付只适用于正文定义的模型类；现有源接口若不满足等式(A1)及共同合同，就不能直接套用。

前篇是已经独立封存的 [ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md](reference/ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md)，18,404 bytes，SHA-256
`ef561d77333220cfd31c9f010c5a5a659cd29b581e11a0516a12bdba8846cfb0`。
正文逐步给出本附录所需代数，不运行 RLS、矩阵求解、模拟或模型。\(\alpha\) 始终是收缩率，和 Chain 的统计 alpha 预算无关。
