# 实际字节回报的 score 梯度：未来随机核接口

状态：仅理论与前瞻接口，不执行模型、抽样、资格或训练，不增加当前三个actual-quality回溯候选。公式已存在于FRAMEWORK §14.2及NDU_GENERATOR_GRADIENT §§3、6、8–10；本稿补清实际codec与持续state的接线，不主张新数学。

## 1. 明确一个新输出随机核

固定输入x、训练目标y和有限事件轨迹τ。τ记录动作、输出原始随机事件、实际bytes、停止/预算以及所需外部事件；持续latent \(s_\theta(\tau)\) 是这些事件下的确定映射，不虚构其Lebesgue密度。actor只读声明的公开历史；目标仅进入训练评分，离线私有事件不进入actor。

在所求导参数邻域内，要求同一有限支持、\(p_\theta(\tau\mid x)>0\)、归一化且可微，回报与导数有限。最大输出长度、合法菜单和终止语义固定；硬top-k、参数相关预算删边或支持变化须另处理。无限/连续情形需要共同测度及交换积分与微分的额外条件。

可写
\[
p_\theta(\tau\mid x)=\prod_t\pi_\theta(a_t\mid h_t)
 K_\theta(e_t\mid h_t,a_t)P_{\rm env}(z_t\mid h_t,a_t,e_t).
\]
环境若也依赖θ，其score必须保留。K必须是实际执行的随机核，不能给确定性argmax结果事后贴一个softmax概率。文字可声明有上限的token/EOS核；PCM/像素可声明离散值或量化bin概率核。本稿不选择新的分布、噪声强度或随机发生器。

若多个事件序列被序列化成相同bytes，要么求和原像得到payload概率，要么将原始事件保留在离线τ、使用其精确概率，而actor/反馈仍只读实际bytes。后一种要求固定事件下序列化映射不再隐含θ依赖；不能把一个原像概率假称完整payload概率。支持中可以包含无效输出并按既定规则评分，或事先声明只产生合法输出的核，不能生成后悄悄删掉概率质量。

## 2. actual CE、score项与风险中性极限

固定κ>0，令实际净回报为 \(R_\theta(\tau)\)，
\[
Z_x=E_{p_x}e^{-\kappa R},\quad C_x=-\kappa^{-1}\log Z_x,\quad
\rho_x(\tau)=p_\theta(\tau\mid x)e^{-\kappa R_\theta(\tau)}/Z_x,\quad
S_x=D_\theta\log p_\theta(\tau\mid x).
\]
D表示固定事件标签下的总参数导数。有限和逐项求导给出
\[
D Z_x=E_{p_x}[e^{-\kappa R}(S_x-\kappa D R)],\qquad
D C_x=E_{\rho_x}[D R]-\kappa^{-1}E_{\rho_x}[S_x]. \tag{1}
\]
若R只由固定τ的实际bytes及固定价格计算，\(DR=0\)。因此byte-edit、codec质量及逐模态min本身无需可微：变化的是产生实际事件的概率。ρ是风险信用权重，不能将它偷偷替换成物理生成律。

由 \(E_{p_x}S_x=0\)，等价地
\[
D C_x=E_{\rho_x}[D R]+E_{p_x}[A_\kappa(R-C_x)S_x],\quad
A_\kappa(v)=-\operatorname{expm1}(-\kappa v)/\kappa. \tag{2}
\]
在共同有界条件下，\(\kappa\to0\) 给出
\[
C_x\to E_{p_x}R,\qquad
D C_x\to E_{p_x}[D R]+E_{p_x}[(R-E_{p_x}R)S_x]. \tag{3}
\]
概率score不会在风险中性极限消失。κ=0应使用明确分支；小κ改写不构成全域浮点误差证明。

## 3. 固定实际历史，仍通过Hepta state求概率导数

例如
\[
s_0=E_\theta(x),\qquad
s_{t+1}=T_\theta(s_t,a_t,f(o_t),b_{t+1}).
\]
本节预算由固定事件及固定费用规则确定；若预算另有直接θ依赖，还须加上 \(D_bT\,D_\theta b\)，不能删去。f为原decoded反馈。固定已观察bytes \(o_{\le t}\) 时，若f无θ参数则 \(D_\theta f(o_t)=0\)，但 \(D_\theta s_t\ne0\)。输出概率项为
\[
D_\theta\log K_\theta(e_t\mid s_t,h_t)
=\partial_\theta\log K_\theta+
 (D_\theta s_t)^\top\nabla_s\log K_\theta,
\]
动作π同理，完整score是所有事件log概率导数之和。状态满足
\[
D_\theta s_{t+1}=\partial_\theta T_\theta+(D_sT_\theta)D_\theta s_t.
\]
\(D_sT\)须包含公开feedback投影读取旧state的间接链。已有完整phase trace/VJP可承接这些cotangent，并汇总共享body、projection、stem、head的所有用途；不能detach整个状态或在每步重新encoder/reset。

实际bytes随参数改变的概率已由score计入，不能又把同一输出当soft连续样本经另一feedback映射反传。若另用连续噪声重参数化，必须在该坐标下统一pathwise与密度项，避免把同一分布变化计算两次。冻结decoder权重也不意味着概率导数为零，因为它仍可能读取随θ变化的state。

## 4. mean-conditional必须逐输入归一化

固定 \(\alpha_i=1/8\)，则
\[
J_{\rm mean}=\sum_i\alpha_i C_i,\qquad
D J_{\rm mean}=\sum_i\alpha_i
 [E_{\rho_i}DR-\kappa^{-1}E_{\rho_i}S_i].
\]
每个 \(\rho_i\) 使用自己的 \(Z_i\)。把所有输入放进一个分母，得到的是
\[
C_{\rm pooled}=-\kappa^{-1}\log\sum_i\alpha_i Z_i,\qquad
D C_{\rm pooled}=\sum_i
 \frac{\alpha_i Z_i}{\sum_j\alpha_j Z_j}D C_i,
\]
另一个偏好，不能仍称mean-conditional。

按真实p独立抽样且score/直接导数正确时，式(1)中DZ的样本平均可无偏。用同批样本的 \(\widehat Z\) 自归一化计算DC，一般是有限样本有偏比值估计；CE值也通常因−log凸性向上偏。分子、分母各自无偏不使比例自动无偏。

单一x最小化Z与最大化C的最优点相同；跨输入最小化 \(\sum_i\alpha_i Z_i\) 对应pooled，不能替代mean-conditional。若引入critic或其它归一化估计，须明确其来源与偏差，不能把“无需codec导数”写成“无偏CE梯度已经实现”。

## 5. 参数相关成本与非兼容递归

若 \(R_\theta=Q(\tau)-c_\theta(\tau)\)，固定τ的直接项为 \(DR=-Dc_\theta\)，仍按ρ加权。固定单位价格乘已观察操作/长度计数，可作为τ的函数；参数改变事件发生概率由score处理。真实wall time或随机资源代价须纳入相应联合事件/密度合同。只记录一个秒数，不会给出其分布对θ的score或可微成本导数，不能声称已对真实耗时求得完整梯度。

一般有限递归
\[
V(h)=c(h)+\gamma_h\,{\rm CE}_{\kappa_h}
 \{r(h,e)+\beta_{he}V(h')\}
\]
需要逐节点风险倾斜及 \(\gamma\beta\) 信用传播。除已有时钟兼容条件成立外，不能用本稿一个固定terminal R和κ替代。资源改变支持、预算或偏好时钟时还须重核合同，不能用普通物理路径平均或任意terminal标签代替一般NDU adjoint。

## 6. 最小未来接口与当前缺口

未来接口只需先明确四类对象：

- **KernelSpec**：合法事件支持、长度/停止/预算、序列化映射、目标独立的公开输入、概率模型及数值版本。
- **ActualTrace**：原始事件与实际bytes、decoded反馈、持续state、动作/输出逐项log概率、资源观测；离线事件与actor信息分开。
- **ScoreVJP**：固定同一事件历史，复算同一log概率并沿已有phase/projection/head反传。缺失概率不能从payload哈希反演。
- **ObjectiveRecord**：逐x的实际R、Z/C与归一化来源，mean/pooled分列，明确精确枚举或有偏/无偏估计的条件。

旧argmax/EOS、PCM/像素round映射是参数平台加跳变，其Dirac输出律随θ移动。选中类别的softmax log概率不等于这条旧管线的概率律；对它套式(1)不能获得旧actual目标的正确梯度。采用显式正支持输出核会改变模型、实际分布及资源合同，必须作为新profile，不改写旧实验。

现有精确量化桥只在给定F32词时保持动作same-floor边际，不提供输出K、完整实际reward梯度或随机资源合同。若θ先经F32舍入/确定整数化再决定概率，参数到实际核仍可能阶梯化；本稿导数属于声明的可微实数核，其与实际有限精度采样器的一致性是另一项义务。当前三候选回溯仍只直接评价原确定性actual管线，不使用本稿新增核。

## 来源与范围

[FRAMEWORK_ZH §14.2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4932549a8697c88e5d56c99d8e0ad476a3a4d2c/research/ndu_continuation_20261223/FRAMEWORK_ZH.md)，Git blob 674242b05e16d4b635d3a5c53e18063e1308216a，已有有限CE梯度、mean/pooled和采样偏差。

[NDU_GENERATOR_GRADIENT_ZH §§3、6、8–10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c4932549a8697c88e5d56c99d8e0ad476a3a4d2c/research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)，Git blob a5c7ff409758441fc8f27a62b23e647dcfe22974，已有共同支持、score/pathwise、状态链及小κ公式。

[当前实际consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd166db8a1c78668a035a2f52241d38a07f0a806/research/ndu_stateful_actual_20261223/stateful_actual.py)，SHA256 deebac6a0d652a843f4f5daa3e365fe67d32a0a264d9603b248d3393278f0632，仍是确定性head/codec与count16合同。

本稿只把已有公式对准实际回报和必要新kernel接口；没有新增随机源、分布实现、优化器、训练、HIA工作负载或回溯候选，不提供生成器全局最优或泛化保证。
