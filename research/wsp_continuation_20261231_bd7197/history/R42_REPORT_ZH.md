# Hepta Neuron / HeptaTrader Weight-Space Programming — R42

日期：2027-01-01（America/New_York）；保留实验原始UTC时间戳。

**固定12维、原379条约束和每臂240秒下，DIRECT与BP128完整对照已完成；两份最终权重在同一原始消费者的704个样本/设计上，动作全部一致。三项精确决策LP进一步证明：在当前受限参数域的数学模型内，剩余30条未保护样本也不能同时修对。** 这使“解析算子正确但端到端收益不足”从笼统的优化问题，推进到可检验的参数域、动作保护与目标选择问题。原生HIA检查器同时完成了降低整数操作成本的修改与实际Core生成，真实21案例验证继续进行。

生产权重采用和真实下单均为0。完整旧结果、失败与未知状态保存在[历史R41报告](history/R41_REPORT_ZH.md)及[历史机器状态](history/R41_CURRENT_EVIDENCE_STATUS.json)。

## 1. 同目标直接编辑与128步BP：完整实验

使用原384条TRAIN、12个可编辑系数、旧48个物理字、原379约束、zero-q parent预算4及λ=1/256。DIRECT求解一次精确凸QP；BP使用实际标量binary64反向图计算梯度，再执行精确欧氏投影。两者采用相同监督平方残差和物理加权正则、相同F32序列化与预定选择规则。

| 比较量 | DIRECT | BP128 |
|---|---:|---:|
| 实际CPU秒 | 6.041674 | 53.047249 |
| 该臂记录墙钟秒 | 6.128205 | 113.680923 |
| 最终F32 J | 0.37267369680333695 | 0.374142595721873 |
| 最终F32选择 | 固定trial2，τ=1/2 | 固定trial2，τ=1/2 |
| 原始消费者TRAIN正确 | 348/384 | 348/384 |

实际任务1a2d6070b88-2493-14ee权威exit0、输出完整持久、worker回收；owner收尾122.984670秒。完整129次QP和129次独立KKT检查均完成，每次核对原379条约束与12项驻点。BP完成128次反向传播与128次投影，272次QP迭代、15次因子构建、257次复用、7,123,276次有理数运算；反向图累计1,384,320节点、4,049,408次binary64 VJP运算。DIRECT为28次迭代、755,516次有理数运算。共享setup CPU0.849891秒另计。

这些成本来自这一次固定诊断。相同预算上限不代表实际计算成本匹配；本BP是预定标量AD基线，不代表最优PyTorch训练。DIRECT连续QP最优性仅对该固定凸问题成立，不能外推为F32离散或全轨迹NDU全局最优。最终动作质量见下一节。

| 保留的实际版本 | BP投影/128 | 科学状态 |
|---|---:|---|
| 原冷启动 | 35 | 不完整 |
| Schur/token | 60 | 不完整 |
| record-flush R1 | 56 | 不完整 |
| batch-commit R1 | 128 | 完整可比 |

最后一版仅修改证据持久化的提交边界，保留原运算、编码、读回与原记录。1,934条journal记录、10,868个有理数token、2,103个逻辑事件均到达持久提交前沿，journal fsync返回24次。原379约束、每臂240秒、128步和20MiB科学限制均未放宽；旧失败没有被覆写。

DIRECT payload为384字节/SHA256 94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf；BP为384字节/45f7fc9d9c900193e0d15f38dfe9d84dba60e2c7e555ef10a804ffb55292fea6。RESULT 18,804字节/08bad8248f0629a42c337bfc9ee329464e7c06a427ae4ebb9f13e094bb722d74。

证据：[源码](same12_batch_commit_source_v1/)、[源审查](same12_batch_commit_root_review_v1/)、[实际原件](same12_batch_commit_actual_v1/)、[完整保管](same12_batch_commit_complete_custody_v1/)。

## 2. 原始消费者：704个样本/设计全部动作相同

同一消费者对两份冻结字段各执行704次评分：新增1,408次C.score、2,816次通道点积。2,112个已存基线评分原字复用，基线重算0次。新预测先共同封存，随后才读取448个唯一标签；两字段合计708次受保护动作检查，违反为0。

| 固定数据/设计 | current | DIRECT | BP128 |
|---|---:|---:|---:|
| TRAIN384 | 346 | 348 | 348 |
| 未保护30条 | 14 | 16 | 16 |
| 受保护354条 | 332 | 332 | 332 |
| high_hazard ORIGINAL_JOINT | 22/32 | 22/32 | 22/32 |
| IID ORIGINAL_JOINT | 22/32 | 22/32 | 22/32 |
| high_hazard四个次级设计 | 各26/32 | 各26/32 | 各26/32 |
| IID原独立及Gaussian marginal | 各22/32 | 各22/32 | 各22/32 |
| IID Gaussian independent及joint pushforward | 各20/32 | 各22/32 | 各22/32 |

DIRECT与BP在全部704项上动作差异为0。TRAIN相对current均2修复0退化，相对mixed均2修复2退化。high_hazard原joint的parent和mixed各24/32，两新字段各22/32，差距完整保留。IID两个次级设计的改善来自同一镜像pair12；每家族16个独立seed pair、32条依赖flow，不能重复计作独立成功。新增盲样本0。

实际任务1a2d6245d82-2493-1697权威exit0、输出完整持久；owner收尾1.889147秒、worker CPU0.971695秒。RESULT 113,651字节/SHA256 cd0e4fce06497ad6d22f3589e7f021520e6be05011d4a7a28429939556b424dc。

此前Selected704字段的固定F32 J距连续下界小于9/2,000,000,000，却同样没有改善原joint主分析。它与新两字段的汇总计数相同，但三者尚未作逐行一致性核对。当前结果不包含概率校准、真实费用、ACT或金融NDU。

证据：[消费者源码](schur_two_field_consumer_source_v1/)、[独立审查](schur_two_field_consumer_review_v1/)、[实际结果](schur_two_field_consumer_actual_v1/)、[完整原件](schur_two_field_consumer_complete_custody_v1/)、[Selected704](selected704_actual_v1/)。

## 3. 三项精确LP：共同修复30条在当前模型内不可行

保护354条原动作会同时保护其中22条错误。因此该固定TRAIN的条件正确数上界为332+30=362；这个计数本身没有证明362可达。

本轮在原379域上加入30条分类margin约束，求解13变量、409约束的三项LP。IDEAL使用理想仿射得分；SUFFICIENT加入足以保持正确的误差余量；NECESSARY加入实际正确必须满足的条件误差包络。后两者的浮点解释明确依赖给定binary64运算与误差模型，实际后端全域绑定仍为false。

| LP | 精确最优值的十进制显示 | 迭代 | 独立核对 |
|---|---:|---:|---|
| IDEAL | −0.03168863483346947 | 48 | 全409行、对偶、互补、驻点 |
| SUFFICIENT_FP64_CONDITIONAL | −0.03168863483347131 | 48 | 同上 |
| NECESSARY_FP64_CONDITIONAL | −0.031688634833467615 | 48 | 同上 |

原件保存完整有理数分子分母，三项原目标与对偶目标精确相等，分子都严格为负。因此它们不是由超时、未收敛或近零误差推测出的不可行。IDEAL的负上界排除了该理想模型内30条同时非负分类margin；NECESSARY的负上界排除了所给条件误差包络内的全部正确必要条件。实际后端尚未资格绑定，所以actual_correctness_exclusion仍为null。

实际任务1a2d634bafd-2493-17b1权威exit0、worker回收、输出完整持久。3次LP和3次独立检查均返回；worker终态前10.217881秒，owner观察前10.351527秒，最终总CPU9.080297秒，原64秒/40CPU秒/16MiB约束未改。新增模型调用、训练、标签、F32候选和EXPOSED读入均为0。

RESULT 13,473字节/SHA256 229809167ffc7189857f1cabb9cd8240126dce220cca5cec81e5574eb69e35c3。科学清单33份原件、6,152,987字节，另保留清单自身及外部控制记录。完整大包转存尚在进行。下一步从正对偶支持追踪具体保护行、系数边界、parent预算和分类行的冲突；本实验没有求最大正确子集，也没有进行不可约冲突搜索。

证据：[冻结LP源码](decision_cell_source_r2/)、[独立源审查](decision_cell_review_r2/)、[实际结果、三份解与外部终态](decision_cell_actual_r2/)。

## 4. 原生HIA：静态fuel缺口已处理，真实执行继续

旧original379 Core的部分必经操作静态下界10,250,070已超过官方10M fuel。新实现采用2³²基数的76个u64 cell、固定系数缓存与精确进位，保留原gamma99、完整TINY、parent成本、输入输出ABI和2432位整数范围。保护中间量严格小于2²³⁰²，parent预算中间量严格小于2²³⁸³。

17个原函数完整对象及原文跨度一致；替换3个并新增4个辅助函数。独立静态操作上界8,396,239，带分项余量上界9,218,350低于声明9,250,000和官方10,000,000。该上界不代替实际墙钟或VM结果。

生成任务1a2d61ab7e7-2493-1619在原20秒/256MiB下exit0，transform1次、shape检查1次。Core585,692字节/SHA256 08b38cda3be5ed105db70e87a699a9030a3362ca0f29617d1a56cb711daadafe，9片完整核对，实际派生Core又经独立源复核。

固定21案例执行器的最终50件源码也获独立审查。计划仍为2次编译、42次VM与42次native，原240秒SDK/244秒owner/245秒外限和10M fuel保持。4个原SDK返回、8个stdout/stderr流及78个backing共13,695,760字节将完整保留。支持案例要求完整输出一致；不支持输入的中途scratch不作新旧等价声明、结果丢弃。此时真实21案例仍未执行，不能报告通过或推广到实际354行和事务owner回滚。

证据：[优化源码](native379_fuel_source_v1/)、[数学审查](native379_fuel_math_review_v1/)、[最终源审查](native379_fuel_final_review_v1/)、[实际Core](native379_fuel_generation_actual_v1/)。Guard48历史结果与原生字节缺口见历史R41。

## 5. Pocket4与全局NDU仍需真实执行图绑定

最近保存的Pocket4只读观察仍为HOLD_NEW_TRAINING_FORWARD_WINDOW，RUNNING0、COMPLETED114、FAILED2、ADMITTED0；可用内存、PSI和训练/forward窗口是实际阻断。注册的child adapter已标记action_head_trained，但注册不能证明实际服务。feed虽报告RUNNING，保存观察中7次socket连接失败、QUOTE事件0；有界进程扫描不完整。没有将陈旧注册信息描述成当前在线服务，也没有更改生产权重。

Pocket scorer3的旧32TRAIN/40ACT实验中，原、ridge和BP64的Brier分别约0.794982584、0.794974368、0.794981377，hits均9、ACT均0；目标和计算未匹配，不能据此给方法排名。72条ACT原件已齐；真实GEMM、激活与完整执行误差上界仍未闭合。

全局目标J(G)=E[G]−βΔ(√(1+Var(G)/Δ)−1)需要联合状态、转移、首达/reset、停止、费用和terminal payoff绑定。已审连续性界为|ΔJ|≤√(1+β²Δ)‖ΔG‖₂；共同轨迹在首个动作分歧前一致时，分歧概率p与payoff范围R给出R√p项。局部节点最优不能直接推出共享权重的全局最优。当前动作消费者没有评估金融NDU，不能用小代理J替代端到端收益。

证据：[Pocket观察](pocket_current_backend_metadata_v1/)、[72条ACT分析](act_captured72_actual_v1/)、[联合轨迹方法](global_ndu_dag_source_v2/)。具体旧路径以ARTIFACT_MANIFEST和历史报告为准。

## 6. 优先云资源：原Colab身份恢复，provider_open仍失败

保留原账户tomas、key hc-e02ac717f81280f73a7e2c845b31961e5177fcd6、job 9d599ea5-e960-48d2-8b46-53256978143f及原profile/code/payload/runner、60秒预算、submit_attempts=1。正常路由plan实际通过；正常status权威exit0，但返回unknown、cloud_observation=unavailable、refresh_error=IntegrityError、cloud_execution_stopped=false、receipt=null。

新窄只读adapter ledger观察1a2d63532ab-2493-17b6实际exit0。DB由原账户配置推导到 /home/qian-qi/.local/state/hepta-colab/accounts/tomas/jobs/jobs.sqlite3；phase_capture确实存在，policy与当前adapter和sink源码完全匹配。原阶段日志41,768字节、30条记录已读取；末尾为provider_open ENTER/RAISE IntegrityError。日志身份链的完整独立验证和正常原身份恢复继续进行，尚不推断provider已停止。没有补写marker、没有重提科学任务，也没有修改原key来绕过检查。Kaggle旧认证阻断仍未闭合。

证据：[正常路由与status](cloud_route_continuation_r42/)、[本轮原身份和阶段日志观察](cloud_phase_capture_actual_r42/)。

## 7. 论文与方法适用范围

已核一手材料包括[Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)、[A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)、[From Diagnosis to Repair](https://arxiv.org/abs/2612.14947)、[WeightCode](https://arxiv.org/abs/2611.25476)和[REA](https://github.com/morluto/rea)。具体来源与组件复现边界保留于历史R41第8节。

当前可支持的是：利用可解释参数域、解析结构、精确约束和独立检查生成可执行权重修改，再通过真实消费者验证。GPT规划、闭式拟合、搜索和验证仍有数据与计算成本；原ALTER仅完成闭式组件复现，没有冒称完成其整个agent基准。本轮完成的固定12维结果也不构成“GPT通用理解任意checkpoint并优于训练”的证明。

## 8. GitHub、保管和剩余blocker

DIRECT/BP全包305原件、16,133,176字节已逐片重组入Library；两字段消费者81原件、9,010,069字节也全部完成。Selected704另79原件、8,591,817字节完整入Library。小型原始结果与源码进入Git，大包保留ROG与Library，旧失败和原始返回均不覆写。

R41提交f3134c39c0b65ded431572a58855114390794b99上的[HIA native NDU bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53284154464)和[v8 canary](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53284154498)在保存查询中已success；其他CI尚未全部取得通过终态。

| 项目 | 状态 |
|---|---|
| 原预算DIRECT/BP128完整比较 | 完成 |
| 两字段各704次原始消费者 | 完成，全部动作相同，原joint主分析未改善 |
| 30条共同修复决策LP | 三项精确最优均负；实际后端解释仍有条件 |
| 具体冲突行与更有收益的状态/目标修改 | 正在追踪对偶支持与联合轨迹 |
| 原生379固定fuel | 静态优化与实际生成完成，真实21案例待执行 |
| 原生参数owner编辑/回滚 | 全状态真实事务仍未闭合 |
| 新盲样本、实际费用、金融NDU | 尚无合格端到端改善结果 |
| Pocket实际服务与后端全域误差 | 未闭合 |
| Colab/Kaggle、全CI | 按实际错误继续恢复，未宣称可用或全绿 |

研究持续推进，未声明连续20小时已经完成，也未把这些局部结果称为全部blocker关闭。
