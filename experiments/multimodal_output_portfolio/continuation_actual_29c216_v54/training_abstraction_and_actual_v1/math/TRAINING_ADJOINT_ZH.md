# 概率约束 NDU 的生成参数训练：精确敏感度、跨层伴随与可验证改进

## 1. 训练对象和固定目标

本文补足“给定生成 law 后选最优 output portfolio”到“训练生成 law 本身”的连接。使用 `root_probability_constrained_ndu_v1/THEORY_ZH.md` 中的概率约束算子 G+，以及 `root_encoder_portfolio_abstraction_v1/THEORY_ZH.md` 中的状态抽象条件。以下是有限状态、有限动作、有限重置层数的定理；本文件没有新增模型训练的实际结果。

固定效用参数 \(h>0,\beta\ge0,\lambda\ge0,\rho>\lambda\)，记

\[
F(u)=(1+h\rho)u+h\lambda\log\cosh u,
\quad \kappa=\rho-\lambda>0,
\quad \gamma=(1+h\kappa)^{-1}<1.
\]

参数向量 \(\theta\) 可控制条件生成概率 \(p^a_{k,s,\theta}\)、生成收益 \(r^a_{k,s,\theta}\)、终止效用 \(S_{k,s,\theta}\)、重置成本 \(c^a_{k,s,\theta}\)，以及数据或软初始编码对应的初始状态分布 \(\nu_\theta\)。效用标度、参考数据分布的定义、计费规则及接受门必须事先固定。改变奖励定义后得到的更大数值不是同一个目标的训练改善。

每层 \(k=0,\ldots,K\) 有有限状态集；Stop、flow 与 reset 的合法动作集合在本定理的参数邻域内不变。reset 从层 \(k\) 到层 \(k-1\) 的固定目的地 \(D^a_k(s)\)，不能产生同层零成本循环。不同 flow 行可以有不同支持集，但各自支持集在这个参数邻域内固定；在该支持集上假设 \(p_i\ge p_{\min}>0\)。零概率的状态不作为正概率坐标求导。

全部输入函数为 \(C^1\)。设参数邻域上仍满足此前不变盒条件，例如统一的 Stop 界、运行收益界和 \(0\le c\le C\)，从而 \(V_k\in[-M_k,0]^n\)，\(M_k=M_0+kC\)。这些条件保证值存在、唯一且保持同一语义。后文定量步长定理额外要求相应策略目标的梯度是 \(L\)-Lipschitz；单独的 \(C^1\) 假设不提供一个已知 \(L\)。

## 2. 一个 flow 行的精确微分

对一个固定支持集上的 \(p\) 和值向量 \(v\)，定义

\[
D_p(q)=\sum_iq_i^2/p_i-1,
\qquad
G^+_p(v)=\min_{q\in\Delta,\ D_p(q)\le\beta^2h}
\left[q^\top v+h\beta-h\sqrt{\beta^2-D_p(q)/h}\right].
\]

当 \(\beta>0\) 时，成本在可行域内严格凸；最小点 \(q^*\) 唯一，并严格位于散度球内部。后一个性质可用与 \(p\) 混合的小扰动证明：若最小点在球面，与 \(p\) 混合时线性项只改变 \(O(\epsilon)\)，根式惩罚则改善 \(O(\sqrt\epsilon)\)，与最优性矛盾。这不要求每个 \(q_i^*>0\)：最优点可以在概率单纯形的某个面上。

### 命题 1：对 continuation value 的导数

\[
\frac{\partial G^+_p(v)}{\partial v_i}=q_i^*,
\qquad q_i^*\ge0,\qquad\sum_iq_i^*=1.
\]

**证明。** 对任意扰动 \(d\)，以原最小点代入扰动后的目标，得到上界；以扰动后的唯一最小点代入原目标，得到下界。有限单纯形的紧性和最小点唯一性给出 \(q^*(v+td)\to q^*(v)\)。两界除以 \(t\) 后收敛至 \((q^*)^\top d\)。当 \(\beta=0\)，可行点只有 \(q=p\)，同式直接成立。证毕。

所以反向传播 continuation value 时，局部敏感度是一个真实概率向量。它不会沿用旧未约束公式在高风险参数下可能出现的负“概率”导数。

### 命题 2：对生成 law 的切向导数

令 \(\sum_i\dot p_i=0\)。在 \(\beta>0\) 时，一个有效的切向梯度代表为

\[
\mathrm d_pG^+_p(v)[\dot p]
=-\sum_i\frac{(q_i^*)^2}{2p_i^2t}\dot p_i,
\qquad t=\sqrt{\beta^2-D_p(q^*)/h}>0.
\tag{2.1}
\]

**证明。** 散度球在最小点严格不活跃，概率约束不随 \(p\) 改变。固定 \(q^*\) 求目标的参数导数，\(\dot D=-\sum_i(q_i^*)^2\dot p_i/p_i^2\)，惩罚对 \(D\) 的导数为 \(1/(2t)\)。唯一最小点的包络比较给出 (2.1)。在紧参数邻域内，最小点与球面的正间距允许使用同一局部定义域。证毕。

直接实现 (2.1) 在小概率或小 \(t\) 下会产生很大的共同常数。以下等价形式更便于实现。

取此前单调包络定理给出的截断向量

\[
w_i=\min(v_i,\vartheta),
\quad \mu=\sum_ip_iw_i,
\quad s=\sqrt{1+\operatorname{Var}_p(w)/h}.
\]

若全部旧权重已经非负，可取 \(w=v\)；否则 \(\vartheta\) 为 KKT 阈值。定义

\[
g_i=w_i-\frac{\beta}{2s}(w_i-\mu)^2.
\tag{2.2}
\]

则

\[
\mathrm d_pG^+_p(v)[\dot p]=\sum_i g_i\dot p_i.
\tag{2.3}
\]

**证明。** 对固定 \(v\)，单调包络的可行集 \(\min v\le w\le v\) 不依赖 \(p\)。正支持集上，旧公式对去常数方向严格凹，而沿常数方向具有严格的现金平移性质，故包络最大点唯一。对
\(\mu-h\beta(\sqrt{1+\operatorname{Var}/h}-1)\)
取切向导数，利用
\(\dot{\operatorname{Var}}=\sum_i(w_i-\mu)^2\dot p_i\)，得到 (2.2)–(2.3)。也可由 KKT 恒等式 \(q_i^*/p_i=1-\beta(w_i-\mu)/s\)、\(t=\beta/s\) 直接核对：式 (2.1) 的每个系数等于 \(g_i-\mu-s/(2\beta)\)。二者只差一个所有坐标相同的常数，其与 \(\sum_i\dot p_i\) 的乘积为零。\(\beta=0\) 时使用 \(g_i=v_i\)。证毕。

若 \(\operatorname{span}(v)\le M\)，则

\[
\operatorname{span}(g)\le M+\frac{\beta M^2}{2}.
\tag{2.4}
\]

这是生成 law 扰动的总变差界在微分层面的来源。数值实现可减去任意共同基线，例如 \(\bar g=\sum_ip_ig_i\)，以避免无意义的大常数进入神经网络梯度。

若 \(p=\operatorname{softmax}(\ell_\theta)\)，则

\[
\nabla_\theta G^+_p(v)
=\sum_i p_i(g_i-\bar g)\nabla_\theta\ell_{\theta,i},
\tag{2.5}
\]

其中 \(v\) 在此局部参数导数中固定；continuation value 本身对参数的依赖由下一节的伴随系统计算。把两部分重复计入会造成错误梯度。

## 3. 固定策略的跨层敏感度

固定一个合法确定性表策略 \(\pi\)。Stop 行的方程是 \(V_{k,s}=S_{k,s}\)，reset 行是

\[
V_{k,s}=V_{k-1,D(s)}-c_{k,s},
\]

flow 行是

\[
F(V_{k,s})=h r_{k,s}+G^+_{p_{k,s}}(V_k).
\tag{3.1}
\]

定义同层矩阵 \(A_k\)：Stop/reset 行全为零；flow 行为

\[
(A_k)_{s,i}=\frac{q^*_{k,s,i}}{F'(V_{k,s})}.
\tag{3.2}
\]

于是 \(A_k\ge0\)、\(\|A_k\|_\infty\le\gamma<1\)，所以

\[
(I-A_k)^{-1}=\sum_{j\ge0}A_k^j,
\qquad\|(I-A_k)^{-1}\|_\infty\le(1-\gamma)^{-1}.
\tag{3.3}
\]

令 \(R_k\) 只在 reset 行向其真实 lower-rank 目的地放一个 1，其他位置为零。令 \(B_k\) 为局部参数导数矩阵；其各行为

\[
(B_k)_{s,:}=
\begin{cases}
\nabla_\theta S_{k,s},&\text{Stop},\\
-\nabla_\theta c_{k,s},&\text{reset},\\
\dfrac{h\nabla_\theta r_{k,s}+\sum_i g_{k,s,i}\nabla_\theta p_{k,s,i}}
{F'(V_{k,s})},&\text{flow}.
\end{cases}
\tag{3.4}
\]

固定效用参数的条件在这里至关重要；若另行优化 \(F\) 或 \(\beta\)，必须加入相应导数，并重新说明优化的目标是否仍与原目标一致。

### 定理 3：参数导数递推

在上述条件下，固定策略值是 \(C^1\)，其 Jacobian \(W_k=\partial V_k/\partial\theta\) 满足

\[
W_0=(I-A_0)^{-1}B_0,
\qquad
W_k=(I-A_k)^{-1}(B_k+R_kW_{k-1}).
\tag{3.5}
\]

**证明。** 唯一最小点和正支持集参数条件使每个 flow 行的右端具有上述连续一阶导数。其值方程对 \(V_k\) 的 Jacobian 为 \(I-A_k\)，由 (3.3) 可逆，隐函数定理适用。层 0 得到第一式；按 rank 归纳对 reset 行求导，得到第二式。这里使用的是同一策略在 lower rank 的导数，不是最优策略或另一策略的 lower value。证毕。

这避免了把无折扣 reset 误写成一个统一的 \(\gamma\)-收缩行。rank 结构负责重置之间的传播，同层 flow 的折扣负责 \((I-A_k)\) 的可逆性。

## 4. 一次反向层求解得到全部权重梯度

对初始 rank 为 \(K\) 的任务，令

\[
J_\pi(\theta)=\nu_\theta^\top V_K^\pi(\theta).
\]

定义伴随列向量，从最高 rank 向下求解：

\[
z_K=(I-A_K^\top)^{-1}\nu_\theta,
\qquad
z_k=(I-A_k^\top)^{-1}R_{k+1}^\top z_{k+1},\quad k=K-1,\ldots,0.
\tag{4.1}
\]

则

\[
\nabla_\theta J_\pi
=(\nabla_\theta\nu_\theta)^\top V_K
+\sum_{k=0}^K B_k^\top z_k.
\tag{4.2}
\]

**证明。** 将 (3.5) 写成 \((I-A_k)W_k=B_k+R_kW_{k-1}\)，左乘 \(z_k^\top\)，并按 (4.1) 从 \(K\) 到 0 展开。全部中间 \(W_k\) 项抵消，只留下 \(\nu^\top W_K=\sum_kz_k^\top B_k\)。加上初始分布的乘积导数即得。证毕。

对百万维参数，(4.2) 不需要为每个参数分别解一个值方程。它需要每层一次转置线性系统求解，然后对生成 law、reward/readout、成本和初始编码调用局部 Jacobian-vector 或 vector-Jacobian 接口。它仍是全局目标的链式求导；不能据此声称已消除反向模式计算或证明无梯度训练必然更优。WSP、有限差分或其他 proposal 方法也可以提供候选更新，后述接受门不依赖 proposal 的产生方式。

## 5. 参数更新何时确实提高全局 NDU

### 定理 4：有误差梯度的定量改进

设 \(\alpha\ge0\)、\(L\ge0\)，沿可行线段 \([\theta,\theta+\alpha d]\)，\(J_\pi\) 的梯度为 \(L\)-Lipschitz，并且已知
\(\|d-\nabla J_\pi(\theta)\|_2\le\epsilon_g\)。则

\[
J_\pi(\theta+\alpha d)-J_\pi(\theta)
\ge\alpha\|d\|_2^2-\alpha\epsilon_g\|d\|_2
-\frac{L\alpha^2}{2}\|d\|_2^2.
\tag{5.1}
\]

**证明。** 沿线段积分梯度差得到
\(J(\theta+\alpha d)-J(\theta)\ge\alpha\nabla J(\theta)^\top d-(L\alpha^2/2)\|d\|^2\)。再以 Cauchy–Schwarz 下界内积。证毕。

当 \(L>0\)、\(\|d\|>\epsilon_g\) 且
\(0<\alpha<2(1-\epsilon_g/\|d\|)/L\) 时右端严格为正。当 \(L=0\) 且 \(\|d\|>\epsilon_g\) 时，每个满足上述可行线段条件的 \(\alpha>0\) 都给出严格正的下界。若允许任意实数 \(\alpha\)，式 (5.1) 的误差项应改为 \(-|\alpha|\epsilon_g\|d\|\)。没有已核实的 \(L\) 或 \(\epsilon_g\) 时，不能把这一公式当成已成立的数值保证；可转用下述直接值区间接受门。

保持同一参考任务与效用定义，构造旧部署策略值的有效上界 \(U_{\rm old}\)，以及候选参数和候选策略值的有效下界 \(L_{\rm new}\)。仅在

\[
L_{\rm new}>U_{\rm old}
\tag{5.2}
\]

时接受。两界必须包含数值残差、生成 law 误差、encoder 抽象误差和相应 lower-rank 值误差；不能仅比较训练 critic 的两个输出。

若旧策略正好达到旧参数下的控制最优值，则保持该策略的一个严格参数改进就蕴含

\[
J^*(\theta_{\rm new})\ge J_{\pi_{\rm old}}(\theta_{\rm new})
>J_{\pi_{\rm old}}(\theta_{\rm old})=J^*(\theta_{\rm old}).
\]

若旧策略只在 \(\epsilon_\pi\) 内近似最优，要推出最优控制值也严格提高，候选改善必须超过该缺口，或直接比较“候选策略下界”与“旧最优控制值上界”。通常的部署策略改进不自动包含这一更强结论。

在策略并列处，\(J^*\) 不必可微；上述保持一个已选策略的改善推理不需要对 argmax 求导。局部权重改善也不证明非凸神经参数空间中的全局最优。

## 6. 对 encoder 与多模态生成的具体含义

一个实现应明确区分四种可训练对象：初始编码、条件 forward 生成 law、真实输出质量与费用读数、动态策略。输入编码可以提供 \(\nu_\theta\) 或初始状态；之后状态必须继续包含生成前缀、剩余预算、已承诺输出和 neuron/cell 内部状态，以满足 Markov 或受控聚合条件。

如果 encoder 是硬离散分区，跨分区边界时不能直接使用 \(\nabla\nu_\theta\) 的普通导数。可选择固定分区内训练、可微的软概率编码，或者把分区变化作为一个新候选模型重新检查抽象误差。不能在旧 encoder 的误差界下无条件替换 encoder。

若真实任务动作是连续 output portfolio，先以此前的可行 \(\epsilon\)-net 误差界连接有限动作问题；随后训练中的 law/收益模型必须把这些组合权重实际映射到生成转移与输出。仅给两个离散动作贴上四维 portfolio 标签，不满足这一要求。

可执行的训练循环由以下步骤组成：

1. 在固定参考任务、固定成本和完整动态状态上估计或构造条件 law；保留独立数据验证其误差。
2. 解有限控制问题，分别得到最优值近似和真实部署策略在各 rank 的值；重置使用该策略自己的 lower value。
3. 用 (3.2)–(4.2) 计算全局 NDU 的生成参数方向，或由其他 proposal 方法给出候选。
4. 对候选重新计算同一目标的有效值区间；有严格改善才接受，不能靠修改目标或删除负例获得通过。
5. 将部署状态、策略版本、encoder/law 版本及成本版本绑定后推理；之后每次新观察进入动态状态并重新决策。

HIA 在这里有明确的局部工作：概率支持判断、固定点/线性系统的数值内核、JVP/VJP 接口、状态和资源约束。当前正在验证的 48-op support2 内核只返回固定 \(h=1,\beta=20\) 两状态问题的支持掩码。它尚不实现本文件的实数值、law 梯度或跨层伴随，不能拿其有限算子通过替代完整训练实现。

## 7. 后续实验的区分要求

本定理可以用小型、真实可训练的条件 law 做第一轮验证：令 logits、收益 readout 与初始软编码共享一个明确参数向量，比较 (4.2) 与独立有限差分，并检查 (5.2) 的同目标改善。随后需要检验主动集变化、Stop/flow/reset 切换、lower-rank 传播和 law 偏移的负控制。

有限差分是梯度对照实验，不能取代精确微分证明；固定 toy law 的成功也不能证明文字、声音、图片、视频的真实 encoder 与 decoder 已满足抽象条件。完整 foundation-model 结论仍需要实际的条件生成模型、数据、训练过程和任务质量结果。
