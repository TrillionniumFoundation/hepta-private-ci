# Encoder 初态进入最优输出组合：有限模型的接口与梯度

## 1. 初态与预算是两个不同的量

本扩展把用户提出的 encoder→forward output process 初值明确放进控制方程。encoder 给四个生成过程提供初态 z；预算仍是编码完成后的可用计算资源，不能把初态当作可任意增加的预算。不同 encoder 的物理初始化成本仍须单独计入全流程资源账；固定剩余预算的控制定理不免除该成本。两日期、完整八事件、严格风险单调门与固定真实价格沿用 MULTITARGET_WATERFILL_ZH.md。

先构造可证明的标量状态模型。为各过程固定 L_i≥1，选择
\[
0<\alpha_iL_i<\log2,\quad
0\le z_i=E_\theta(o)_i\le L_i-1,\quad
A_i=1-e^{-\alpha_iL_i}.
\]
定义实际输出曲线
\[
h_i(s)=\frac{1-e^{-\alpha_i s}}{A_i},\quad 0\le s\le L_i.
\]
这次最终状态是 z_i+x_i+y_{ji}，不再默认从零开始。完整可行集仍是
\[
\mathcal P=\{x,y_j\ge0:\ \mathbf1^\top x+\mathbf1^\top y_j\le1
\text{ for every }j\}.
\]
每个路径实际使用的 early+late 份额最多1，所以最终状态不会超过 L_i。

z 是可观测输入经 encoder 产生的状态，不能从未来的私有 target 或评估标签读入。晚期公开的任务状态可以改变该时刻的 target；提前使用它们仍会改变原信息时序。L、真实费用、任务偏好、剩余预算和事件法则均是固定的外生定义。同一公开状态/history 与同一公开 profile 必须使用同一 canonical 控制；不能按未公开评估标签分别选择私有 law。公开 profile 应作为控制器输入或实验共同固定配置。

## 2. 为什么不能任意加一个“质量偏置”

若直接用 b_0+(1-b_0)g(s) 代替 g(s)，对于平方损失，
\[
-\frac{d^2}{ds^2}\big[-(b_0+(1-b_0)g(s)-\tau)^2\big]
=2(1-b_0)(\alpha/A)^2r
 \big[(1-b_0)(2r-1)+A(\tau-b_0)\big].
\]
当 b_0>τ 时，最后一项可为负；原强凹证明不再自动成立。例如取 τ=0、α=1/2、s=1、b_0=9/10，括号为
\[
\tfrac1{10}(2e^{-1/2}-1)
-\tfrac9{10}(1-e^{-1/2})
=\tfrac{11}{10}e^{-1/2}-1<0,
\]
因为 \(e^{1/2}>1+1/2>11/10\)。这里 g 使用原 unit-range 的 A=1−e^(−1/2)，偏置 b_0 与后文 H 的系数 b 不同；由解析连续性，正曲率也存在于 s=1 左侧的一段域内区间。

因此“把 encoder 输出加到原质量函数上”不是一个无需证明的改动。这里通过固定总状态范围和 α_iL_i 的限制，显式恢复所需曲率；没有把任意真实 decoder 都假定为该标量曲线。

## 3. 任意允许初态下的强凹性

对 deadline 与 continuation 分别允许目标向量
\(\tau^D_j,\tau^L_j\in[0,1]^4\)，定义
\[
G^D_j(w;z)=-\sum_i[h_i(z_i+w_i)-\tau^D_{ji}]^2,\qquad
G^L_j(w;z)=-\sum_i[h_i(z_i+w_i)-\tau^L_{ji}]^2.
\]
令 r=e^{-αs}，则每个标量负损失的负二阶导为
\[
2(\alpha/A)^2r(2r-1+\tau A)
\ge k_i
=2(\alpha_i/A_i)^2e^{-\alpha_iL_i}
 (2e^{-\alpha_iL_i}-1)>0.
\]
下界对整个 z box 与全部可行策略共同成立。

令 H(v)=av+b log cosh(v)，a=1+tρ、b=tη，
a>b≥0，\(\ell=a-b>0\)，ψ=H^{-1}。固定
\[
D_j=G^D_j(x;z),\quad
T_j=G^L_j(x+y_j;z)-d^\top y_j,\quad L_j=\psi(T_j).
\]
以完整八事件法则 p_e>0、Σp_e=1，t>0、γ≥0，定义
\[
F(v)=\sum_e p_ev_e-t\gamma\!
 \left(\sqrt{1+\operatorname{Var}_p(v)/t}-1\right),
\quad
V_z(x,Y)=\psi\big(F(D_1,\ldots,D_4,L_1,\ldots,L_4)-d^\top x\big).
\]
全域单调门是
\[
m_e=1-\gamma\sqrt{t(1-p_e)/p_e}>0.
\]
所有后继与根值非正，所以 \(1/a\le\psi'\le1/\ell\)，且 ψ 凹。先前强凹证明逐项成立：以新的 k_min 代入，得到
\[
A_D=\sum_jp_{Dj}m_{Dj},\quad B_j=p_{Lj}m_{Lj}/a,\quad
\mu_F=\frac{k_{\min}}{a(5/A_D+\sum_j1/B_j)}>0.
\]
完整20维问题有唯一最优策略。这是对固定允许 z 的结论；同一个 μ_F 又对整个已声明初态 box 有效。早期 reduced value 的强凹下界仍为
\(\mu_E=k_{\min}A_D/a\)。

## 4. 带初态的水位式

固定 x、R=1−1ᵀx。晚期每个状态的单坐标边际变成
\[
M_{ji}(s)=2(\tau^L_{ji}-h_i(s))h_i'(s).
\]
它在 [0,L_i] 严格递减。按同一二次方程反解阈值 s_ji(p)：
\[
s_{ji}(p)=0
\quad\text{if }\tau^L_{ji}=0
\text{ or }p\ge2\alpha_i\tau^L_{ji}/A_i,
\]
否则
\[
s_{ji}(p)=-\alpha_i^{-1}
\log\!\left[
\frac{1-\tau^L_{ji}A_i+
\sqrt{(1-\tau^L_{ji}A_i)^2+2pA_i^2/\alpha_i}}2
\right].
\]
现在 0≤s_ji(p)≤L_i，不再把阈值的绝对状态上界误写成1。最优新增服务为
\[
\boxed{y^*_{ji}=[s_{ji}(d_i+\lambda_j)-z_i-x_i]_+.}
\]
水位使总新增服务不超过 R，并满足互补性。上界为
\[
\overline\lambda_j
=\max(0,\max_i[M_{ji}(z_i+x_i)-d_i]).
\]
R>0 且零水位超预算时，唯一根在 (0,overline λ_j)；R=0 取最小乘子 overline λ_j。非绑定时取0。

这仍只需四个标量晚期根和一个四维 early 问题。稳定阈值公式保持不变，只把 A 换为 −expm1(−αL)；它的实数等价性不证明所有 F64 极端情况都已通过。

对偶化只放松总预算，保留冗余宽盒 0≤y_i≤L_i−z_i−x_i；阈值最大点因此始终在已证曲率域内。不能在求非可行端需求时提前截到较窄的 1−x_i 而仍声称原严格下降式不变。

原水位 dual gap \(\epsilon_j=\lambda_j(R-\sum_i y_{ji})\) 以及
\[
0\le U_z(x)-V_z(x,\widetilde Y)
\le \ell^{-2}\sum_jp_{Lj}m^+_{Lj}\epsilon_j
\]
也成立，前提仍是精确阈值、非负水位与真实可行性。

## 5. 初态梯度不是 early 控制梯度

定义 \(\mathcal V(z)=\max_{(x,Y)\in\mathcal P}V_z(x,Y)\)。
可行集不随 z 改变，最优策略唯一，且固定策略的 V 对 z 连续可微。因此 value envelope 给
\[
\nabla_z\mathcal V(z)
=\partial_z V_z(x^*(z),Y^*(z)).
\]
这里只停止 argmax 对 z 的导数；由 z 引起的真实输出变化必须保留。边界点按允许的单侧方向解释。

令 v=(D,L)，\(\bar v=\sum_ep_ev_e\)，
\(S=\sqrt{1+\operatorname{Var}_p(v)/t}\)。则
\[
F_e(v)=p_e\left(1-\gamma(v_e-\bar v)/S\right)>0.
\]
在同一最优 forward 的状态处记
\[
M^D_{ji}=2(\tau^D_{ji}-h_i(z_i+x_i^*))h_i'(z_i+x_i^*),
\]
\[
M^L_{ji}=2(\tau^L_{ji}-h_i(z_i+x_i^*+y^*_{ji}))
                   h_i'(z_i+x_i^*+y^*_{ji}).
\]
正确的初态偏导是
\[
\boxed{
\partial_{z_i}\mathcal V
=\frac{\sum_jF_{Dj}M^D_{ji}
 +\sum_j[F_{Lj}/H'(L_j)]M^L_{ji}}{H'(\mathcal V)}.}
\]
该式没有 late 预算影子价格减项：增加初态不是支出本轮 late 预算。若 g_x 是同点完整20维目标对 early 份额的偏导，则
\[
\partial_{z_i}\mathcal V=g_{x_i}+d_i/H'(\mathcal V).
\]
相反，对固定 z 的 reduced early 梯度是
\(g_x-\sum_j c_j\lambda_j\mathbf1\)。混用这两种梯度会把资源计费和初态传递混为一谈。

初态的偏导可以为负，例如某个已存在输出超过真实目标；算法不能只保留正梯度或强行把“更多初态”当作收益。

## 6. Encoder 与真实生成器的训练接口

对实际观测 o，固定其训练/评价事件法则及真实任务配置：
\[
J(\theta)=\mathbb E_o[\mathcal V(E_\theta(o))].
\]
若 encoder 可微、交换期望与导数满足支配条件，则
\[
\nabla_\theta J
=\mathbb E_o[J_{E_\theta}(o)^\top\nabla_z\mathcal V].
\]
这是一个具体的 encoder→初态→全局最优控制→root NDU 的训练链。当前七参数 profile VJP 验证并未覆盖这一新增四初态接口，需要单独的新协议与实际执行。

若真实生成器本身还含共享参数 φ，且终端质量由真实 decoder 输出计算，令联合参数 w=(θ,φ)、z=E_w(o)，一般式是
\[
\nabla_wJ
=\mathbb E[
J_{E_w}(o)^\top\partial_z V+
(\partial_wV)_{z,q\ {\rm fixed}}
]_{z=E_w(o),q=q^*}.
\]
J_Ew 包含所有真正进入初态的共享参数；若 E 只依赖 θ，φ 对应块为0。直接偏导固定 z 和 q，避免重复计入 encoder。

直接模型路径包括各模态 decoder、状态转移和共享 backbone；它们不能因采用 envelope 而删除。若更换为耦合网络导致内层不再全局凹，只能使用确实得到的控制解及相应一阶/局部性质，不能借用本标量族的全局最优标签。

初态只能影响实际生成结果和真实评估量。把 encoder 输出作为自报质量，同时跳过 decoder/assessor，不构成上述学习目标的实现。未知动态参数或条件法则需独立校准；不能任意调低真实成本、风险厌恶或失败概率以提高自报 NDU。

## 7. 近似控制的使用条件

对完整真实可行策略 q 和精确完整20维残差 Γ，
\[
\|q-q^*(z)\|\le\sqrt{\Gamma(q)/\mu_F}.
\]
若固定声明域内 \(\partial_zV(z,q)\) 对 q 的 Lipschitz 常数为 L_zq，
则使用同一个 q 的近似 envelope 满足
\[
\|\partial_zV(z,q)-\nabla_z\mathcal V(z)\|
\le L_{zq}\sqrt{\Gamma(q)/\mu_F}.
\]
这个常数不能从一次有限差分拟合后冒称全域界。有限精度还要另加梯度求值误差、Γ 舍入误差及可行性误差；本稿没有报告机器区间结论。

## 8. 下一次资格的明确对象

新协议应固定非零/非对称 z、非均匀法则、不同速率和价格、至少一个同时非零目标、晚期预算绑定/不绑定/零余量的实例。独立 full20D 值/梯度与多起点参考检验控制；对四个 z 坐标重新求解正负扰动检验初态 envelope；共享 encoder 的参数差分则重算所有受影响的任务。

独立审阅原稿见 [ENCODER_INITIAL_PEER_ZH.md](ENCODER_INITIAL_PEER_ZH.md)。本版按该审阅补明联合参数链、公开 profile、初始化成本与冗余宽盒；公式均已独立核验，仍为 SOURCE_ONLY，尚未跑任何新数值实例。它没有修改已封的80-case、七参数VJP或异质one-hot菜单。研究依据为 MULTITARGET_WATERFILL_ZH.md、同目录 THEORY_ZH.md 与 scalar_recourse_v1/FULL_POLICY_CURVATURE_ZH.md。
