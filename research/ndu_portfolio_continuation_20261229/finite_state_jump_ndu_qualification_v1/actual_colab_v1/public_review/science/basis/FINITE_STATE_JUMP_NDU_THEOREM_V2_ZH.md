# 有限状态跳跃 NDU：闭域、收缩与一阶时间极限 V1

状态：SOURCE_ONLY，作者推导待 ROOT 独立审阅。本文证明一个固定有限状态模型的结论；没有执行 ODE 求解、Decimal 根、Torch、native、训练或 provider。所有旧 profile、源码、8+1 层实际任务和科学结果不变。

## 1. 固定模型、时钟与定理

令 \(I=\{1,\ldots,n\}\)，\(n\ge1\)。每个状态的动作集 \(A_i\) 固定、非空且有限。对 \(j\ne i\)，给定有限常数 \(q_{ij}^a\ge0\)，定义
\[
q_i^a=\sum_{j\ne i}q_{ij}^a,\qquad \bar q=\max_{i,a}q_i^a.
\]
给定 \(r_i^a\in[-R,0]\)、\(M>0\)、\(g\in K=[-M,0]^n\)，以及固定偏好
\[
\beta\ge0,\quad \rho>\lambda\ge0,\quad \kappa=\rho-\lambda>0,\quad
\beta M\le1,\quad 0\le R\le \rho M-\lambda\log\cosh M. \tag{1}
\]
\(M=0\) 时必有 \(R=0,g=0\)，结论退化为恒零，以下证明取 \(M>0\)。

时间单位先固定，\(q\) 是该单位下的到达率，\(r\) 是效用率。暂不在 continuation 中另减随机事件费。费用已由状态、终端评分或 \(r\) 明确编码，且各项只计一次。若另减随机事件费，方差中的交叉项与费用平方项会改变下文，不能沿用本定理。

记
\[
b_i^a(v)=\sum_{j\ne i}q_{ij}^a(v_j-v_i),\quad
\Gamma_i^a(v)=\sum_{j\ne i}q_{ij}^a(v_j-v_i)^2,\quad
f(x)=\rho x+\lambda\log\cosh x,
\]
\[
H_i(v)=\max_{a\in A_i}
 \{b_i^a(v)+r_i^a-\beta(\sqrt{1+\Gamma_i^a(v)}-1)\}-f(v_i). \tag{2}
\]
剩余时长为 \(\tau\)，目标 ODE 为
\[
u'(\tau)=H(u(\tau)),\qquad u(0)=g. \tag{3}
\]
这是剩余时长约定；不能把其符号直接用于日历时刻的向前终端问题。

定义 \(\delta_{\max}=1\) 当 \(\bar q=0\)；否则
\(\delta_{\max}=\min(1,\bar q^{-1})\)。对 \(0<\delta\le\delta_{\max}\)，令
\[
p_{ij}^{a,\delta}=\delta q_{ij}^a\ (j\ne i),\qquad
p_{ii}^{a,\delta}=1-\delta q_i^a. \tag{4}
\]
这是显式 Euler 转移核 \(I+\delta Q\)，不是声称它等于有限时间 CTMC 的精确转移矩阵。零概率原子可以存在，不能擅自删除正概率稀有事件。

若 \(Y=v_J,\ J\sim p_i^{a,\delta}\)，定义原形状的矩 NDU 备份
\[
h_\delta(x)=x+\delta f(x),\qquad
T_{\delta,i}^a(v)=h_\delta^{-1}\!
 \left[\mathbb EY+\delta r_i^a-
 \beta\delta\{\sqrt{1+\operatorname{Var}(Y)/\delta}-1\}\right],
\quad (T_\delta v)_i=\max_aT_{\delta,i}^a(v). \tag{5}
\]

**定理。** 在 (1) 下：
1. (3) 对每个 \(g\in K\) 有所有 \(\tau\ge0\) 的唯一解；\(K\) 正向不变。流 \(\Phi_\tau\) 保序，并满足
   \(\|\Phi_\tau v-\Phi_\tau w\|_\infty\le e^{-\kappa\tau}\|v-w\|_\infty\)。
2. \(T_\delta:K\to K\) 保序，且以
   \(\alpha_\delta=(1+\kappa\delta)^{-1}\) 为 sup 范数收缩上界。每个有限层模型的最优值取得，具体策略范围见第 7 节。
3. 下述完全显式常数给出，对 \(T=N\delta\)，
\[
\|T_\delta^Ng-\Phi_Tg\|_\infty
\le C\delta^2\sum_{k=0}^{N-1}\alpha_\delta^k
\le C T\delta. \tag{6}
\]
\(N=0\) 时两侧为0。近似备份的附加误差是相同权重的逐层误差和，详见第 8 节。上述均为实数数学结论，不等于任何固定浮点诊断已经取得严格误差界。

## 2. ODE 的存在、闭域与比较

先说明全局存在与唯一性，而不预设解已经留在盒内。每个动作函数在 \(\mathbb R^n\) 上全局 Lipschitz：\(b\) 的常数为 \(2q_i^a\)，且
\[
\sqrt{1+\Gamma_i^a(v)}
=\left\|\left(1,\{\sqrt{q_{ij}^a}(v_j-v_i)\}_{j\ne i}\right)\right\|_2
\]
相对于 sup 范数的 Lipschitz 常数不超过 \(2\sqrt{q_i^a}\)。\(\log\cosh\) 是 1-Lipschitz。因此 \(H\) 有全局常数
\(2\bar q+2\beta\sqrt{\bar q}+\rho+\lambda\)；有限个函数的逐坐标最大值保持该常数。Picard 唯一解可延拓至所有有限时长，不发生有限时爆炸。

上盒面 \(v_i=0\) 时，\(b_i^a\le0,r_i^a\le0,\Gamma_i^a\ge0\)，故 \(H_i(v)\le0\)。下盒面 \(v_i=-M\) 时，令 \(d_j=v_j+M\in[0,M]\)，则
\[
b_i^a\ge0,\qquad \Gamma_i^a=\sum q_{ij}^a d_j^2\le M b_i^a,\qquad
\beta(\sqrt{1+\Gamma_i^a}-1)\le\tfrac12\beta\Gamma_i^a\le\tfrac12 b_i^a.
\]
由 (1)，每个动作在该盒面的分量均不小于
\(-R+\rho M-\lambda\log\cosh M\ge0\)。连续 Lipschitz 向量场在盒的各面均向内或相切；等价的首次越界比较给出 \(K\) 正向不变。

更具体地，把任意解逐坐标投影为 \(P_Ku\)，令 \(d_K=\|u-P_Ku\|_\infty\)。在取得最大盒外偏差的坐标，盒面方向条件给
\(D^+d_K\le L_{\rm global}d_K\)；\(d_K(0)=0\)，Gronwall 得 \(d_K=0\)。因此上述闭域论证并不依赖形式上的“导数为0就不能越界”。

记动作向量场
\(G_i^a=b_i^a+r_i^a-\beta(\sqrt{1+\Gamma_i^a}-1)-f(v_i)\)。
对 \(j\ne i\)，在 \(K\) 内
\[
\partial_jG_i^a(v)
=q_{ij}^a\!\left(1-\frac{\beta(v_j-v_i)}{\sqrt{1+\Gamma_i^a(v)}}\right)\ge0, \tag{7}
\]
并且其 Jacobian 第 i 行和为
\[
\sum_j\partial_jG_i^a(v)=-f'(v_i)
=-\rho-\lambda\tanh(v_i)\le-\kappa. \tag{8}
\]
式 (7) 用到了 \(\beta\ge0,\beta M\le1\)；根唯一性不能代替这个单调条件。

给定 \(u,v\in K\)，若 \(e_i=u_i-v_i=\max_j(u_j-v_j)=m\ge0\)，在连接二者的盒内线段上，
\[
G_i^a(u)-G_i^a(v)
=\int_0^1\left[
 \sum_{j\ne i}\partial_jG_i^a(v+\theta e)(e_j-m)
 -f'(v_i+\theta m)m\right]d\theta
\le-\kappa m. \tag{9}
\]
取在 u 处取得 \(H_i(u)\) 的动作，并用 \(H_i(v)\ge G_i^a(v)\)，同样得到
\(H_i(u)-H_i(v)\le-\kappa m\)。对两条解，应用于
\(m_+(\tau)=\max(0,\max_i(u_i-v_i))\) 的上 Dini 导数，得
\(D^+m_+\le-\kappa m_+\)。初始有序时它恒为0，故流保序。
再交换两条解，合并两个正部即得
\[
\|\Phi_\tau u-\Phi_\tau v\|_\infty
\le e^{-\kappa\tau}\|u-v\|_\infty. \tag{10}
\]
不要求最优动作随状态连续，也没有对 max 的切换面作不存在的经典微分。

## 3. 精确一步矩恒等式

固定 i,a，并令 \(D=Y-v_i\)。由 (4)，
\[
\mathbb ED=\delta b_i^a(v),\qquad
\mathbb ED^2=\delta\Gamma_i^a(v).
\]
所以这是精确恒等式，而非仅渐近展开：
\[
\mu=\mathbb EY=v_i+\delta b_i^a(v),\qquad
\frac{\operatorname{Var}Y}{\delta}
=\Gamma_i^a(v)-\delta b_i^a(v)^2. \tag{11}
\]
当 \(q_i^a>0\)，加权 Cauchy–Schwarz 给 \(b_i^a(v)^2\le q_i^a\Gamma_i^a(v)\)；
\(q_i^a=0\) 时两者均为0。因 \(\delta q_i^a\le1\)，式 (11) 右端非负。省略 \(-\delta b^2\) 就改变了实际一步离散风险；它仅在极限中消失。

## 4. 离散备份的闭盒、单调与收缩

对任意固定有限概率向量 p，记
\[
F_{\delta,p}(y)=\mu-\beta\delta(\sqrt{1+\operatorname{Var}_p(y)/\delta}-1).
\]
在 \([-M,0]^n\) 上，它的坐标导数为
\[
\partial_jF_{\delta,p}
=p_j\!\left(1-\frac{\beta(y_j-\mu)}
 {\sqrt{1+\operatorname{Var}_p(y)/\delta}}\right)\ge0,\qquad
\sum_j\partial_jF_{\delta,p}=1. \tag{12}
\]
零概率坐标的导数为0；方差为0也无奇点，因为根号内至少为1。盒是凸的，沿线段积分说明 F 保序且 1-Lipschitz（sup 范数）。常值输入给
\(F(-M\mathbf1)=-M,\ F(0)=0\)，故 \(F(y)\in[-M,0]\)。

\(h_\delta\) 在整条实轴上严格递增且满射，因为
\[
1+\kappa\delta\le h_\delta'(x)\le1+(\rho+\lambda)\delta.
\]
其全局逆为 \(\alpha_\delta\)-Lipschitz。再由 (1)，
\[
h_\delta(-M)=-M-\delta(\rho M-\lambda\log\cosh M)
\le-M-\delta R,\qquad h_\delta(0)=0.
\]
备份自变量 \(F(y)+\delta r\in[-M-\delta R,0]\)，所以根确在 \([-M,0]\)。
这一步先定义全局逆，再证闭域，避免循环使用“输出已在盒内”的假设。

每个 \(T_{\delta,i}^a\) 都保序且 \(\alpha_\delta\)-Lipschitz。有限 max 保持二者：
\[
\|T_\delta v-T_\delta w\|_\infty
\le\alpha_\delta\|v-w\|_\infty,\qquad
\alpha_\delta=(1+\kappa\delta)^{-1}<1. \tag{13}
\]

## 5. 显式常数与一步截断误差

下列常数均由模型和预声明步长上限决定，不取决于 N、终端 g 或实际最优动作：
\[
\begin{aligned}
B&=\bar q M+R+\beta(\sqrt{1+\bar q M^2}-1)
       +\rho M+\lambda\log\cosh M,\\
E&=\tfrac12\beta\bar q^2M^2,\\
L&=2\bar q(1+\beta M)+\rho+\lambda,\\
C_T&=E+(\rho+\lambda)(B+E\delta_{\max}),\\
C&=C_T+\tfrac12 LB.
\end{aligned} \tag{14}
\]
这里 \(C_T\) 下标表示离散映射 T 的局部常数，并非随总时长 T 变化。

首先 \(|b|\le\bar q M,\ 0\le\Gamma\le\bar q M^2\)，逐项取绝对值得
\(\|H(v)\|_\infty\le B\)。其次在盒内
\[
|b(v)-b(w)|\le2\bar q\|v-w\|_\infty,\quad
|\Gamma(v)-\Gamma(w)|\le4\bar q M\|v-w\|_\infty.
\]
\(\sqrt{1+x}\) 在 \(x\ge0\) 上为 \(1/2\)-Lipschitz，\(f\) 的常数不超过 \(\rho+\lambda\)；有限 max 保留常数，因此 H 在 K 上为 L-Lipschitz。B 与 L 保守但有效；不把其数值大小作为实验挑选门。

令 \(F_i^a(v)=b_i^a(v)+r_i^a-\beta(\sqrt{1+\Gamma_i^a(v)}-1)\)。式 (11) 给出的风险修正为
\[
e_i^a(v,\delta)
=\beta\{\sqrt{1+\Gamma_i^a}-\sqrt{1+\Gamma_i^a-\delta(b_i^a)^2}\}
=\frac{\beta\delta(b_i^a)^2}
 {\sqrt{1+\Gamma_i^a}+\sqrt{1+\Gamma_i^a-\delta(b_i^a)^2}}
\in[0,E\delta]. \tag{15}
\]
因此
\(\xi_i=\max_a(F_i^a+e_i^a)-\max_a F_i^a\in[0,E\delta]\)。
逆函数共同且递增，记 \(t_i=(T_\delta v)_i\)，则
\[
t_i-v_i+\delta\{f(t_i)-f(v_i)\}
=\delta H_i(v)+\delta\xi_i. \tag{16}
\]
这里没有假设离散与连续最优动作相同。先用逆函数 Lipschitz 性得
\[
|t_i-v_i|\le\alpha_\delta\delta(B+E\delta)
\le\delta(B+E\delta_{\max}).
\]
再用 (16) 与 f 的 Lipschitz 性得
\[
\|T_\delta v-v-\delta H(v)\|_\infty
\le \delta^2 E+\delta(\rho+\lambda)\|T_\delta v-v\|_\infty
\le C_T\delta^2. \tag{17}
\]
不要求显式 Euler 点 \(v+\delta H(v)\) 仍在 K；实际的 v 与 \(T_\delta v\) 已由第 4 节保证在盒内。

ODE 闭域和 B 界给 \(\|\Phi_s v-v\|_\infty\le Bs\)，故积分恒等式给
\[
\|\Phi_\delta v-v-\delta H(v)\|_\infty
\le\int_0^\delta L\|\Phi_s v-v\|_\infty ds
\le\tfrac12LB\delta^2. \tag{18}
\]
(17)+(18) 证明一致的一步误差
\[
\sup_{v\in K}\|T_\delta v-\Phi_\delta v\|_\infty\le C\delta^2. \tag{19}
\]
这核实了 (14) 中提出的全部候选常数，包括 E 的 \(1/2\) 系数。

## 6. 全局时间误差

置 \(v_k=T_\delta^kg,\ u_k=\Phi_{k\delta}g\)，两者都在 K。由 (13) 和 (19)，
\[
e_{k+1}:=\|v_{k+1}-u_{k+1}\|_\infty
\le\alpha_\delta e_k+C\delta^2,\qquad e_0=0.
\]
迭代即得 (6)，且还有不随总时长线性增长的界
\[
e_N\le
\frac{C\delta(1+\kappa\delta)}{\kappa}(1-\alpha_\delta^N). \tag{20}
\]
这里首先比较的是相同时刻 \(T=N\delta\)。若取 \(N=\lfloor T/\delta\rfloor\) 而仍要求比较 \(\Phi_Tg\)，须另加 \(B(T-N\delta)\le B\delta\)，不能把少走的一段时间冒充零成本 padding。固定 T 也可直接选 \(\delta=T/N\le\delta_{\max}\)。

## 7. 有限层 Markov 最优值与随机化的准确范围

先规定准则：在每个决策层观察当前 i，选一个 \(a\in A_i\)，按该动作的已声明 \(p_i^{a,\delta}\) 对下一层 continuation 应用 (5)。终端为 g。动作集、条件转移、费用和终端评分对历史的依赖已经全部进入状态 i；没有遗漏可观测信号、预算、输出承诺或隐藏变量。

令 \(V_0=g,\ V_k=T_\delta V_{k-1}\)。任一同准则下确定性非预见历史策略，在当前历史以 i 结束时，其下一层各分支值由归纳不超过 \(V_{k-1}(j)\)。备份坐标单调给当前值不超过 \(V_k(i)\)。反之，在每个 \((k,i)\) 选取有限集合中的一个最大化动作 \(a_k^*(i)\)，例如固定排序的首个最大者，逐层拼接即取得 \(V_k(i)\)。因此存在确定性、时间非齐次 Markov 最优策略；不是仅有未取得的 supremum。非空有限动作同时提供取得与可测选择，有限策略类允许逐状态拼接。

**私有随机化不能省略其可见时点和效用定义。** 若先实现随机选择的 a，再按 a 条件化执行上述准则，单个已实现分支的值不会超过该状态的最大动作值。若在这一步把未观测选择合成一个 mixture law 后才做一次 NDU，则它是一个显式定义的动作 law，不能把条件化与混合两种评估顺序默认为相同。

在一个可单独证明的特殊情形，mixture 恰为同一 profile 下若干已有动作 continuation laws \(Y_a\) 的概率混合，运行项恰为 \(\bar r=\sum_a\theta_a r_a\)，所有 continuation 在同一合法盒内。令 \(\mu_a,v_a\) 为各 law 的均值和方差，则
\[
\operatorname{Var}(Y_{\rm mix})
=\sum_a\theta_a v_a+\sum_a\theta_a(\mu_a-\bar\mu)^2,
\quad
\sqrt{1+\operatorname{Var}(Y_{\rm mix})/\delta}
\ge\sum_a\theta_a\sqrt{1+v_a/\delta}.
\]
后一不等式先用总方差再用根号凹性。因此混合动作的风险调整自变量不超过各自变量的加权平均，进而不超过最大者；由 \(h_\delta^{-1}\) 递增，其值不超过最佳纯动作。此处只证明“≤最大纯动作”，未把非线性反演与平均交换。若 mixture 带来不同信息、随机费用、共同资源或额外层次，应另立动作/状态与效用定义，不能泛化本取得结论。

同样，(3) 的存在与收缩只证明该有限 ODE 及由 (5) 导出的极限。它不自动给原连续 HCSN 的有限状态 Markov 充分性，也不代替更一般混合过程的可测反馈或黏性解定理。若真实状态包含持续 E/C、快状态、预算或过滤分布，必须证明所用有限表示保留全部条件核和可行集，或另外给抽象误差界。自生输出不是新的外部观测。

## 8. 近似备份与真实数值误差

设第 k 层近似输出 \(\widetilde T_{\delta,k}(v)\) 对所有实际可能的 \(v\in K\) 满足
\[
\|\widetilde T_{\delta,k}(v)-T_\delta v\|_\infty\le\eta_k.
\]
要求实际递推仍在 K，或使用
\(\widetilde v_k=P_K\widetilde T_{\delta,k}(\widetilde v_{k-1})\)。
因为 \(T_\delta v\in K\)，逐坐标投影不增该误差。由同一递推，
\[
\|\widetilde v_N-\Phi_Tg\|_\infty
\le \alpha_\delta^N\|\widetilde v_0-g\|_\infty
+C\delta^2\sum_{k=0}^{N-1}\alpha_\delta^k
+\sum_{j=1}^N\alpha_\delta^{N-j}\eta_j. \tag{21}
\]
若 \(\eta_j\le\eta(\delta)\)，额外项至多
\(\eta(\delta)\sum_{k=0}^{N-1}\alpha_\delta^k
\le T\eta(\delta)/\delta\)。
因此在没有额外抵消结构时，为由这一统一保证得到原 ODE 极限，须令
\(\eta(\delta)=o(\delta)\)；若 \(\eta(\delta)=O(\delta^2)\)，仍保持一阶全局误差。这里“须”指对一般误差序列的最坏情形保证，不声称每条特殊抵消序列都必须满足该充分条件。

该尺度确有内容。取单状态、\(\beta=\lambda=R=\bar q=0,\rho>0\)，则
\(T_\delta v=\alpha_\delta v\)。固定 \(T>0\)，令 \(g=-M/2\)，并选择
\[
0<c<\frac{\rho M}{2(e^{\rho T}-1)}.
\]
对 \(\delta=T/N\)，定义未投影递推
\(\widetilde v_0=g,\ \widetilde v_k=\alpha_\delta\widetilde v_{k-1}+c\delta\)。
其显式式为
\[
\widetilde v_k=-\frac M2\alpha_\delta^k+
\frac{c(1+\rho\delta)}{\rho}(1-\alpha_\delta^k).
\]
它随 \(k\) 单调增加，初值为 \(-M/2\)，终点随 \(\delta\downarrow0\) 趋于
\(-Me^{-\rho T}/2+(c/\rho)(1-e^{-\rho T})<0\)。
因此对足够小的 \(\delta=T/N\)，全部 \(0\le k\le N\) 离散点均在
\([-M/2,0)\subset K\) 内，投影从未激活，而
\[
\widetilde v_N-\alpha_\delta^Ng=c\delta\sum_{k=0}^{N-1}\alpha_\delta^k
\longrightarrow \frac c\rho(1-e^{-\rho T})\ne0.
\]
故仅令每步绝对误差趋于0并不足够；固定正误差容差更不能支持 \(\delta\to0\) 的原问题极限。

\(\eta_k\) 必须包括实际转移概率、均值/方差、根号、反演、动作比较和保存/投影的误差。若有**真实方程**残差上界 \(\varepsilon\)，反演误差可由 \(\alpha_\delta\varepsilon\) 控制；但浮点程序报告的 residual 数字本身不等于真实残差界。高精度 Decimal 对照也只给其预声明资格证据，除非另有舍入/截断包围证明，不能自动标为本定理的严格 \(\eta\)。

## 9. 与现有实现、事件边界及资格的边界

- 原 implicit_ndu V2 的真实接口是 CPU FP64、有限 1..64 原子、\(\delta\in[0.001,4]\) 和精确 Fraction 域准入。本定理的任意有限 n、任意足够小正 \(\delta\) 是数学族，不静默扩大该执行接口；\(\delta<0.001\) 的极限证明不声称旧程序已经运行。
- 现有八槽与 terminal law 合并的 generation 为8层，setup 另1层。本文改变 N 或细化 \(\delta\) 是研究固定生成元/价格单位的离散族，不把原任务重新标为 CTMC，也不抹去其 planning/执行费用。
- 有限强度跳跃是条件模型。强制首达边界、零时 reset cascade 或另计随机事件费必须按 Hybrid V2 分别处理；没有先完成这些语义，不能把它们塞入有限 \(q\) 后直接套本证明。
- 模型、rates、偏好、合法动作集和评分接口均固定。同一任务的 learned critic/law 换代需要独立版本和误差证据；这里没有识别或估计 q，也没有为当前数据附统计置信区间。
- 后继可以设计纯 Decimal/Fraction 资格核对闭域、矩恒等式、网格误差、动作取得和残差尺度。当前文件只有定理；未创建或授权任何实际科学 RUN，未根据实验结果调整常数或门限。

## 10. 原始依据与版本

本推导依据已独审 Hybrid V2 的内点局部矩语义，以及既有 implicit_ndu 的标量公式；证明在本文自包含完成。父源原字节不修改，完整绝对路径及 SHA256 随 SOURCE_FREEZE_V1.json 固定：
- Hybrid V2 正文：13059 B，SHA256 `1b72b96e1cfe53158a3fe525585edf0a4f1dc7dd01462f01cd50bcbba20c6cf2`。
- Hybrid V2 freeze：3923 B，SHA256 `60bf1fa348d2d26bcf476c9998344ff93fa72eefb997ff71512ed8917fbf33bb`。
- implicit_ndu.py V2：6398 B，SHA256 `74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535`。

来源 hash 证明字节关联，不证明真实条件核已被学习、费用已实际支付或有限抽象充分。所有这些外部事实仍需各自证据。
