# 外部效用锚定的 NDU 训练、全局控制误差与付费规划

状态：23 式已完成独立逐式审阅，并落实全域 gap、数值分母、共同不变域和 STOP 条件补正。本文给出与现有 NDU driver 接合的证明和实现条件；模型校准、训练与生成质量由各自实际实验单独报告。原稿、完整同行报告和逐项修订原件同时保留。

前驱为 docs/research/ndu_generated_conditional_moments_r346/ 的条件矩理论；实际实现依据固定 main 28cb55193e2fb9373c293635dd464d9910f3790b 的 joint_real、video V2、holding，以及本研究分支的 FrozenJet 与 shared-encoder 端点实验。下述结果各自列明适用域，不能把局部控制、共享参数训练与完整动态最优当成同一项已验证事实。

## 1. 决策对象与共同信息

将原输入 \(C\) 的文字、声音、图像、视频编码成初态 \(z_0=E_\theta(C)\)。初态需同时关联不可由模型任意修改的任务要求、剩余资源、实际时钟和当时可见的信息。若编码状态不是充分统计量，需另有 belief/state approximation 误差；重建输入并不自动证明 Markov 充分性。

输出组合动作 \(u\) 表示合法的生成进度、资源分配或同一输出空间中的混合。不同模态的对象不能直接进行向量加法。跨模态组合应通过同一任务的预先定义效用、完成要求和一致性约束评价。参数 \(\theta\) 不得自由改变用户偏好、真实账单或未来目标来抬高自己的分数。

本文局部训练结论在一个固定公开信息单元内成立：真实条件目标律与信息集固定，\(\theta\) 改变实际输出。若参数改变转移分布，则应使用第 3 节的分布导数，或在参数无关的随机种子上进行合法的重参数化；不能忽略分布变化。

Merton 的连续时间动态规划提供状态、控制、预算和价值函数的组织方式；递归效用允许把风险与 continuation value 放在同一动态目标中。这一对应不使算力预算自动成为可交易财富，也不赋予当前模型 Merton 特例的闭式解。[1][2]

## 2. 固定 NDU 逆映射

设 \(h>0,\rho>\lambda\ge0,\beta\ge0\) 已固定，定义
\[
 H_h(y)=(1+h\rho)y+h\lambda\log\cosh y,\quad
 D_h(y)=1+h\rho+h\lambda\tanh y,\quad \Psi_h=H_h^{-1}.
 \tag{1}
\]
全局 \(D_h\ge d_0:=1+h(\rho-\lambda)>0\)。在所有值非正的范围还可用
\[
 d_0\le D_h(y)\le A:=1+h\rho,\qquad
 |D_h'(y)|\le h\lambda .
 \tag{2}
\]
\(H_h\) 严格递增且满射，所以 \(\Psi_h\) 存在；其 Lipschitz 常数至多 \(d_0^{-1}\)。

取固定紧可行域 \(Q\)，令内部完整净目标为
\[
 \phi(\theta,u)=\mu(\theta,u)
 -h\beta\{\sqrt{1+\operatorname{Var}(X_{\theta,u})/h}-1\}
 -c(\theta,u).
 \tag{3}
\]
\(c\) 是本阶段已换算成效用单位的完整成本，不是未经标定的 MAC 个数。它表示本阶段总费用时不再乘一次 \(h\)。真实时间随机或费用与后续值相关时，应保留联合分支；本式的固定 \(h\) 与已公开确定费用不能用平均时间/平均费用替代。

定义
\[
 M(\theta)=\max_{u\in Q}\phi(\theta,u),\qquad
 J(\theta)=\Psi_h(M(\theta)).
 \tag{4}
\]
因为 \(\Psi_h\) 递增，内部最优动作与最终 NDU 最优动作相同。此等价只适用于共同 driver；不同动作的时钟/driver 不同，应先分别转成 NDU 值再比较。

## 3. 外部效用的路径导数和分布导数

先设概率律固定，\(X_{\theta,u}\) 在 \(\theta\) 上可微，二阶矩及微分交换由一个局部可积支配函数保证。固定 \(u\)，记
\[
 \mu=\mathbb EX,\quad s=\sqrt{1+\operatorname{Var}(X)/h}.
\]
则
\[
 \nabla_\theta\mu=\mathbb E\nabla_\theta X,\qquad
 \nabla_\theta\operatorname{Var}(X)
 =2\mathbb E[(X-\mu)\nabla_\theta X],
\]
从而
\[
 \boxed{\nabla_\theta\phi
 =\mathbb E\!\left[
 \left(1-\frac{\beta(X-\mu)}s\right)\nabla_\theta X\right]
 -\nabla_\theta c.}
 \tag{5}
\]
证明直接对均值与二阶矩求导；风险项中的 \(h\) 与方差导数中的 \(1/h\) 抵消，不能额外遗漏或增加一个 \(h\)。

若使用依赖参数的密度 \(p_\theta\)，假设共同支配测度、局部固定支持、可交换微分且 score \(l_\theta=\nabla_\theta\log p_\theta\) 可积，则需增加
\[
 \boxed{\mathbb E\!\left[
 \left(X-\frac{\beta}{2s}(X-\mu)^2\right)l_\theta\right].}
 \tag{6}
\]
证明：\(\nabla\mathbb EX=\mathbb E\nabla X+\mathbb E[Xl]\)，
\(\nabla\operatorname{Var}(X)=2\mathbb E[(X-\mu)\nabla X]
+\mathbb E[(X-\mu)^2l]\)，且 \(\mathbb El=0\)。

式 (5) 的重参数化导数和式 (6) 的 score 修正不能对同一分布变化重复计入。离散 token、分支切换或不可微外部评价不满足路径可微性时，需要合法的 score estimator 或有限候选值比较；本文没有据此宣称任意 decoder 都可直接逐路径求导。

## 4. 最优值梯度及共享参数的上下文权重

假设 \(\phi\) 在参数邻域与紧 \(Q\) 上联合连续、对 \(\theta\) 连续可微，参数导数也联合连续，最大动作 \(u^*(\theta)\) 唯一；可行域在该参数邻域保持不变。由最大值包络定理，
\[
 \nabla_\theta M=\partial_\theta\phi(\theta,u^*).
\]
与式 (1) 接合得到
\[
 \boxed{\nabla_\theta J
 =\frac{\partial_\theta\phi(\theta,u^*)}{D_h(J)}.}
 \tag{7}
\]
这里不必显式求 \(\partial_\theta u^*\)。证明可分别把旧/新参数的最大动作代入对方目标夹住差商，再利用唯一性与紧性；最后对 \(H_h(J)=M\) 求导。若最大动作不唯一，一般只能给最大化集合上的方向导数，不能自动给唯一梯度。若 \(Q\) 随 \(\theta\) 变化，约束移动的 KKT 项也不能省略。

对具有固定概率 \(\omega_s\) 的多个公开上下文，
\[
 {\cal J}(\theta)=\sum_s\omega_sJ_s(\theta),\qquad
 \nabla{\cal J}=\sum_s\omega_s
 \frac{\partial_\theta\phi_s(\theta,u_s^*)}{D_{h_s}(J_s)}.
 \tag{8}
\]
只遗漏最外层一个共同标量分母时，单上下文梯度仅发生正比例缩放；多个上下文的不同分母会改变合成方向。树内各 continuation 的分母也不同，不能据单上下文缩放性质省略内层伴随量。现有同名义半径比较正是用来区分方向和步长效果；实际 dyadic 位移长度仍须逐件报告。

编码器通过 \(z_0=E_\theta(C)\) 进入式 (7)，应继续乘相应初态 Jacobian。把输入转成初态给出了可训练接口；它本身不构成真实效用的导数或全模型最优性证明。

## 5. 控制求解误差如何传到训练梯度

本节仍针对真实同一 \(\phi\)。假设 \(-D_u^2\phi\succeq\kappa I\)，其中 \(\kappa>0\)，且 \(Q\) 凸。对真实可行候选 \(\hat u\)，有支持 gap
\[
 \Gamma=\sup_{v\in Q}\nabla_u\phi(\theta,\hat u)^\top(v-\hat u).
\]
强凹性与最大点的变分不等式给
\[
 0\le M-\phi(\theta,\hat u)\le\Gamma,\qquad
 \|\hat u-u^*\|^2\le\Gamma/\kappa .
 \tag{9}
\]
第二式使用的是支持 gap：由
\((g(\hat u)-g(u^*))^\top(\hat u-u^*)\le-\kappa\|\hat u-u^*\|^2\)
和 \(g(u^*)^\top(\hat u-u^*)\le0\)，可得
\(g(\hat u)^\top(u^*-\hat u)\ge\kappa\|\hat u-u^*\|^2\)。
仅给目标 gap \(\delta\) 时通常只有 \(\|\hat u-u^*\|^2\le2\delta/\kappa\)，两个口径应分开。

令 \(B(\theta,u)=\partial_\theta\phi(\theta,u)\)，并假定
\[
 \|B(\theta,u)-B(\theta,v)\|\le L_B\|u-v\|,\quad
 \|B(\theta,u)\|\le B_{\max}.
\]
写 \(\hat y=\Psi_h(\phi(\theta,\hat u))\)，
\(g_{\rm env}=B(\theta,\hat u)/D_h(\hat y)\)。则
\[
 \boxed{\|g_{\rm env}-\nabla J\|
 \le \frac{L_B}{d_0}\sqrt{\Gamma/\kappa}
       +\frac{B_{\max}h\lambda}{d_0^3}\Gamma.}
 \tag{10}
\]
证明：先用式 (9) 控制 \(B\) 的变化；再由
\(|J-\hat y|\le\Gamma/d_0\) 与
\(|1/D(y)-1/D(z)|\le h\lambda|y-z|/d_0^2\)
控制分母变化，最后用三角不等式。

若实际使用的 \(\widetilde B,\widetilde y\) 还满足
\(\|\widetilde B-B(\theta,\hat u)\|\le e_B\)、
\(|\widetilde y-\hat y|\le e_y\)，并明确数学梯度为 \(\widetilde g=\widetilde B/D_h(\widetilde y)\)，其中 \(D_h\) 是式 (1) 的精确函数，则再增加
\[
 e_B/d_0+B_{\max}h\lambda e_y/d_0^2.
 \tag{11}
\]
若实际使用近似分母 \(\widetilde d\)，除 \(\widetilde d\ge d_0\) 外还需独立证明 \(|\widetilde d-D_h(\widetilde y)|\le e_D\)；式 (11) 再加 \(B_{\max}e_D/d_0^2\)。最后的除法／向量归约舍入误差另行计入；分母只有正下界不限制其偏差。

本节没有从保存的 F64 梯度自动获得 \(L_B,B_{\max},e_B\)。奇异/平坦控制情形仍可使用值 gap，但不能套式 (10) 的距离项。

## 6. 值校准不能自动变成梯度校准

即使 \(\sup_\theta|\widehat M(\theta)-M(\theta)|\le\varepsilon\)，也不能推出梯度接近。取
\[
 M(\theta)=0,\qquad
 \widehat M(\theta)=\varepsilon\sin(\theta/\varepsilon^2).
 \tag{12}
\]
值误差至多 \(\varepsilon\)，但零点处梯度误差为 \(1/\varepsilon\)。因此条件矩的统一值误差界是控制 regret 的依据，不能自行升级成 encoder 的真实梯度误差界。

可操作的替代是对固定候选参数作真实值接纳：保留训练梯度作为候选生成方法，而由外部效用误差和严格值区间决定是否采用。这样可处理非唯一动作、离散切换与尚未取得的 \(C^1\) 校准。

## 7. 有限候选参数的严格接纳

设旧参数 \(\theta_0\) 的预测目标有候选 \(u_0\)，已验证
\(\widehat\phi_0(u_0)\le U_0\)、
\(\sup_Q\widehat\phi_0-\widehat\phi_0(u_0)\le\Gamma_0\)。
新参数 \(\theta_1\) 的某个合法动作 \(u_1\) 有
\(\widehat\phi_1(u_1)\ge L_1\)。
两参数各自有同目标统一误差
\[
 \sup_Q|\phi_j-\widehat\phi_j|\le e_j,\quad j=0,1 .
\]
则直接加减得
\[
 \phi_1(u_1)-\sup_Q\phi_0
 \ge \Delta_\phi:=L_1-U_0-\Gamma_0-e_1-e_0.
 \tag{13}
\]
新候选不需要先证明最优；旧比较对象的优化余量 \(\Gamma_0\) 不能省略。

在共同 driver、两端及连接区间均非正的情况下，定义
\[
 {\cal L}(d)=
 \begin{cases}d/A,&d\ge0,\\d/d_0,&d<0.\end{cases}
\]
由式 (2) 沿区间积分，
\[
 \boxed{J_1(u_1)-J_0^*\ge{\cal L}(\Delta_\phi).}
 \tag{14}
\]
若新参数采用还额外产生已在同一效用尺度中确认的外层费用 \(K\ge0\)，则可接纳的充分条件是
\[
 {\cal L}(\Delta_\phi)>K.
 \tag{15}
\]
若费用实际上在 driver 内计入，应放进 \(\phi_1\) 或 \(e_1\)，不能再在外层重复扣 \(K\)。随机费用/耗时应重建联合分支，不能用式 (15) 掩盖其风险效应。

前驱条件矩理论给出一种 \(e_j\) 来源：
\(e_j\le e_{0,j}+e_{b,j}+e_{G,j}+\beta e_{\Sigma,j}+e_{c,j}\)。
这些误差必须来自独立校准、真实律界或明确适用的统计结论；预测 loss 下降、PSD 与源身份不产生误差上界。两个候选必须使用同一事前任务/信息协议；评估结果已用于研发选择后，不再称为新的 holdout。若误差界来自统计推断，必须让所有可能被选择的有限候选所需误差事件同时有效；逐候选的点态置信水平不能直接沿用为选择后的共同保证。

## 8. 从局部控制到全局动态 NDU 的桥梁

取有限的公开受控 Markov 充分状态集合、非预知策略和固定真实转移律；状态须包含需要的预算、时钟和生成状态或 belief。每个非终端状态/动作使用
\[
 T_u V(s)=H_{h(s,u)}^{-1}\!\left[
 \mathbb E[V(S')\mid s,u]
 -h(s,u)\beta(s,u)
 \{\sqrt{1+\operatorname{Var}(V(S')\mid s,u)/h(s,u)}-1\}
 -c(s,u)\right],\quad TV=\sup_uT_uV.
 \tag{16}
\]
假设动作集合真实、非空且最大值可取得，\(h\ge h_{\min}>0\)；
所有被比较向量位于一个共同不变盒 \(I^{|S|}\)，宽为 \(R\)；
\(\beta(s,u)R\le1\)，并有统一
\(d_0(s,u)\ge d_{\min}>1\)。\(\widehat V,V^*,V^\pi\) 及证明中所有连接线段都在这个闭的共同盒内。\(\pi\) 是逐状态已选定的合法 action selector，\(T_\pi\) 在比较中不随 value 重新选动作，并同样将该盒映入自身；不同随机化语义须先明确其算子。

若问题有终端集合 \(D\)，在 \(s\in D\) 定义 \(TV(s)=T_\pi V(s)=G(s)\)，其中 \(G\) 是固定公共函数。若包含 STOP，则将该固定 \(G(s)\) 作为 action，与式 (16) 的 continuation 值取最大。终端／STOP 行对 continuation 的 Lipschitz 常数为零。收缩本身不保证有限 STOP；若任务必须完成，还须由真实 horizon／预算或合法策略类确保。

对风险 backup，令 \(\bar V=\sum_jp_jV_j\)、
\(s_V=\sqrt{1+\operatorname{Var}_p(V)/h}\)。其偏导为
\[
 \partial_{V_j}T_uV=
 \frac{p_j\{1-\beta(V_j-\bar V)/s_V\}}{D_h(T_uV)}\ge0,\qquad
 \sum_j\partial_{V_j}T_uV=\frac1{D_h(T_uV)} .
 \tag{17}
\]
在凸盒内沿线段积分，可得
\[
 \|TV-TW\|_\infty\le q\|V-W\|_\infty,\quad q=d_{\min}^{-1}<1.
 \tag{18}
\]
固定策略同理。因此在该完备闭盒上，\(T\) 与 \(T_\pi\) 各有唯一不动点 \(V^*,V^\pi\)。在 \(V^*\) 逐状态取达到最大值的固定 selector \(\pi^*\)，有 \(T_{\pi^*}V^*=V^*\)，故 \(V^{\pi^*}=V^*\)；对其他固定 \(\pi\)，单调性与收缩给 \(V^\pi\le V^*\)。若扩到 history-dependent 类，须依同一受控 Markov 核用有限期归纳和统一收缩消去尾项；共享参数的受限策略族不自动允许任意逐状态拼接。

若真实 Bellman residual 与真实动作误差满足
\[
 \|\widehat V-T\widehat V\|_\infty\le\epsilon,\qquad
 0\le T\widehat V-T_\pi\widehat V\le\delta ,
\]
则
\[
 \|\widehat V-V^*\|_\infty\le\frac{\epsilon}{1-q},\qquad
 \boxed{\|V^*-V^\pi\|_\infty
 \le\frac{2q\epsilon}{(1-q)^2}+\frac{\delta}{1-q}.}
 \tag{19}
\]
证明：第一式对 residual 加减并用式 (18)。第二式将
\(TV^*-T_\pi V^\pi\)
拆成与 \(\widehat V\) 的两段差及动作误差，得到
\((1-q)\|V^*-V^\pi\|\le2q\|\widehat V-V^*\|+\delta\)。

由预测算子计算的 residual，必须先补真实 backup 统一误差；给定矩或局部 jet 求解成功不等于真实 \(\epsilon,\delta\) 已知。式 (19) 也没有证明连续空间/连续时间离散化误差，\(h_{\min}\to0\) 时不能保持同一个收缩常数。

一个可检查的不变盒充分条件是 \(I=[-M,0]\)，所有阶段费用非负且
\[
 c_{\max}\le h(\rho-\lambda)M,\qquad \beta M\le1,
 \tag{20}
\]
并且终端值位于该盒。因为风险 backup 单调，最小输入为全 \(-M\)；利用
\(\log\cosh M\le M\) 得
\(H_h(-M)\le-M-h(\rho-\lambda)M\le-M-c\)，从而输出不低于 \(-M\)。
式 (20) 按每个状态／action 的实际 h、rho、lambda、beta 与有效费用上界验证；终端／STOP payoff 也须位于共同盒。这个充分条件可能不满足当前任务，应按真实参数验证，不能改偏好以便通过。

## 9. 随机可达路径的 holding 增益传播

已有 holding 交换定理在固定成功轨迹上给出局部增益 \(\Delta>0\)。在随机前缀下，仅有“以正概率可达”不能直接沿用确定性全局下界。

对固定树形公共前缀，转移概率与费用在比较双方相同；沿两 continuation 向量之间的整段，假设
\[
 1-\beta(V_j-\bar V)/s_V\ge\gamma\ge0,\quad
 D_h\le A .
\]
式 (17) 给每条边的敏感度下界 \(p_j\gamma/A\)。若只在某个叶节点改善 \(\Delta\)，沿长 \(k\) 的路径积分并归纳得到
\[
 \boxed{\Delta_{\rm root}\ge
 \Delta\prod_{\ell=1}^{k}\frac{p_\ell\gamma_\ell}{A_\ell}.}
 \tag{21}
\]
若多个叶同时改善，可在同一全叶插值所诱导的全部内部 continuation 路径上使用统一偏导下界，再累加相应项；仅检查内部端点或不包含该曲线的直线不够。这里的叶改善是完整条件 continuation value 的改善，须由同一公共信息下的合法策略改动实现，其他叶不能有未计入的下降，额外费用／时间也须保留。单条成功样本的改善不自动建立这些前件。固定前缀策略、固定概率与共同 future law 的条件不可删除。

因此只有右端严格超过全局容忍量 \(\varepsilon\)，才能排除该策略是 \(\varepsilon\)-近最优。
反例：\(\beta=\lambda=0\)，一个分支概率为 \(p>0\)，该分支改善 \(\Delta\)；根收益恰为 \(p\Delta/(1+h\rho)\)。任意条件改善 \(\Delta>\varepsilon\) 仍可因 \(p\) 足够小而产生小于 \(\varepsilon\) 的根收益。
这补足了“随机可达”与“确定轨迹”之间所需的概率权重，保持原 4628 条确定记录不变。

## 10. 付费规划的停止与摊销

在同一冻结状态、同一信息与同一输出问题上，进一步计算仅细化当前控制解，不增加世界信息、候选模型或合法动作。要求当前点 \(\hat u\in Q\) 真实可行，\(\Gamma\) 是预测完整净目标的已验证全域 gap 上界，即 \(\sup_Q\widehat\phi-\widehat\phi(\hat u)\le\Gamma\)，且 \(\sup_Q|\phi-\widehat\phi|\le e\)。若 \(\Gamma\) 由一阶支持量取得，必须另证预测完整净目标凹、Q 凸并使用该预测净目标含完整费用的梯度或其可靠外向界；预测风险部分凹而成本非凸时不能自动沿用。若有其他可靠全域 gap，也可直接使用而不要求预测目标凹。此时任意后续控制求解的真实最大毛收益至多
\[
 B_{\rm refine}=(\Gamma+2e)/d_0 .
 \tag{22}
\]
这是前驱真实 regret 界的直接应用。若新计算已确认的完整外层效用费 \(K\ge B_{\rm refine}\)，则该冻结控制问题下额外净收益的上界不大于零。未知 \(e\) 时没有得到该停止判断；新观察、新模型训练和不同动作集的价值也不由式 (22) 限制。

对明确定义为“跨请求 NDU 值之和”的外层目标，若一个可复用策略的额外 setup 费为 \(K\)，其第 \(i\) 个真实合法请求的毛优势下界为 \(\Delta_i\)，额外在线费用上界为 \(k_i\)，则批次净优势至少
\[
 \sum_{i=1}^N(\Delta_i-k_i)-K .
 \tag{23}
\]
当统一 \(\Delta_i-k_i\ge d>0\) 时，\(Nd>K\) 是充分条件；若 \(d\le0\)，不存在由该下界推出的有限摊销次数。
若外层也采用跨请求递归风险效用，应直接在那个联合目标中计费，不能套加性式 (23)。

已观察的 holding 三预算在完整 planning 费用后输最佳 baseline，不能只移走费用便改称获胜。应测试复用、蒸馏或 actor 的真实在线费用及毛优势；当前没有正的 \(d\) 估计。缓存只能在任务、law、资源、源码和状态绑定仍有效时复用，不能跨不相容请求挪用旧 policy。


### 10.1 为什么全域条件与真实边界不可省略

取 \(Q=[0,1]\)、真实净目标 \(\phi(u)=-1-(u-1)^2\)、预测净目标
\(\widehat\phi(u)=\phi(u)-\frac1{10}\sin(20u)\)，当前点为 \(\hat u=0\)。
真实目标严格凹，且全域值误差不超过 \(1/10\)；但
\(\widehat\phi'(0)=2-2=0\)，裸一阶支持量为零。
在 \(h=\rho=1,\lambda=\beta=0\) 时 \(H(v)=2v\)，真实最优动作 1 相对当前动作 0 的 NDU 提升为 \(1/2\)，大于错误套用裸支持量得到的 \(1/10\)。
这证明式 (22) 的“已验证全域 gap”是实质条件；预测值准确和真实目标严格凹仍不能省略它。

数值分母也有独立反例：\(H(y)=2y,B=1,e_B=e_y=0\)，错误机器分母 4 仍满足下界 2，梯度却为 \(1/4\) 而非 \(1/2\)。因此式 (11) 的 \(e_D\) 不能只由分母正性取代。

终端必须按第 8 节直接赋值。一个真实终端 \(G=-1\) 若被误写成 \(T(v)=v/2\) 的 continuation，其不动点会成为 0；它改变了原任务。若免费等待本来合法，收缩仍不保证有限停止，完成要求必须进入真实 horizon、预算或策略可行类。

同样，单条成功分支不能替代完整条件改善。等概率两分支的旧终值 \((-1,0)\) 改为 \((0,-2)\) 时，第一分支改善 1，但在 \(H(v)=2v,\beta=\lambda=0\) 下整体值从 \(-1/4\) 降至 \(-1/2\)。式 (21) 要求由合法公共策略产生的完整条件 continuation 改善，并保留其他分支与费用。

这些反例使用解析恒等式，不是新的数值或模型实验。

## 11. 与现有实现的接合

| 层 | 已有可复用对象 | 本稿要求的新增可检查对象 |
|---|---|---|
| 输入/状态 | 真实 adapter、state codec、video 八步因果协议 | 同一公开输入/任务绑定与必要 belief 误差 |
| 质量/风险 | full Gram/covariance 条件矩理论、FrozenJet 完整噪声列 | 外部评价及真实条件矩/backup 误差 |
| 控制 | 有限图 NDU policy、局部连续控制和支持 gap | 合法域内的 \(\Gamma\)、critic residual 与动态单调域 |
| 训练 | shared encoder、同前向保存解和端点区间 | 式 (7)–(11) 的完整伴随量，或式 (13)–(15) 的值接纳 |
| 执行 | JointOwner 的 controller/model/outbox 同事务与已付费恢复 | 视频接入扩大的已验证 profile、首错 successor 迁移 |
| 成本 | 真实 dense MAC/call/event 计数、完整 planning 费 | 非线性、序列化、DB、墙钟/能耗的同效用标定 |
| HIA | 已执行的原生 residual/division 叶与计费入口 | full-covariance 组装/控制核的独立语义与数值验证 |

HIA 适合承载固定布局状态、事件更新、受控预算、矩阵收缩和严格边界内的控制叶；并不提供外部任务效用、真实 law 或上述误差常数。当前 FrozenJet 的矩阵组装、范数、优化与区间工作仍在宿主端，不能把 16 个成功原生叶调用写成整个训练/控制系统已 HIA 原生化。

实现应沿既有 adapter、controller 和 owner 扩展，以同一外部任务接合可见输入、生成结果、质量反馈和账单。每一次训练候选或策略迁移都绑定新源码与参数，保留旧负结果和已用评估集；不通过改风险参数、遗漏交叉项或事后选择费用获得优势。

## 参考与来源

[1] Robert C. Merton, 1971. Optimum Consumption and Portfolio Rules in a Continuous-Time Model. Journal of Economic Theory 3, 373–413. DOI: 10.1016/0022-0531(71)90038-X. 原文：https://www.sfu.ca/~kkasa/Merton_71.pdf 。

[2] Darrell Duffie and Larry G. Epstein, 1992. Stochastic Differential Utility. Econometrica 60(2), 353–394. DOI: 10.2307/2951600. 作者页原文：https://people.bu.edu/lepstein/files-research/SDU1992.pdf 。

[3] 本仓库 docs/research/ndu_generated_conditional_moments_r346/THEORY_ZH.md：条件矩、支持 gap、统一误差和动态单调性；原 source blob 48a054c4df51095403f0ec9163994c43c6785b3a。

[4] 固定 main 28cb55193e2fb9373c293635dd464d9910f3790b 的 natural_inputs 全量增量审阅（不可变包 cc4e60f9ae57a308dd09d26866332fab2aaae127）与 holding 保存数据复核（9d34c184026de07da16b95a2537d30940ad0b125）。其中尚未回收的私有媒体/权重 body 不因保存 SHA 被视为已重新审阅。
