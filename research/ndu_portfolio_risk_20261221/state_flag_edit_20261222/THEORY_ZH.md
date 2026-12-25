# 现有状态标志的精确参数子空间：隔离 post-T 决策

状态：SOURCE ONLY。适用对象为当前320叶文本/图像有限机制的96维共享线性控制器。本文直接审阅固定源码，给出可实现的两标量权重提案、效用导数及后续接受条件；尚未修改checkpoint或执行新forward/训练。

## S1．实际特征和参数

源码JointLowCost.features把16维h、10维token one-hot、64维image组成90维context，再拼接used_T、used_I、剩余预算比例、selected probability、最大概率及前两名差。下表为零起点索引。

|坐标|含义|根x0|post-T xt|post-I xi|
|---|---|---:|---:|---:|
|0–89|连续context与公开token|真实值|真实值|真实值|
|90|used_T|0|1|0|
|91|used_I|0|0|1|
|92|剩余预算/BUDGET|profile确定|profile确定|profile确定|
|93–95|已选token概率、最大值、差值|真实值|真实值|真实值|

动作列按STOP=0、T=1、I=2。三个菜单分别是(STOP,T,I)、(STOP,I)、(STOP,T)。alpha形状96×3，beta形状3；mean/scale是固定buffer，源码要求每个scale≥10^-3。当前提案冻结生成器、mean/scale、物理核、所有费用和除指定元素外的控制器参数。

固定源码：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ac44fd12100a901c222a275d0f022834099e916/research/ndu_completion_20261219/joint_low_cost_training_20261221/model.py)，SHA256 a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891。路径和内容已与远端固定提交逐字核同。

## S2．两标量编辑与精确隔离

I列的logit为 ℓ_I(x)=Σ_j α_{j,I}(x_j−m_j)/s_j+β_I。对任意有限实数c，设置

\[
\Delta\alpha_{90,I}=c\,s_{90},\qquad
\Delta\beta_I=c\,m_{90},
\]
其他元素保持。直接代入可得

\[
\Delta\ell_I(x)
=c s_{90}(x_{90}-m_{90})/s_{90}+c m_{90}
=c\,\mathrm{used}_T.
\]

根和post-I的所有logit因而不变；post-T只把I的logit增加c。对应两动作概率满足

\[
\rho_c(h)=\sigma(\eta_h+c),\qquad
\eta_h=\ell_I(h)-\ell_{\rm STOP}(h).
\]

这个等式对任意输入、token、image及confidence成立，不依赖有限guard矩阵的秩。它给已有参数空间中一个明确方向，不需要增加特征、head或推理时矩阵维度。两参数写入、搜索、验证及保存费用仍另计；推理路线概率变化会改变原已收费的路径分布。

同理，用坐标91并改T列可给post-I一个独立常数偏移，根和post-T仍隔离。固定根law下，仿射目标中两个互斥子树的贡献可相加；指数风险CE经外层−log一般仍耦合。

## S3．隔离的是决策阶段，不是该阶段每个输入

c对所有post-T上下文相同，因此不能实现任意的h→ΔQ(h)。正、负I优势都会受影响。精确隔离上游只保住先前逐末端证明的一部分前提，不能直接声称全局改善。

若原两动作净收益在h处为R_S(h)、R_I(h)，则逐状态提升需要ρ_c(h)−ρ_0(h)与R_I(h)−R_S(h)同号。相同c无法同时满足正负优势混合。既有保存数据中两种符号都实际出现，故这里仍须优化并验证完整原目标；不能只用correct-token正优势子集来选择c。

固定局部Q及critic时，仿射局部目标导数是
Σ_h w_h ρ_c(h)(1−ρ_c(h))[Q_I(h)−Q_S(h)]。
它只是该固定局部目标；跨输入任意critic的加权平均不自动等于原平均风险效用。

## S4．原全树风险目标的精确一维表达

指定model.objective本身计算期望质量减费用；本节使用既有torch_objective.conditional_utility中明确的指数风险profile，不改其质量、费用或叶law。β=5是既有shared-credit训练的风险值；一般β>0的推导如下。

对固定输入i及固定评估target/label，完整post-T历史h=(k,j)包含初始token k与T后token j。其到达概率w_i,k,j=p0_i(k)π0_i(T|k)pT_i(j|k)不变。给定这些信息，当前image_ti由冻结MLP和sigmoid确定，I后没有额外物理抽样。定义A_ih=exp(−βR_T,ih)、B_ih=exp(−βR_TI,ih)；100个历史各给两叶，K_i完整含根STOP的10叶、I的10叶和IT的100叶，合计320叶而不重复。则

\[
M_i(c)=K_i+\sum_h w_{ih}
[(1-\rho_c(h))A_{ih}+\rho_c(h)B_{ih}],
\qquad C_i(c)=-\log M_i(c)/\beta.
\]

所以

\[
M_i'(c)=\sum_h w_{ih}\rho_c(h)(1-\rho_c(h))(B_{ih}-A_{ih}),
\qquad C_i'(c)=-M_i'(c)/(\beta M_i(c)).
\]

这里wrong-token按post-T最终j≠label定义；此时T/TI质量均为0，净回报差仍是−4928×5×10^-6=−0.02464。初始k错误但IT后修正正确的叶也完整留在K_i，不将它误归零。若未来省略j或把I改为随机图像/结算，应改用A=E[exp(−βR_S)|i,h,S]、B=E[exp(−βR_I)|i,h,I]，不能以exp作用于条件平均回报替代。固定输入权重d_i的训练目标就是Σ_i d_i C_i(c)，导数逐项相加。若β=0，使用原期望净回报的极限表达；不把其他NDU driver偷换为本指数风险profile。

若每个正质量w_ih对应B_ih≥A_ih，则每个C_i随c非增；在预定有限区间[c_min,c_max]内，c_min是该子空间的最优解。混合符号时一般不能推出凹性、唯一极值或闭式最优c；需声明搜索范围和实际算法，并保存所有候选。有限格点最优只指该格点。

全树系数可从一次固定body展开取得并复用，因为只编辑控制器。缓存仍绑定原参数、输入、费用和dtype身份。形成这些系数的完整生成工作、候选计算和最终真实参数验收均须计费，不把缓存变成免费数据。

## S5．实数恒等式与F64执行分别验收

实际写入以F64表示alpha/beta/mean/scale，新增乘法、参数加法和dot累加存在舍入。代数上的两个补偿项不保证F64根logit逐位不变；小概率变化也可能跨越q52格点。所有scale正且有限只排除除零，不能消除舍入或更新溢出。

本节光滑导数属于理想P目标。q52必须绑定具体数值节点、公共prefix分组、CDF归一和cell规则；固定节点的q在不跨cell边界时可保持不变、跨界则跳变，不能把P导数称作q导数。不能将叶级独立重算再归一化或任意batch形状程序，冒称同一个共享prefix参考law。

候选至少保存原/新两个元素的字节、c、乘加残差、所有根与post-I logit/概率差、原完整P目标，以及冻结数值节点与原转换规则下的完整q叶law及目标。必须使用真实编辑后actor重新验收；仅将缓存η加c所得结果是提案计算，不能代替参数执行。

若实际推理采用exported的raw weight/bias，还须验收alpha/scale及beta−mean@weight转换后的执行路径，不能从standard参数的结果推定其逐位等价。

c=0应直接保持原参数字节，作为固定基线。任一非有限值、预算/菜单变化、模型版本变化或实际接受条件失败，都保留旧部署字节并保存该候选。不能为通过结果而修改原量化、费用或评分规则。

若另外实现显式used_T门控残差，其浮点执行和参数化已经改变，应单列新实现合同；不能把它当原两元素编辑的逐位等价实现。

## S6．与训练、H=3及HIA的关系

该构造是当前共享actor中的可辨识子空间：只需搜索一个参数，就能避免实数模型中同步改变根路由的混杂。它仍不能表达输入条件相反的post-T修正。增加used_T×context交互或状态专属head会改变模型容量，后续必须与同容量对照比较。

本profile的两次修正菜单是既定有限任务。H=3可完成Bellman解决的是更丰富的公开历史决策类；两者的H、动作、费用和目标须分别绑定。对模型本体和形成参数训练，还须使用固定政策的完整物理score/pathwise梯度及最优包络条件。

HIA可承接完成标志和合法菜单的离散结构。实际F64权重编辑、稳定exp/log、完整q转换和全树风险验收仍须真实数值能力及原生资格。当前没有采用、部署收益、比BP省时或新checkpoint质量结论。

来源另含[条件策略更新和误差界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d2f9628c4b80cb641e54a01ee76cb70b93fe40/research/ndu_portfolio_risk_20261221/conditional_policy_step_20261222/CONDITIONAL_POLICY_STEP_ZH.md)。本稿推导独立写出，0新科学执行。

