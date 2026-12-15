# 冻结命中 law 接入 Core：有限步合同与误差边界

本页仅做源级推导与下一模型规范，没有运行新 checkpoint forward、训练或质量比较。
已完成的五物理参数 VJP 见 [FROZEN_LAW_VJP_ZH.md](FROZEN_LAW_VJP_ZH.md)；
实际80格证据见 [FROZEN_LAW_VJP_RESULTS_ZH.md](FROZEN_LAW_VJP_RESULTS_ZH.md)。
它们并不证明连续适应性 Core 已被精确求解。

## 1. 必须区分三个模型

| 合同 | 状态/系数 | 已有解析式能证明什么 |
|---|---|---|
| 原确定性 Core | 每次调用输入上计算 mu，保存确定性状态特征 | 原 forward 与梯度审计的对象；nv 是 killed terminal mean |
| 新离散冻结核 | 给定完整状态，一个格点区间内冻结系数，保留输出联合 law；下一格点刷新 | 一步冻结核可以精确；完整核组合定义新的离散随机模型 |
| 连续适应性 reset 过程 | 系数在区间内部随随机状态更新，可能在命中时再更新 | 常系数 renewal 公式不能直接替代；需重新定义并控制冻结误差 |

格点刷新系数不破坏第二行的定义。保留完整条件 law 时，该格点 Markov 链是精确组合。
误差来自把它当作第三行的近似，或在两步之间额外将分布压成均值。

源绑定为 [原 Core](../neural/run_neural_portfolio.py)，
Git blob c40eaff83cd2b9a83f28fa1ddec386145819872c，
SHA256 9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804。
其 mu=bias+tanh(drift(signal))−rho*gate_R*v+gamma*gate_G*e−a；
gate 依赖 signal 与 c，而 sigma、barrier 是学习得到的逐神经元常参数。
现有源码没有定义这些量在一次调用内部如何随真实随机路径持续更新，
不能事后将某个连续模型说成原 forward 的隐藏精确语义。

## 2. 最小均值转换及其可训练范围

可以另名定义 deterministic renewal-moment cell：保持当步
p=H(b−v,mu,sigma,Delta) 及原 c/a/e 更新，仅将 nv 改为
\[
m_V=v+\mu\Delta-bm_N,\qquad
m_N=E[N_\Delta]=\sum_{n\ge1}H(nb-v,\mu,\sigma,\Delta).
\]
它是常系数即时 reset 的条件电位均值，定义新的确定性网络，
不等于保存完整随机状态的网络。

记 M_j 为 m_N 对 x=(v,mu,sigma,b,Delta) 的偏导。
已验证算子的 eta=0、r=1 情形给出
\[
D_\theta m_N=M_vD_\theta v+M_\mu D_\theta\mu+
 M_\sigma D_\theta\sigma+M_bD_\theta b+M_tD_\theta\Delta ,
\]
\[
D_\theta m_V=D_\theta v+\Delta D_\theta\mu+
 \mu D_\theta\Delta-m_ND_\theta b-bD_\theta m_N.
\]
mu 对 v/c/a/e、gates、encoder 等的依赖必须继续传播，
不能将条件偏导 M_mu 当作全网络梯度。

数学上真实终值 V<b 几乎处处，且可积，故 m_V<b。
初始 v=0、b>0 的精确均值递推保持域内；浮点截断仍须检查域余量，
不能越界后静默 clamp 而继续声称是同一模型。
custom VJP 逼近解析函数导数，附有实数尾界；
它不是对“项数随输入改变的停止程序”作精确自动微分。
forward 近似、backward 近似和截断分支跳变都需记录。

原输出是 x+out(nc)，不读取当步 nv。
仅改 nv 且保持 p 时，本次输出、c/a/e 均不变；
效果只能经下一次 mu 的 v 项进入 refinement。
因此只调用一次 Core 的初始质量及其输出参数梯度不能检验此转换。
不应重复运行一轮与原模型等价的单调用质量实验。

## 3. 保留分布时，一步究竟需要什么状态

一种明确的新格点随机模型可如下定义。给定当前完整 s=(c,v,a,e)、输入 x，
先计算并冻结所有系数。各神经元使用明确声明的条件独立 Brownian 驱动，
按已定义的联合 kernel 产生 (N_j,V_j)，令 A_j=1{N_j>=1}。
在区间末一次更新
\[
w_j=1-(1-A_j)e^{-\lambda_j\Delta},\quad
c'_j=(1-w_j)c_j+w_j\,candidate_j,
\]
\[
a'_j=a_je^{-\delta_j\Delta}+\kappa_jA_j,\quad
e'_j=A_j,\quad v'_j=V_j,\quad z'=x+out(c').
\]
多次命中仍只触发一次区间末 write/adaptation，是此定义的一部分。
若改为每次命中更新 adaptation、在命中时衰减或更新 gates，就定义了另一个模型；
(N,V) 甚至可能不再包含全部必要的命中时间信息。

给定确定状态时，E[c']、E[a']、E[e'] 等于以 p=E[A] 替换 A 的原更新，
E[v'] 则是 renewal mean。由于 out 线性，pre-decoder 的 E[z'] 也可精确。
但一般
\[
E[decode(z')]\ne decode(E[z']),\qquad
C_\eta(U(decode(z')))\ne U(decode(E[z'])).
\]
即使只走一块，非线性 decoder/utility/risk 也不能由均值替代。

继续到下一块时，至少保留 (A,V) 的联合 law，再由它得到 (c',a',e',v')。
A 和 V 不独立；不同神经元的条件独立也不推出混合随机初态后的边缘独立。
gates 依赖混合后的 c、后续输出依赖联合 latent，多模态质量中又有乘积项。
因此逐坐标均值、独立边缘乘积和完整状态 law 是不同近似。

原 initial 只调用一次 Core，四模态共享其同一 latent。
新随机版本也必须先抽取同一向量再供四个 heads 使用；
分别抽四次会改变组合相关性，不能声称保持原共享结构。
生成噪声条件于已有输入独立于隐藏 target；它本身不提供新的 target 观测。

## 4. 均值 closure 的误差不是冻结 law 的尾界

令 K(s,ds') 为上节格点 kernel，m(s)=E[S'|s]。
准确均值和确定性 surrogate 分别满足
\[
\bar s_{k+1}=E[m(S_k)],\qquad \widetilde s_{k+1}=m(\widetilde s_k).
\]
即使 m 每次精确求出，二者仍不同。
若在包含相应状态及其凸包的区域内，m 是 L-Lipschitz，且向量 Hessian 的
双线性算子范数不超过 B，则 Taylor 余项给出
\[
\|E[m(S)]-m(E[S])\|
 \le \tfrac12 B E\|S-E[S]\|^2,
\]
\[
\|\bar s_{k+1}-\widetilde s_{k+1}\|
 \le L\|\bar s_k-\widetilde s_k\|
      +\tfrac12 B\,\operatorname{tr}\operatorname{Cov}(S_k).
\]
只假设 Lipschitz 时，第一项可改界为 L*sqrt(tr Cov)。
这是条件性估计，须真正获得协方差和适用域中的常数。
随机电位的负尾无界，不能把有限 checkpoint 轨迹包络自动当作随机状态支撑；
局部化时还需另加退出概率/尾部误差。

已有相同均值反例使用初态 delta_0 和对±0.5的等概率混合，
b=sigma=t=1、mu=0。下一段命中概率分别是
2*Phi(−1)=0.317310508 与 Phi(−0.5)+Phi(−1.5)=0.375344740。
均值为0不决定下一段命中概率，因而也不决定后续 risk。

[实际 checkpoint 诊断](checkpoint/RESULTS_ZH.md) 已在 commit
514c0cfc04413e0157fd3e79d75a45bf2d01e596 发布：
6个冻结模型的168,192个标量调用比较了旧 killed mean 与冻结 renewal mean，
归一平均差约1.02%–2.10%，最大约13.28%。
所有后续路径仍使用旧状态。重复历史中的调用不是独立统计样本。
这些数字证明局部模型差异存在，没有估计新 stochastic Core 的 Cov(S_k)，
没有控制上述 Jensen closure，也不估计连续刷新系数的误差。

更不能从小 value error 推出参数梯度误差小。
例如 f_epsilon(theta)=epsilon*sin(theta/epsilon²) 一致不超过 epsilon，
但在 theta=0 的导数为1/epsilon。
若要用近似网络训练，需另有参数方向正则性与导数误差估计；
一条有限步均值差或少量 FD 不自动给出这种全域保证。

## 5. 连续刷新漂移：可用但有条件的 law 误差证书

可以比较一个另行定义的连续适应模型 P 与其格点冻结漂移模型 Q_h，
但须使用相同的初态、非退化 diffusion 矩阵 Sigma、barrier、reset及其它状态更新规则。
先在连续的 unreset 驱动路径上比较，再通过同一个 reset/输出映射推到观测状态。
假定两个问题存在且具有所需唯一性，Girsanov 密度是一个真鞅，
并且下式能量有限。仅有形式上的积分表达式或有限若干样本并不够。

令 b_t 和 b^h_t 是两种适应漂移。在这些条件下
\[
{\cal E}_h=E_P\int_0^T\|\Sigma^{-1}(b_t-b^h_t)\|^2dt,\qquad
D_{\rm KL}(P\|Q_h)=\tfrac12{\cal E}_h,
\]
\[
\operatorname{TV}(P,Q_h)
 \le \min(1,\tfrac12\sqrt{{\cal E}_h}).
\]
reset 与输出映射的数据处理不增大这个 TV。
绝对连续性、唯一性与能量等式的主源为
[Léonard, Girsanov theory under a finite entropy condition, Theorem 2.4](https://leonard.perso.math.cnrs.fr/papers/2012-Leonard-Girsanov%20theory%20under%20a%20finite%20entropy%20condition.pdf)。
特别是没有其附加唯一性条件时，该定理的能量不等式方向不能直接拿来当 KL 的上界。
本文对 reset 的使用是基于共同路径映射作出的条件性推论，没有引用一个不存在的
“任意自适应 Hepta 已满足全部条件”的定理。

若另能证明漂移 L-Lipschitz、sigma_min>0，并对相关真实路径有
E||S_t−S_floor(t/h)h||² <= C*(t−floor(t/h)h)，
才可推出 E_h <= L²*C*T*h/(2*sigma_min²) 和相应 O(sqrt(h)) 的 TV 界。
reset 会造成有限幅度跳变，靠近阈值的初态不满足从 Brownian 增量直接猜出的统一 C。
这些常数和路径期望尚未由 checkpoint 诊断校准。

这套比较在固定同一个 theta 时只改变漂移冻结规则。
若比较两个不同 sigma 的连续路径 law，二次变差一般不同，路径 law 可互相奇异；
若改变 barrier，reset 跳幅不同，命中路径部分可能不再绝对连续。
这两者都不属于该漂移变换的范围，不能借 Girsanov 将 sigma/b 偏导转换成有限 KL 证书。
解析命中 CDF 的参数可微性与整个连续路径的绝对连续性是不同命题。

对范围长度 R 的同一有界 payoff U，TV<=delta 给出
\[
|C_\eta^P(U)-C_\eta^Q(U)|
 \le\psi_\eta(R,\delta)
 =
 \begin{cases}
 \eta^{-1}\log[1+\delta(e^{\eta R}-1)],&\eta>0,\\
 R\delta,&\eta=0.
 \end{cases}
\]
这是对 exp(−eta U) 的振幅差作界，再用其正下界控制 log 得到的。
它可用于有界生成质量与有界预算费用，
不能直接用于无界 rN+qV；后者需要指数矩/加权误差控制。

固定共同偏好、费用和可行动作集合时，条件 CE 对 continuation 的 sup 误差为1-Lipschitz。
所以有共同全状态域上的逐阶段 kernel 误差界 delta_k 时，
固定策略或有限动作 Bellman 的价值误差可按各阶段 psi_k 之和控制。
此处没有把均值替代 delta_mean 的 TV 当成小量：
连续随机 law 与其单点均值 law 往往 TV=1。
改变状态压缩、风险偏好、费用或动作可行图时，还需额外算子误差；
此论证不提供 argmax 的参数可微性。

## 6. 一个真正有限、可实现的终端随机块规范

当前 width=12 的 initial Core 中，终端 decoder 只读取 c' 产生的 latent。
在第三节随机 write 定义及独立神经元驱动假设下，所需随机量只是12个 Bernoulli：
\[
p_\theta(A\mid x)=\prod_{j=1}^{12}p_j^{A_j}(1-p_j)^{1-A_j},
\quad p_j=H(b_j-v_j,\mu_j,\sigma_j,\Delta).
\]
可完整枚举4096种 A，而非先将 A 换成 p。
四模态必须共享同一 A 和 initial latent。
这并不表示完整多步 V 分布已被离散化。

用当前合成任务的有限 hidden target H 与固定后验 pi(H|x)，
共同固定 eta 的终端条件目标可写为
\[
J_\theta(x)=-\eta^{-1}\log
 \sum_Ap_\theta(A\mid x)\sum_h\pi(h\mid x)e^{-\eta U_\theta(A,h)} .
\]
直接对完整 U 求 CE；不对随机 STOP baseline 差值冒用 cash translation。
A 来自生成器条件噪声，不能根据隐藏 h 选取。

令 rho_j=logit(p_j)，w 为上述联合倾斜概率，保持后验不依赖 theta，则
\[
D_\theta J=E_w[D_\theta U_\theta(A,h)]
 +\sum_j\frac{p_j-E_w[A_j]}{\eta}D_\theta\rho_j .
\]
第一项固定 A，沿真实 decoder、latent、encoder 作 BP；
第二项是生成 law 的 score。
eta=0 时第二项系数的极限为 Cov(U,A_j)。
固定-law utility VJP 不含第二项，不能直接充当新目标完整梯度。
实现需要稳定 log probability 或成对条件求和，不能除以已舍入为0的 p。
若后验也学习，要加其 law 导数；未使用的下一步状态参数不能宣称已被训练。

按原完整 Linear 图保留门控计算、共享 coefficient/candidate precompute 时，
源级 forward MAC 估计为
\[
(4224-144)+4096(144+6144)=25,759,728
\]
每请求。144为 Core.out，6144为四 heads。
这未包含特殊函数、概率/质量/后验求和、反向或内存，也不是实际 hook 测量。
不能仍按原10368 MAC initial forward记账。
以后若删除确定无效的门控操作，应另立明确账本。

有限枚举只闭合另名的一块终端目标及梯度语义。
第二块读取 V 并刷新漂移，4096个 write patterns 不再包含全部状态；
也不能称现有73节点 H2 模型获得了免费扩展。
其参数目标仍非凸，Merton 类比不提供全局训练保证。

## 7. 当前证据与后续门槛

| 项目 | 当前状态 |
|---|---|
| 冻结 count law 的五物理偏导 | 已解析推导、80格独立数值验证、完整证据 |
| 原 checkpoint 的 killed/renewal mean 差异 | 已发表原路径诊断，没有替换 forward |
| deterministic renewal-moment cell | 本页给出链式接口与范围；未训练 |
| 一块 stochastic-write CE | 本页给出有限目标、必要 score、源级成本；未执行 |
| 多块 stochastic Core 分布传播 | 需要联合状态/核的算法及受控近似 |
| 连续自适应冻结误差 | 需要模型定义、共同路径规则及可计算能量/退出界 |
| 近似模型的训练导数误差 | 不能由现有均值差推断，需单独控制 |

后续实验应先选择并冻结一个明确模型合同，再决定数据、预算、梯度门与质量门。
本页没有选新 heldout、调整风险偏好/噪声或宣称修复提升了生成质量。
