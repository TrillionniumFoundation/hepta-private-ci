# v4 后续复核：同一生成元的 reset 价值怎样成立

这是公式与建模范围的独立复核，不是新实验结果或经典 renewal identity 的
原创声明。审阅了已取的 dual_channel_closed_form、gauge_nonlinear_generator、
finite-renewal 及当前 moving-corridor 说明。

## 1. 历史已经闭合的正确组合

20261208 分支的 dual_channel_closed_form/README.md 已给出真实的同生成元组合：
零漂移、反射上端 L、线性 running reward、确定不应期 d、固定 reset a。
它求解

\[
DU''-rU+(y-c)=0,\qquad U'(L)=0,\qquad
U(b)=-K+e^{-rd}U(a),\quad U'(b)=0.
\]

其显式 U、折现首达 h、折现累计事件数 N=h/(1-e^{-rd}h(a))、
K(b)=e^{-rd}U_b(a)-U_b(b) 彼此一致。独立微分复核：

\[
\partial_bU_b(y)=A_bh_b(y),\qquad
K'(b)=-A_b[1-e^{-rd}h_b(a)]<0,
\]
\[
\frac{dU_{b(K)}(y)}{dK}=-N_b(y).
\]

最后一式给风险通道一个精确的价值敏感度解释。QVI 验证使用 U'>0、
U''(b)>0 和相应停止扩展；这项历史结果应明确计为已经存在，不能列成
“尚无同生成元价值/reset 组合”。

gauge_nonlinear_generator 将实际 drift 改为 2D H'/H，并同步改变价值、
首达、population 和参数导数；其 H-transform 恒等式与 max-principle
条件同样形成一致的特定模型。它不是只替换了一个 readout。

## 2. 为什么不能直接继承到本轮另外两个模块

这些历史模型的上侧是反射边界；当前 six-physical-tangent 的上侧是永久逃逸。
完整金融 HX v4 又在无上壁的半线上定价，并在首次 default 后终止。
它们的 generator differential expression 可能局部相同，但完整 generator
的域、边界条件及 intervention law 不相同。因此不能把三个资格记录相加，
宣称已验证同一个全网络价值过程。

历史正确结论也很明确：时变 b(t) 上逐时评估的 U_b(t) 是 frozen family
feature；真正未来价值还含 u_t 与未来 reset 值 u(t+d,a)。controller 改 drift
时，原固定 generator 的价格公式必须重建。上述限制应继续保留。

## 3. 一个能直接保留原 HX 算子的条件式连接

下面给出经典 renewal-resolvent 构造的专门化，说明“不能无条件拼接”不等于
“不存在精确定义的连接”。不将该代数构造声称为新的一般定理。

固定一组 admissible HX 参数、原边界 b，令 x=log(V/b)>0。
同一实际 log diffusion 为

\[
dX_t=\nu\,dt+\sigma\,dW_t,\qquad
\nu=r-\delta-\sigma^2/2.
\]

记 E(x) 为本轮稳定求值的完整有限债务期限 HX equity，并明确保留它的
原现金流 f_b(x)。它是首次触底停止前的 discounted running value：

\[
E(x)=\mathbb E_x\int_0^{T_0}e^{-rt}f_b(X_t)\,dt,
\qquad E(0)=E_x(0)=0.
\]

金融债务期限 m 是 f_b 的参数；此处不是把 m 当作 neuronal episode horizon。
将神经过程定义为：每次触底立即支付 K，零 running reward 地等待 tau>0，
然后在固定 log-margin a>0 重新激活，其他 generator/reward 不变。

对 q>0 定义同一实际扩散的首达变换

\[
H_q(x)=e^{-\beta(q)x},\qquad
\beta(q)=\frac{\nu+\sqrt{\nu^2+2\sigma^2q}}{\sigma^2}.
\]

设 s=e^{-r\tau}、rho=1-sH_r(a)>0。由强 Markov 性，固定阈值的真实 policy
value 满足

\[
U^K(x)=E(x)+H_r(x)\{-K+sU^K(a)\},
\]
从而
\[
\boxed{U^K(x)=E(x)+H_r(x)\frac{sE(a)-K}{\rho}.}
\]
相同过程的 discounted firing count 为
\[
\boxed{N_r(x)=H_r(x)/\rho=-\partial_KU^K(x)}
\]
（后一导数固定 b、reward 和 reset law）。这不是 vanilla put。

该偏导不能自动改称沿最优 b(K) 重新求解后的总导数。特别是金融 f_b 本身
会随 b 改变时，移动 b 还改变 running reward；对这一族求总导数必须保留
相应 reward 路径，不能直接套用固定 running reward 的 envelope 结论。

### 保留原 smooth fit 的充要匹配条件

由于 E_x(0)=0 且 H_r'(0)=-beta(r)不为零，
\[
(U^K)_x(0)=-\beta(r)\frac{sE(a)-K}{\rho}.
\]
因此在保留原 b 与原现金流的前提下，
\[
\boxed{(U^K)_x(0)=0\quad\Longleftrightarrow\quad K=sE(a).}
\]

在这个匹配成本上 U^K=E，且 reset value matching 变成
0=-K+sE(a)。若 E(a)>0，则 K>0。它赋予“原完整 HX equity + 重复
发放风险”一个明确一致的固定系数模型，但代价是每次 reset 成本必须匹配；
不是任意选择 reset/K 后仍自动保留原金融边界。

如果原 E 在某些合法金融参数上确为非负最优停止值，并且其停止侧满足
(L-r)E+f<=0，则同一 E 与 K=sE(a) 也满足该 reset 问题的 QVI。
验证仍需原 admissibility、增长/discount transversality 与正不应期条件。
本轮现金流局部必要条件失败的负 equity 候选不能靠该拼接变成合法价值。

若 K 固定而改变 b，则应重新计算该 b 下真实 killed resolvent 和 reset
matching。不能把只对原 smooth-fit b 有效的 v4 local initial-value
表示，直接用于任意 b 后再宣称它仍是远场正确的 equity。

## 4. 导数与真实限制

若 a 是独立 log-margin，则匹配成本的金融参数导数为
\[
K_{\theta_j}
=s\{E_{\theta_j}(a)|_x-\tau\mathbf1_{j=r}E(a)\},
\quad K_a=sE_x(a),\quad K_\tau=-rK.
\]
若 reset 给的是固定物理 V_reset，则必须使用 v4 的 fixed-V 总导数；
若 reset 自身随参数改变，还需加入其状态导数。

该半线过程的完整有限时间发放数可以使用已存在的 finite-generation
first-passage sum，条件为每个 episode 保持相同的常系数与 fixed reset/delay。
因此可以先建立一个统一模型并验证全部链式图，而不必把当前有限 corridor
求解器无定义地接到原 HX equity 上。

这仍不赋予两个 channel 独立的机械“恢复力/恐慌力”。若将它们的梯度加入
实际 drift，generator 已变，以上 value equation 要重求。时变参数、
自洽 moving boundary、全 population/age readout、网络层之间的反馈及训练
质量也没有被这个固定系数公式自动解决。

本复核的行动结论：保留历史已闭合的反射/gauge 模型；若本轮选择原 HX
half-line 路径，则把上述 reward/reset/cost 条件写成同一份模型合同，再做
实际联合验证。不要把“必须定义完整连接图”写成一个无条件的不可能性结论。
