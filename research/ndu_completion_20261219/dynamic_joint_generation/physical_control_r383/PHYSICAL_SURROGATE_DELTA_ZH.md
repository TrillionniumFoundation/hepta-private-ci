# 物理控制与surrogate误差：本轮delta接口审阅

状态：SOURCE_ONLY。旧D8/D9为既有基础，不重复包装；0新模型/Torch/H/isqrt/训练/provider执行，不改四RHS菜单或原joint源码。

## 1. 真正未闭合的语义接口

旧稿0ad19b60d2c1107b3c053a0a9df7ed5829426258已完整证明D8随机动作替代（含条件外生噪声）和D9同情景exposure凹性。本轮全文重读。新问题是u如何实际改变cell/state/decoder/cost，并取得全region误差证书。

若u只改评分权重而不改输出，它只是改目标。已生成得分(0.9,0.1)，固定等权为0.5；改成(1,0)得0.9但输出未变，不能称训练改善。用户偏好与效用权重必须固定。

## 2. 原源证据

- nested_control_cover.py（18ab2bf2fefccc45a62a3741d81fd7c322392e6c，8591 B）只消费外部band、inner_value_gap、modulus、control_id；selected_records保留x，没有物理u、plant实现或误差证书。返回值也明确外部前件与机器/共享NN/整策略范围未建立。条件汇总器本身没有因此变成错误，但消费端不可把这些声明当作已证明。
- composite_training.joint_probabilities中allocation乘rates，仅改变mask概率。CompositeState.child只消费mask，没有x或u。fixed_policy_value按choice是否FixedMask决定gate_evaluated。
- composite_refinement.prepare按每模态固定advance_one()/decode()构造prefix，terminal_value为固定均值；无physical u。ordinal构造任务不能被重命名为自然joint数据。
- context_stream.py（7c8b77c7327e9d8fc296a2a195f0ca90265b6daf，12478 B）的advance_one()无控制实参，decode()读缓存state；reset_fast_preserving_context是显式重置，不是自动first-passage事件。原admission固定dt profile，不能同一generation下偷偷改config。
- pinned HCSN stem（36f6c71d0b01cfab16bb28f2d6e22041587444cd，13012 B）中dt依sigmoid，系数含exp/expm1、where/clamp和near分支。所谓affine是固定coefficients对旧(b,ready)的映射，不是对u或深层decoder仿射。one_step_from_preact明确局部差分不是总序列导数。该profile是input-conditioned phase-type renewal，并非Brownian QVI/live RK4。
- composite_live确有tick_fixed，不能误报确定动作执行缺失。joint_runner仍固定ALLOCATION=(1/2,1/2)、共享JointGate和原live路径，未消费本轮chosen_control_id或u。tick_fixed“无gate”适用于预给定baseline；shared actor计算后产出FixedMask时，真实选择工作必须另保留/计费，不能按动作类型免除。

这些源码已全文读取；未发现原源已解决物理u或全域surrogate误差。r361负责actor/live实现后继，本件限定物理合同及其误差转移。

## 3. 最小物理合同

新接口必须同时绑定以下对象，不能只有一个control_id：
1. 完整初态/encoder和fast state、模型/decoder参数代与source pin、固定continuation、固定评分偏好及同单位成本。
2. 明确control_semantics。原x为MASK_LOTTERY_ALLOCATION；PHYSICAL_CONTROL u必须通过冻结的plant port进入状态/输出/成本。METRIC_WEIGHT_REDEFINITION不接受为物理改善。
3. 固定同一外生情景空间Omega、事件ID和P；全部u共用相同情景/耦合。不能以各自独立抽样或未知边际拼成joint law。
4. 非空可行trust region U，含物理/质量/预算约束，明确当前点和候选点都在U。控制超出U时本证书失效。
5. 真正的净payoff Y_true(u,omega)，其效用偏好固定，随机费用同事件。surrogate为X(omega)u-c(omega)。可在双方F之后减去同一确定凸且连续C(u)，但此时Y内不重复包括C；若改用cash-equivariance将C放入两边payoff，也须绑定唯一放置。双方共同费用不产生误差，费用差须进入总误差。
6. 全部u、完整比较线段处共同payoff盒[ell,h]，跨度D且beta D<=1；共同clock/delta/r/H和相关逆域H'>=m>0。改变内部duration不能悄悄改变NDU clock却仍使用本合同。
7. 全region误差证书，含来源、范围与事件分支覆盖；不是只在若干anchor观测误差。
8. FW的Gamma严格包围同一U的gap；LMO/提议满足全约束，不能把simplex顶点默认视为可行。
9. 全部value band单位为经过H的Q；若保存的是RHS带必须另按共同逆转换。所有证书只给此region范围，不能称全控制域最优。

这是一份待消费接口合同，字段相等不证明其外部数学前件。原源码没有实际plant port和完整误差证书，因此状态应保持WAIT_PHYSICAL_CONTROL_AND_UNIFORM_ERROR，不得虚设epsilon=0。

## 4. 均匀误差转移

若sup_{u∈U,omega}|Y_true-Y_lin|<=epsilon，且完整线段在上述共同单调盒内，D2的1-Lipschitz性给
|F_true-F_lin|<=epsilon，
|Q_true-Q_lin|<=epsilon/m。
若surrogate候选的FW gap上界为Gamma，真实region regret<= (Gamma+2epsilon)/m。两次epsilon分别对应真实region最优点与候选点，不能漏掉其一。

如用完整外层gate/x cover，须把整个cover标为同一surrogate目标，再在覆盖的整个domain取得统一e_Q，才能把全局带[L,U]扩为[L-e_Q,U+e_Q]。若误差仅在局部U成立，则upper仅对该region，不是全物理控制域。不要把surrogate band与真实inner gap混装而不改target binding；也不要在多层接合中把同一model误差重复记账或漏账。

## 5. reset/分支例外的统一概率界

允许对每个u有不同坏事件集合B_u，但必须有全U统一P(B_u)<=p。好事件上|Delta|<=epsilon，坏事件上|Delta|<=D，其中0<=epsilon<=D、0<=p<=1。原源观测到的reset频率、有限样本切换率或单点Taylor残差都不能直接充当这个全域p。

在共同盒任意比较线段上，方向导数密度满足
0<=d_s<=K=1+beta D，且E_P d_s=1。
故
|F_true-F_lin|<=∫ E[d_s |Delta|] ds
<=epsilon+(D-epsilon)min(1,Kp) = e_F。
推荐这一界；它在p=0时回到epsilon，在Kp>=1时为D。

保留原粗界：
e_F_old=min(D,K[(1-p)epsilon+pD])。
因为E[d_s 1_B]<=min(1,Kp)，新界不大于旧界。若Kp<1，新式与未截断旧式差为(K-1)epsilon>=0；若Kp>=1，两式都可由D截断。归一与非负密度必须在全共同盒成立，不能仅查两个端点的q。

令e_Q=e_F/m，则真实region regret<=Gamma/m+2e_Q。若随机费用、clock或H另有误差，应按对应合同加到正确单位，不能放进未说明的p。

## 6. 严格真实改善门与分支范围

同一真实目标下，两个surrogate Q带为[L0,U0]、[L1,U1]，相应转移误差为e0,e1。只有
L1-U0>e0+e1
才严格证明Q_true(u1)>Q_true(u0)。相等不证明严格改善。固定偏好反例在诚实误差下不能通过此门。

当前HCSN的where/clamp/near分支和显式reset，应分别选择：
- 在整个trust region证明分支不切换，并取得完整序列/decoder/费用的统一余项界；
- 分事件区域给严谨界，并对跨分支情景给上述uniform p；
- 显式包围跳跃误差，不假设不存在跳跃。
未建立自动first-passage过程，就不把理论坏事件集合写成已实现事件。

## 7. 可检验的闭合条件

该接口只有在以下结果都真实取得后才能被消费：物理u进入冻结plant且目标偏好不变；同场景完整输入与输出/成本留存；整个U及分支的误差证明；同target的严格surrogate带和Gamma；完整可行候选与真实选择工作；必要的实际live执行和原参数/state身份核验。若任一缺失，保留未闭合项，不用D8/D9或解析benchmark替代。

本件不实现新的plant、不设置后台任务、不运行实验，也不把当前构造数据、statewise oracle或局部region证明冒充全模态模型目标已经闭合。

