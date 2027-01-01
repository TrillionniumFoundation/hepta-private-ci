# Encoder 初态到受控 forward process：全局 NDU 的动态接口

本文接续 TWO_PARAMETER_CONTROL_ZH.md、MONOTONE_EDIT_AND_INPUT_SCOPE_ZH.md。
它定义数学接口并证明相应条件命题；没有把现有离散程序自动认定为连续扩散模型。

## 1. 初态、记忆和真实动作

对四类输入及缺失模态mask、时间信息，构造
\[
(z_0,M)=E_\theta(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video},m).
\]
z0是演化状态，M是episode中固定且实际可读取的条件记忆。
M可以是序列bank。只有在z0已是任务充分统计量时，才可完全删去M；
增加forward步数不能补回encoder丢弃的信息。

动作u包括实际可执行的计算分配、生成器推进、额外观测、允许的reset、交付和STOP。
theta在一次episode内固定；训练编辑theta属于另一个版本，不得在旧/新law比较中混用。
当前训练快照的网络处于deterministic eval，128原子来自有限任务混合。
额外Brownian噪声会改变该law，不能仅凭Merton类比就加入而声称目标不变。

首先采用离散受控核
\[
P_\theta(ds',d\Delta r,d\Delta b\mid t,s,u),
\]
其中s包含神经元状态、M的身份、已生成内容、实际可观测信息和必要的belief；
r是累计净流收益，b是剩余资源。确定性forward是该核的点质量特例。
动作不能依据尚未产生的潜在结果选择。

Delta r以共同效用单位记录质量流与实际成本；质量只在末端评价时，中间可仅为负费用。
Delta b记录资源消耗并约束可行性，不是再次从效用扣同一笔钱。
逐路径硬预算要求支持保证b-Delta b非负，平均费用不足以证明它。
终值为
\[
Y^\pi=r_\tau+g_\theta(s_\tau,M),\qquad \tau\le T.
\]
g须评价实际联合交付物。不同模态独立MSE的数值相加，不自行建立同context联合效用。
共同支持[L,U]、初始输入分布、评价器、beta/delta和计费口径均须固定。
随机路由与共同生成仍按独立的routing/affine推导处理。

## 2. 全局两参数内层是普通期望控制

固定episode开始时承诺的eta/lambda，定义
\[
u_{\eta,\lambda}(y)=y-\frac{\beta}{2\lambda}(y-\eta)^2,\quad
c_\lambda=\beta\delta-\frac{\beta\delta}{2}(\lambda+\lambda^{-1}).
\]
内层终值与可提前交付的递推为
\[
V_T(s,r,b)=u_{\eta,\lambda}(r+g_\theta(s,M)),
\]
\[
V_t(s,r,b)=
\max\left\{u_{\eta,\lambda}(r+g_{\rm stop}(s,M)),
\sup_{u\in\mathcal A(t,s,b)}
\mathbb E_\theta[V_{t+1}(s',r+\Delta r,b-\Delta b)]\right\}.
\]
只有实际可交付时才有STOP项，其费用也进入终值。不允许STOP时移除该动作。

对固定模型与encoder版本theta，原策略类Pi须对可观测历史的可行后继拼接封闭；增广状态须充分；
递推采用的可测选择须属于Pi。有限时域下，条件期望与反向归纳给出该同一Pi的内层sup。
对确定初态（或已明确条件于固定 context 的目标），逐策略两参数间隙恒等式给出
\[
\sup_{\pi\in\Pi}J(\pi)
=\sup_{\eta\in[L,U],\,1\le\lambda\le\Lambda}
 [V_0^{\eta,\lambda}(s_0,r_0,b_0)+c_\lambda],
\quad
\Lambda\ge\sqrt{1+(U-L)^2/(4\delta)}.
\]
若初始输入本身也属于总体随机性，令nu0为固定输入分布经encoder得到的共同初态law，则正确公式为
\[
\sup_{\pi\in\Pi}J(\pi)
=\sup_{\eta\in[L,U],\,1\le\lambda\le\Lambda}
 \left[\mathbb E_{\nu_0}V_0^{\eta,\lambda}(S_0,R_0,B_0)+c_\lambda\right].
\]
同一eta/lambda在初态期望之外；内层策略可以使用实际已观察初态，但不能逐input重选外层参数后把平均条件NDU称为总体J。
例如无控制Y公平取-1,+1、beta=delta=1，总体J=1-sqrt(2)<0，而逐input确定law的条件J平均为0。

受限共享神经网络类不满足拼接时，自由状态DP只是它的放松上界。
该式只优化此theta下的控制策略；改变encoder、动力学或decoder权重还需另解共同评价问题上的外层训练，不能由状态DP的全局解推成全权重全局解。

这里的Bellman算子对延续函数保序且在sup范数下1-Lipschitz，
因为期望采用概率权重，max也具有这两个性质。**这不要求beta(U-L)<=1。**
该条件属于某些直接复合一步NDU算子的另一套保序论证。
beta大时u本身对终值y可能非单调；它影响偏好，不破坏期望对延续函数的保序性。

## 3. HJB/QVI是需另行建立的连续模型

如果真实forward另有被验证的连续表示
\[
dZ_t=b_\theta(t,Z_t,u_t,M)dt+\Sigma_\theta(t,Z_t,u_t,M)dW_t,\quad
dR_t=(q_\theta-c_\theta)dt,\quad dB_t=-k_\theta dt,
\]
则内层生成元为
\[
\mathcal L^uV=b_\theta\cdot\nabla_zV+
(q_\theta-c_\theta)\partial_rV-k_\theta\cdot\nabla_bV+
\tfrac12\operatorname{tr}(\Sigma_\theta\Sigma_\theta^\top D^2_{zz}V).
\]
共同随机性保留在完整协方差中，不能仅保留模态对角方差。

允许STOP与有成本reset时，可写
\[
\max\{h_{\eta,\lambda}-V,\ \partial_tV+\sup_u\mathcal L^uV,\ \mathcal IV-V\}=0,
\]
\[
\mathcal IV(t,z,r,b)=\sup_{\xi\in\Xi(t,z,b)}
 V(t,\mathcal R_\theta(z,\xi),r-\kappa_{\rm value}(\xi),b-\kappa_{\rm resource}(\xi)).
\]
h是实际STOP净终值经u变换后的值。若采用明确干预次数上限，须把剩余次数n加入状态或预算b=(b_phys,n)；干预算子相应为
\[
\mathcal IV(t,z,r,b_{\rm phys},n)=\sup_{\xi\in\Xi(t,z,b_{\rm phys},n)}
 V(t,\mathcal R_\theta(z,\xi),r-\kappa_{\rm value}(\xi),
 b_{\rm phys}-\kappa_{\rm resource}(\xi),n-1),
\]
且n=0时禁止reset。次数余额在连续段不变，不能仅在文档声明次数限制而保留不读取该状态的动作集。
另一种排除无限瞬时干预的方法是有限预算加每次干预严格为正的资源消耗下界，并逐次真实扣减、保持预算非负。
外生跳跃可另加跳跃生成元，不能和主动reset的费用/信息事件混用。

条件验证命题：假定受控过程存在且不爆炸、终值有界、V足够光滑，
Itô局部鞅可取期望、停止/干预次数受控，并有属于原Pi的可测选择。
若V满足终值条件及上述QVI，则连续段由生成元不等式给出超鞅方向；
每次reset由V>=IV给出同方向；STOP由V>=h给出终值上界。
期望并相加得到V0>=E[u(Y)]。沿达到等号的控制/干预/停止规则，
每一步为等号，因而达到内层值。
这不是当前HCSN代码的自动扩散极限证明，也不是把金融闭式仓位公式直接转成媒体权重。

## 4. 优化误差的可核分解

含端点的两参数网格最大间距为h_eta、h_lambda时，
\[
E_{\rm outer}=\beta(h_\eta^2+\delta h_\lambda^2)/8.
\]
各点对原Pi的内层误差为epsilon_inner，且同一事件上全部评价误差不超过E_eval时，
实际选择损失至多
\[
E_{\rm outer}+\epsilon_{\rm inner}+2E_{\rm eval}.
\]
模型偏差和统计偏差可纳入E_eval，但须证明一致界；单个选中点的残差不覆盖其它点。

无STOP/干预的连续有限时域特例还可检查HJB残差。设近似V的末端误差至多e_T，
全可达域上
\[
|\partial_tV+\sup_u\mathcal L^uV|\le\varepsilon,
\]
实际控制的Hamiltonian次优差至多gamma。则内层真实策略损失至多
\[
2e_T+(2\varepsilon+\gamma)T.
\]
证明：任意控制有partial_t V+L^u V<=epsilon，Itô取期望给出最优终值期望
<=V0+epsilon*T+e_T。所选控制有partial_t V+L^pi V>=-epsilon-gamma，
故其终值期望>=V0-(epsilon+gamma)*T-e_T，相减即得。
这些是精确生成元上的uniform前件；有限collocation点和未校准learned kernel不能替代。

## 5. 与当前真实代码接合

training_updates.update已具真实权重提案、decoder终值和restore。
dyadic有限law门先验证固定旧两参数的单调接受，保留MSE代理和费用旁账范围。
接下来需在同一context下真正执行多模态输出，使共同语义质量和实际费用组成episode终值。
动态动作必须真正改变forward；结束后重配已给scalar不能代替动态控制。

内层控制器需明确共享参数策略能否实现自由DP选择，再把模型/统计/优化误差接到部署收益。
HIA可承载状态更新、joint-moment/区间算术、动作/资源边界和版本切换；
encoder充分性、真实生成分布、语义效用与最优性仍须各自的模型和证据。

背景：Merton, JET 3 (1971), 373–413, doi:10.1016/0022-0531(71)90038-X；
Zhou and Li, AMO 42 (2000), 19–33, doi:10.1007/s002450010003。
本稿具体两参数接口和误差命题按本轮推导给出，不归作上述论文的原命题。
