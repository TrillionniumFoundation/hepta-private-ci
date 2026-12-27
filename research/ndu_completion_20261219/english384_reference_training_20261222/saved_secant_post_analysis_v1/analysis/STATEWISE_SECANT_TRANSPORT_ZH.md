# 固定联合历史核的状态级 secant 运输：已保存非零递归审计的精确分解

版本：statewise-secant-v1。性质：证明与只读分析接口；不运行 teacher、actor、fit、encoder，不改变已执行策略或效用。本文针对 Episode 下一个完整受限控制问题，不把每个输出、状态或 neuron 定义为独立 NDU 主体。

## 1. 绑定对象与明确范围

实际父算子是 english_pair_recursive.py，Git blob 9eba7447c4560f59cad159891e8945fe5d06cea5，19,787 B，SHA256 2bf64a1468843cdce058c8e67af72011b636be8a611fd3147bee1e55f383e5fa；保存桥为 english_recursive_saved_bridge.py，blob 4953784c3f23a693b508f1bba4ea1f4cdb40e0bb，16,206 B，SHA256 e94aa33b4fe90e07ca7fd2d9a98579b455b1f49449e8da9200b2be597fe4881b。前者第 243–249 行、后者第 255–262 行均明确：先对每个条件 child 的 continuation 应用父状态 P 对应的 Phi，再按原 conditional multiplicity 求均值。它们不是对 child 均值应用 Phi。

本次已公开原审计：normal ref ff3d42fb122defcbcf8429055632a610512e971f，目录 research/ndu_completion_20261219/english384_reference_training_20261222/nonzero_recursive_saved_fit_v1/actual/original_run_v1/。RECURSIVE_ACTOR_AUDIT.json 为 92,279 B，SHA256 a8f6f4379d8a6e56b972bac152ca68413110b9c098d3b1bd49f46e51e4cc9fd7，blob 7d5cf65d4835cb44a100ecc87f45ed3fac3190c9。本文只引用其中原有精确字段，不声称已经执行新的运输分析。

原 OUTPUT_MANIFEST 给出 RECURSIVE_FIT_PROBLEM.json 的 pin：2,262,322 B，SHA256 d22492089998922d03c0c198398e253a847e6b6787b129df46021b5f2a720379。本文写作时仅取得其生产源和 manifest pin，尚未全文接收该实际文件。分析实现必须完整取得并核对该文件后才运行，不能把生产 schema 当实际核验结果。

固定评价合同是 objective=hepta.english-pair.refine-y-recursive.v1，mode=recursive，program=common-scored-paid，source_scope=nominal_complete_catalogue。原均匀 64 个 fit 原子组成同一个根 law；候选和 baseline 共用该 law、观察分组、合法动作、true-P、费用和终值规则。不存在本轮 CAL/TEST 或总体统计结论，也没有生产故障分布或原 cheap baseline 的同目标评价结论。

## 2. 有限核及算子

令 h 是完整可观察历史状态。其精确边界包含 ordered history、已经返回的完整可见文本与 encoder words、true-P、nominal balance、logical ticks、paid/completed masks。每个 Refine 动作的结构 child 表为 (c,n_hac)，根表为 (h,n_0h)。在本原件中：

p_hac = n_hac / |support_h|，r_0h = n_0h / 64。

每个合法 Refine 的 counts 和必须等于 parent support 大小；每个 child 的 history 长度恰增加 1。相同 child 出现多次表示原样本质量的 multiplicity，不能当成一个均匀 child。多父合流时，每条有向边的贡献均保留。本定理只需要有限无环图；实现可保留此处更窄的相邻 history 检查。

令 Q=2^32，父状态的两个 P word 满足 |P_j|≤Q，实际无量纲 P_j=word_j/Q。定义

a_h = (4Q−P_left_word−P_right_word)/(256Q)，
Phi_h(y) = y + a_h y(y+4)，y∈[-4,0]。                        (S1)

于是 1/128≤a_h≤3/128。原 Refine 恰应用一次此原子步；它没有建立连续时间半群或独立的 Brownian 动态。本文不改变其逻辑 dt=1。

对所有 x,y∈[-4,0]，

Phi_h(x)−Phi_h(y) = kappa_h(x,y)(x−y)，
kappa_h(x,y) = 1+a_h(x+y+4)，
1−4a_h ≤ kappa_h(x,y) ≤ 1+4a_h = L_h。                       (S2)

因此全局 29/32≤kappa_h≤35/32。此式在 x=y 时也直接使用同一个多项式定义，不作除零。Phi 的导数为 1+a_h(2y+4)>0，二阶导数为 2a_h>0；端点 -4、0 固定，所以它保序、凸，并把 [-4,0] 映到自身。凸性没有给出“两路错误率均不劣”或一般风险厌恶语义。

合法 Refine 的 backup 是

B_h^a(v) = sum_c p_hac Phi_h(v_c)。                           (S3)

Emit 和 Abstain 是终端动作，B_h^a 不依赖 child，其值是同一固定外部终值的条件均值 g_h^a。Emit 使用两路任务读出，Abstain 不读任务头且两路错误均为 1。原 terminal_utility 的每项成本只计一次。此处所有 terminal assessment、费用和成功分类均沿实际父源；未观察的生产失败不能填 0。

## 3. 最优动作 regret 的精确正运输定理

令完整合法历史策略类允许按当前可见状态选择动作，并对当前有限核的必要 pasting 闭合。V* 满足

Q*_h(a)=B_h^a(V*)，V*_h=max_legal a Q*_h(a)。

这只是此完整有限可执行目录的 oracle，未声称 ridge 参数族对 pasting 闭合或神经权重全局最优。若被比较的受限策略族不闭合，V* 仍可作为包含该族的更大目录的上界。

固定已经执行并保存的合法策略 pi。令 V^pi 按同一核、同一 Phi、同一终值评价，定义

r_h = V*_h−Q*_h(pi_h) ≥ 0，
D_h = V*_h−V^pi_h ≥ 0。                                      (S4)

若 pi_h 是 Refine，则

D_h = r_h + sum_c p_h,pi,c kappa_h(V*_c,V^pi_c) D_c。           (S5)

若 pi_h 是终端，则 D_h=r_h。

证明：终端处，V^pi_h=Q*_h(pi_h)，故成立。对于 Refine，把
V*_h−V^pi_h
写成
[V*_h−B_h^pi(V*)]+[B_h^pi(V*)−B_h^pi(V^pi)]；
第一项是 r_h，第二项逐 child 使用 (S2) 即得 (S5)。逆拓扑归纳同时给出 D_h≥0，因为 r_h≥0、p≥0、kappa>0，且子状态 D≥0。没有交换非线性与条件期望，也没有给不同 child 使用不同根 law。证毕。

定义选定策略图上的正运输质量 w*：先对每个 root h 加 r_0h；按拓扑顺序，对每条选定 Refine 边累加

w*_c += w*_h p_h,pi,c kappa_h(V*_c,V^pi_c)。                  (S6)

那么

D_root := sum_h r_0h D_h = sum_h w*_h r_h。                    (S7)

证明：把 (S5) 在 root 上逐次代入；有限无环性保证有限终止。等价地，将每条路径上的 root mass、条件 p 与 kappa 乘积求和，合流时累加。每一个残差 r_h 的总系数恰为 w*_h。w* 是正的效用敏感度质量，不是概率测度，其总和不必为 1。不能把它拿来计算输出错误率。证毕。

## 4. 与原 2 delta + alpha 包络的精确关系

保存桥给每个 h 的实际导出分数 Qhat_h(a)，包括真实 Q32 读出、原 clip 和原 selected action。定义

delta_h=max_legal a |Qhat_h(a)−Q*_h(a)|，
alpha_h=max_legal a Qhat_h(a)−Qhat_h(pi_h) ≥ 0，
e_h=2 delta_h+alpha_h。                                       (S8)

alpha 不能因为拟合成功或 tie 就设为 0；若 actor 在非唯一最大值时选择的 Abstain 不是最大分数，必须保留其实际差。

对任意 Q* 最优动作 a*，逐项相加给出

r_h =
[Q*_h(a*)−Qhat_h(a*)]
+[Qhat_h(a*)−Qhat_h(pi_h)]
+[Qhat_h(pi_h)−Q*_h(pi_h)]
≤2 delta_h+alpha_h。                                         (S9)

第一、第三项的共同平移误差可能相互抵消；取两次绝对最大值会丢失该抵消。因此大 delta 并不单独证明实际动作 regret 大，也不能据此把误差全归因于优化器。反过来，训练目标下降也不保证 r 小。

原保存上界沿 selected policy 递推：

E_h=e_h+L_h sum_c p_h,pi,c E_c                                (S10)

（终端和为空）。由 (S5)、r≤e、kappa≤L、D_c≥0，逆拓扑归纳得 0≤D_h≤E_h。

这里还有一个可逐节点检验的松弛分解。令 S_h=E_h−D_h，则

S_h=(e_h−r_h)
    +sum_c p_h,pi,c [L_h S_c+(L_h−kappa_h(V*_c,V^pi_c))D_c]。  (S11)

右侧各项非负。它区分：
一、把真实动作差 r 换成 2 delta+alpha 的局部松弛；
二、把真实 secant kappa 换成共同上界 L 的运输松弛；
三、下游已有松弛的传播。
若同一份已存数据中 (S11) 不成立，应报告输入或实现不一致，不能调整数值使它通过。

因此使用已保存 q_star 与 values 进行 (S5)–(S11) 的分析，可以解释原粗界为什么不给正下界；它不构成新策略、不改 Q*、不改变费用，也不产生新的泛化证据。

## 5. 对固定 baseline 的有符号精确增益

令 beta 是保存的 common-scored-paid 固定 L→R→Emit baseline，并在每个合法历史状态有完整后继定义。其 value 为 V^beta。定义

ell_h = B_h^{pi_h}(V^beta)−V^beta_h，
G_h = V^pi_h−V^beta_h。                                      (S12)

Refine 处：

G_h=ell_h+
 sum_c p_h,pi,c kappa_h(V^pi_c,V^beta_c) G_c。                 (S13)

终端处 G_h=ell_h。证明只需加减 B_h^pi(V^beta) 并逐 child 应用 (S2)，不需要 G 或 ell 非负。

由 (S13) 定义另一组 exact transport w^gain，其边系数为 p kappa(V^pi,V^beta)，便有

G_root=sum_h w^gain_h ell_h。                                (S14)

w^gain 与 (S6) 通常不同，不能混用。ell_h<0 或 G_c<0 时，不能把 kappa 换成下界后仍宣称下界；对于一般区间 m≤kappa≤M，安全有符号下界使用 m max(G,0)+M min(G,0)。本接口优先保留 exact secant，避免引入该松弛。

(S14) 的 baseline 必须是同一个完整程序、同一组终值/失败/费用定义。原 cheap 程序没有本 common-scored-paid baseline 的 3 次 critic decision 和 2 次 P-estimator 调用，但非零 driver 还依赖 true-P 和 clock。不能从非零增益机械减去或加上 5/4096 就声称击败 cheap 程序；该比较需要独立共同 clock 合同。

## 6. 两个输出风险用真实概率运输

令 R^pi_{h,j}、R^beta_{h,j} 为固定外部错误映射下的条件错误概率，j∈{left,right}。成功、弃答、失败、截止各自的错误映射必须先固定。此原 profile 只包含其 nominal 完整动作目录。

定义动作风险算子：
Refine 时 T_h^a(r)=sum_c p_hac r_c；
terminal 时 T_h^a(r)=g^risk_haj（与 r 无关）。
令

b_hj=T_h^{pi_h}(R^beta_{\cdot,j})−R^beta_hj，
DeltaR_hj=R^pi_hj−R^beta_hj。

则精确地

DeltaR_hj=b_hj+sum_c p_h,pi,c DeltaR_cj，                    (S15)

终端处第二项为 0。其正向质量 w^prob 只累积 root mass 和 p：

DeltaR_root,j=sum_h w^prob_h b_hj。                           (S16)

这是通常的条件塔，和效用的 (S13) 不同。kappa、Phi 或效用增益不能替代真实概率权重。两路约束需分别核 DeltaR_root,left≤0、DeltaR_root,right≤0；一个 scalar NDU 改进不能推出这两项。

(S15)–(S16) 既允许局部风险损害由其他位置的改善补偿，也没有授权在线 controller 在未准入的条件风险预算下擅自使用这些补偿。若要把根风险门转为在线资本状态，需以同 law 的条件错误或相对 baseline 错误鞅构造资本，并精确保留预算分配；后验审计本身不是在线资本优化器。

## 7. 根部 law、信息和可行性的限制

以上等式对每一个固定 mu 分别成立。变更根权重后，条件 p 必须由该同一个 mu 与同一个可见历史分区推导。不能保留旧均匀 p 而只改 root mass，也不能在每个节点独立选最坏条件 mu。

如果需要有限多个根 law 的联合门，使用同一个 pi，对每个 mu 保存一组 value/risk/transport，并检查每个同 mu 的候选减 baseline。对完整凸权重集合 U，非线性递归 value 一般不是 mu 的仿射函数；有限顶点检查不足以自动给出 inf_{mu∈U} 结论。这里实际只绑定原均匀 fit law。

信息分组使用完整已观察 history；实际 critic 只接受当前两路 384 words 与 32 controls。两者可能有表示差距。delta_h 是该固定有限表上的总体 Q 误差，不会因为 exact rational 运输而自动分解成或消除 encoder alias、数值求值、量化、有限拟合或 selector 的误差。若同一可见 group 的实际分数/动作不同，分析拒绝该输入；不得把隐藏样本 id 引入策略。

预算、paid mask、completion、legal action 和 history 次序均保持 exact。此分析不会复活 post-Emit 状态，不会免费调用未来 decoder，也不会把 LR/RL 合并。只要这些物理或信息条件改变，就不是当前等式绑定的同一控制问题。

## 8. 实际原字段如何解释

原 audit 保存：
exact_recursive_gain =
7711706091353943813028735209328066903427 /
696898287454081973172991196020261297061888 > 0；

oracle_minus_policy =
54131585184573570810318700861549075796061 /
696898287454081973172991196020261297061888；

gap_upper =
25656345099725827671057 /
9444732965739290427392；

baseline_relative_gain_lower =
−57226901137804078498302173944797215637905 /
21778071482940061661655974875633165533184；

per_output_risk_delta = [0,0]。

这些是原 audit 的既有精确字符串，不是本文重新计算的结果。正 exact gain 与负 bound-based lower 可以同时成立：(S10) 是充分上界，未必紧。(S11) 的新只读分析将分别量化两类松弛，但在新分析真正完成前不能预填其贡献数值。

audit 明确 beats_original_cheap_baseline=null，fit_table_only=true，population_or_failure_law_claim=false，production_adopted=false；本后继保留这些界限。Root 当时仍在回收完整 40 输出，本文不把局部公开文件当成全件持久化完成。

## 9. 最小可实现只读分析接口

输入只有冻结 RECURSIVE_FIT_PROBLEM.json 与同次 RECURSIVE_ACTOR_AUDIT.json，以及调用者提供并核对的完整 bytes/SHA/实际来源。不得调用 original prepare、recursive_catalogue、critic_fit、rollout、encoder、task/P reader，不读取 CAL/TEST 或新标签。

先核两件完整 pin、schema、complete/first_error、共同 objective/program/mode/source_scope/common_input_pin；再核完整节点集合、support/count、相邻 history、所有 legal q_star、root counts、政策合法性以及 baseline/candidate 保存值的 box。给定 V*=max q_star 是读取既有 oracle 表，不重新选择候选。逐一核给定 q_star 与给定 child V* 的 backup 恒等式，核保存 candidate/baseline values 的对应恒等式；任一不一致先错拒绝，不输出“改正后的原审计”。

然后输出每个 h 的 r,D,e,E,S、两个 exact secant 及路径累积、ell/G、两路 b/DeltaR 与最终 root 恒等式。按 (S7)/(S11)/(S14)/(S16) 分别核保存 root 字段。所有分数用规范十进制整数对表示，不能经过 F64 或 JS Number。输入 group id/count/动作在明确小界内才可用安全整数。

实现需要独立有界计数：integer/rational/gcd/compare、最大约分前位长、nodes/edges/atom multiplicities、root records、identity checks、已完成输出前缀。范围上限是拒绝门，不是已测复杂度。任何晚期计费/序列化失败必须令 complete=false，保留最早错误、已完成前缀和所有计数；不能重试、不修源后复跑同一实际。若结果超出调用者固定输出帽，保留拒绝，不能删关键项凑过。

本证明不增加新的资格案例家族。Root 可审固定代码后，唯一对同次保存输入执行分析。它得到的是有限表代数归因，不是新的模型实证或新的独立统计样本。
