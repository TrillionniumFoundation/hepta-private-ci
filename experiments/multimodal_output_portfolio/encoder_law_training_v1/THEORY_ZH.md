# 真实效用、概率学习和控制梯度：encoder 初态的训练接合

## 结论、来源与状态

可训练的下一步是：用当时真实公开的信息形成状态；以完整条件 law 计算 NDU；在同一真实任务效用下训练 encoder 和生成器；用实际事件的正确评分损失学习未知 law。预测器不得靠调低坏事件概率、费用或风险偏好来制造“生成改进”。固定模型内的控制最优性不推出神经参数目标全局凸。

本稿完整读取固定提交 9198f5afa9c35bb820e5c515b35ebae1a8277c2a 的 encoder_abstraction_20261229/THEORY_ZH.md（blob 252e8c126a9ba266b3e7fa40ee738b1eddbb9c9d）、moment_ndu.rs（da901201f1e902397c8749c1288457a587f152df），以及两项自然任务原报告。本稿承接初态证明 8584106440d724ba3384d333c9f05c5f4d6689b0 与独立 peer cf0b63cd9da7ae4dbe570cdd4256415ff934c86e；未修改这些原件。

新内容是 law 的切向导数、所有节点直接项的统一反传、正确概率学习的反例与分工、近似 greedy 的误差和已有 2E_t 的接合。所有公式是实数模型命题。附属 Python 仅提供未执行的局部 VJP 接口，不求根、不求控制、不训练。SOURCE_ONLY；0 候选导入、0 模型、0 参考数值、0 H、0 普通 Git ref 写入。

## 1. 先固定运行时能知道什么

公开历史 h_t 包含已收到的输入、实际已交付输出、真实外部反馈、时钟、剩余预算、合法动作与未完成义务。状态可写成 z_t=E_w(h_t)，但可行性必需字段应原字保留，不靠有损 embedding 猜测。belief 或条件 law 必须是公开历史的函数；若控制器另读 p(h_t)，它也是控制器公开输入的一部分，不能宣称控制器只消费 z_t。

同一公开历史、同一任务配置和同一冻结参数得到同一合法控制。隐藏 target、未来事件、split、样本 id 不进入 actor。生成一个动作或内部 token 不会自动揭示隐藏 target；只有协议中的真实外部反馈可以改变其条件 law。两日期有限模型中，晚期 j 的公开是明确的信息到达；它与此前没有新反馈的 coarsened-cohort 实验不是同一信息任务。

每个公开状态须先组成完整条件事件分布，再做非线性备份与控制最大化。minibatch 的独立公开状态分别有自己的均值、方差和最优控制；把 B×8 个后继扁平混为一个 law 会引入跨请求方差。若一个公开状态的八个世界分散在多个计算微批中，应在同一参数快照下完整汇合后再备份和更新。子集上的方差、非线性根或 argmax 的无偏性不由均值无偏性保证。

本稿使用完整条件方差的 H/矩风险模型。旧 public-cohort 的有理 Phi 递归、entropic 目标与这里的目标各自保留；共享的信息约束不使三者数值上成为同一目标。

## 2. 单节点 law 导数：必须在单纯形切空间解释

固定合法控制 q、初态 z、后继实值 Y=(Y_1,...,Y_n)、加性收益 k，以及 driver 参数。令

\[
m=\sum_jp_jY_j,\quad v=\sum_jp_j(Y_j-m)^2,\quad
s=\sqrt{1+v/\Delta},
\]
\[
H(V)=(1+\Delta\rho)V+\Delta\lambda\log\cosh V
=m-\beta\Delta(s-1)+k,\quad \sum_jp_j=1.
\]

假定 Delta>0、rho>=lambda>=0、beta>=0，并在声明的共同范围内保持 H'>0 与单调性。对 dp 满足 sum dp_j=0，

\[
dm=\sum_jY_j\,dp_j,\qquad
dv=\sum_j(Y_j-m)^2\,dp_j.
\]

第二式由 dv=sum Y_j^2 dp_j-2m dm 得到；减去 m^2 sum dp=0。故

\[
d_pV=\sum_jg_{p,j}\,dp_j,\qquad
\boxed{g_{p,j}=
 \frac{Y_j-\beta(Y_j-m)^2/(2s)}{H'(V)}}.
\]

这是切向梯度的一个代表；给全部 g_j 加同一常数不改变结果。若 p=softmax(r)，链式法则给

\[
\boxed{\partial_{r_j}V=p_j\left(g_{p,j}-\sum_kp_kg_{p,k}\right)}.
\]

边界 p_j=0 处对允许的单纯形方向解释。有限 softmax logits 只能给正概率；对正计数或零计数的离散编码不能擅自使用 straight-through 导数。

这里的“固定 Y”只用于定义偏导。如果 Y_j 自身含下一层 law、decoder、动态状态或同一网络参数，完整导数还必须包含 sum a_j dY_j；不能把这个 law 偏导当成整个系统梯度。k、H 或 event support 若也依赖所扰参数，同样要保留其直接项。

## 3. 统一节点微分，保留时钟与下一层 law

定义

\[
a_j=p_j[1-\beta(Y_j-m)/s],\qquad
b_j=Y_j-\beta(Y_j-m)^2/(2s).
\]

共同宽度 D 内 beta D<=1 时 a_j>=0 且 sum a_j=1。节点完整微分为

\[
\begin{aligned}
H'(V)dV={}&\sum_ja_j\,dY_j+\sum_jb_j\,dp_j+dk\\
&-\left[\rho V+\lambda\log\cosh V+
 \frac{\beta(s-1)^2}{2s}\right]d\Delta\\
&-\Delta V\,d\rho-\Delta\log\cosh V\,d\lambda
-\Delta(s-1)d\beta.
\end{aligned}
\tag{1}
\]

风险项的时间偏导来自
d_Delta[-beta Delta(s-1)]=-beta(s-1)^2/(2s)。
若 k=Delta r，则 dk=Delta dr+r dDelta；若 k=-d^T x 是固定一次费用，则直接用 dk=-x^T dd-d^T dx，不能再额外扣一次费用或添加 r dDelta。

给节点 cotangent c，传给后继的量是 c a_j/H'(V)，传给 law 的切向代表是 c b_j/H'(V)。在树上继续反传这些后继 cotangent，就会逐层包含 child law、child clock、局部奖励和共享 decoder 的全部直接路径。D_j 或 L_j 共享上游参数时，所有出现位置的 cotangent 相加，不能取均值或保留最后一次调用；外层若定义等权 batch 均值，只在外层乘 1/B。

若真实 law 还依赖控制 q 或初态 z，式 (1) 必须继续乘 D_q p 或 D_z p。当前 waterfill/强凹证明固定 law；控制相关 law 一般会改变边际和曲率，不能沿用旧 globality 或只用终端质量偏导计算 full Gamma。初态捷径 partial_z V=g_x+d/H' 也仅属于原固定 law、经 z+x 进入同一输出曲线的结构；额外 z-only law 路径需另加，不能混入这一捷径。

对非正后继使用完整 Var(Y)/Delta。改用非正交 shock 坐标时必须同时变换协方差度量；不能对任意几个 latent shock 求欧氏范数就称完整创新风险。式 (1) 直接在条件原子值上写出均值和协方差导数，避免漏掉 Dp 与 DVar。

## 4. 二原子反例：预测收益增加而真实世界不变

只有一项固定任务、没有控制动作。真实后继为 0 与 -1，各占 1/2。取 Delta=1、rho=1、lambda=0、beta=1/2、k=0，故 H(V)=2V；共同范围 [-1,0] 满足 beta D=1/2<1。真实 law 不随学习参数变化。

预测器报告坏事件概率 q。它的自报值为

\[
\widehat V(q)=\frac{-q-\frac12(\sqrt{1+q(1-q)}-1)}2.
\]

\[
\widehat V'(q)=
-\frac12-\frac{1-2q}{8\sqrt{1+q(1-q)}}<0.
\]

其导数始终位于 [-5/8,-3/8]。因此直接最大化预测 NDU 会把 q 推向 0，使自报值趋于 0。真实值却始终为

\[
V_{\rm true}=\widehat V(1/2)=-\sqrt5/8<0.
\]

没有动作、输出或真实概率发生改善。正 softmax 的有限 logits 仅逼近这个极限；并不消除作弊方向。当前 Rust bounded-law 域还允许零计数原子，故不能以“概率不能恰为零”回避问题。

相反，在真实事件上计算的二分类 log loss
-1/2 log q-1/2 log(1-q)
在 q=1/2 唯一最小，q趋零时发散；向量 Brier 的超额期望损失为 2(q-1/2)^2。这两个是概率学习的监督目标，预测 NDU 上升本身不是校准证据。正确评分也不能单靠一个有限测试均值证明所有控制下的统一 law 误差。

## 5. 真正 encoder 与生成器的联合训练

在已审的有限初态模型中，固定 L_i>=1，0<alpha_i L_i<log 2，

\[
z_i=E_w(h)_i\in[0,L_i-1],\quad
h_i(s;\alpha_i)=\frac{1-e^{-\alpha_i s}}{1-e^{-\alpha_iL_i}}.
\]

控制可行集始终是 x,Y>=0、sum x+sum y_j<=1；预算不能再减 z。若需要同时训练实际生成曲线，可让共享网络的两个头分别输出 z 与 alpha。固定 0<a_min<a_max<log 2，使用

\[
z_i=(L_i-1)\sigma(f_i(w,h)),\quad
\alpha_i=\{a_{\min}+(a_{\max}-a_{\min})\sigma(g_i(w,h))\}/L_i.
\]

这定义一个受限的、实际输出就是 h_i 的合成生成族，不是自然媒体 decoder 已满足强凹条件。网络更改 alpha 必须真的改变输出 h_i；把 alpha 仅作为自报质量预测而不改变被评估输出，不符合此定义。真实费用、风险偏好、时钟和 law 固定为任务配置。

终端状态 s_i=z_i+x_i+y_ji 的曲线直接项为

\[
\partial_s h_i=\alpha_i e^{-\alpha_i s_i}/A_i,\quad
\partial_{\alpha_i}h_i
=\frac{s_i e^{-\alpha_i s_i}A_i
 -L_i e^{-\alpha_iL_i}(1-e^{-\alpha_i s_i})}{A_i^2},
\quad A_i=1-e^{-\alpha_iL_i}.
\]

归一化分母的 alpha 导数不能省略。对实际质量 G=-sum_i(h_i-tau_i)^2，
dG=sum_i 2(tau_i-h_i) dh_i+2(h_i-tau_i) dtau_i。
tau 是真实任务标签，通常固定；把它当训练旋钮不是质量提升。

固定真实模型内，严格凹性给唯一 q*(w)。对同一个目标和固定可行集，Danskin 给

\[
D_wV^*(w)=D_wV(w,q)|_{q=q^*(w),\,q\ {\rm fixed}}.
\tag{2}
\]

这里只删去 argmax 解映射的导数。z、真实 decoder/backbone、alpha、物理状态转移及任何真实参数依赖都在右侧。特别地，已审初态公式是

\[
\partial_{z_i}V^*=g_{x_i}+d_i/H'(V^*).
\]

它使用完整20维的 g_x；reduced early 梯度 g_x-Lambda 1 不能直接替代 g_x。增加 z 不减少本轮 carry，初态导数没有 carry shadow-price 减项。

用 w 表示全部共享权重，则

\[
D_wV^*
=J_{E_w}^{T}\partial_zV
 +(D_wV)_{z,q\ {\rm fixed}}.
\]

第二项包含上面的 alpha 导数及其他真实直接路径；同一 w 同时出现在 encoder 与生成器时，两项都要累加。最优控制接缝处只需唯一最优及 C1 原目标即可得到 value 的一阶 envelope，不需要 q* 可微。不能据此声称 value 跨接缝 C2，或把旧中央 FD 的 C1 接缝偏差删除。

若 q 仅近似最优，完整真实可行策略的精确 Gamma 和强凹常数 mu 给
||q-q*||<=sqrt(Gamma/mu)。
当 partial_w V 对 q 有已证明常数 L_wq 时，近似 envelope 误差至多
L_wq sqrt(Gamma/mu)，再加浮点评价、可行性和 Gamma 误差。不能从几个 FD 点反推全域 L_wq，也不能把 observed Gamma 自动当区间证书。

在固定紧参数域上，若 V 的交叉导数有界且内层统一 mu>0，则变分不等式给
||q*(w)-q*(w')||<=L_qw||w-w'||/mu。
因此外层梯度可有 Lipschitz 界 L_ww+L_wq L_qw/mu。它只支持适当步长的局部改进分析；并不使外层神经训练凸或保证找到全局最优。可微且有界的网络、固定域及这些常数均是额外前提，不是当前执行结果。

## 6. 已知真实 law 与学习 law 的训练模式要分开

**可先执行的精确机制验证。** 用明确公开的完整八事件条件 law、固定真实费用及有限曲线生成族。forward 产生实际 z、实际 alpha 与实际输出，内层 solver 对同一目标给 q 与完整 Gamma；反向应用式 (1)、(2)。batch 中每个公开请求各自求控制；非零 cotangent 与共享上游 w 的全部贡献相加。四个 z 与四个 alpha 以及共享 w 的差分都须重优化所有受影响的 profile。这样验证的是完整训练接线，不能先预称训练胜过 STOP 或自然媒体基线。

**未知 law 的实际任务。** 世界模型 omega 用真实后继事件、公开历史和执行动作学习 p_omega、转移、奖励与成本预测；对概率用事前固定 log loss 或 Brier，对实际输出与费用用独立观测监督。必须有相应动作覆盖；只观测自己偏好的动作，不能证明全部合法动作上的误差界。风险偏好、真实价格和预算本身不是收益优化器可调整的自由参数。

固定一个 world-model 版本，再由 controller 使用其预测规划。给 p_omega 的 NDU 导数可以用于敏感性、校准误差传播或真实可微环境模型的链式法则；不用于把预测坏事件概率朝较低方向自由训练。若 law head 与 encoder 共享 backbone，停止 law-head 参数梯度不够；NDU 路径必须在整个预测 law 张量处 stop-gradient，校准损失仍可通过自己的路径更新共享 backbone。

对实际事件 J 的 categorical log loss，logits 梯度是 q_j-1{J=j}，真实条件期望为 q_j-p_true,j；向量 Brier 的超额期望损失为 sum_j(q_j-p_true,j)^2。附属 proper_scores.py 只实现这两项的源接口，不执行学习；采样权重、动作覆盖及预测必须先于事件封存由 caller 绑定。不能把标签在训练期可用误写成该标签在推理控制期已公开。

仍需更严格地区分以下两种目标：

\[
\widehat q(w,\omega)=\arg\max_q\widehat V(w,\omega,q),\qquad
J_{\rm real}(w,\omega)=V_{\rm real}(w,\widehat q(w,\omega)).
\]

若预测模型不等于真实目标，则

\[
D J_{\rm real}
=(D V_{\rm real})_{q\ {\rm fixed}}
 +(\nabla_q V_{\rm real})D\widehat q.
\]

此时不能对真实目标直接套用式 (2) 删除第二项：qhat 最大化的是另一函数。停止 qhat 梯度时得到的是固定策略下生成器的训练梯度，或预测模型最优值的 surrogate 梯度，应如实命名。要得到真实策略改进，需要真实可微环境的完整策略链、合法 score-function/actor 信号，或采用每轮冻结策略的 policy-improvement 方案并独立评价。策略是随机分布时，Dpi 的 actor credit 也不能遗漏。

在规划模型冻结的窗口内，可以交替进行：
1. 用实际事件与正确评分训练/校准 world model，并封存该版本；
2. 在合法公开状态上求控制，保存预测值、实际控制、完整残差；
3. 执行选中控制，保存实际输出、时间/资源和独立 assessor；
4. 用真实输出监督 encoder/生成器；actor 的更新只使用声明的真实或可证明模型信号；
5. 模型或 encoder 更新后，重新检查 law/奖励/状态压缩的误差条件，再进入下一窗口。

收益目标若进入 law 校准，只能在事先明确的受约束估计或外部真实性目标内处理；一个加权校准正则并不自动排除收益作弊。训练均值、重建误差或参数数量均不能单独认证 law。

## 7. 近似 greedy 与已有 2E_t 的严格接合

沿用固定源码的有界、范围保持、相同 driver 与同一合法动作集合。令真实备份为 T_t^a、抽象备份为 That_t^a，二者在所用范围上具有同一 C_t-Lipschitz 界，
C_t=[1+Delta_t(rho_t-lambda_t)]^{-1}。
连续动作的扩展还须有紧性、连续性与最大值达到；以下有限动作结论不需要神经目标凹。

抽象最优后继值 Vhat*_(t+1) 的状态 Lipschitz 常数为 L_(t+1)。把源码里的单步模型误差记为

\[
\delta_t=C_t[\Delta_t\varepsilon_{r,t}
 +(1+\beta_t\sqrt{\Delta_t})L_{t+1}\varepsilon_{P,t}],
\quad
E_H=\varepsilon_G,\quad E_t=C_tE_{t+1}+\delta_t.
\]

其中 epsilon_P 是同一合法控制后真实推前 law 与抽象 law 的 W2 界，须逐状态/动作统一成立。embedding 点距离不能替代它。若 driver、时钟或效用定义也被预测且不相同，须另计其备份误差；上述 delta 不自动包含这些变化。

设 critic vtild 满足共同范围内
||vtild_(t+1)-Vhat*_(t+1)||_infty<=epsilon_(t+1)。
选出的公开策略 pi 满足

\[
\max_a\widehat T_t^a\widetilde V_{t+1}
-\widehat T_t^{\pi_t}\widetilde V_{t+1}\le\gamma_t.
\]

对任意动作替换 critic 的备份误差不超过 C_t epsilon_(t+1)。分别在最优动作与已选动作应用一次，得到

\[
\boxed{
0\le\widehat V_t^*
-\widehat T_t^{\pi_t}\widehat V_{t+1}^*
\le\ell_t:=\gamma_t+2C_t\epsilon_{t+1}.}
\tag{3}
\]

两次误差不能只保留一次；gamma_t 是实际抽象算子的近似 greedy 损失，普通浮点残差不自动认证它。若每动作备份又有统一数值误差 nu_t，则可把额外 2nu_t 加入 ell_t，或在 gamma_t 的定义内明示已包含，不能重复计入。

令 S_H=0，S_t=ell_t+C_t S_(t+1)。以抽象最优值 Vhat* 作为共同参照，可直接证明

\[
|V_t^{\pi\circ\phi}-\widehat V_t^*\circ\phi_t|
\le E_t+S_t.
\]

证明：对固定 pi，把真实后继策略值替换为 Vhat*_(t+1) o phi，误差至多 C_t(E_(t+1)+S_(t+1))；再替换真实 law/奖励，误差至多 delta_t；最后使用式 (3)，误差至多 ell_t。终端误差是 epsilon_G。归纳即得。此证明只使用已有 Vhat* 的 L 常数，不额外假定可能跳变的近似策略价值具有同一个 L。

结合原证明 ||V_t*−Vhat_t* o phi_t||_infty<=E_t，得到

\[
\boxed{0\le V_t^*-V_t^{\pi\circ\phi}
\le2E_t+S_t
=2E_t+\sum_{s=t}^{H-1}
 \left(\prod_{u=t}^{s-1}C_u\right)
 [\gamma_s+2C_s\varepsilon_{s+1}].}
\tag{4}
\]

epsilon_H 可以非零，已通过 s=H-1 的 critic 项出现；S_H=0 只表示终端没有再选控制。若完全精确求解且 critic=Vhat*，S=0，恢复已发布的 2E_t。模型误差为零时，仍有求解和 critic 误差项。这里不把 2E_t 逐层重复叠加，也不把 critic 点样本误差冒称统一 epsilon。

如果概率只在固定有限原子上学习，原子状态直径为 D_state，则最大耦合给
W2(P,Q)^2<=D_state^2 TV(P,Q)。
这仅在已有真实 TV 界时接到 epsilon_P；有限样本 log loss 或 Brier 均值不是自动的逐状态/逐动作 TV 界。若原子位置也由 decoder 预测，还要控制位置/转移误差。encoder 或生成器更新改变状态映射、核与 L 时，原 E 不会自动沿用。

值误差界 (4) 不推出梯度误差界。前一节的近似 envelope 界需要内层强凹与交叉偏导常数；两组前提及用途分别保留。

## 8. 自然任务负结果对下一训练目标的约束

以下是固定主分支原报告的既有结果，不是本次新执行：

- speech_reconstruction/actual_rog_v2 的 README（blob 3577ab3d0178c0c1e4a609fb5cc7630cb20f24b7）记录：HCSN normal PCM MSE 约 0.000222959502、MLP 约 0.000259508131，均劣于静音约 0.000155624834；交换 HCSN state 的总体误差略低于正常 state。真实波形接线、梯度和参数更新已建立，可靠语音内容收益尚未由该协议建立。不能只用全零 latent 的退化证明信息有用。
- useful_memory/README_ACTUAL_ZH.md（blob b1157edf3fe9bb178db6c15ce1f00f82e13c27e5）记录：三 seed 的全部神经臂新书 NLL 均高于 train-only bigram 2.3372016123；spectrum/hybrid 在 lag256 的 wrong−correct 与 absent−correct 均值均为负。长期状态影响不等于预测收益。

因此下次真实效用评价保留所有合法低成本分支：STOP、静音/均值等任务允许输出、训练拟合的简单语言基线、以及正确/同分布错误/缺失历史的比较。指标在新数据前冻结。若要改语音效用为内容或时频指标，应先资格化独立 assessor；不能在已见结果后选一个让候选获胜的指标。旧 test/new-book 已被观察，后续不能再称未使用确认集。

学习 law 的评分、生成输出质量、控制收益和实际资源分别保存。记录“预测风险下降”不能替代真实波形、真实 token loss 或实际事件。两项原报告不证明所有可能模型都失败，也不支持屏蔽简单 baseline 后再声称组合收益。

## 9. 可实施接口与验收对象

三个接口明确分工：

| 接口 | 输入与输出 | 允许的梯度 |
|---|---|---|
| 真实性监督 | 公开历史、执行动作、实际后继/输出/费用；返回 proper-score、质量和成本误差 | 校准 world model；不以自报 NDU 替代观测 |
| 完整条件备份 | 每公开节点完整 law、全部后继实值、固定 driver、实际奖励；返回值、观测残差与节点 partial | 式 (1) 的 value/law/clock/reward 路径全部保留 |
| 控制与生成训练 | 合法公开状态、固定任务、实际 decoder；返回可行控制、full Gamma、实际输出与梯度 | 同目标精确 argmax 可用式 (2)；预测模型外推需区分真实策略链与 surrogate |

当前 moment_ndu.rs 的 law 是 count/sum(count)，最多1024原子、总 count<=10^9，输出 numerical_error_bound=None、DENY_ALL。它已有完整均值/方差与隐式根，不包含本稿 law VJP、encoder 训练器或普通 Cell 的 NDU 控制替换。不能把新公式写成该 Rust API 已有能力；也不能对整数 count 的离散选择假装连续 autograd。

附属 moment_partials.py 仅在调用者提供同一个 forward 节点的 p、Y、V、收益与 driver 后计算局部 partial、残差诊断和 cotangent。它不解根、不生成控制、不接触标签/文件/网络、不决定是否采用预测 law。source-only 接口的求解器 pin 明示尚未绑定，未来冻结由 Root 统一完成。

最小下一资格应分别检验：
1. 固定八事件、非均匀 law 和非零初态；law 切向 FD/softmax 方向、时钟及奖励的直接项；
2. 两层节点中同一参数同时改变 root law、child law 和 decoder；重新 forward 后核完整总导数；
3. batch、非单位 cotangent、共享 encoder/生成器参数累加，所有相关 profile 同时重优化；
4. 合法活动集接缝采用事先冻结的 C1 FD 规则，保留原粗步长和失败，不事后挑 h；
5. true-law 固定下的二原子作弊反例与正确评分方向；明确只是数学/接口检验；
6. 真实 decoder 的输出质量与 baseline、实际计算和信息约束，另行自然数据协议。

具体菜单、阈值、计数、依赖 pins 与唯一执行 owner 必须在运行前另冻；本稿没有猜测未来 source SHA，也没有因为这份理论增加任何新科学执行。新 multi-target solver 由另一 owner 实现，本稿不复制其求解算法。
