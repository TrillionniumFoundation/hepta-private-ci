# 已完成 Riccati 图的连续值反向信用：最小生产候选

## 1. 本次补齐的对象与没有补齐的对象

固定生产父为 d6473aee54ef87f1ec191b66015b4e4e5a70b857。候选只增加已完成 EpisodeRiccatiGraphV1 的 continuous_value_pullback；其输入是该对象内部、同一 EpisodeWorkAccount 已付费完成的私有 progress。它不接收可修改的公开 solution/prediction、另一账户或调用方填写的中间值，不重算 Encoder、世界模型或 exp。

目标是在原有限公共事件 DAG 上，对连续实数值函数的固定严格策略分支求一组向外包围的 cotangent。该函数沿用原条件均值后 Riccati flow、原终端 gross−累计费用、原 held P/clock 和原联合 counts。它不是实际 Q24/RNE 程序的参数梯度，也不是 Encoder backward 的实现。没有赋予模型调用、修改 P、更新权重、采用候选或发布权限。

这里的策略是原图 max-lower/strict 分支定义的公共节点策略，并不自动等于某个真实参数化 actor 的执行策略；只有另行证明二者同策略时，才可把该值函数用于该 actor 的评价。原图允许的逐公共节点策略类也不自动由共享神经参数实现。

本次不重新证明已有 actor–critic、一般全模型 adjoint 或统计学习结论；这里只证明新整数包围与私有完成态接合。整体训练链仍缺少真实 Encoder/state-dynamics/model VJP 或 score 接口，见审计正文。

## 2. 精确连续函数及允许的坐标

节点索引严格拓扑向前。终端值为 Y_t=R_t−C_t∈[−4,0]。在选中动作的一行 n：

m_n=Σ_i p_ni V_child(i)，u_n=log E_n，
V_n=F(exp u_n,m_n)，F(E,m)=4Em/[4+(1−E)m]。

条件 p_ni=count_ni/sample_count_n 来自该完成图实际 retained service；所有已列 atom 的 count>0。来源计数不按 ProbabilityQ32 近似，不将 outcome 自动加入 reward，不将已含终端费用的 child 再减一遍 fee。

本微分坐标为各终端净值 Y_t、各行条件概率 p_ni、各行 log 指数 u_n。它们是偏导计算中的独立 ambient 坐标；合法方向仍须满足：

- 每行 Σ_i dp_ni=0，保持非负概率、相同有限支持和公共信息分组。
- 同一个物理模型参数影响多行/终端/clock 时，须按该参数的真实联合 Jacobian 收缩所有相关项，不能把相同模型约束下的坐标当作独立可优化旋钮。
- 终值在 −4 或 0 时只允许域内的切锥方向；u=0 时只允许向 u≥0 的可行方向，u=27/32 的原单段域上界只允许向内方向。保留终值、行 mean 和原 Q38 指数分子供调用者识别这些边界。
- P 是已授权偏好状态，不因本接口存在 logE 敏感度而变成 actor 可以免费修改的目标参数。固定偏好的训练令 dP=0。
- 拓扑、可见历史/披露时序、合法菜单、模型版本和原成本位置必须固定。新出现零概率 atom、reset/first-passage 分支变化、跨 eligibility/deadline 边界均不属于此微分。

若使用 q_i=p_i V_i 的联合质量坐标，则 dm=Σ_i dq_i。若使用独立的 (p_i,V_i) 坐标，则 dm=Σ_i(V_i dp_i+p_i dV_i)。两种坐标不得混加；本输出采用后一种。概率 cotangent 可加同一常数而不改变满足 Σdp=0 的方向导数；本实现保留自然 ambient 值，没有把它当作概率更新算法。

## 3. 严格策略与全图反向链

原图的节点区间为 [max_a L_a,max_a U_a]，原选择为最低 catalog 序号的 max-lower。新接口只在所有正质量、选中策略可达的决策节点满足 L_selected>max_other U_other 时继续。输出同时保留该选中行相对全部其余上界的 Q32 严格间隙；singleton catalog 的 gap=None，并非声称数值间隙为零。没有模型参数 Lipschitz/Jacobian 时，不能把这个值域间隙冒作参数空间半径。否则返回 AmbiguousPolicy，保留已计算前缀、实际收费并吸收账户失败；不把重叠解释成平局、等价或可导的最优点。

在固定有限图、各行连续以及上述严格间隙下，选中的策略在某个连续模型参数邻域保持不变。因此该分支的导数也是该图最优值在该点的导数。无正质量可达的未选分支不需要提供其梯度。若模型变化改变公共状态、支持或菜单，此邻域前件失效。

记 D=4+(1−E)m，a=F_m=16E/D²>0，
b=F_logE=E F_E=4Em(4+m)/D²≤0。
令 λ_root=1，按拓扑正序处理选中行：

- 行均值 cotangent：g_m,n=λ_n a_n。
- 行 log 指数 cotangent：g_u,n=λ_n b_n。
- 条件概率 cotangent：g_p,ni=g_m,n V_child(i)。
- 每条边向 child 累加 λ_child += g_m,n p_ni。

每条概率坐标保留原 canonical atom_index 和 atom_digest；不同 outcome 即使抵达同 child 也不混成一个坐标。共享 child 的所有 incoming 均累加，不因其 primal 只计算一次而只保留一条路径。终端 g_Y,t=λ_t；于是 gross 导数为 λ_t，累计成本导数为 −λ_t。对于符合前件的真实参数方向：

dJ=Σ_t λ_t(dR_t−dC_t)+Σ_n,i g_p,ni dp_ni+Σ_n g_u,n du_n。

这不是局部 reward 加总。原成本只在终端净值出现一次；若一项费用进入多个后继累计成本，参数方向必须在各 C_t 的真实导数中反映它。不能把即时 running cost 未经合法变换搬进本合同。

式中 du=4(d da+a dd) 仅是该行固定服务参数的连续延拓。在原 a=(4−P_L−P_R)/256 下，du=4a dd−d(dP_L+dP_R)/64。实际整数 clock、资源可行性与时刻改变的条件 law 仍不能由该偏导替代。

## 4. primal 区间如何进入导数包围

本接口读原 CountedRiccatiReceiptV1.mean_interval 和 exp_lower_q48/exp_upper_q48。原 child、均值外舍入、Taylor 舍入和尾项已包含在这些包围内；不把 midpoint 当作精确 primal。

设 Q=2^32，S=2^48，E∈[e_l/S,e_h/S]，
x=−m∈[x_l/Q,x_h/Q]，0≤x_l≤x_h≤4Q，
S≤e_l≤e_h<5S/2。定义整数：

d_l=4Q+floor((e_l−S)x_l/S)，
d_h=4Q+ceil((e_h−S)x_h/S)。

则 D∈[d_l/Q,d_h/Q]，且 d_l≥4Q>0。故 a 的 Q32 包围为：

a_l=floor(16 e_l S / d_h²)，
a_h=ceil(16 e_h S / d_l²)。

因为 Q³/S=S，这个算序直接使用 u128，不计算超宽的 D² 原 Q80 分子。E 与 D 相关不妨碍独立盒包围；只会增加宽度。

对 h(x)=x(4−x)，其区间最小值在两端，最大值在包含 2 时取 4，否则取端点最大。用整数 h_min/h_max 包围 x_raw(4Q−x_raw)。由 b=−a h/4 得：

b_l=−ceil(a_h h_max/(4Q²))，
b_h=−floor(a_l h_min/(4Q²))。

再与 [−Q,0] 相交：D²−4Ex(4−x)=[4−(E+1)x]²≥0，故 |F_logE|≤1。相交是数学已知导数范围，不是将候选导数饱和后谎称精确。若区间不合法则 Arithmetic 拒绝。

## 5. 整数传播、范围和失败

一般有符号区间乘法先取四个端点积的 min/max，再对 Q 作 floor/ceil。Rust div_euclid(Q) 是负数的 floor；ceil(z/Q)=−floor(−z/Q)，不使用向零截断冒充向外舍入。正概率因子直接以 count/sample_count 缩放原 Q32 端点，最后才向外取整，不先把概率转 Q32。

所有内部 cotangent 端点限制为 |raw|≤2^48（实数幅值≤65536）；超出直接 Arithmetic，不裁剪或扩大范围。加法最大临时幅度≤2^49，乘法≤2^96，均小于 i128。导数原语中：

- d_h<10Q+1，d_h²<2^74；
- 16 e S<2^102；
- x_raw(4Q−x_raw)≤4Q²=2^66；
- a_h≤ceil((5/2)Q)，与 h 的乘积<2^101。

u128 的 checked_mul/checked_add 与最终有符号范围检查仍保留。所有分母严格正；0 count/非法 total/失配私有引用均拒绝。

每次区间运算包含精确实数结果，按拓扑归纳即得到所有 λ、g_m、g_p、g_u 的包含性。没有声称宽度是全图两 tick；当前 API 原样给出真实传播后的宽度。包围很宽仍是包围，不能擅自取中心值发训练更新。

## 6. 不可误称的梯度与非光滑边界

SharedEncoderDriver 的真实方法只有 encode；F32 输入先 RNE 到 Q24，stem/Head 还有整数运算。新接口没有观察原浮点预量化 tape，也没有真实权重地址/Jacobian，因此不会调用一个伪造的 backward port。

对于固定有限输入、固定参数化输出排序和固定模型 law，原 hard argmax 策略在原生输出保持的区域上不变。actor-only 改权重不自动改变 J；量化单元内更不能将本连续模型的非零 cotangent当作原生参数导数。整数严格分数 gap 本身不保证连续参数邻域远离 RNE、clamp、abs、reset 边界。

在量化阈值、饱和切点、abs 的零点、reset/first-passage 切点或状态合并变化处，需要真实模型专用的单侧/广义导数或有限候选验证；本接口没有该信息，故没有提供对应参数梯度。调用方必须拒绝将未知 VJP 宣称为完整 NDU 梯度。不是把上述切点静默赋零或使用 straight-through。

## 7. 同账户与 retained prefix

新增方法只挂在 EpisodeRiccatiGraphV1，复用其私有 counter。启动和索引/分配前收费；每个选中行导数与分支输出分配前再收费；逐节点和结束沿原绝对 deadline/cancel 检查。结构收费与真实支付的 utility fee、物理 clock 继续分账。

最坏新增结构收费为
1+1024+256×4096+128×4096+1024×4096+512×16384
=14,156,801，未提高任何原 episode 上限。账户不足时保留原 primal 与已付前缀并拒绝；不得借新账户继续同图。已有大图接近 200m，不能据原求值成功声称新 backward 也能在原预算内成功。

RiccatiGraphCreditProgressV1 私有、非 Clone，完整结果仅在 completed=true 且无 first_error 时有效。原 graph progress、model、P、owner 均不修改。错误返回保存已完成 nodes/rows/branch 前缀；unwind guard 吸收同账户。重复调用同一已开始 progress 仅返回 ReusedAttempt，不再计算、也不退款。返回的可读数值只是报告，不是参数采用许可。completed 只表示这次数学计算完成；若其他 scope 此后吸收账户失败，已经返回的数值仍保留，但不能据它继续新的工作准入或采用。

## 8. 冻结的回归范围

候选共七个新 sibling tests，均未编译或执行：

1. E=1,m=−2 的精确导数及负半 tick 向外舍入/范围拒绝。
2. E=9/8,m=−1 的独立分数 128/121、−96/121 包围；该有理 E 仅测试数学原语。
3. 原真实 five_menu fixture 的完整菜单、3:1 counts、端点终值、净成本符号和同账户收费。
4. 两条不同概率路径汇入同 child，终值 cotangent 累加回 1。
5. 正质量根动作相等时明确 ambiguity、保留 prefix 和原 primal。
6. 未完成图/取消账户拒绝；可修改 detached solution 不成为输入能力。
7. 原 P=0,d=1 的实际 exp40 receipt 接合，利用 1<exp(1/16)<16/15 独立得到 960/961<F_m<1。

这些是将已有全局数学接到实际生产类型的有限回归；不证明自然模型梯度准确、总体 law 已识别、采样误差受控、硬件收益或基础模型训练完成。
