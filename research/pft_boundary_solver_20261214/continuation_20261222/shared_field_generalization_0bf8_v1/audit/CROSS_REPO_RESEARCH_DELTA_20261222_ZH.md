# 参数场、Hepta Neuron 与 HIA：跨仓进度补充审计

日期：2026-12-22（America/New_York）。本文件区分源文件审阅、历史结果复核与本轮新执行。没有把全部可访问仓库或所有历史工件声称为逐字审完。

## 1. 覆盖范围

组织目录列出37个可访问仓库，关键词检索用于定位相关工作。hepta-runtime的固定递归树完整返回12,660项、truncated=false；树项含目录、历史和工件，不是已审源文件数。HeptaTorch两次全树请求连接关闭，随后实读根目录、完整docs子树55项、runtime子树175项及相关正文。

| 仓库 | 固定版本与实读范围 |
| --- | --- |
| hepta-private-ci | [4307050c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4307050c1f77e61b3a24312d446b7212f2ce0a62)：NDU_FBSDE_SPEC全文、1024世界确认报告、原始八项主比较表及实际终态 |
| Hepta | [0da63721](https://github.com/TrillionniumFoundation/Hepta/tree/0da6372108aa1590bd44bb09304bc7c5a4ac91f0)：HIA_NDU_FEEDBACK与HIA_NDU_POLICY_AUDIT全文 |
| NDU | [aaab0b45](https://github.com/TrillionniumFoundation/NDU/tree/aaab0b459d1794652443773a3b45ade21951cd8e)：learned solver bridge报告、R18相关四函数、完整2000行CSV及重新分组均值 |
| hepta-runtime | [c68c1aba](https://github.com/TrillionniumFoundation/hepta-runtime/tree/c68c1abaea0855a2df682763caa960b1c37546c0)：完整目录树；HIA支撑可达性README、原生摘要和数学/ABI全文；既有云资源快照 |
| HeptaTorch | [4792b3bf](https://github.com/TrillionniumFoundation/HeptaTorch/tree/4792b3bf1bf29b0361c97b455ef9f7661dffc982)：README最新实现段、F64 rank-N范围与qualification、17项验收状态、数值规则、Softmax CI及部分历史合同 |
| hepta-papers | [journal/jmlr固定8ff02764](https://github.com/TrillionniumFoundation/hepta-papers/tree/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/source)：此前已实读PFT框架、反馈、观测方程，见同分支PAPER_TO_BOUNDARY_MAP |
| heptatrader | 搜索头f897bdb82071939c530e5c3c55ccadcbcb97a6b6；本补充审计未读取训练中checkpoint，不把目录定位当权重检查 |

本分支新增数学检查、原生调用与Pythia-14M实验是本轮执行。其他仓库的历史通过数是带来源的审计发现，没有重跑其全部历史工件。

## 2. PFT/FBSDE与输入—输出逆问题

原PFT区分训练状态和训练时间下的观测波动场；Y不是所有权重逐坐标的同义词。后向变量是条件成本/伴随量，终端条件来自指定成本函数和完整状态，一个期望输出token不会自动给出这些量。

private-ci的 [NDU_FBSDE_SPEC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4307050c1f77e61b3a24312d446b7212f2ce0a62/docs/learning/NDU_FBSDE_SPEC.md) 同样区分文档闭合与实现、U/Z与参数梯度、训练时间与推理深度，并保留优化器状态、噪声、规范和终端成本合同。“有FBSDE表达式”不能替代可识别性及实际训练收益。

本分支给出单输入全概率输出下的非唯一解族；硬token的信息更少。为新任务构造满足输出约束的最小代价权重，是可定义的设计问题；从这一对输入/输出恢复历史训练权重，不具备一般唯一性。正则、保护空间、已知backbone等附加条件提供的是所设计问题的选择规则。

## 3. NDU确有受限FBSDE控制实验

不能把缺少一般LLM逆推，误写成没有任何FBSDE实现。NDU的 [bridge artifact](https://github.com/TrillionniumFoundation/NDU/tree/aaab0b459d1794652443773a3b45ade21951cd8e/papers/NDU_RL_NeurIPS/source/artifact) 含已知LQ控制残差学习。R18以三个系数表示时间增益；3个训练种子各18轮、20候选、64路径、50步，总计3,456,000训练状态转移。

本轮读取完整2000行CSV后重新核算，三个学习控制器mean cost为0.1057020076、0.1063540127、0.1039702297；固定0.8增益为0.1890130516，无控制为0.4658064325。终端及后向残差也下降，支持这个受限控制问题中的收益。

源码score实际是 terminal_residual + backward_residual + 0.01*mean_cost。元数据optimizer说明还提到stationarity/Z；Z按既定公式构造、projection残差为结构性零，不能因此声称独立学出了Z。这里保留说明与实际score的区别，不改写历史观测。

五种控制器共享400条评价路径，合计2000行不是2000独立路径。训练采用CEM候选优化；这不是无优化恢复LLM权重。本轮进行了CSV算术复核和相关函数静读，没有重跑上述全部训练转移。

## 4. Hepta Neuron的1024世界确认

[WSP Confirmation1024](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4307050c1f77e61b3a24312d446b7212f2ce0a62/research/wsp_root_policy_edit_20261222_a467/Hepta_Neuron_WSP_Confirmation1024_20261222_ZH.md) 使用85→48 tanh→4结构，仅改三条Continuation行和bias，共147个F64参数。177开发世界、24直接候选、24匹配Adam候选先选择，随后512 IID和512 OOD世界确认。Adam的4轨迹、20,000步、5,120,000梯度行保留计费。

主直接编辑相对E6的mean NDU点估计约+0.00191/+0.00196，两套law区间均跨零；相对Adam约−0.00322/−0.00360，区间也跨零。得到支持的主比较是较Adam调用更少，尚未证明NDU更高。相对E6的尾部风险及调用增加；890/1024通过双父不退化，其余世界不能忽略。

原始八项TSV和实际进程终态已核对：计算成功、无自动重试，但主要收益主张不成立。没有替换生产权重。精确有限世界的更强规划策略，不能自动推成147参数Actor达到同样能力。

## 5. HIA已经能做什么

### 原生行为影响筛选

hepta-runtime的 [支撑可达性核](https://github.com/TrillionniumFoundation/hepta-runtime/tree/c68c1abaea0855a2df682763caa960b1c37546c0/experiments/weight/hia_support_edit_reachability_20261221_0b80) 记录实际HIA编译和10次原生调用。两套law各有278状态、153条父策略正支撑边，根可达9状态，四个动作修改点可达命中为0；与独立deque BFS和保存occupancy支撑相符。

在完整状态、转移law和支付语义固定时，所有修改点都在父策略可达闭包外，根轨迹分布不变；若额外引入严格正费用，也不会产生净NDU增益。命中大于零只表示可能影响行为，仍需收益评价。报告同时标明live MCP部署、生产准入、完整规划器和模型质量改善为false。本轮未重演其83个历史工件。

### 浮点软件实现与本次MCP配置应分开

[HeptaTorch数值规则](https://github.com/TrillionniumFoundation/HeptaTorch/blob/4792b3bf1bf29b0361c97b455ef9f7661dffc982/docs/numerics.md) 记录通过整数significand、guard/round/sticky、明确打包实现F32、软件FMA及exp/log近似。其数值路径采用标量逻辑顺序累积，不是张量核、TF32或并行BLAS reduction。有限功能验证不能直接给出训练速度结论。

最新README领先入口是 [3,964函数、42单元的F64 rank-N原生镜像](https://github.com/TrillionniumFoundation/HeptaTorch/tree/4792b3bf1bf29b0361c97b455ef9f7661dffc982/tools/current_runtime/rankn_f64_tracked_r41_v1)。限定范围内的view、梯度、归约和自乘通过固定案例；自乘范围仍为相同tracked view、rank5–64、1–256输出元素和显式F64 seed等条件。不能据此称任意规模大矩阵训练已经就绪。

部分current-audit及单算子文档仍记录runtime800/1660等历史身份，不能将历史PASS直接转移到3964镜像。最新qualification也标明完整重写false。固定 [全验收台账](https://github.com/TrillionniumFoundation/HeptaTorch/blob/4792b3bf1bf29b0361c97b455ef9f7661dffc982/compatibility/full-acceptance.json) 的17项全部OPEN或IN_PROGRESS；accelerators、distributed和final-integration为OPEN。

本研究已经测试的MCP标量配置使用整数Q32，不代表整个HIA不能实现浮点。HeptaTorch已有某些浮点路径，同样不代表50,304词表目标已具备高吞吐原生算子。需要同一源/镜像、规模、数值要求下的实际集成及完整成本比较。

## 6. 本分支的实际结果与下一缺口

直接输出头实验实现指定8-token序列并保护有限前缀；新任务mean ΔNLL为+0.0208048296，未过泛化门槛。训练尾部目标A求解通过，但新16文章B中full均值和最差四分之一仍为正，且未胜bias。失败结果、系数及完整输入原字节均保留Git。

中心化推导澄清full/bias的常数方向正则成本差，没有据此改写B。协方差加权理论证明固定D下训练隐藏态logit扰动风险可下降，不蕴含新任务CE下降。构造和新8文章评价分离；实际AQ头须先提交再读新验证。

HIA闭环在09d01ad6464d1ea65aadff68b95440113851c487固定源码后实际执行：24步、48次新算owner梯度、2,304次原生调用，主执行exit0。独立验证在最终JSON输出遇到numpy.bool_序列化错误，原外层作业exit1，不能记作完整通过。原失败证据保留，正在冻结仅修复序列化的保存数据重验；不重跑原生轨迹，新增验证成本单列。

分布式方面，已有两真实主机、持久owner及全词表精确归一化的功能证据；仍有协调者，部分历史控制面成本缺失，尚未证明净速度或真正去中心化收益。下一步明确各peer的数据/参数持有、归一化及更新权责，并比较同算法和同资源预算的完整时间。消息体压缩比例不等于速度提升。

算力优先hepta-runtime Colab/Kaggle；已记录快照显示Colab会话需明确绑定或忙碌，Kaggle报HTTP_ERROR，不能当作空闲已分配算力。本轮受限CPU计算使用已授权ROG，保留来源及失败成本。
