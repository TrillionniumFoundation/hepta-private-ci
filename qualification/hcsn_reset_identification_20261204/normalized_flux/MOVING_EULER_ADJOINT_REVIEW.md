# AC 移动边界的 Euler 更新与完整反向链：独立源码审查

## 审查范围

本报告只读核验新的 40 参数移动边界协议与源码，没有执行该 producer，没有读取它的数值结果，没有改其源文件、有限差分门或参数。已知的开发信息包括此前固定壁动态实验的结果以及压缩 v1 未能产生候选；它们不构成本次 40 参数实验的结果。

| 快照 | SHA256 |
|---|---|
| moving_boundary_qualification/PROTOCOL.md | b25a6691f1133ba3657e17945aab1f36702c700b5ac59586ec6ac1070852a77a |
| moving_boundary_qualification/study.py | 4f411537eecd061a6936e163810932aebd9cdf222e23ab27c36c2a88fe5cbd36 |

代码中的坐标尺度、两条移动边界信用、全部参数分块以及两种初态依赖相符；没有发现阻止按原协议封存运行的方程错误。以下给出可逐项检查的证明。

## 1. 物理坐标与实际代码的对应

连续合同中的 \(Y=\log V\)、\(\ell=\log B\)、\(x=Y-\ell\) 满足
\[
dx=[j+J_{\rm phys}m+U\ell-\ell-\dot\ell-x-H_{\rm price}(x)]dt
+\sqrt{2D}\,dW-dK^M,
\]
其中物理 leak \(a=1\)、rest anchor 和 filter reference 均为 0。固定相对上反射壁、相对复位和不应期；filter 在不应期也继续演化。

代码取
\[
\beta=D/M,\quad s=\ell/\beta,\quad
v=-\Gamma s+b_B+K_{\rm raw}m,\quad
s^+=s+\Delta t\,v,
\]
\[
u=e(t)+J_{\rm raw}m+(\operatorname{Id}-U)s+v.
\]
物理量的合同是
\[
J_{\rm phys}=-\beta J_{\rm raw},\quad
K_{\rm phys}=\beta K_{\rm raw},\quad
\ell=\beta s,\quad \dot\ell=\beta v,\quad
j=0.48-\beta e(t).
\]
所以
\[
j+J_{\rm phys}m+U\ell-\ell-\dot\ell
=0.48-\beta u.
\]
原 fixed-domain generator 的输入接口正是右端。这解释了代码中 \(u\) 的速度项为什么带正号：真正的物理漂移中，它仍是必要的 \(-\dot\ell\)。

\(\beta\) 在本次参数集合中固定。原 rate derivative 已经包含 \(I=0.48-\beta u\) 的链；再给它乘一次 \(-\beta\) 会重复缩放。观察损失用的是 \(m\)，边界损失用的是缩放后的 \(s\)，不是直接对 \(B=e^{\beta s}\) 作平方损失。因此当前边界损失的梯度也不需要额外的 \(e^{\beta s}\) 因子。

Euler 节点应理解为 AC filter 的数值近似，可用节点间的分段线性 \(\ell(t)\) 插值。若把同一节点值误解释成瞬时跳动的 threshold，则还会出现被边界扫过的事件原子，不能用当前相对漂移更新代替。代码实现的是声明的有限步相对坐标算法，不是一个新的精确时变金融价值解。

## 2. 活跃概率、吸收和队列的切向接口

固定当前 \(u_n\)，令 \(K(u_n)=Q(u_n)^T\)，
\(R=(\operatorname{Id}-\Delta tK)^{-1}\)，\(k^T=-\mathbf1^T K\)。一次概率更新为
\[
a=Rp,\quad e=\Delta t\,k^Ta,\quad
p^+=a+\kappa q_1,\quad
q^+=(q_2,\ldots,q_L,e).
\]
这里用 \(a\) 表示中间活跃概率，避免与边界速度 \(v\) 混淆。初次释放只能在步末进入活跃状态，新吸收质量在队尾等待完整 \(L\) 步；有限步最小事件间隔为 \((L+1)\Delta t\)。

固定复位分布时，
\[
\delta a=R[\delta p+\Delta tK_u a\,\delta u],\quad
\delta e=\Delta t[k_u^Ta\,\delta u+k^T\delta a].
\]
源码中的三对角转置求解与吸收率直接导数实现这个完整接口。后向得到的 \(\bar u\) 因而已经是所有概率未来路径对当前生成元输入的 cotangent。

## 3. 两条边界信用必须同时存在

设从下一时刻传回的缩放边界 cotangent 为 \(b=\bar s^+\)，从概率更新传回的输入 cotangent 为 \(a=\bar u\)。先不包括本步损失。计算图为
\[
v=-\Gamma s+b_B+K_{\rm raw}m,\quad
u=e+J_{\rm raw}m+(\operatorname{Id}-U)s+v,\quad
s^+=s+\Delta t\,v.
\]
直接按边求导，速度 cotangent 是
\[
w=\bar v=\Delta t\,b+a.
\]
旧边界状态收到
\[
\bar s=b+(\operatorname{Id}-U)^Ta-\Gamma w.
\]
观测收到的反馈项为
\[
\bar m_{\rm feedback}=J_{\rm raw}^Ta+K_{\rm raw}^Tw.
\]
之后再加本步运行损失对 \(s,m\) 的直接导数。

这与源码
\[
vbar=\Delta t*sbar+ubar,\quad
soldbar=sbar+(\operatorname{Id}-U)^Tubar-\gamma*vbar
\]
一致。省略 \(\bar v\) 中的 \(a\) 会漏掉由 \(-\dot\ell\) 进入物理漂移的信用；省略旧状态的 \((\operatorname{Id}-U)^Ta\) 则会漏掉边界 level 和固定物理 anchor 的信用。两种错误都不能靠“最终边界 loss 已回传”补救。

相应的逐步参数梯度是
\[
\nabla J_{\rm raw}=a\,m^T,\quad
\nabla K_{\rm raw}=w\,m^T,\quad
\nabla U=-a\,s^T,
\]
\[
\nabla b_B=w,\qquad
\nabla\gamma=-w\odot s.
\]
input bias 梯度为 \(a\)，input amplitude 梯度为 \(a\) 乘固定正弦值。所有式子按时间累加。连续物理单位下，\(\bar u=-\beta\,\bar I\)、\(\bar s=\beta\,\bar\ell\)，因此 \(\nabla K_{\rm raw}\) 对应连续 Hamiltonian 中的 \((q-\text{drift-adjoint})m\) 项，符号相符。

## 4. 四十个参数与损失、初态的链

| 代码切片 | 参数 | 反向项 |
|---|---|---|
| 0:2 | input bias | \(\sum_n\bar u_n\) |
| 2:4 | input amplitude | \(\sum_n\bar u_n\sin(2\pi t_n/1.7)\) |
| 4:16 | 两行 \(J_{\rm raw}\) | \(\sum_n\bar u_nm_n^T\) |
| 16:28 | 两行 \(K_{\rm raw}\) | \(\sum_n\bar v_nm_n^T\) |
| 28:32 | \(U\) 的四项 | \(-\sum_n\bar u_ns_n^T\) |
| 32:34 | boundary bias | \(\sum_n\bar v_n\) |
| 34:36 | positive boundary decay | \(-\sum_n\bar v_n\odot s_n\) |
| 36:38 | initial scaled log boundary | 完整逆传后的 \(\bar s_0\) |
| 38:40 | initial forced inputs | \(\bar p_0^T(p_0)_u+\bar q_0^T(q_0)_u\) |

运行损失采用 \(\Delta t\) 加权，终端损失不乘 \(\Delta t\)。边界平方损失的系数为 0.01，代码在终端和每个旧状态都正确加入 \(0.01(s-\text{target})\) 及其时间权重。观测 target 与固定壁协议一致；阶跃发生时刻没有被当成可编辑参数，因此不引入本次参数的 step-function 导数。

两个初态参数族相互独立：完整相对概率初态由指定 forced input 的离散稳态给出，初始边界 \(s_0\) 另外指定。改变 \(s_0\) 因而也改变物理初态 \(Y_0=\beta s_0+x_0\) 的位置；这不是“固定物理初态而只移动阈值”的另一种合同。后者还需相对初始律对边界的导数，不能删除该区别。

源码从概率更新完整逆传到第 0 步后，使用存储的 active/age 初态导数；同时将完整边界 costate 写入 initial-boundary 参数。没有发现这两个端点遗漏。其初始稳态只针对各自 forced input，不是整个时变反馈网络的平衡态。

## 5. 全时域概率可微性也可覆盖线性边界 filter

这一段是连续模型的条件证明，不是从一个有限网格实验推断连续误差。固定相对初态与 \(\ell_0\)，消去 filter 后
\[
\delta\ell_j(t)=\int_0^t e^{-\gamma_j(t-r)}
(K_{\rm phys}\delta m(r))_j\,dr.
\]
在 \(\|m\|_\lambda=\sup_t e^{-\lambda t}\|m(t)\|_\infty\) 下，
\[
\|\delta\ell_j\|_\lambda
\le\frac{\|K_{{\rm phys},j,:}\|_1}{\gamma_j+\lambda}\|\delta m\|_\lambda.
\]
令 \(C=U+\Gamma-\operatorname{diag}(a)\)，则
\[
\delta I=(J_{\rm phys}-K_{\rm phys})\delta m+C\,\delta\ell.
\]
所以定义
\[
G_i(\lambda)=\|(J_{\rm phys}-K_{\rm phys})_{i,:}\|_1+
\sum_j|C_{ij}|\frac{\|K_{{\rm phys},j,:}\|_1}{\gamma_j+\lambda},
\]
概率输入响应在整个 \([0,T]\) 上的加权 Lipschitz 常数不超过
\[
\max_i\frac{G_i(\lambda)}{\sqrt{16D_i\lambda}}.
\]
有限参数、正 \(D_i,\gamma_i\) 下，它随 \(\lambda\to\infty\) 趋于 0。故可以直接使用全时域收缩与已证明的 Gaussian Fréchet 响应，无需只携带 \(m\) 而错误地重新启动中间过程。候选 \(m\) 的开域仍是整个有界可测函数 Banach 空间；概率范围只是映射的像。

若 \(\ell_0\)、filter 参数或完整相对初态依赖待微分参数，filter 变化产生非齐次输入项，包括 \(e^{-\Gamma t}\delta\ell_0\)，完整相对初态还产生 \(C_{\rm init}\delta\nu_0\)。相应 IFT 右端必须保留这些项。它们不能被解释成仅有显式 loss 参数导数。正 \(\gamma\) 的一个固定邻域可以统一选择时间权重，因而给出局部参数可微性。

加权范数中的收缩不代表原时间范数下没有大梯度；转换范数可能带来指数因子。这份证明仍不包含原始瞬时首达通量反馈、改变相对扩散系数、随机 Brownian 边界或任意移动初始 Dirac 的总变差可微性。

## 6. 科学结论的限度

本报告确认的是一个定义清楚的神经控制阈值模型及其有限维 reverse 链；正式数值通过与否仍由独立运行的预定门决定。时间细化包含初始离散稳态的变化，固定 104 节点没有给出空间连续误差证书。正性、质量、坐标恒等式和正确梯度均不能单独证明任务泛化、物理神经保真或训练速度优势。

原金融价格在这里是固定的 force/feature 模板。另一个“所有未来债务现金流按同一确定性指数增长”的金融解析子族可以合法改变有效利率，但不能因此把任意反馈控制的 \(B(t)\) 称为原 stationary 金融模型的最优移动违约壁。

