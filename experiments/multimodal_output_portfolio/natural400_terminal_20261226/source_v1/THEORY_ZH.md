# 自然四模态硬codec：最小训练合同

状态：纯源码审读与数学方案；0新模型、codec、RNG、资格或训练。原25项头资格及28项接口资格不变。SOURCE_PINS.json列出所读源码身份。

## 1. 原源码与梯度边界

heads packet d2769c55c84f8e894bbb2e45e9188d8932271b5b 中，完整头有812736参数，输入是full400的16维readout，权重/偏置盒[-4,4]。输出维度16448/3072/16000/12288。文本为64×257 raw logits，其余为tanh(raw)。

compose实际使用输入给定missing位置的文本33:127共94个ASCII logits，以及missing数值坐标。文本argmax；RGB round(127.5*(y+1))；PCM round(32767*y)。可见值复制输入。因此missing PCM生成范围是[-32767,32767]；文本只补ASCII，不能暗称任意缺失Unicode已可表示。

exact_reward在真实bytes重新decode、核visible后评分：文本为字节编辑距离，数值为原整数样本归一MSE；joint=mean/2+min/2，是[0,1]的精确Fraction。它是质量，不是NDU。固定C0递归仍由core/objective负责；不得将terminal模块新增一次隐式节点来改变时钟。

现head.pullback正确微分raw/tanh和线性层，不能穿过argmax、round、bytes编辑距离或min。有限固定输入/固定费下，硬终端质量对head参数分片常数，几乎处处路径导数0、切换处不可微。state-dependent C0系数/概率仍可有直接导数，不因此把全部参数的NDU梯度说成0。

## 2. 最小建议：平滑硬moment只生成方向，原硬目标决定接受

保留原确定性部署compose(packet,heads(theta))。训练只增加临时输出扰动层，不修改原head/codec，不把随机部署目标偷换成原目标。

固定输入x，用ObservedPacket定义真正消费的坐标S(x)。mu_theta取head.outputs，不是raws。固定正对角Sigma=diag(sigma_j)，四模态尺度由新协议预先声明，不学习、不按target或结果调整。令
\[
 W=\mu_\theta+\Sigma\epsilon,\qquad\epsilon\sim N(0,I).
\]
数值W送compose前clip到[-1,1]；文本不clip，其他坐标不动。clip是固定后处理，推前分布可有原子。不能截断epsilon或按theta拒绝后仍套Gaussian score；非有限返回记失败，不静默重采样。

所有扰动都实际生成、decode、评分；target只在输出返回后进入reward。可采用固定经验联合分布sum omega_i delta_(x_i,y_i)，不假称它是学到的真实posterior。四模态耦合joint必须整体算，不能拼四个独立reward替代。

平滑目标只是训练辅助目标。它的改善不自动推出无扰动硬目标改善，也没有sigma趋0的梯度收敛或全局最优保证。


## 3. Gaussian score 的有效范围

固定输入、完整目标联合律、费用和正尺度 Sigma，不让它们依赖待微分的 head mean。D 是 clip/argmax/round/serialize/decode 的固定可测映射。对有界可测 F，
\[
J(\mu)=E[F(\mu+\Sigma\epsilon,Y)],\quad
\nabla_\mu J=E[F(\mu+\Sigma\epsilon,Y)\Sigma^{-1}\epsilon]. \tag{1}
\]
证明在 clip 前的 Gaussian 密度上微分：密度导数是密度乘 Sigma^{-1}epsilon，在任意紧 mean 邻域有可积 Gaussian 尾支配，故差商可与积分交换。不微分 codec；clip 后有端点原子不妨碍此证明。sigma、目标律或 mean-dependent 采样律若也变化，须另加导数，本片排除。

F=G 给平滑硬质量均值的 bar；F=exp[-4(G-c)] 给外部指数矩的 bar。一对共同目标积分后的 antithetic 返回给
\[
\widehat J=(F_++F_-)/2,\quad
\widehat{\nabla_\mu J}=(F_+-F_-)\Sigma^{-1}\epsilon/2. \tag{2}
\]
真实声明的 Gaussian law 下分别无偏；不保证每例减方差或小 sigma 稳定。代码只接受显式 epsilon，不生成或认证其分布。实际有限 PRNG/F64 law、非有限失败与全部调用成本须在新协议冻结，不能把有限机器映射声称为处处可微。


原硬 C0 叶是 gross quality G。最小 proposal 图可把每叶换成 E_epsilon[G] 后使用相同 C0 图与费用时间。这是明确的新辅助目标，一般不等于 E[NDU(整棵硬树)]。不能额外插入隐式节点，也不能把 -log(moment)/4 塞进 G 位置改变原目标。有限 Monte Carlo 再经过 -log 或非线性 C0 的 plug-in 梯度通常有偏；代码返回未归一化 quality/moment bars，不宣称真实硬 NDU 的无偏梯度。

## 4. 完整图的链式规则

对终止路径 l，物理概率 P_l，外部矩 Z=sum_l P_l M_l：
\[
DZ=\sum_l P_l DM_l+\sum_l M_l DP_l.
\]
前项是硬评分 Gaussian score 经 head 的 mean 链；后项是 actor/可见 kernel 概率链。若费用本身可微变化，还要加 4E[exp(-4(G-c))Dc]；本片固定路径 tariff 没有该导数。NDU credit 不等于物理概率，不能互换或重复加入 actor score。

固定 C0 adapter blob a22e547197003dd7dc6a15542bac5e87b74502ec；标量核 blob20076b640b1f7aacb68f6b67580d5655d2917573（SHA12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd）：
\[
(1+\rho)y+\kappa y^3=(1-p)v_-+pv_+-A\tanh^2(\sqrt{p(1-p)}(v_+-v_-)).
\]
当前费用在反解后扣，child 已带其后续费用。递归反向保留 leaf credit、H_p、固定系数网络对 first8 boundary 的局部输入导数及完整 child carry。冻结网络不表示状态导数为0。terminal 不替 core 决定费用位置，不执行 C0 备份。

bar 散射回原四个完整输出，未消费坐标为0；原 head.pullback 已乘 numeric tanh 的稳定导数，不能重复乘或除饱和导数。继而 readout 四数组、20条 carry/held-input、一次 initial_pullback、小 stem/fusion。原28项仅资格基础链，不自动资格新21节点 actor/kernel/C0/proposal。


## 5. 固定新费用及真正接受门

按 commit5b07e2de62f91891160e121d37881f0ccebf97fa 的 natural400_bridge_20261226/DESIGN_ZH.md：
static 为15单位；dynamic 为16+18d，d=0,1,2，即16/34/52；price=1/2000。所有模型另付 setup1/1024 与 visible copied samples/2^24。copy-only另走真实四payload输入复制，付 setup+STOP1/256+观察payload字节数/2^24。不能复用旧codec.fee，也不能用旧19/37或3/4/22/40评分比较。

terminal 返回的 external_total_fee 是完整路径累计费用，只用于外部净奖励 G-c；它不是每个 C0 节点再次扣除的 current_fee。初始化/actor/continue/head/readout/codec、setup/copy在递归中的准确时点由固定core/objective承担。caller必须核各路径local fees之和等于此总费，同时保持现有非平移C0的费用位置。terminal不自行选择一个时点，也不把四模态quality叫NDU。

每个Gaussian方向两份真实四payload生成与两份post-generation评分都计实际调用；完整树一次离线枚举最多21节点/观察，不能把枚举成本伪装成一条16/34/52部署路径。root core已计算所有反事实heads；只消费missing坐标不退还full-head成本。proposal、所有拒绝试点、actual候选、独立static和copy、目标评分均另记；不宣称硬件速度优势。

训练分Phase I与已可行Phase II：Phase I只接受用无扰动实际payload重评后满足预声明恢复规则的候选；进入可行域后，每次接受须保持绝对actual CE门并满足actual固定C0改善及任何预先固定逐模态门。完整菜单冻结后才看选择/测试。soft或smoothed CE/NDU只产生方向；没有接受的方向、有限失败与不跨门都不证明无解。不能靠降低固定baseline、增加时钟节点、丢评分成本、事后增加步数证明收益。

## 6. 最小源码边界与执行前缺口

natural400_terminal.py仅是未运行接口候选：
- fees返回确切Fraction费用；copy_actual真实返回四输入payload。
- score_leaf调用原exact_reward；score_tree消费core.emit_all已返回的完整dict，按tuple path和row给gross质量及单目标外部moment，不生成新媒体，不备份C0。
- conditional_actual接受显式完整四模态联合target law权重，必须原先精确归一；不从该例真Y伪造可见posterior。原自然样本的singleton只表示offline评分目标。
- make_proposal_pair只接显式epsilon，numeric仅missing处clip；compose_proposal每次只生成一个sign，必须先保全这一返回再调用另一sign/评分。
- proposal_output_bars给相对head.outputs的两种未归一bar；后续外部CE归一用全root Z，不能逐叶除自己的M。与head.pullback和core generic proposal_pullback相接，目标/费用/概率语义由objective提供。
- retention_view把完整bytes转完整hex、Fraction转十进制分子分母；数组保留为数组，供typed Store.snapshot而非直接Store.event/json。tuple-path字典保留顺序。此转换没有替调用者完成持久化。

本片没有新的sigma/K/候选步长、没有RNG实现、没有实际资源/归档门或首次资格runner；不改变原25/28资格。整合前须固定这些常量及有限新资格，覆盖两真实sign/visible invariance、前置range、targets不影响generation、score方向与可独立验证的有界Gaussian参考、complete C0/actor/kernel/fullcarry链和所有返回先保全。仅有Gaussian noise后的codec不等于真实外部新信息；内部计算创新也不等于query hidden target。

conditional_actual把精确Fraction净奖励/权重转换F64后用normal math.exp/log，保留转换后质量与全部项；这是实际计算值，不是有向实数区间、IEEE误差证明或统计保证。snapshot完全性/实际limits/异常prefix由新执行器闭合。本片既未导入科学模块也未运行AST、codec、模型、RNG或数值资格。
