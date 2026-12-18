# NDU偏好与生成状态：统一建模、profile绑定与严格反例

解析推导，未运行新生成、拟合或数值实验。原稿84f6ca4d8bf422a59e41331d1e46b70434871b84经独立peer ec578ab0030f5fc89ad9fa930987b0bd0f213c1e复核后，补全终端折扣约定与逐动作head误差条件。依据主线430f7da79585611adc14e192c1c349aa822f37ee的docs/control-plane/NDU.json（6e0050cc）、docs/DEVELOPMENT.md第7节（52697aa3）、docs/learning/NDU_FBSDE_SPEC.md的状态/模型/学习合同（d7ecc62d）。本文连接已完成的global risk-clock、HJB和proper CE critic；不将entropic子类扩写成所有NDU。

## 1. 两个forward变量的含义

项目的NDU forward变量P是资源受限主体的内生偏好状态；生成器forward变量X是多模态潜在生成状态。encoder初始化X，不能仅凭“forward”名称或低重建误差把X等同于P。可采用
\[
c=E_\phi(I,M),\quad X_0^m=A_\phi^m(c,\epsilon_m),\quad
P_0={\cal F}_\psi(\text{subject prior, approved history}).
\]
M是缺失模态掩码，epsilon保留条件生成随机性。P_0可利用输入中的偏好观测，但偏好识别与内容编码仍是两个合同。NDU主体保持system/domain/agent/episode；cell是其优化单元。

闭合状态S至少包含共同条件、各模态latent/cursor、必要历史或后验H、P、真实预算B、时间与交付义务。H须足以确定未来条件joint law；已有普通belief与风险倾斜filter的区别继续适用。本文不重复此前134策略/16,402路径的风险filter运行。

## 2. 一般递归NDU与生成器的联合模型

固定外部目标J、偏好适应规律及本次参数快照，可写
\[
dX=b^X_\theta(t,S,a)dt+\sigma^X_\theta(t,S,a)dW^X,\quad
dP=b^P_\psi(t,S,a)dt+\sigma^P_\psi(t,S,a)dW^P,\quad
dB=-c_B(t,S,a)dt,
\]
\[
dU=-f_\omega(t,S,a,U,Z)dt+Z\,dW,\qquad U_\tau=G_J(S_\tau,Y_\tau).
\]
Y是真实交付。W^X与W^P的相关性产生联合协方差及X-P交叉二阶导数，不能只分别求边际扩散。首达、reset、消息与媒体解码还需完整事件law和费用。Z是效用对驱动噪声的敏感度，不是权重梯度。

Brownian形式须具备相应martingale representation；其他噪声可能需要正交martingale。此处forward系数依赖S,a；若依赖未知U,Z，则完全耦合FBSDE需要另列条件。神经参数化不自动提供存在唯一性、比较或可积性。

在已存在正则Markov候选且适用验证/比较条件下，形式方程为
\[
V_t+\sup_{a\in{\cal A}(S)}
\{{\cal L}^aV+f_\omega(t,S,a,V,\Sigma_a^\top\nabla V)\}=0,
\]
配真实FINISH障碍及首达/付费reset条件。P可影响固定目标下的资源、信息、时效和风险偏好；J、外部成功标准和硬预算不能成为任意重写的参数。该式不是已求得一般高维神经FBSDE的声明。

## 3. Profile A：固定根风险的全局折扣回报

本分支已执行的global-entropic profile固定eta_0，优化
\[
{\rm CE}_{\eta_0}\left(\sum_{k<N}A_kr_k+A_Nq_N\right),\quad
A_0=1,\quad A_{k+1}=A_kD_k.
\]
eta_k=eta_0A_k必须入状态。对完整joint atom(r,D,C,S')，
\[
Q_A^a(S,\eta)=-\eta^{-1}\log E_a
e^{-\eta[r+D V_A(S',\eta D)]}.
\]
eta0用期望。P可进入固定动力学/成本/终值，但不能把child eta D重置为任意rho(P')后仍称同一根目标。连续discount产生deta=-delta eta dt，因而HJB含-delta eta V_eta；此前的条件验证和Gaussian残差针对此profile。

## 4. Profile B：偏好驱动的递归entropic子类

另一种不同而合法的设计是在每个当前偏好P定义rho(P)>=0：
\[
Q_B^a(S)=-\rho(P)^{-1}\log E_a
e^{-\rho(P)[r+D V_B(S')]},\qquad V_B(S)=\max_aQ_B^a(S).
\]
rho0用期望。P'由同一joint kernel产生，child值已按rho(P')及该profile计算。r,D,C,P',X'相关性不能拆开。

当前一步对随机child效用做尺度变换时出现rho(P)D，不等于强制child的偏好坐标为rho(P)D。前者是当前CE的缩放恒等式，后者是下一状态动力学的额外条件。只有专门构造rho(P')=rho(P)D并匹配全部费用/终值/信息合同，才可能恢复A的同一目标。

B可以按自身递归定义时间一致，同时不等于固定初始风险的终局CE。“时间一致”不意味着两个目标数值相同；B也不是全部一般NDU aggregator的定义。

## 5. 同一已知生成law下，A与B严格选择不同动作

设物理预算B=2。root动作F花费1并实际交付确定效用1/5；动作C花费1、D=1/2进入child，child另花费1并实际交付等概率0或1的Q。阶段效用r=0；价格系数取0，但实际算力花费仍是F的1和C的2，硬预算完整检查。F的最终交付折扣D_F=1，child最终交付折扣D_child=1；唯一非平凡折扣为root C的1/2。rho=eta_0=1，P甚至保持常量。

A的C价值是v_A=-log[(1+exp(-1/2))/2]；B的C价值是v_B=-log[(1+exp(-1))/2]/2。F的两种值都是1/5。严格有理界为
\[
1+e^{-1/2}<617/384<614048/375000<2e^{-1/5},
\]
其中exp(-1/2)四阶上界为233/384，exp(-1/5)五阶下界为307024/375000。因此v_A>1/5。
另一方面
\[
(1+e^{-1})/2>41/60>419/625>e^{-2/5},
\]
来自exp(-1)五阶下界11/30和exp(-2/5)四阶上界419/625。因此v_B<1/5。各Taylor界对0<x<=1来自交错递减级数。

A严格选择C，B严格选择F。这是时间偏好组合的差异，非舍入或生成器变化。不能把A的203项实际验证及另行冻结的872项协议算成B或一般NDU已经实现；此稿没有声称872已运行。

## 6. 有限profile各自的稳定性和最优性

有限动作/层数、非空合法集、共同有界候选值和收益、0<=D<=beta<=1、固定状态风险和同一条件joint kernel下，令e=||V-W||_infinity，则逐原子
\[
r+DW-\beta e\le r+DV\le r+DW+\beta e.
\]
CE单调且对确定常数平移等变，因此动作算子及max均beta Lipschitz。A在child参数(S',eta D)上比较；B在包含P'的S'上比较。该证明不比较改变过的偏好law或encoder。

准确终端后向归纳给有限模型中的确定性Markov最优动作。近似充分状态、未知law误差、受限神经参数类不继承这一完整信息最优性。beta=1仅非扩张；逐层一致的head/Bellman误差delta_h及终端误差E0给
\[
E_H\le\sum_{j=0}^{H-1}\beta^j\delta_{H-j}+\beta^HE_0.
\]
这里的head误差合同明确为每个合法动作
\[
\sup_{s,a}|\widehat Q_h(s,a)-T_h^a\widehat V_{h-1}(s)|\le\delta_h,\quad
\widehat V_h=\max_a\widehat Q_h,\quad
\pi_h\in\arg\max_a\widehat Q_h.
\]
实际策略值按同一profile、同一joint law与真实终值向后计算。最优值误差和策略值误差分别满足
\[
\|\widehat V_h-V_h^*\|\le\delta_h+\beta\|\widehat V_{h-1}-V_{h-1}^*\|,\qquad
\|\widehat V_h-V_h^\pi\|\le\delta_h+\beta\|\widehat V_{h-1}-V_{h-1}^\pi\|.
\]
第二式使用所选动作的同一head残差；这一步不能只由max值的残差推出任意head选择的策略。共同终端误差E0后，令上式传播界为E_H，即得0<=V_H^*-V_H^\pi<=2E_H。误差与状态闭合条件需覆盖所有涉及动作及其可达child域，不能只采用训练残差。

## 7. 训练与HIA实现接口

冻结当前state/action、当前风险gamma、child版本和完整transition，X=r+D V_child。已证明的proper loss
\[
\ell_\gamma(v,X)=[e^{\gamma(v-X)}-1-\gamma(v-X)]/\gamma^2
\]
（gamma0取平方损失极限）在真实条件law下以当前CE为唯一标量最优。A调用child时用eta D；B使用完整P'。同一loss形式不能纠正错误child语义。

固定特征和child可用解析gradient/Hessian及阻尼Newton求小head；改变encoder、生成器或偏好动力学须处理其对转移、reset、信息状态、终值的全部导数。head不反传backbone不等于已全面替代BP。目标/observer也不能通过同批自造标签证明外部质量提升。

建议分别绑定global_entropic_discounted_v1与recursive_preference_entropic_v1。每条轨迹/critic还绑定objective、subject/P快照、encoder/state、joint law或dataset、风险含义、实际资源/duration、FINISH费用、child版本、特征/参数、随机流和适用域。两者可共享CE原语、joint atom、预算owner、HIA排序及proper-loss，但不能共享没有profile标记的rho字段或child head。一般f(P,U,Z)仍需独立求解合同。

可行的总体架构因而是：encoder初始化生成状态；NDU偏好状态与生成状态联合控制；选定明确profile后以同一目标训练和评价真实媒体交付。已有结果保持其原profile，未执行能力不计入完成。
