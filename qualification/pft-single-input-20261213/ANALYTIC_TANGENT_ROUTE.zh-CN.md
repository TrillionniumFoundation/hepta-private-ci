# Hepta 解析算子的前向敏感度

本文推导小参数子空间的一阶敏感度接口，作为下一独立实验的依据；尚不声称实现、速度优势或完整权重反演。

## 1. 固定源码

来源是[公共固定 capsule](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/97239878a7f239161a3e7ce0846456b9a621ef0e/qualification/pft_six_experiments_20261125/actual_hcsn/runtime_capsule.tar.gz)：`src/qualification/hcsn_smallnet_20261124/model.py` 为20658字节，SHA256 `aabc7a29ebfdaed592ebd4a16d7e4db927a6a88cb7247d4b334fd7299eab8576`；`src/qualification/hcsn_training/population_generator.py` 为2726字节，SHA256 `a41e840088282586545b4f84cccbbf0fe22471dd158b45283cda8002fc25d876`。

该 `_QVI` 用二分寻找根，在 backward 中重新启用自动微分计算隐式残差导数，标记 once_differentiable，没有 setup_context 或 jvp。它尚不能当作已支持 torch.func 前向变换的算子。[官方 PyTorch 2.15 文档](https://docs.pytorch.org/docs/2.15/notes/extending.func.html) 分别要求兼容的 context、JVP 和所需的批处理规则；文档本身不证明实际安装的2.13运行资格。

## 2. QVI 的显式隐式导数

保持扩散 sigma、折现 rho、延迟因子 eta、收益G、维护M固定，其中 sigma,rho,G>0，0<eta<1。重置位置为a，边界b<a，漂移mu，代价c。定义

\[
r=\sqrt{\mu^2+2\rho\sigma^2},\quad k=(\mu+r)/\sigma^2,
\quad S=G/\rho,\quad C=G\mu/\rho^2-M/\rho,
\quad A=S/k,\quad E=e^{-k(a-b)}.
\]

mu<0 时使用源码中的稳定式 k=2rho/(r-mu)。根方程是

\[
R=S(b-\eta a)+(1-\eta)C+A(1-\eta E)+c=0.
\]

利用 k_mu=k/r、A_mu=-A/r，直接求得

\[
R_b=S(1-\eta E),\quad R_c=1,\quad R_a=-\eta S(1-E),
\]

\[
R_\mu=(1-\eta)G/\rho^2-A(1-\eta E)/r
+\eta S(a-b)E/r.
\]

因此一个参数方向的切向传播为

\[
\boxed{\dot b=-(R_\mu\dot\mu+\dot c+R_a\dot a)/R_b.}
\]

点表示参数方向导数，不是物理时间导数。实现宜用 -expm1(log(eta)-k*(a-b)) 计算1-eta E、-expm1(-k*(a-b))计算1-E；R_mu各项仍可能相消，需实际数值检验。

由于 b<a，有0<E<1，所以 R_b>S(1-eta)>0。存在性括区成立时根在该区域唯一，隐函数定理给出上述导数，并有

\[
\partial_c b<0,\quad |\partial_c b|<1/[S(1-\eta)],
\qquad 0<\partial_a b<\eta<1.
\]

这证明局部给定reward/动力学的边界性质，不证明网络权重唯一或全局NDU最优。原FP64程序运行56次二分；隐式导数在近似根处求值，不能解释为逐位浮点分支程序的经典导数。资格必须记录括区、残差、R_b、AD及两个步长的FD。

## 3. 必须保留的全网络切向量

若一步写成 s_next=F(s,x,theta)，则 dot(s_next)=F_s dot(s)+F_theta dot(theta)。OLD messages 的 recurrent 项尤其需要 dot(rec)=dot(W)m+W dot(m)，包括固定mask；不能只求局部权重项。可训练初始化、encoder与readout也各有显式切向项。

remap/deposit的ramp分段线性；源码在精确knot处选择两侧斜率中点，这是约定而非经典可微性证明。跨段候选须重算真实目标。固定默认base_drift=-0.2、drift_scale=0.15把漂移限制在[-0.35,-0.05]，所以此配置的upwind ReLU不跨零；其他配置须重审。

矩阵指数的一阶方向导数为

\[
D\exp(A)[E]=\int_0^1e^{(1-u)A}Ee^{uA}du,
\qquad
\exp\begin{pmatrix}A&E\\0&A\end{pmatrix}
=\begin{pmatrix}e^A&D\exp(A)[E]\\0&e^A\end{pmatrix}.
\]

块ODE的一阶变分即可验证。A、E不交换时不能用E exp(A)替代。对行密度p，dot(p_next)=dot(p)exp(A)+p Dexp(A)[dot(A)]。[Al-Mohy–Higham 2009](https://doi.org/10.1137/080716426)已有成熟Fréchet算法；论文中的算术成本不等于此网络的实际提速倍数。

Continuation value满足(rho I-Q)v=r。rho固定时

\[
(\rho I-Q)\dot v=\dot r+\dot Qv.
\]

可以复用分解，不应显式求逆。rho可训练时右端还要减v dot(rho)。对真正有限状态Markov生成元，rho>0时积分表示给出逆矩阵无穷范数不超过1/rho；实际浮点求解仍需残差和条件检验。

## 4. 固定 uniformization 参数的切向尾界

对行生成元Q，选与待优化参数无关、在声明区域始终有效的lambda>0，且lambda>=max_i(-Q_ii)，令P=I+Q/lambda非负、行和为1，z=lambda t。则

\[
e^{tQ}=e^{-z}\sum_{k=0}^{\infty}\frac{z^k}{k!}P^k.
\]

一个方向E_Q=dot(Q)给出dot(P)=E_Q/lambda，以及递推

\[
u_{k+1}=u_kP,\qquad \dot u_{k+1}=\dot u_kP+u_k\dot P.
\]

固定lambda、阶数及分段数后，这是固定多项式的切向计算。若K~Poisson(z)，截到k=N的矩阵导数尾项在精确算术下满足

\[
\|D e^{tQ}[E_Q]-D M_N(Q)[E_Q]\|_\infty
\le t\|E_Q\|_\infty\Pr(K\ge N).
\]

证明：D(P^k)有k个乘积项，各自范数不超过||E_Q||_infinity/lambda；再用E[K 1(K>N)]=z Pr(K>=N)。若初态同时变化，行向量l1尾界为

\[
\|\dot p\|_1\Pr(K>N)
+\|p\|_1t\|E_Q\|_\infty\Pr(K\ge N).
\]

此界不包括浮点舍入、参数相关lambda或动态改变阶数。当前_flow将reward积分拼入非保守增广矩阵，其行和不为零；不能把上述Markov界直接贴到整个增广action。必须另推增广界或拆开积分。[Differentiated uniformization的2024年研究](https://doi.org/10.1007/s00180-024-01454-9)是相关背景，本节不宣称通用方法创新。

## 5. 前向和反向的比较范围

对m=24观测、p=6未知坐标，可用p个JVP列或m个VJP行构成完整雅可比。p/m不是提速倍数：primal复用、矩阵函数导数、向量化、内存与调度成本都需实测。数千万未知权重不具备小p优势。GN仍依靠导数反复求解残差；显式导数省掉局部reverse pass不等于无梯度学习或单对输入输出的全权重闭式解。

## 6. 可以汇总的分布式步骤

在同一theta、模型、坐标与归一化版本下，按观测拆r=[r_1;...;r_K]、J=[J_1;...;J_K]。阻尼GN满足

\[
H=\sum_kJ_k^TJ_k+\lambda I,\qquad g=\sum_kJ_k^Tr_k.
\]

p=6时，对称局部H的独立上三角21项、g为6项，共27个数值；版本、路由、误差及完整性元数据另计。真实候选目标和线搜索仍需全局汇总。正规方程平方条件数，应比较QR/SVD或稳定的square-root汇总。p大时H的二次存储不可接受；按neuron分块会丢失一般存在的跨块项，必须作为近似检验。

陈旧theta、不同缩放、未知branch不能混入上述同点恒等式。27个数值可加也不证明独立运营者、隐私、拜占庭容错或通信净收益。

## 7. 实际资格顺序

1. 冻结QVI显式导数/JVP；验证括区、函数值、残差、广播反向归约、AD与双步长FD，保留失败。
2. 建立完整网络前向敏感度，核对所有状态项与24x6雅可比，单列精确knot约定。
3. 在相同质量门下计入完整成本，比较JVP、reverse Jacobian、GN与强L-BFGS；不改写正在准备的跨段恢复协议。
4. 再测实际两宿主共同theta、真实残差/雅可比或稳定因子汇总、候选安装及端到端成本。

HIA可承载有界数值核、输入域检查、版本绑定与证据协议。现有Q24点积资格尚不包含本文的FP64根、矩阵指数、切向计算或完整训练；这些步骤各需实际数值和系统证据。
