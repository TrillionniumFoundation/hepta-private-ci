# 从有限真 law 的梯度到近似 actor–critic：偏差、误差传播与保守改进（Root v1.1）

## 0. 范围与结论

本文接续《有限 law-shift 递归 NDU 梯度》及连续/混合稿 V2.1，只推导固定合法程序上的训练接口，不声称现有 FIT64、原仿射拟合或某个真实模型已经满足这些条件。本文不运行模型、拟合、采样、宿主程序或新数学 fixture。

需要区分五件事：

1. 对完整有限联合 law 的求导可以精确；把条件均值替换成小批量均值后再经过非线性 flow，梯度通常有偏。
2. 对一个冻结参数点及同一真实 law，actor score 项的 critic 误差可以按实际可达概率和非线性传播权重界定。
3. 值残差或 MSE 小，不意味着 encoder/forward/decoder/law 的参数导数误差小。
4. 若另有真实目标在整个可行更新线段上的 Hessian 上界，梯度误差界可给严格改进的保守步长。
5. 风险预算、硬资源、实际信息时序与真实计算费用仍是独立约束；不能从效用改善推得风险可行。

所有梯度使用同一个当前参数点 θ、同一个外部任务和共同根 law μ。

## 1. 可求导的有限程序

### 1.1 原程序及其展开

把有限合法程序展开为完整公开历史树。隐藏状态只经真实条件联合 law 进入条件均值，控制只能使用实际可见的信息。不可把训练标签、尚未付费取得的观测或另一个互斥分支的状态放入 actor 输入。

节点 h 的条件概率为 p_hj(θ)，子节点值为 y_hj(θ)。基本 profile 是
\[
m_h=\sum_jp_{hj}y_{hj},\qquad
y_h=F_{E_h}(m_h),\qquad
F_E(m)=\frac{4Em}{4+(1-E)m},\quad E=e^{4ad}\ge1. \tag{1}
\]
真实值与用于误差界的近似值均处于已证明不变的盒 [-4,0]。费用按照原任务进入 terminal、driver 或边界；物理预算扣账本身不自动等于效用费用。先取 identity 价值边界；非 identity 的 J 必须另加真实导数、误差和传播因子。

随机动作若在服务开始前揭示，应先放真实的动作选择节点，再放各动作的服务节点。动作相关时长或费用不能无声移到共同 F 之外。失败、取消、超时和 paid Emit 的终态全部保留，不删除失败行重新归一化。DAG 可展开成历史树；实现合并节点时，各进入路径的运输权重要相加，不能选一个祖先乘积代替全部路径。

### 1.2 参数、初始信息与策略类

固定 θ 的梯度定理要求一个邻域内有共同合法结构、可微概率/状态/评估映射及相同硬资源与信息语义。固定菜单本身不保证 hard argmax、RNE、clip 后 tie-break 或中断分支可微。

若根位于非平凡公开 I0 之后，条件 law 和梯度应条件于 I0。完整程序起点在 encoder/信息取得之前时，应沿真实公共前缀递推，不能把 E[Y0] 自动当作完整起点 NDU。

随机 actor 指程序实际采用的随机控制 law。固定 shared-key→action 表没有每次访问重新独立抽样的语义。若先随机抽全局表，须在真实抽表/揭示位置对整张表的概率求导；不能为套公式添加不存在的局部随机性。

### 1.3 Flow 导数

记 D=4+(1-E)m≥4。则
\[
L=F_m=\frac{16E}{D^2},\quad H=F_E=\frac{4m(m+4)}{D^2}, \tag{2}
\]
\[
F_{mm}=\frac{32E(E-1)}{D^3},\quad
F_{mmm}=\frac{96E(E-1)^2}{D^4}. \tag{3}
\]
因此
\[
0<L\le E,\quad |H|\le1,\quad
0\le F_{mm}\le K_2(E)=\frac{E(E-1)}2,\quad
0\le F_{mmm}\le K_3(E)=\frac{3E(E-1)^2}{8}. \tag{4}
\]
F 对 m 为凸；这不是全局凹优化、唯一 portfolio 或分散化收益的证明。

## 2. 非线性 flow 的小批量代入有偏

### 命题 A：明确反例

取 X∈{-4,0}，各概率 1/2，E=2。则
\[
F_2(\mathbb EX)=-8/3,\qquad \mathbb EF_2(X)=-2. \tag{5}
\]
二者是先求均值再 flow 与先 flow 再平均的不同目标。

令坏分支概率 pθ=1/2+θ，终值仍 -4 或 0。在 θ=0，坏/好分支 score 为 2、-2，真实梯度为
\[
g=\frac{d}{d\theta}F_2(-4p_\theta)\big|_0=-32/9. \tag{6}
\]
三种代入式却分别给
\[
\mathbb E[F_2(X)s(X)]=-4,\qquad
\mathbb E[F'_2(X)Xs(X)]=-2,
\]
\[
\mathbb E[F'_2(X')]\mathbb E[Xs(X)]=-5, \tag{7}
\]
最后一式两估计独立。证明：F2 在两终值上仍为 -4、0，F'2 分别为 1/2、2；逐项代入。F2(-4p)=-8p/(1+p) 给式 (6)。第一式是另一个目标 EF2(X) 的无偏梯度，但不是本任务梯度；独立拆批去掉协方差，却不去掉曲率偏差。□

这不证明任何特殊去偏估计器都不可能存在；它证明普通 plug-in 与简单拆批本身不提供无偏保证。

### 命题 B：单节点偏差界

X1,…,Xn 在固定 θ、固定条件节点及同一 law 下 iid 且在盒中。m=EX，mhat 为样本均值。Taylor 余项及 (4) 给
\[
0\le\mathbb EF_E(\widehat m)-F_E(m)
 \le \frac{K_2(E)\operatorname{Var}(X)}{2n}. \tag{8}
\]
若 bhat 无偏估计 b 并与 mhat 独立，则
\[
\|\mathbb E[F'_E(\widehat m)\widehat b]-F'_E(m)b\|
 \le\frac{K_3(E)\operatorname{Var}(X)\|b\|}{2n}. \tag{9}
\]
证明分别展开 F 和 F'，一阶项均值零，二阶导数由 K2/K3 控制；第二式再用独立性。□

无需无偏或独立性，逐样本还有
\[
\|F'_E(\widehat m)\widehat b-F'_E(m)b\|
 \le E\|\widehat b-b\|+K_2(E)|\widehat m-m|\|b\|. \tag{10}
\]
合法联合误差事件足以支持保守训练。固定 θ/critic 的集中界不能原封不动用于同批选择出的 θ/critic；需要独立评估、具有相应条件独立结构的 cross-fit，或覆盖被选函数类的统一界。

## 3. 共享 actor 的 score 项误差

### 3.1 精确同 law 梯度

本节限制 θ 只改变程序真实采用的随机动作概率 αθ(a|kh)。给定完整公开历史与动作后的 encoder、环境、decoder、费用、服务时长均固定。连续 effort 同时改变服务核的情形应使用第 5 节的完整导数。

设 dh=Pθ(到达历史 h)，sh(a)=∇θ log αθ(a|kh)，Qh(a) 是执行动作后完整合法 continuation 的真实值。Γh 是到达 h 前各 flow 的 L 乘积，Kh=Γh Lh；瞬时纯随机选择节点可取 Eh=1。完整根梯度为
\[
g=\sum_{h\in\mathcal D}d_hK_h
 \sum_a\alpha_h(a)s_h(a)Q_h(a). \tag{11}
\]
零概率或支持改变时先用 Σa(∇αa)Qa 原式；score 式只在相关概率正且可微时使用，不形成 0/0。

证明：逐节点求导：
\[
\nabla y_h=L_h\left(\sum_jp_{hj}\nabla y_{hj}
+\sum_j(\nabla p_{hj})y_{hj}\right).
\]
本节 terminal 的直接参数导数为零。沿有限树展开，每个局部概率导数被其祖先 pL 的乘积运输，即 dhKh。代入 ∇α=αs 即得 (11)。共享参数意味着所有实际采样位置的项都对同一个 θ 相加，不允许各节点独立调参数。□

式 (11) 已包含访问概率随 actor 改变的效应，不应另加未经推导的 occupancy 导数项。但 dh、Kh 在换 θ 后通常改变，旧点的误差界不能未经覆盖条件沿用。若同一 key 在不同历史下不决定同一合法动作分布，须保留完整历史或真实全局表 law；公式不能修复 shared-key 类的不可拼接性。

### 3.2 Critic 误差界

冻结本次梯度估计用的 critic 与传播权重。设
\[
\epsilon_{Q,h}=\max_a|\widehat Q_h(a)-Q_h(a)|,\quad
\epsilon_{K,h}=|\widehat K_h-K_h|,\quad
S_h=\sum_a\alpha_h(a)\|s_h(a)\|,
\]
并要求 Q、Qhat∈[-4,0]。令
\[
\widehat g=\sum_h d_h\widehat K_h
             \sum_a\alpha_h(a)s_h(a)\widehat Q_h(a).
\]
则
\[
\boxed{\|\widehat g-g\|
\le\sum_h d_hS_h(K_h\epsilon_{Q,h}+4\epsilon_{K,h}).} \tag{12}
\]
证明：分解
\(\widehat K\widehat Q-KQ=K(\widehat Q-Q)+(\widehat K-K)\widehat Q\)，
再三角不等式。Kh≥0 来自单调 flow；第二项用 |Qhat|≤4。□

K 精确时，Σaαasa=0 允许每节点误差 ea=Qhata−Qa 减去公共常数。取最大最小误差的中点，可把 εQ 换为 span(e)/2。局部 action-independent 值偏移不影响该 score 项；若它改变 mhat 进而改变 Khat，传播权重误差仍要计入。

这解释优势误差和值误差的区别之一。critic 与权重的 stop-gradient 是此估计器的定义；随意再加其参数导数会变成另一个估计器。若参数确实改变 forward/decoder，应使用完整导数，而不是一概 detach。

### 3.3 非线性传播权重的误差

E 精确、J 为 identity，且每个祖先节点 |mhat−m|≤εm,r 时，
\[
|\widehat L_r-L_r|\le K_2(E_r)\epsilon_{m,r},
\]
\[
\epsilon_{K,h}\le
\sum_{r\preceq h}K_2(E_r)\epsilon_{m,r}
 \prod_{i\preceq h,\ i\ne r}E_i. \tag{13}
\]
证明为两个有限乘积逐因子的望远镜展开，使用 |L|、|Lhat|≤E。这里是当前同一个 θ 的导数，不是两个旧策略间的 secant。

若每路径 Σr log Er≤A、所有 εm,r≤εm，则
\[
K_h\le e^A,\qquad
\epsilon_{K,h}\le\tfrac12e^A(e^A-1)\epsilon_m. \tag{14}
\]
因为 Σr(Er−1)≤ΠrEr−1。每路径至多 N 个 actor 决策、Sh≤Smax 时，粗界是
\[
N S_{\max}\{e^A\epsilon_Q+2e^A(e^A-1)\epsilon_m\}. \tag{15}
\]
通常应保留 (12) 的实际 dh 权重。非 identity 的 J 必须另有 J' 上界与误差，不能直接沿用 (14)。

### 3.4 MSE、可达权重与 shared key

K 精确时 Cauchy–Schwarz 给
\[
\|\widehat g-g\|\le
\left[\sum_h d_hK_h^2\sum_a\alpha_h(a)\|s_h(a)\|^2\right]^{1/2}
\left[\sum_h d_h\sum_a\alpha_h(a)
 |\widehat Q_h(a)-Q_h(a)|^2\right]^{1/2}. \tag{16}
\]
第二因子是当前真实 on-policy 访问测度下的真实 continuation 误差，不是任意经验 loss。用训练分布 ν 的 MSE 代替，至少需要 dhαh(a) 相对 ν 的覆盖/密度比上界，并另处理 target 噪声、统计误差和模型偏差。访问测度总质量可达 N，并非自动归一化。

同 key 历史若有相同菜单及 α、s，可按
\[
W_k=\sum_{h:k_h=k}d_hK_h,\qquad
\overline Q_k(a)=W_k^{-1}\sum_{h:k_h=k}d_hK_hQ_h(a) \tag{17}
\]
聚合 (11)，Wk=0 项忽略。target 是当前 θ 的 NDU 运输加权条件值，不是普通 key 均值；是否属于受限参数类仍需证明。若训练单位为 Q/64，回到效用误差须乘 64，MSE 须乘 4096。

## 4. 采样梯度可以无偏于近似泛函，而非真目标

### 命题 C：冻结 critic 后的有限轨迹估计

条件于先前训练资料，冻结 θ、Qhat 与由它构成的 Khat。用 n 条独立、完整、同 law 的实际轨迹，逐条计算
\[
Z=\sum_{h\text{ 本轨迹实际访问}}
 \widehat K_hs_h(A_h)\widehat Q_h(A_h). \tag{18}
\]
Khat_h 必须是冻结 critic 对该公开历史给出的量，不能换成未经处理的同条未来随机回报。条件期望公式给 EZ=ghat，后者由第 3 节定义，通常不等于真 g。

若每路径至多 N 个决策、|Khat|≤Kbar、|sh,r(a)|≤Sr、|Qhat|≤4，坐标 r 满足 |Zr|≤Br=4NKbarSr。Hoeffding 给
\[
P(|\bar Z_r-\widehat g_r|>\eta_r)
 \le2\exp\{-n\eta_r^2/(2B_r^2)\}. \tag{19}
\]
对参数维数 D 的坐标取 Σδr≤δ，并使右端≤δr，则在同一概率至少 1−δ 的事件上
\[
\|\bar Z-g\|\le
\epsilon_{\rm critic}+\sqrt{\sum_{r=1}^D\eta_r^2}. \tag{20}
\]
证明：每坐标范围长度 2Br；逐坐标集中及 union bound，再用 (12)。无需坐标之间独立。□

独立评估不是假设轨迹内部独立；内部全部公共历史依赖保留。失败轨迹也在原 law 中，不能只平均成功轨迹。训练后选择 θ 或 critic 的同一批资料，若直接再当 (19) 的独立评估数据，证明不成立。

只有 logged partial data 时，(18) 不可凭空形成完整目标策略轨迹。合法 importance weighting 需要完整已知 logging 条件 propensity、所有目标正概率分支的支持、正确停止/失败信息与相应权重界；长路径比率可以很大。零覆盖动作的目标不是未记录的 counterfactual 标签。保留记录可以给识别区间，但不能把缺项置零。

训练数据上的 MSE、部署期间的 actor 随机性、外部根分布不确定性是三类不同误差。条件于冻结训练结果的界可再对训练随机性积分得到无条件结论，但前提仍是其所需独立性/统一覆盖真实成立。

## 5. 同时训练 encoder、forward、decoder 与 law

### 5.1 值误差不能控制 tangent：两个反例

**反例 1（小值误差、大参数导数误差）。** 真实终值为 -2，a=0，真实 Yθ恒为 -2。取 0<ε≤1，
\[
\widehat Y_\theta=-2+\epsilon\sin(\theta/\epsilon^2).
\]
整个参数域的值误差≤ε、MSE≤ε²；让近似值与时间无关，内部时间残差为零，terminal 残差也≤ε。θ=0 时值恰好正确，但
\[
\nabla_\theta\widehat Y_0=1/\epsilon,\qquad \nabla_\theta Y_0=0. \tag{21}
\]
所有函数光滑且在盒内。若要求正 a，可在 terminal 之前插入预先承诺的固定正-a服务段，并在逆向递推中作用 F2；导数误差仍被一个严格正的有限因子放大。把 θ 换成 encoder 输出 x、令 x=eθ(o)=θ，也直接得到 encoder chain-rule 的反例。

**反例 2（当前 law 完全相同，law 导数不同）。** 真实坏分支概率 pθ恒为 1/2，近似
\[
\widehat p_\theta=1/2+\epsilon\sin(\theta/\epsilon^2),\quad
0<\epsilon\le1/4.
\]
两分支终值 -4、0，服务 E=2。全域 TV 距离≤ε，两个概率始终≥1/4；θ=0 两 law、条件值乃至所有终值都完全一致。但是
\[
g_{\rm true}=0,\qquad g_{\rm model}=-32/(9\epsilon). \tag{22}
\]
因此只识别一个 θ 点的联合 law、或保证一个 C0 law 误差，不能识别模型族随 θ 改变的真实方向。自动微分拟合模型只给该拟合模型的导数。

这两例没有否定所有基于值拟合的训练方法；它们否定“只要 value residual/MSE 足够小，tangent 便自动正确”的推论。

### 5.2 完整 chain rule 与必须识别的对象

对完整有限程序，
\[
\nabla y_h=L_h\nabla m_h+H_h\nabla E_h,\quad
\nabla m_h=\sum_j(\nabla p_{hj})Q_{hj}
            +\sum_jp_{hj}\nabla Q_{hj}, \tag{23}
\]
\[
\nabla E_h=4E_h(d_h^{\rm time}\nabla a_h+a_h\nabla d_h^{\rm time}). \tag{24}
\]
这里 d_time 是服务时长，与第 3 节的到达概率 dh 不同。所有导数均是沿当前参数化状态/历史的总导数；概率项包含 encoder 初值与受控转移/观测 law 的变化。费用若进入 Q 或边界，也必须求导。

例如 x0=eθ(o)，完整目标写为 Vθ(x0)，则
\[
\nabla_\theta J=
\partial_\theta V_\theta(x_0)
+D_xV_\theta(x_0)\,D_\theta e_\theta(o). \tag{25}
\]
控制 (25) 的误差需要相应的状态梯度、encoder Jacobian 及其误差；仅控制 V 的数值不够。初始观测本身若由 θ 控制，另有其真实 law 项，不能仍当外生固定 o。

隐藏状态模型还需同一可见历史下的联合 posterior 导数。只要隐藏分支合法可识别，可以在完整联合核上用直接概率导数递推；不能让 actor 看到隐藏状态以绕过 filtering。概率很小的 Bayes 分母会放大导数误差，须有相应下界或直接保留未归一化联合表示的界。

### 5.3 一个可计算的 C1 误差递推

以下给 identity 边界的保守充分界。p、phat 都非负、和为 1，在共同分支上可微；Q、Qhat 都在盒内。定义
\[
\epsilon_p=\sum_j|\widehat p_j-p_j|,\quad
\epsilon_{\partial p}=\sum_j\|\nabla\widehat p_j-\nabla p_j\|,
\]
\[
\epsilon_Q=\max_j|\widehat Q_j-Q_j|,\quad
\epsilon_{\partial Q}=\max_j\|\nabla\widehat Q_j-\nabla Q_j\|,
\]
\[
B_p=\sum_j\|\nabla p_j\|,\quad
B_{\partial Q}=\max_j\|\nabla Q_j\|.
\]
则
\[
\epsilon_m\le\epsilon_Q+4\epsilon_p,\qquad
\epsilon_{\partial m}\le
4\epsilon_{\partial p}+B_p\epsilon_Q
+B_{\partial Q}\epsilon_p+\epsilon_{\partial Q}. \tag{26}
\]

证明：值差用 Σphat(Qhat−Q)+Σ(phat−p)Q。导数差准确分解为
\[
\sum_j(\nabla\widehat p_j-\nabla p_j)\widehat Q_j
+\sum_j\nabla p_j(\widehat Q_j-Q_j)
+\sum_j(\widehat p_j-p_j)\nabla Q_j
+\sum_j\widehat p_j(\nabla\widehat Q_j-\nabla Q_j),
\]
逐项范数估计即得。□

再设 E、Ehat∈[1,Ebar]。直接微分 (2)，在共同盒上有
\[
|L_m|\le K_2(\bar E),\quad
|L_E|=|H_m|\le1+2\bar E,\quad |H_E|\le8. \tag{27}
\]
最后一式来自 \(H_E=8m^2(m+4)/D^3\)；这些是保守界，并不声称最优常数。因此
\[
\epsilon_L\le K_2(\bar E)\epsilon_m+(1+2\bar E)\epsilon_E,
\]
\[
\epsilon_H\le(1+2\bar E)\epsilon_m+8\epsilon_E. \tag{28}
\]
若 Bm、BE 分别是真 \(\|\nabla m\|\)、\(\|\nabla E\|\) 上界，则
\[
\boxed{\epsilon_{\partial y}\le
\bar E\,\epsilon_{\partial m}+B_m\epsilon_L
+\epsilon_{\partial E}+B_E\epsilon_H.} \tag{29}
\]
证明用
\(\widehat L\,\Delta\nabla m+\Delta L\,\nabla m+
\widehat H\,\Delta\nabla E+\Delta H\,\nabla E\)，
再用 |Lhat|≤Ebar、|Hhat|≤1。□

ε∂E 必须来自真实导数误差合同，不能由 εE 推得。若 critic 还满足
\(\widehat y=F_{\widehat E}(\widehat m)+r_\theta\)，
则 (29) 另加 \(\|\nabla r_\theta\|\)。小 r 不自动给小 ∇r。非 identity 的 J 同理需要 J、J_y、J_θ 及必要混合导数的误差界。

### 5.4 什么附加条件能从 C0 转向 C1

一个明确的充分条件是：残差 r 在 θ 周围完整半径 ρ 的球内 |r|≤ε，并且该球内 Hessian 算子范数≤M。对任意单位方向 v 和 0<t≤ρ，
\[
|v^\top\nabla r(\theta)|
\le\epsilon/t+Mt/2. \tag{30}
\]
证明：中心差商的绝对值≤ε/t；它与 r'(0) 的差，是 [-t,t] 上导数变化的平均，由 |r''|≤M 界为 Mt/2。对所有单位方向取上确界即可。若 M>0 且 \(\sqrt{2\epsilon/M}\le\rho\)，得
\[
\|\nabla r(\theta)\|\le\sqrt{2M\epsilon}. \tag{31}
\]
若最优 t 超出 ρ，取 t=ρ；M=0 时也使用 (30)。

这需要邻域内的统一残差和曲率界，不是当前 θ 的一项 MSE。反例 (21) 的高频参数振荡恰好违反所需统一曲率控制。

### 5.5 Hessian 上界也可以沿有限程序递推

在共同可行 C2 邻域中，写 bm1≥||∇m||、bm2≥||∇²m||，bE1、bE2 类似。链式法则给
\[
\nabla^2y=
L\nabla^2m+H\nabla^2E+
F_{mm}\nabla m\nabla m^\top+
F_{mE}(\nabla m\nabla E^\top+\nabla E\nabla m^\top)+
F_{EE}\nabla E\nabla E^\top.
\]
因此可取
\[
b_{y,2}\le
\bar E b_{m,2}+b_{E,2}
+K_2(\bar E)b_{m,1}^2
+2(1+2\bar E)b_{m,1}b_{E,1}
+8b_{E,1}^2. \tag{32}
\]
对 m=ΣpQ，有
\[
b_{m,2}\le
\max_j b_{Q_j,2}
+4\sum_j\|\nabla^2p_j\|
+2\left(\sum_j\|\nabla p_j\|\right)\max_j b_{Q_j,1}. \tag{33}
\]
这些界由 terminal 及已识别的 encoder/transition/decoder/cost 一、二阶界初始化。自动微分可以实施代数，但不能把没有证据的参数/时长/law 导数界置零。真实 wall time、离散中断、量化和 hard selector 通常不能仅凭源码可求导算子获得这些前件。

## 6. 梯度近似何时足以保证真实 NDU 改进

### 定理 D：带梯度误差的可行步长

J 是完整程序的真实根 NDU，外部任务、law 解释、信息时序和费用定义固定。给定 θ、方向 v，整个线段 θ+αv（0≤α≤αcap）合法且 J 为 C2，Hessian 算子范数≤𝓗。一次估计 g_est 满足
\[
\|g_{\rm est}-\nabla J(\theta)\|\le\epsilon.
\]
定义 δ=g_est·v−ε||v||。则每个允许的 α 都满足
\[
\boxed{J(\theta+\alpha v)-J(\theta)
 \ge\alpha\delta-\tfrac12\mathcal H\alpha^2\|v\|^2.} \tag{34}
\]

证明：沿真实线段用积分 Taylor 公式，
\[
J(\theta+\alpha v)-J(\theta)
=\alpha\nabla J(\theta)\cdot v+
\int_0^\alpha(\alpha-t)v^\top\nabla^2J(\theta+tv)v\,dt.
\]
第一项至少 α(g_est·v−ε||v||)，第二项至少 −𝓗α²||v||²/2。□

δ>0、𝓗>0 时，任何
\[
0<\alpha<\frac{2\delta}{\mathcal H\|v\|^2},
\quad\alpha\le\alpha_{\rm cap} \tag{35}
\]
给严格改善。若
\(\alpha_*=\delta/(\mathcal H\|v\|^2)\)
整段合法，则改善至少
\[
\delta^2/(2\mathcal H\|v\|^2). \tag{36}
\]
若只知 α≤αcap 合法，取 min(αcap,α*) 并使用 (34)，不可仍不加条件地声称 (36)。只知道 θ→θ+v 合法时 αcap=1。𝓗=0 的情形直接是 αδ，下界不含除以零的式子。

特别地取 v=g_est，r=||g_est||>ε；若允许步长 (r−ε)/(𝓗r)，改善至少 (r−ε)²/(2𝓗)。小梯度相对误差过大时，这个充分条件不会接受更新；它不证明该点已最优。

### 推论：凸参数集合上的投影步

Θ 闭凸、θ∈Θ、η>0，取精确欧氏投影
\(v=P_\Theta(\theta+\eta g_{\rm est})-\theta\)。
投影变分不等式给 g_est·v≥||v||²/η。若真实目标在 θ→θ+v 上满足同一 Hessian/合法性前件，则
\[
J(\theta+v)-J(\theta)
\ge(1/\eta-\mathcal H/2)\|v\|^2-\epsilon\|v\|. \tag{37}
\]
严格改善要求 v≠0 且
\((1/\eta-\mathcal H/2)\|v\|>\epsilon\)。
非凸最近点、近似投影、仅 L1 径向缩放或另一个数值投影不能直接引用该结论；它们需要各自已证明的方向不等式。参数集合凸也不等于部署策略类可以任意节点拼接。

### 6.1 真实部署目标与 surrogate 的区别

(34) 的 Hessian 必须属于真实部署程序的 J。若用连续 affine scores 的光滑损失求梯度，但实际动作经 RNE、clip、argmax 和固定 tie-break，surrogate 的 Hessian 不控制部署 J。局部严格 margin 只保证离散选择不变；它不自动给新策略改善。跨切换边界应比较候选完整程序的真实/有界递归值，不能把 surrogate 的下降量充当全局 NDU 增益。

同样，额外 critic query、encoder 更新、读取新特征若改变真实时钟、服务成功率或费用，须包含在 J 的模型和更新比较中。不能先证明零成本 surrogate 改进，再省略真实新增操作。

### 6.2 同一根 μ 与统计事件

若有一族根 law μ，(34) 应分别或统一对同一个 μ 的旧新程序成立，且最终用同一方向/同一步长。若所有 μ 的改善下界≥κ>0，才得到对应 worst-root 目标改善≥κ。不能在不同节点各换 worst μ，也不能用两个独立最坏值之差替代同 law 的局部收益证明。

若梯度误差、Hessian 界及风险界各来自统计事件，应先建立一个同时有效的事件。方向和步长可在该事件覆盖的条件内依数据选择，因为 (34) 对所有允许方向成立。概率结论是
\[
P(\text{接受且真实改善条件失败})\le\delta_{\rm total},
\]
不是未经额外条件的 \(P(\text{失败}\mid\text{接受})\le\delta_{\rm total}\)。

## 7. 风险与硬资源另行满足

设 Rj 是输出 j 的真实错误概率或相对共同 baseline 的风险差。baseline 是比较时冻结的完整程序；若其本身也随 θ 变化，必须同时保留它的导数。假设在同一可行线段上另有
\[
|R_j(\theta)-\widehat R_j|\le\epsilon_{R,j},\quad
\|\nabla R_j(\theta)-\widehat g_{R,j}\|\le\epsilon_{gR,j},
\]
以及真实风险 Hessian 上界 𝓗R,j。则
\[
R_j(\theta+\alpha v)\le
\widehat R_j+\epsilon_{R,j}
+\alpha(\widehat g_{R,j}\cdot v+\epsilon_{gR,j}\|v\|)
+\tfrac12\mathcal H_{R,j}\alpha^2\|v\|^2. \tag{38}
\]
证明是与 (34) 同一 Taylor 公式取上界。每个输出、每个所要求的同根 μ 都必须满足原预算。效用梯度向上不推出式 (38) 下降。

若风险不可微或没有这些导数界，使用合法完整程序的精确风险递推、条件风险界或独立评估界；不能因缺少界就省略风险门。紧预算、尤其处于有限目录的风险下界时，正效用方向未必存在风险可行步长。对偶惩罚可以生成候选，但惩罚 loss 的改善不是风险通过的证明。

hard paid/held/commit 账、所有结构分支（含样本零频分支）上的预算与 deadline 则需逐路径保持。风险的条件资本分配必须使用实际共同条件 law；期望风险界不能代替硬资源约束。

## 8. 最小训练与推理接口

下表列出数学推导真正需要的输入，而不是另造执行框架。

| 接口 | 必须包含的事实 | 不能替代它的量 |
|---|---|---|
| 冻结完整程序 | 可见历史、实际动作抽样位置、服务/失败/终止、全部费用、共同根 law | 仅静态输出分数 |
| ActorAtTheta | 真实 α、同参数 score、共享 key/表约束、参数支持邻域 | 未部署的 softmax surrogate |
| ContinuationCritic | 同 continuation 的 Q/条件均值与误差、实际访问覆盖 | 任意训练 MSE 或正则化 normal-equation residual |
| TransportWeights | 当前 θ 的 F_m/J_y 及误差，完整公共前缀 | 另一个策略的 secant 或免费查询假设 |
| TangentModel | encoder/reset/decoder/law/cost/time 的真实导数及误差 | 单个 θ 下 law 拟合正确 |
| StepDomain | 完整可行邻域及真实 Hessian/曲率上界 | 一批梯度的经验平滑程度 |
| RiskAndLedger | 每输出条件风险界、同 μ 预算、所有硬分支准入 | 效用改善或拉格朗日 loss 下降 |

一个可实现但有条件的训练轮次是：先固定实际 actor θ 与其 continuation 语义；用训练资料拟合 critic/必要的 tangent 模型；冻结这些估计；用独立的完整同 law 轨迹估计 (18)，并合并 (12)/(20)/(29) 的误差；在已验证的参数域内按 (34) 提案，另满足 (38) 和硬账本；没有曲率/导数依据时改用完整候选之间的有界值比较。

例如要把 (19) 的 Euclidean 采样误差压到 ηg，若所有 Br≤B，可取每坐标阈值 ηg/√D、失败预算 δ/D，充分样本量为
\[
n\ge\frac{2DB^2}{\eta_g^2}\log(2D/\delta). \tag{39}
\]
这是保守条件，不是声称该样本量在当前任务可负担。N、score 上界、非线性运输权重或 importance ratio 大时，该界可能非常宽；不能用“无偏”二字忽略这一点。

若 θ 同时训练 foundation model 的 forward latent dynamics、decoder 或观测 law，新增的实质资料是这些变化的联合转移/观测/成本信息、合法参数扰动覆盖，或已知可微生成机制与真实随机耦合。仅末端质量标签、现有有限支持分类数据、当前点的 posterior/value 拟合不能识别所有导数。模型内部可知的抽样概率可以给 score；实际机器延迟、失败与外部数据 law 仍须另有来源。

actor 参数共享不允许将独立节点最优动作拼成一张未必可实现的表。critic 可以在完整历史上估值；部署仍须满足原 actor 可见输入和共享约束。MPC 每次重新求解也必须支付新增查询费用，并保留一个真实可行的已承诺 continuation；不能通过规划器的离线知情程度增加线上信息。

所有开发内部拟合/选择与最终独立评估应按冻结协议分开。已经暴露并用于方法选择的旧 CAL/UJI 不能改名为新的独立证据。本文没有读取这些数据，也没有给出新的真实模型收益。

## 9. 与已完成精确小例的接合及未完成事项

前篇 law-shift 文稿/候选源的原自然包为 515d41846decd26bbdd0c42d682c7c707cb1c281。[完整证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed231911e96160c5b5520d5540abf1ccd4cb8cc2/research/ndu_completion_20261219/recursive_control_20261222/finite_law_shift_gradient_v1/FINITE_LAW_SHIFT_NDU_GRADIENT_ZH.md)与[原始实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31879f323a5d2a4d771873b134701b4dd681e236/research/ndu_completion_20261219/recursive_control_20261222/finite_law_shift_gradient_v1/RESULT.actual.json)已由 Root 全量核对并正常推送：唯一运行 57/57 断言、3 参数点、6 flow、2 完整轨迹，完整梯度 −9/8、遗漏 score 后 +3/8，差分严格负。此处引用该既存结果，没有重新执行，也未把该数学 fixture 当作模型训练数据。

本稿新增的是近似训练的条件定理、偏差反例、C1 误差递推与保守步长。式 (26)–(29)、(34)–(37) 曾由 ep11_peer 仅作纯符号交叉核对；这不等于全文独审或实际算法资格。

当前仍需实质取得：真实任务下的联合 law/encoder 充分性或表示缺陷界；actor 可达历史的覆盖；候选邻域内的概率/时长/成本一、二阶依据；同一完整程序的独立风险与效用评估；以及 actual critic/encoder/commit 执行费用。本文的充分条件说明这些量到位时可以怎样接受训练更新，并不声称它们已由现有有限实验全部闭合。
