# 共同历史策略对既有 15-z 外放松的映射

状态：根代理已完整复核本证明，并对照原 original_joint.matrix 和区间构造器接受下述条件范围扩展。没有新的 LP、DP、PMF、模型或策略执行；此前冻结数值结果中的 Markov 范围文本保持不变。

## 1. 精确命题

固定此前同一对有限源模型：396 个 state+exact-fee 节点、437 条正概率控制边、两套固定终端条件奖励核。允许策略使用全部合法规范观测历史和 与环境随机过程独立、且 law 独立的内部随机性，而不局限于只看当前节点。

在下述合同内，每个这样的共同历史策略都产生满足既有401个流/分量等式、15个z变量对应的30个上下界/非负约束和质量行的 (x,z)。若该策略满足原两law三预算、其primary最优eta=1，且tau不超过两law相对增益最小值，则 (x,z,tau) 也满足相应secondary eta分支的外放松。结合原primary全eta筛选，同一原矩阵的有效上界/不可行性证书约束该更大的策略类。证明不需要重新运行优化。

扩展的是所约束的策略类，不是观测、源概率、奖励、预算或真实物理系统。

## 2. 观测与源模型合同

### 2.1 可用信息

固定 public；至当前时刻的规范 state、精确累计 fee、合法行动及其完成观测/失败；同一固定或与环境随机过程独立的初始内部状态/随机性。内部记忆、recurrent hidden state、对两个候选 law 的后验推断，以及仅以此历史作输入的自适应参数更新，都可以是这种策略的实现。

这里的完整规范历史是 public 与增广节点/行动序列；完成观测/失败仅限由这些规范转移编码的内容，不包含一个聚合边背后的额外事件标签。

不允许访问被实现 law 的身份或其 evaluator-only posterior/label。策略可以预先知道两套候选模型，同时计算两个候选 posterior；以观测历史推断哪套更可能，仍是同一个历史函数，不等于由真实 law oracle 指明应该选哪个 posterior。

没有引入 Owner 原始 content、额外文件、外部时钟/CPU receipt 信号、跨 episode 已揭示标签或新的传感信息。原 NumpyPolicy 接受 public/state；风险159虽然有显式 posterior 参数，实际源固定传入 learned posterior，对两 law 共用。joint_task.evaluate_terminal 才接收最终 label。

### 2.2 固定受控模型

两 law 的转移核 T_l(u,a,v) 只依赖该源图节点及行动；终端奖励核 K_l(dr|v,a) 是原保存的每节点终端分布：STOP 得 −fee，SUBMIT 得 ±1−fee，概率按该 law 在节点的 positive 表。这是原有限模型的执行/评价语义。

对历史策略应用旧终端系数，必须保持这个条件：给定当前规范节点/行动后，终端条件奖励核仍是原 K_l。不能只凭一个按 state 聚合的经验均值表，对额外观测或未知真实物理世界推断条件独立性。本命题不声称验证了真实市场中的这种假设。

joint_task.Oracle 的 belief/future_mass 使用固定 public 驱动和 state 中已完成观测的 tick/符号；Owner 不把 teacher belief/Q 放入 state。原 graph_source.primary_nodes/secondary_nodes/terminal_atoms 则把各自固定转移与终端表明确组成评价模型。两处角色不能混为“policy 得到当前真实 law 的后验”。

扩大策略时不能同时改动 observation decoder、T_l、K_l 或 fee/call 语义。若 encoder/decoder 修改获得了规范二值观测以外的新信息，应另建合同。

### 2.3 结构事实

源记录已核：两 law 相同正支持；ρ_root=1、ρ_v>0；除五条边外均有 ρ_v T0(u,a,v)=ρ_u T1(u,a,v)。

五条例外为 (72,1,167)、(84,1,202)、(96,1,238)、(109,1,272)、(123,1,312)。其 parent 位于 tick5，child 位于 tick6，T0=T1=1，g_e=ρ_child−ρ_parent>0。五个 child 互异，child 只允许 STOP/SUBMIT0/SUBMIT1，无后续控制转移。任一路径至多经过其中一条边。

节点的 state+fee 观察身份无别名，是原保存 precheck 的事实。历史策略可以记住“刚才是否通过某一例外边”，不需要识别被实现的 law。

## 3. 路径似然比引理

令 h 是在节点 v 选择本次行动之前的规范历史。对同一合法正概率 h，共同策略 π 的动作因子完全相同，故

q1(h)/q0(h)=∏(沿历史控制边 T1/T0)。

行动依赖整段历史不会破坏消去：每个因子是同一已给定 h 前缀上的 π(a|前缀)。与环境随机过程独立的内部随机种子也可先加入共同初始空间，再边缘化；给定完整规范路径，环境的似然比与种子无关。这里要求同一观察历史对应同一策略机制，不要求同一当前节点对应同一动作分布。

没有经过缺陷边时，乘积望远镜为 ρ_v。若 h 经过唯一缺陷边 e=(u,a_e,v)，该边已经是最后一个控制转移，T0=T1=1，因此比率为 ρ_u=ρ_v−g_e。

令 B_e 为通过该坏入边到达 child v 的历史集合。则对缺陷 child：

q1(h)=q0(h)[ρ_v−g_e·1_{h∈B_e}]。

对其他节点，q1(h)=ρ_v q0(h)。这些等式没有说两 law 历史分布相等；ρ 一般不等于 1。

## 4. 聚合动作占用与 15 个 z

定义 primary 行动占用

x_{v,a}=∑_{h结束于v}q0(h)π(a|h)。

对缺陷 child v_e 及其三个终端行动 a∈{0,4,5}，定义

z_{e,a}=∑_{h∈B_e}q0(h)π(a|h)。

这正好需要 5×3=15 个非负 z。定义不要求 terminal 策略在不同到达历史上相同。

将路径引理乘 π(a|h) 后求和，实际 secondary 行动占用是

y_{v,a}=ρ_v x_{v,a}                    （非缺陷 child），
y_{v_e,a}=ρ_{v_e}x_{v_e,a}−g_e z_{e,a} （缺陷 child）。

这与 original_joint.matrix 的原 lift 系数一致：secondary 的 x 系数乘 ρ，z 系数乘 −g。没有把历史策略替换成只依赖节点的 π。

### 4.1 原 primary 流等式

由固定的受控 Markov 转移核，对任意历史策略都可在相同当前节点/行动处汇总：

∑_a x_{v,a}=1_{v=root}+∑_{u,a}T0(u,a,v)x_{u,a}。

源是按 tick 严格增加的有限 DAG，不存在回流或多次访问同一节点。这是原 396 行 primary_flow；不需要 π(a|h) 在末节点相同时相等。

### 4.2 五个终端分量等式与三十个不等式

令 e=(u,a_e,v)。在 primary 下，所有经 e 到达 v 的历史概率和为 x_{u,a_e}T0(e)=x_{u,a_e}。v 是 tick6，必须从三个合法终端动作中选择且只能选择一次。因此

∑_{a∈{0,4,5}}z_{e,a}=x_{u,a_e}。

这就是原五行 terminal_component_mass_v：parent action 的 x 系数为 −1，三个 z 系数各 +1，右端为零。无需假定终端行动与入边类别独立。

每一 z 求和集合是相应 x 的子集，故 0≤z_{e,a}≤x_{v,a}。实际 secondary 行动占用必非负，故 g_e z_{e,a}−ρ_v x_{v,a}≤0。这正是原 z_below_x 和 secondary_nonnegative 两类各15行。实际 y 还自然满足 secondary 流守恒；旧外放松不显式添加这些行，不影响上述条件的必要性。

关键是原上界矩阵没有加 z_{e,a}=x_{u,a_e}π(a|v) 这一 Markov 因式分解约束。若加入该等式，本文对记忆策略的扩展将不成立；原矩阵实际只使用上述线性必要条件。

### 4.3 质量行的历史策略证明

一次 episode 在 tick0,…,6 至多各作一次行动，最后的终端行动也计一 call。因此

∑_{v,a}x_{v,a}=E0[calls]≤7。

五个 parent 均为 tick5 且互异，故“在 parent u 选择 a_e”这五个事件互斥，连同提前终止也有

∑_{e,a}z_{e,a}=∑_e x_{u_e,a_e}≤1。

相加得到原 proved_nonnegative_mass_at_most8 行。它对全部1453个 x 与15个 z 的系数均为1，对自由τ的系数为0，右端8。由该行修复对偶残差时加 r 到所有非负列、RHS加8r的旧证明可原样用于历史策略。

本文只讨论 original_joint.matrix(..., tightened=False) 的 U11 上界外放松及由它构造的 VaR 区间上界。用于恢复某个 Markov 策略的 L11/tightened=True、2D/40D/12D 收紧和策略构造不是本范围扩展的依据，也不在此声称对所有历史策略成立。

## 5. 奖励、风险、调用及原 eta 覆盖

给定第2.2节的固定终端条件核，设 u0=x、u1=y。每个 law 的终端奖励分布可写为

P_l(R=r)=∑_{(v,a)终端}u_{l,v,a} K_l(r|v,a)。

即使终端动作依赖到达历史，该式仍成立，因为条件奖励核在给定 v,a 后没有未建模的历史依赖。有限期限和强制终端合法性保证每个 law 的终端总质量为1。

因此 mean、每个损失原子的质量、固定 eta 的 hinge、严格/弱尾质量和平均 calls，都是相应 u 的线性函数。calls 的线性式是所有行动占用之和，包括最后的终端行动；没有把某一路径记忆所消耗的实际 CPU 时间计成原 logical call。改变物理计价需新模型。

在 alpha=.95 下，

H_l(eta)=eta+20 E_l[(L−eta)_+]，CVaR_l=min_eta H_l(eta)。

由于终端总质量为1，eta 常数可以且只能一次地写进逐终端条件量 phi_{l,v,a}(eta)=eta+20∑_r K_l(r|v,a)(−r−eta)_+。对原固定区间 I，C_I=∑u_{1,v,a} min_{eta∈I}phi_{1,v,a}(eta)。只要该策略有一个 CVaR 最优 eta 位于 I，即 C_I≤CVaR_1。它是原 secondary risk/gain 向外放松的方向，不是风险估计或更改指标。

在区间 I=[a,b] 中，VaR 最优条件 P_1(L>eta)≤1/20、P_1(L≥eta)≥1/20 继续蕴含

P_1(L>b)≤1/20，P_1(L≥a)≥1/20。

严格/弱符号保持原原子等号语义。历史控制只改变这些原子权重，不增加新的 fee/reward 支撑。因而旧两区间的四个尾部约束及局部条件 hinge 下界对适用的历史策略仍是必要条件。

原目标不变：J_l=mean_l−CVaR_l/4−calls_l/100，tau 不超过相对各 law 原 root-SUBMIT0 基线的两项 J 增益。

### 5.1 单 law primary 筛选没有隐含的 Markov 限制

对任一历史策略，primary x 满足原 DAG occupancy 流，且由 x 和终端核恢复相同的奖励分布及 calls。因此原单 law 线性固定 eta 上界也约束历史策略。等价地，可用节点条件动作概率 x_{v,a}/∑_b x_{v,b} 在该单 law 还原相同 occupancy；这是证明单 law 上界范围的构造，不在两 law 上同时换策略。

继承的原全 eta 筛选排除了所有能给出正共同增益、但 primary 最优 eta 不为1的情况。本文没有重跑该筛选，也没有从两 law 分别 Markov 化得到一个虚假的共同策略。

### 5.2 既有上界的条件推论

令 tau 是任一满足原两 law 三预算的共同历史策略的最小相对增益。若 tau≤0，则已被非负上界覆盖。若 tau>0，继承的 primary 筛选要求 primary 使用 eta=1 的有效最优支撑点。secondary 的最优 eta 可取原有限支撑中的一点，旧192点覆盖将它分为低184点、中心1点、高7点。

- 低区间：本文映射产生满足旧低区间矩阵的非负 x,z 与自由 tau，违反已保存严格 Farkas 反证，因此这一情况不可能。
- eta=1：映射属于 U11 外放松，旧有效中心上界给 tau≤U11。
- 高区间：映射属于旧高区间矩阵，已保存负上界与 tau>0 矛盾。

故在本合同内，0≤sup_pi tau(pi)≤U11。下界0来自原共同 root-SUBMIT0；U11 的精确 Q64 外包围为 [305462,305463]/2^64，约1.655913901558302e−14。严格正上端保留；不把它改写成等于零的定理。中心对偶、primary筛选、原支撑覆盖及 baseline 可行性仍是此前已绑定的继承证据，而非本说明重新计算的结果。

## 6. 能得出的结论与不能扩大之处

此映射说明，在固定源对、同一规范信息、三预算和固定 reward/call 语义下，增加记忆、用 recurrent state 保存入边、或让 Agent 仅根据同一规范历史更新权重，并不能逃出这个外放松的上界。它不要求策略由159参数实现，不依赖有限参数个数，也不要求真实运行一次这样的记忆策略。

这个结论不是“两个 law 不可分辨”的定理。432个零残差是 rho 加权恒等式，不是 T0=T1。已保存 tick2 的 (parent=1, action=1, child=3) 给出相异控制概率；其事件概率差远大于五个终端残差 D。不能把 D 当成全轨迹 total variation 上界。允许从历史推断 law，仍可受到相同 source-bound robust objective 的预算/效用限制。

该上界也没有断言某个单 law 不能改善、模型质量普遍不可提高，或任意更改任务后仍不可改善。改变两 law 的共同目标/预算、提供新的合法 context 或观察通道、改变decoder所获得的信息、不同物理执行成本或终端奖励定义，都需要新合同和新证据。单纯证明旧有限模型条件下的策略类扩展，不批准获取这些新信息或修改部署。

这里没有证明每一个外放松点都可由共同历史策略实现，也没有将旧 LP oracle 策略冒称 native actor。没有提供新的 encoder、RNG、episode gate、atomic publication 或原生物理成本资格。L11恢复策略的来源、数值proposal与任何失败均保持原档案。

本文件为事后纯证明；根代理已复核完整观测合同、似然比与x/z占用映射，并接受对上述共同历史策略的条件扩展。既有 frozen RESULT/protocol 中原先 Markov 范围文本不回写。

## 7. 原证据与源码绑定

下面均为既有保存来源的身份；本文件没有运行它们。

| 来源 | SHA256 | 用途 |
| --- | --- | --- |
| var_tail_interval_v1/reference/original_joint.py | 0628ebc599ef5a66915e84ee6ff7edc0807e98d7f4913da6f75d7ae182b22a2d | load_inputs 绑定437边、两套terminal表、五缺陷；matrix定义401eq/39ub及15z |
| var_tail_interval_v1/reference/original_legacy_probability.py | 3cfd20f6e31ba7ec4f6c59f91e0f9f5eaa291ce0033e614492309ab633d7f76b | 两有限转移源、terminal_atoms及单law指标 |
| continuation159_v1/reference/joint_task.py | 51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5 | state/history、Owner输入及Oracle/terminal label边界 |
| continuation159_v1/reference/risk_graph.py | 0e0fb02c2a300b6e661f01e42efd78ce8ec0f85b4f1b521d7c1e280f66aa4c4a | exact-fee增广、原终端评价语义 |
| continuation159_v1/SOURCE.py | 607879b1b3c74f3adf66a20908040267b065f87f0269a2b1061be68183a47d83 | 两law同用learned posterior的实际159比较输入 |
| var_tail_interval_v1/input/POTENTIAL_Q1.private.zip | 1f1047404d620443fcb48187a2b91805dfbc7738c6092e2c426aaded19ff8f4a | 原graph/weighted-potential诊断；成员RESULT的SHA为850a5f7ed41b4406a67891c965b33e55e0d00c9128689e7dbf3ab0bacdca64bb |
| var_tail_interval_v1/TAIL_INTERVAL_BUILDERS.py | 1a41efa3c24334093446a2d7f65e96230afd73555e392f84bdf424a2591fad9d | 两区间四尾约束及条件hinge外放松 |
| var_tail_interval_v1/PROOF_AND_COST.zh.md | 667f3c364af3c62c0430e08ab4cccd80d377616e0f8f28230a3fed626991b6f4 | 原风险区间证明与预算 |
| var_tail_farkas_run_v2/results_q1/RESULT.json | 883f7e78a3b10650df6490f632e494a081dcdec70a7a42fd7c61d9011c4afe90 | 实际低分支反证、完整after gate与新上界 |
| var_tail_farkas_run_v2/RESULTS.zh.md | a41c6635e9efb7675b1e3feb2a86fb1f1a496bccf9990e029bd58d3105fe74db | 原数值结果与继承边界，不被本证明覆盖或改写 |
| law_observation_scope_v1/OBSERVATION_SCOPE.zh.md | ed7daaaf5119fe606d9e62c625cbb45c4bc46a347bfae9a90c6d017267b2bd19 | 先前观测接口审查与tick2反例说明 |

这些项目相对路径均位于本任务 ROG 目录。原始 raw excerpt 包另已固定，SHA256 f02c0eac83cc767051ae45856bd34f5e1732a511bcb0a5588a47158f1e9a3a95。此处只继承其保存数值，不重新计算边或PMF。

## 8. 本次成本与复核状态

新增科学调用数全为0：没有LP、DP、PMF、head/encoder、native、BP、world生成或策略重评。工作为源码只读与数学证明撰写；保存文件的字节/hash不计为模型实验。原始结果和原scope仍保持冻结。

该扩展依赖的两个必要条件：一是完整规范历史必须限制为同一源图可表达的信息；二是原终端K_l必须在给定规范节点/行动后对完整历史仍适用。满足这两个合同，x/z映射与原15z外放松完全一致；不满足时，本文件不给范围扩展。


公开版本仅更新审阅状态，数学内容不变。原证明提案16282B，SHA256 a8ef7fdc65f305a3c49d4eb65a6ad45cebf1a4e3b4699bd4ebbbd640507c1cb6；审阅记录见ROOT_HISTORY_REVIEW.json。
