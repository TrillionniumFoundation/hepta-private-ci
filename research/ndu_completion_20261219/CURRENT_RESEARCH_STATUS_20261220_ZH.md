# Encoder、联合生成过程与全局 NDU：当前研究状态 V5.5

更新日期：2026-12-22（America/New_York）。本页集中报告实际结果、推导条件和正在执行的工作；[总报告](OUTPUT_PORTFOLIO_AUDIT_ZH.md)保留历史协议、负结果和原始证据。

## 1. 结论与实现对象

这个方向在数学建模和可执行结构上可行：encoder 初始化联合生成状态，HeptaNeuron 动力学推进状态，策略在同一个全局 NDU 下选择生成、精修、获取反馈、提交与停止。Merton 提供随机控制和资源配置结构；联合质量、同步、不可逆提交及实际成本由生成任务自身定义。

已完成原仿射NDU的有限梯度、894项新适配器差分、六组偏好配对训练、共享图像三次训练，以及H3公开决策树612项检查/2,506条记录。新状态条件编辑完整评估99候选：三个P目标均改善，但无约束赢家未通过固定q参考门，原接受数为0。六fit和共享训练的质量负结果继续保留。R7真实Colab已失败并释放，R8诊断组件177项有限检查通过，真实imports-only候选已发布。[H3](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef68fcfa54e7464e588c804d6a7dfd0f26712d0f/research/ndu_completion_20261219/h3_completion_oracle_20261222/results) · [99候选](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66602ae2a50438d7295c1610259fef0c427a3da2/research/ndu_portfolio_risk_20261221/state_flag_edit_20261222/results) · [R7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/482c77a989dfa9370f7d8bb969303f37c59b9ba6/research/ndu_completion_20261219/omni_fulltext_r7_model_results_20261222)

生成规律、偏好形成、控制策略和价值近似分别建模。提高可改变的内部偏好效用，不保证固定外部任务质量提高；所有训练须同时保留固定外部质量和成本。NDU提供目标与控制结构，语义能力仍须由数据、生成模型及训练过程建立。

## 2. 原始 NDU 与一般递归控制

固定原模型采用共同终点T=2、三条生成路线、真实HCSN状态和内容反馈，以及受控偏好形成。仿射driver包含折扣、物理费用和形成费用；内部终端效用、固定等权外部质量G及扣同费用回报分别记录。[原仿射实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d66676eb5f533825e0225a8fcf4ea39f3bf45d77/research/ndu_completion_20261219/affine_formation_portfolio_20261222)

NDU仓固定main b01d868a33c232981bac6a239258ae0561780a30的OR主文采用仿射driver；Neural Foundations主文已包含对续值非线性的递归目标。仿射是目前已实现的子族。[OR主文](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/main.tex)；[一般递归主文](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/papers/Neural_foundations__ECTA_/source/ECTA.tex)

新的策略改进推导适用于dS=b_a dt+Σ_a dW和标量BSDE dY=−g(t,S,a,Y,Z)dt+Z·dW。基准价值V^F的Hamiltonian必须使用候选动作自己的Z=Σ_aᵀ∇V^F。光滑、可解、导数有界和鞅可积等条件下，策略价值差等于候选路径上带正权的Hamiltonian residual积分期望；一般g_Z引入相应测度变换，仿射情形恢复物理测度下的折扣积分。

统一Hamiltonian误差≤ε时，估计优势≥2ε才保证该条件下的非下降。整数floor打分另计一格取整余量、共同尺度和溢出处理。HIA执行已给分数与阈值，真实ε必须另有依据。V1曾写反误差预算不等式，V2已修正并保留独立复核；真实大模型满足这些假设尚待验证。[推导V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24f1d2316eb56229dbd110c919fc7a0d7a86a6e4/research/ndu_completion_20261219/recursive_control_20261222/RECURSIVE_CONTROL_ZH.md)；[复核与修正](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/551ab23f9829f234e3e86770f531b476af03572b/research/ndu_completion_20261219/recursive_control_20261222/review_v2)

## 3. 原仿射形成控制：876项差分实际通过

| 项目 | 实际结果 |
|---|---:|
| 参数与状态 | 131参数、5输入坐标、u0，3个固定案例 |
| 坐标 / 物理初态方向差分 | 822 / 54，共876 |
| 最大绝对差 | 5.0265834285642924e−11 |
| 完整前向 / HCSN body步 / reverse | 1,761 / 5,283 / 9 |
| 优化更新 | 0 |
| 科学窗口 | 20.530911877秒 |

运行真实退出0；原参数、输入与源码首末身份一致，Popen.wait、ECHILD及35件原件分别保存。三个案例内部价值约0.68404、0.68565、0.68473，属于固定程序观察。两个输出是标量资格对象。[实际结果与全部差分](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4334f112020b7a75944df2f65aeb9f89c867a5f3/research/ndu_completion_20261219/affine_formation_portfolio_20261222/results)

旧actor只直接读取六维神经特征，同x/物理初态下不能直接区分正负u0。新适配器增加三个偏好系数，logits=Wf+b+v·u0；grad_v=u0·logits_bar，原u0 cotangent增加vᵀlogits_bar。零v保持旧前向，新参数梯度仍可非零。

新134参数资格实际完成840坐标与54初态方向比较，共894；1,799 forward、6 reverse、5,397 body步。最大坐标绝对差6.326281892134262e−11，最大初态方向差4.5174036386597116e−11。三个零v面对照及alias/common-shift通过，0训练；真实H与Popen退出0，双流完整、最终ECHILD为空，科学窗口22.5633321988862秒。[894项完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/be9af83764a2b5ed0b7cd686dae16fc0fa14fb70/research/ndu_completion_20261219/direct_preference_conditioning_20261222/results)

六组配对训练随后实际完成：三个固定初始化各blind/direct两臂、顺序AB/BA/AB、每组200次Adam，共1,200更新；固定9训练点、15开发点，无提前停止/择优。两臂初始134参数相同；blind不更新三个preference系数，direct更新全部参数。共同优化原内部J，固定外部G及同费回报仅报告。

| 初始化 | direct−blind：内部J | 固定外部G | 扣同费外部回报 |
|---|---:|---:|---:|
| 1103 | −4.9389685067661544e−8 | +2.5027779848585398e−11 | −5.058850932974461e−8 |
| 2207 | −4.9443412371748725e−8 | +1.8275033338473653e−11 | −5.062666759148016e−8 |
| 3301 | −5.264279029730072e−8 | +2.2604259205157482e−11 | −5.383841300184618e−8 |
| 同输入先平均三初始化 | **−5.049196257396934e−8** | **+2.1969011794927458e−11** | **−5.1684529989159955e−8** |

三个初始化平均J差均负；平均到15个开发点后，J及外部回报各9负/6正，G为6负/9正。新v确实变化，最大绝对值约0.00247–0.00248，blind保持0。差异很小，固定初始化标记不是独立数据集，没有统计显著性或训练收益结论。

实际11,088完整律forward、10,800 reverse、33,264 body步；main wall116.92763204011135秒、CPU115.294714608秒、outer117.26722463103943秒，窗口重叠不能相加。真实H/kernel/Popen均0，Owner ECHILD为空；全部27原件、1,219事件和原参数/梯度/Adam轨迹保存，19公共件包含288端点、48比较汇总、576逐输入差及全部正负结果。[六fit完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5aebe1007d16f4c2f9273525c77e5c678f1c8a39/research/ndu_completion_20261219/direct_preference_conditioning_20261222/training_results)

这套模型仍只在根部选择joint/先0后1/先1后0，缺失输出后续生成预设，五个formation control读取当时偏好。事后仅分析保存端点：90个最终开发点joint全部为三路线唯一最优，平均joint概率0.7092846844170168；固定三路线max−J平均0.0052998581587203695、范围[0.005288448003464841,0.005312349967195873]。这是固定body/形成/续步的混合上界，不是动态NDU全局最优值；任务本身不足以识别中间自适应决策的收益。

H=3新规范保留原仿射终端质量、一致性和费用：先排除任何正概率结果下无法付费完成的动作，再求Bellman最大值；STOP支付结算费用/耗时后吸收。公开历史、预算、完成mask、偏好、内容/body和必要belief进入状态，同一信息集不能按隐藏原子选不同动作；负价值不截零，回放使用同一策略见证。规范及反例已发布，独立有限求解器正在实现/复核。[H=3理论和接口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92d2f9628c4b80cb641e54a01ee76cb70b93fe40/research/ndu_completion_20261219/h3_completion_oracle_20261222)

### H3公开决策树与全局CE风险合同

固定28个profile、215节点、172动作、187结果原子，独立枚举2,235个原始公开政策赋值，其中2,224个可行。612项检查全部通过，完整2,506条记录保留8个不可行根、2个负最优根和所有并列。逐正概率分支检查完成义务，STOP先结算再吸收，同一完整政策回放值与费用。实际fixtures只有一个硬预算维度。[完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef68fcfa54e7464e588c804d6a7dfd0f26712d0f/research/ndu_completion_20261219/h3_completion_oracle_20261222/results)

三个预固定生成冲突核H=3、预算3、β=9/10，偏好1/4、1/2、3/4。两个端点joint比顺序路线根frontier高79/20000，中点顺序路线比joint高2381/320000；frontier已含receipt后的最优续步。完整最优赋值9/324/9对应可达政策1/4/1。该结果提供中间决策基准，没有训练真实四模态骨干。[全部案例与根菜单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef68fcfa54e7464e588c804d6a7dfd0f26712d0f/research/ndu_completion_20261219/h3_completion_oracle_20261222/results)

全局entropic CE合同从完整折扣路径回报推导γ_t=γ₀β^t；随机持时逐公开receipt更新，等价绝对折扣单位实现可保持γ₀。纯动作最优要求公开历史可拼接且混合不改变核/费用；完整梯度保留物理score、pathwise和encoder链。严格反例表明错误局部固定γ会选错动作、隐藏费用的边际不足以确定联合风险。该合同已独立复核，新CE数值资格另行推进，旧612项仿射检查不替代它。[推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f16e86955fd1c8f355ce3796a2f23cfd3638a774/research/ndu_completion_20261219/h3_completion_oracle_20261222/global_ce_contract)

## 4. 图像信用分配与共享计算：成本下降，主质量缺口仍在

原训练中错误文本会令联合图像质量项归零。正确文本条件展开保留原联合奖励，计算相应后续actor和图像分支；三次非共享训练共1,800更新、230,400路径。22参数张量全部改变，四个image refiner每步均有非零梯度。[非共享完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7888179e0e8bf0bb073068755033f6352080acde/research/ndu_portfolio_risk_20261221/image_credit_training_results_20261222)

按同一更新内的输入行共享正确文本对应的图像计算，保留live梯度及各prefix独立actor后，额外反事实成本从5216N变为288N+4928M。N是prefix数，M是输入行并集大小，缓存不跨Adam更新。[共享推导与实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e9563d0836b2fa3b7b4861a732edb43bcb48b10a/research/ndu_portfolio_risk_20261221/image_credit_shared_20261222)

资格实际18对案例、396组张量梯度、184组前向数组、43,552检查全部通过；最大前向/梯度绝对差2.220446049250313e−16，75条非零末位差异记录保留。该固定集合的额外反事实MAC少53.2189%，计入全部前向与critic少15.7787%，均不是墙钟提速结论。[资格结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/91f1af24b1f503ff2dd878a3d355aa03231d777a/research/ndu_portfolio_risk_20261221/image_credit_shared_results_20261222)

后继唯一共享三fit已真实退出0，共1,800更新、230,400路径，22参数均改变、四个image张量各600步非零。源、原始初态、Adam、RNG、三seed和600更新均预先固定；旧基线与旧资格未重跑。

| seed | 非共享 / 共享预算内闭合步 | 非共享 CE5−旧IID | 共享 CE5−旧IID | 共享600更新 CE5−旧IID |
|---|---:|---:|---:|---:|
| 7103 | 416 / 480 | −0.01357050714892416 | −0.005792097577424271 | −0.001743928806567263 |
| 8207 | 420 / 482 | −0.01121606278433851 | −0.004400875747434974 | +0.0014430626389474455 |
| 9301 | 419 / 484 | −0.00791133616704498 | −0.005438358673976018 | −0.00016150763929623224 |

前三列采用原IID600的固定前向预算上限，报告其内最后闭合更新前缀；跨预算的首个前向已经付出并单列，不把它隐藏为免费检查。所有fit仍完整运行600步，主端点不等于一次到预算即停的真实墙钟实验。共享方案缩小三个质量差距，但相对旧IID主门仍3/3负；同600更新仍一正两负。

新训练实际前向1,110,801,280MAC，较非共享1,276,879,808少166,078,528（约13.0066%）。各fit的N/M和旧对应fit相同；8207有7步离散叶、2步最终token不同，各fit全部22个最终参数哈希均不同。最大终点指标漂移约1.69e−5，不能称600步浮点逐位等价。新循环约8.974679/8.971078/8.870639秒，旧参考并非同场性能对照，没有建立墙钟加速。

六次完整树诊断另付3,984,359,424MAC，合计前向5,095,160,704MAC；保存费用另列，反向MAC尚未测定。全部仍使用原512训练输入，没有新holdout。原midpoint_q_integrand合同保留；共享改写没有消除有限格点抽样偏差。[共享三fit完整结果及账本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a14ceb11c2f26cedbab6d503b296e04e88a1a0e3/research/ndu_portfolio_risk_20261221/image_credit_shared_training_results_20261222)

### 保存路径诊断与条件策略更新

对原共享三fit的1,800更新做保存数据分析，0新forward/训练：73,111个正确文本prefix中，70,913个净I续步优势负、2,198个正；正优势均值按seed约0.00457/0.00518/0.00537，其I概率中位数均在10⁻¹⁰量级。该结果同时反映原费用对决策的影响和稀有动作的学习困难；未保存的G0、D、完整Jacobian及critic值不能从这些记录补造，没有实际梯度方差下降结论。qT均值是动作概率质量，不是任务质量。[全部保存诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e7098433fd505544ec0ef1284b72af346945bc13/research/ndu_portfolio_risk_20261221/image_credit_prefix_selection_20261222/saved_diagnostic)

前缀选择V2使用已公开随机历史的信息集：选中项以条件期望替换suffix，未选中项保留原估计，不乘逆选择率。条件均值可保留，但完整梯度方差还含交叉协方差，不能普遍声称下降。唯一46例/260检查实际退出0，保留部分估计量、固定图像块、后验选择偏差、预算及梯度负例，0神经训练。[V2理论及46例结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92d2f9628c4b80cb641e54a01ee76cb70b93fe40/research/ndu_portfolio_risk_20261221/image_credit_prefix_selection_20261222)

条件KL提案μ∝p exp(Q/τ)是已有相对熵更新结构。在上游到达概率、完整净收益、费用及其他决策固定，且末端策略可独立编辑时，可证明原指数效用不下降；共享actor一般破坏前提。统一Q误差≤ε时须扣ε||μ−p||₁，投影ν还须扣span(Q)||ν−μ||₁/2；有限guard只保护其已声明状态。指数倾斜本身不作为新发现。[已复核推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d2f9628c4b80cb641e54a01ee76cb70b93fe40/research/ndu_portfolio_risk_20261221/conditional_policy_step_20261222/CONDITIONAL_POLICY_STEP_ZH.md)

跨输入任意critic的平均J提高，不保证原平均CE提高：β=ln2、旧确定回报(0,0)、critic(0,3)、新确定回报(−2,+1)，平均CE变化−1/2，而平均βΔJ为+1/2。共享两个上下文的I概率从1/2改为3/4，也可令指数矩从21/16增至47/32、全局CE下降。上述反例、完整费用、零支持/q52、正负误差余量及guard组成预固定12例/35检查，实际唯一退出0，Fraction精确部分及80位Decimal/1e−60阈值未改，0模型/训练/网络。该结果未取得真实模型的统一Q误差界、正收益权重编辑或取代BP的时间优势。[12例源码与实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/341069ce19ec186f82c2e5acf549b9e4e9409129/research/ndu_portfolio_risk_20261221/conditional_policy_step_20261222)

### 状态条件编辑：99候选、原接受0与后继可行域

冻结三个STEP600的生成体和原512训练输入，各评估33个c∈{−32,−30,…,32}。原协议先选P最大值，再检查该赢家q完整及q不降；三个P赢家均为边界−32，P条件CE5增量依次0.0021880254069416294、0.0020175776336912588、0.0022350635318167944。但赢家q不完整，三个c_accept均为0。完整99行及失败保留，checkpoint/部署指针未变。[原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66602ae2a50438d7295c1610259fef0c427a3da2/research/ndu_portfolio_risk_20261221/state_flag_edit_20261222/results)

实际50,688输入候选、1,584候选批次，body MAC939,835,392，实际actor与审计actor各1,751,777,280，总4,443,389,952；0反向/优化/抽样路径。主及子退出0、双EOF、最终ECHILD。外层到最终产物前32.286654056981206秒，含检查与I/O，不是BP速度对比。完整72文件493,385,591 B保留在ROG并逐字节核验；Git公开小型原结果、全清单及99行。[执行与封存](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66602ae2a50438d7295c1610259fef0c427a3da2/research/ndu_portfolio_risk_20261221/state_flag_edit_20261222/results)

q按32输入批构造，CDF正区间消失使整批q缺失，不证明每行独立失败。q完整点数22/21/21。事后规则在完整q且q均值不降集合内最大化P，严格提高才输出提案，否则原字节回退。保存表选到−10/−8/−8，P与q增量约0.00218770/0.00201360/0.00223205，平均质量均略降。规则和误差裕量条件是后验方法发现，没有新验证、候选导出或采用，原零接受不变。[可行域推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d5562613ad872bf01dda567e5c392b80d8a4ca9b/research/ndu_portfolio_risk_20261221/state_flag_sampler_feasibility_20261222)

## 5. 主线与关联 NDU 仓的真实任务结果

主线已刷新到17568f4011b1947a3731dbc764689244b6ef0ac5，相对前次e5514004…新增2提交、150个变更路径。本次按路径分类并读取8份主要说明、容量/构造与HIA理论及五seed head-refit完整组合结果；该增量阅读不等于重新执行或逐行证明全部150项。以下主线结果来自其他作者保留的原件，没有计入本分支新运行；五种子共用128训练/256已曝光开发样本。

| 主线比较 | 开发平均准确率 | 解释 |
|---|---:|---|
| HCSN最后6维 | 51.796875% | 70参数head |
| HCSN历史48维 | 81.328125% | 490参数head |
| reservoir历史48维 | 86.171875% | 同维度/head主要对照 |
| raw-flat40 | 85.546875% | 同一固定数据基线 |

同48维/head490，HCSN−reservoir平均−4.84375个百分点，五对均负；6→48维的提升同时改变head容量。第一seed使用Colab旧collector，其余ROG新collector，时间窗口不能混算。五初始化也不是五个独立数据集。[主线五种子审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/tools/hcsn/fixed_upper_history_probe_20261222/results/AUDIT_FIVE_SEEDS_MIXED_V2_V3_FINAL.json)

另一两状态相位ODE的五种子joint Adam平均31.71875%，冻结特征head拟合38.4375%，reservoir60.9375%。相位ODE不同于原概率/first-passage/reset-queue HCSN；几何、局部RK4差分及周期结果没有替代任务收益。[相位pilot](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/tools/hcsn/fixed_upper_phase_pilot_20261222/results/AUDIT_FIVE_PHASE_SEEDS_FINAL_ROG.json)

新增的固定joint body输出头重拟合已完成全部五seed，平均准确率38.59375%，相对原joint增加6.875个百分点；平均开发CE却增加0.042720477680382805。相对原始body的冻结CE端点，准确率仅增0.15625个百分点、CE增加0.3550327544231154。五个fit CE都改善，但表示与泛化问题仍在；seed47的不利CE完整保留。新head优化平均2.885712毫秒只覆盖已给定特征的小矩阵问题，之前的body学习与特征费用仍须计入。原1,908项审核的一项低精度残差比较失败保留，7项高精度补核只解决该差异，没有重拟合。[五seed原件组合核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_phase_head_refit_20261222/results/COMBINED_VERIFICATION_FIVE_HEAD_REFIT_SEEDS.json)

移动边界网络采用(x,v,b)状态、margin/Risk消息和共享旧状态时钟；两层对第八个输入需要真实第九步flush。局部有限算法VJP正确与连续模型梯度已分开验证：接点处梯度误差可不随步数单调下降。静态容量证明则在非零drive增益下把实际算子嵌入经典连续sigmoid逼近族，并能对n个已知锚点显式构造n−1个单元；参考构造的完整成本为O(n²d+nq+n log n)，宽度和权重代价保留。它们给出了可实施的状态和编辑子结构，真实未曝光任务收益仍须验证。[移动网络及flush](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_network_20261222)；[接点细化](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_contacts_20261222)；[静态容量和显式构造](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_capacity_20261222)

NDU最新权重编辑对照中，同质量且至少10%提速的门，相对原始BP为4/12，相对同先验且允许提前停止的BP控制器为0/12；8/12编辑路径支付BP尝试。它支持有条件的方法选择，没有建立普遍取代BP的结论。48个立方递归控制案例是有限程序检查，不是神经训练。[关联研究整合](https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/research/ndu_weight_rl_20261214/NDU_RESEARCH_SYNTHESIS_20261222_BE15_ZH.md)

## 6. 完整骨干与 Colab：R7真实失败，R8定位候选已发布

R7 V2的16例离线回归通过后，真实Colab完整流程实际failed/1，provider窗口174.1890246868秒，正常release确认。实际setuptools84.2.1及所属官方记录通过，原10wheel保留；计划保存88分发、1,269要求和36个required import事件。失败位于首次imports_closure的sys.modules来源检查：unowned_loaded_file_outside_declared_system_roots。[原失败、原件身份与释放](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/482c77a989dfa9370f7d8bb969303f37c59b9ba6/research/ndu_completion_20261219/omni_fulltext_r7_model_results_20261222)

具体module/raw path/resolved path未保存，不能把/tmp、动态源、maps或解释器当成已知原因。尚未进入完整checkpoint和forward；原请求/forward字段仍null，保存pre-ready调用0。47个官方分发与8,292个潜在代码文件已核不代表整个加载闭包通过。R1–R7历史失败及释放状态继续保留。[失败范围](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/482c77a989dfa9370f7d8bb969303f37c59b9ba6/research/ndu_completion_20261219/omni_fulltext_r7_model_results_20261222)

R8增加模块表快照、首次拒绝的module/path/phase/rule及次生I/O错误记录，原来源准入不变。固定12案例、14次observe、177项检查实际通过，H及子退出0、双EOF、ECHILD为空。使用合成sys.modules和空maps、直接构造实例，未覆盖真实provider构造器；worker只做AST。[有限资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/09b54eb8d05bb5925aa7803ec201ab21d969c7e7/research/ndu_completion_20261219/omni_module_diagnostic_results_r8_20261222)

新imports-only候选保持原初始化和来源要求，在首次imports_closure成功后return，末阶段provenance_imported；不进入ABI/meta/load/ready/generate。22源/冻结和执行文件已发布并逐字回读、实际远端ref核同；171142 B payload经根独立反构核验53角色/45包内成员/8固定资产。官方只读select确认单T4 STANDARD可选择，唯一原key的正常执行、完整采回与release按实际回包推进。[新源及合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f16e86955fd1c8f355ce3796a2f23cfd3638a774/research/ndu_completion_20261219/omni_imports_diagnostic_r8_20261222)

同一provider时钟保留setup1200s、受管停止1210s、关闭1260s、outer1300s、归档1350s，原3600s硬限、128MiB单件、诊断32MiB总量不扩张。完整四shard共16,075,690,238 B、1,260键、四文本请求及真实四模态联合完成仍待证据。模型计算优先HeptaRuntime Colab/Kaggle，小型确定性资格使用已有CPU环境。

## 7. HIA与生产集成

旧HIA门控512个真实native案例已经与参考一致，原生调用时间含FFI。更早75-worker完整路径相对guarded NumPy快10.1231%，相对direct F64慢16.5656%、相对static T慢44.9784%；没有全模型加速结论。[固定HIA证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5e966dd014d1d1043dd83d88a930e36f9f1370e2/research/ndu_completion_20261219)

新value selector已有40个SSA操作、6个ABI参数、720固定参考例，按工具上限分成2×360。第一workload原operation处于HIA_OPERATION_UNKNOWN，原host/job目录读取失败，同key重观测仍未定；后继context/verify/emit/evaluate/adopt均未执行。没有换key、host或把未知写成通过。[新选择器源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e8a19f976d007ce65cb97e972e9f34f0300e6f93/research/ndu_completion_20261219) 本轮确认原x230的SSH认证和固定探测正常，catalog/profile与原一致；同原请求/key仍返回HIA_OPERATION_UNKNOWN，原job目录仍缺失。仅可确认主机连通，不能补造作业终态。

主仓新增Q30边界核是真实HIA原生子算子：402个冻结案例及7×4096=28,672次原生回送调用，与整数参考逐次一致。互补系数确保中间量≤2^60+2^29<2^63及输出盒不变；一般单步舍入误差≤2^−31，状态、目标与系数量化另计。最小非零松弛系数的累计浮点比较差约1.82e−6，仍在其已给递推界内，不能推为零松弛极限一致准确。其独立ELF lowering核验因Safe Core不支持int.mul.checked返回unsupported；原记录保留，没有被有限测试替代。[原生Q30结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/hia_q30_boundary_20261222)

HIA适合已定义的状态、完成菜单、预算、可靠打分门槛和成熟算子。Q30实证增加了边界更新这个可用内核，完整x/v浮点场和伴随尚未原生化。当前具体backend的整数/布尔接口不能直接承接完整NumPy/SciPy HCSN、浮点生成器或GPU训练；语言整体能力、具体backend与实测性能分别评价。该主仓原生作业也不恢复本分支未知selector作业的状态。

旧生产336PASS/6skip仅对原固定代码有效。invocation/freshness后继两次ROG取消143、两次desktop取消−15均未完成原测试，调用原因未知。PR#8660保持开放，源码持续推送；44204128快照9项check均queued、conclusion=null，尚未取得最终head全部required checks的完成结果。[既有门禁记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35b6ecf421e0f30021ce2db58fdf4eff24345486/research/ndu_completion_20261219/invocation_freshness_validation_20261222)

## 8. 正在闭合的剩余项

| 阻碍 | 当前事实与下一验收出口 |
|---|---|
| 同预算模型质量 | 原共享/六fit负结果保留；99候选原接受0，后继采样约束规则须预固定并取得未曝光数据证据 |
| 中间决策与偏好路由 | H3仿射612检查已完成；连接参数化encoder/生成核，验证实际模型可表示的策略 |
| 全局风险与一般NDU | CE风险状态/完整梯度已推导，另做有限资格；一般recursive driver与候选Z仍需自身实现 |
| 完整真实骨干 | R7首次imports闭包失败且释放；执行已发布R8定位候选，再按证据修复与接全checkpoint |
| 全费用与HIA采用 | 原selector仍UNKNOWN；取得实际原生验证、采用/回滚和完整规划/codec/提交费用 |
| 当前生产门禁 | f16e8695快照41 checks中38 queued、2 skipped、1 success；required checks尚未全通过 |
| 未曝光自然任务评价 | 原512训练、256开发及既有外部写者评价均有曝光历史，不能作为本轮新holdout |

main再次读取仍为17568f4011b1947a3731dbc764689244b6ef0ac5，受保护。PR8660开放、未合并。上述CI只描述指定head的实际快照，后继提交须取得自己的结果。

## 9. 持久化和执行事实

H3结果、99候选、后验可行域和CE推导均按小提交自动推送并逐文件全文/Git blob回读；旧完成实验复用原件。R8新源另绑定真实publication receipt与实际CLI ref。Library仍报HTTP400 library_storage_limit_exceeded，新交付以固定Git提交与ROG原件为准。

一次本地ENOSPC已实际记录。只清理总99,929,402B的两件压缩重复文件，删除前确认其完整字节仍在保留外层归档成员；源码、原始结果和dirty checkout未改。失败写入留下的空发布收据已补写并回读，未重跑科学实验。后续R7 V1再次遇到空间不足，完整新候选保存到/tmp及ROG；V1、R6和失败写入原件保留，未删除其他任务文件。

工作持续推进证明、源码、实际实验和负结果分析；未创建每小时续研任务，未将空跑时长当作研究。尚未宣称全目标闭合或已经达到20小时实际持续运行。
