# 下一项真实 PEN critic 实验：固定前缀、外部目标与三种续行
状态：source-only proposal；没有运行模型、训练、资格、H 或候选 JS。本文不改变已完成的 point、40-state joint oracle、旧32项实验或其门。

## 1. 要识别的缺口
原联合 DP 的效用是固定 count 表，能验证调度和预算机制，却没有证明该表预测真实 paid logits 的任务效用。
本次只问：在同一个真实、已计算的两输出前缀上，固定 critic 能否正确比较有限三个续行；标签不进入在线选择，decoder 不被免费预读。
这不是连续 HJB 的数值收敛实验。当前 PEN 固定 .2f32 point、完整16字节输入、无已实现内部随机驱动；跨样本不确定性不能冒充内部 Brownian。

repository_audit_v3 已接同一实际数据/训练来源工作。本文件沿其共同 k=(4,4) 和三菜单提纲约束接口，不另造冲突的 split、模型或运行器。最终输入行身份、训练/校准集合、真实标签及其 source pins 尚待该包完整冻结；缺失时不得启动本实验。

## 2. 固定模型与信息边界
模型文件 hcsn-pen-phase-v1.bin：
- Git blob e75366b67a654351bd60cf94fa97cd354c2aaf4c，
- 10664 B，SHA256 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74。
公开八行 fixture：
- blob 361bf740aecac3d2cac2cb0a875ad314fe7c86ed，
- 500 B，SHA256 284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10。
该八行末字段是 scalar 预测，不是真标签。不得从它反造 correct target。
同行报告模型610个权重与原保存 state 逐 F32 字相等，tra7494 用于训练/归一化、tes3498 已多次暴露；这项来源报告需在最终数据包给出精确不可变 pins。本提纲不把未经本包重读的报告升级为新独立审计，也不称 tes 为全新留出。

原输入字节、模型、mean/scale、数值库和 tie rule 固定。共同前缀必须包含两个 child 各自实际 voltage/filter/sum/last，共192个 F32 字，加 point/paid/余预算和已绑定的原输入身份。
同一输入下 k 固定可确定机器 state；不同输入的相同 k 不保证同任务值。
在线 critic/actor只能使用公开输入、这些已生成状态、当前预算和已付费输出；不得输入标签、从离线表查询未来 logits，或用样本ID作为隐藏答案键。

## 3. 明确的固定续行菜单
到达共同状态 k=(4,4)、两输出未 Emit、还可分配4个 point时，只允许：
A=(8,4)，B=(6,6)，C=(4,8)。
每个 action 描述完整后缀顺序、最后两次 paid Emit 以及失败/期限规则，不能只给末 count 而忽略数值顺序。
顺序固定为：先完成输出0所需新增 point，再完成输出1，再 Emit0、Emit1。若要测试另一执行顺序，应另列完整动作并独立计费，不能默认为同一 option。
所有完整轨迹总计12 point和两次 paid readout；每次 readout仍固定分母8、480 head FMA和24 feature division。所有正路径都保留两 head 储备。发生 failure 不条件化删除。

当前 API没有因本提纲自动获得可复制 continuation。若没有已审的 exact fork，三菜单离线取真值必须用三个独立会话重新开始：
- 每个会话两个 child，从原输入推进到(4,4)，逐字核共同192字与其余状态；
- 再运行该预定后缀与两 paid Emit；
- 原全段/前缀都实际计费。不能仅在工作账上“共享”却执行三次，也不能拿旧完整 predict 的未付费中间量作为在线 state。
若以后实现 fork，须另核全部私有 state、余额、费用、冻结epoch及 no-extra-compute，另定 profile；本方案不预先扣除那些费用。

## 4. 外部 terminal与根目标
本候选仅在 Root 明确接受一个新诊断任务 epoch 后使用：
q_i = 1{固定 paid logits 的 argmax 等于真实离线 label_i}，
r = (q_0+q_1)/2，
M_a(s) = E[exp(-5r) | 共同可见 state s, 完整续行 a]。
固定 tie 用最小 class index。r取0、1/2、1，因此
M_a = p00 + exp(-5/2)(p01+p10) + exp(-5)p11。
这里必须是两输出的联合正确性 law。除非另外证明条件独立，不能用两个边际相乘；更不能平均两份 conditional CE来代替共同 M。
这是一种显式 eta=5 终端 entropic 诊断任务，不是将自由效用参数联合训练，更不是一般 z/u recursive driver已校准。

对一个固定且标签已经离线揭示的输入对，真实生成路径确定，观测 r_a 为单个有标签评估值；它不因此给出总体 conditional p。
在训练样本分布上拟合 M_a，需要明确抽样/配对/过滤合同。一次固定输入对的三个观测只提供有限机制比较，不能识别整个输入域的条件矩。
原 root 输入测度及同μ四门不变；此处局部改进不是整个P/C目录已可行。真实 physical价、selector/critic加载、walltime与失败价未绑定，不能把这个 task M 当完整成本后的NDU。

## 5. Critic只逼近固定目标
优先复用同行已提出的 learn-only ridge、lambda=1、三个 action conditional moment输出，不更改 generator。
最终 feature须在看评分结果前冻结；最直接的合法输入是共同192个已生成字及声明的公开坐标。若压缩特征，则必须把状态混叠保留为可反驳假设，不能把 encoder充分性写成前提已获证。
训练 target只来自已支付完整路径、真实标签和固定 r/eta。可在训练集合上使用非平凡 continuation bootstrap，但终端 target不能由同一个 critic自报。

ridge 的三个输出不天然是概率、正矩或在[exp(-5),1]内：
- 预测可以作为排序提案，实际 score仍用原目标；
- 若将预测投影到该已知矩区间，只是critic数值profile，不改true M，也不以projection证明误差小；
- 比较必须保存未投影预测、投影、实际误差及可能rank变化；
- 不从结果中选择更有利的lambda/特征/输入/终点。
训练、校准与机制评价若复用已暴露数据，明确标为 exposure-aware benchmark。独立总体/泛化声明必须等真实独立样本及相应统计条件。

部署时 freeze critic、模型、任务及所有feature定义。只在共同prefix进行一次三action预测，选择最小预测M的合法action（tie固定）。不读取任一尚未执行的paid head或离线oracle。

## 6. 可实际反驳的接受/失败门
先冻结actor，再从已支付三后缀原件做有限完整菜单验收：
1. 三前缀的192 state words、预算/phase/model身份完全一致；不等即失败，不换allclose。
2. 每个 action的所有目标、费用、failure输出完整，不缺分支；没有true label则不评correct。
3. target/driver/eta、tie、rootmeasure同一任务epoch；任何自改常数/尺度立即拒绝“改进”解释。
4. 对同一有限菜单给每个M的认证区间和critic误差界，严格保留exp库/数学exp的实际语义差别。未知数值误差不得置0。
5. 资源逐分量检查，最后Emit储备和额外critic/controller操作单列；无物理价则只能报operation可行。
6. actor argmin缺口对这三项完整菜单计算，不能用被资源删掉或隐藏状态才可选的动作作为max/min。
7. 只当同外部目标下新旧差的保守下界严格正且资源门全过，才记有限目录改进；否则记未获改进保证并保留旧policy与原不利结果。

若有限菜单中 |Mhat_a-M_a|<=e_a 且选择近似argmin gap<=alpha，
M_selected-min_a M_a <= e_selected+max_a e_a+alpha。
证明：插入selected预测、预测最小值、true最优对应预测，三次三角不等式；此式只使用同一可行菜单。
与incumbent o比较，可用
M_o-M_selected >= Mhat_o-Mhat_selected-e_o-e_selected。
两者严格正矩时，实际CE差为 log(M_o/M_selected)/5，用真正正的分子下界/分母上界给认证CE下界。负或未获正下界不叫改善。
一般递归NDU替换为主文(17)/(21)及原近似改进合同；不把这个moment线性例子外推为所有driver。

“拟合loss下降但有限菜单未改进”“count-only特征无法分辨同count不同input”“三选项全相同”“最佳action撞资源门”都是有效否例，不补挑样本。
若只有一个输入对，所得三值无法证明状态特征充分或独立任务准确率改善；报告必须直说。

## 7. 固定前向工作与仍缺的收费
上述无fork、三条完整轨迹方案的已知最坏操作账为：
- 6 child begin；decay exp6；
- 36 point，864 cell advances；input normalization72，projection FMA864；
- table FMA1728，sigmoid1728，shape exp864；
- hit ln、hit exp、hit expm1各最多864（按实际分支保存）；
- 6 paid Emit；head FMA2880，feature division144；
- finite-boundary checks3456。
一次共享模型load的48个softplus单列。这里复用现有point15槽定义；不把各类非线性合并成FMA。
三会话192-word共同prefix记录、输入/权重哈希、日志、控制选择、critic dot/solver及任何训练forward另记，不能借“轻量”省略。
如果最终runtime独立跑一次冻结policy，另加2 begin、最多12 point、2 head及一次critic三action调用；不免费引用离线三后缀数据作为在线执行。

这些是源推导上界，不是已观测计量；所有新actual字段为null。实际dtype/shape归约/依赖必须绑定原point代码；无数学上限就不得填物理总成本、总墙钟或绝对NDU值。

## 8. 数据与执行前置，不新增wrapper
复用已实际point/portfolio的隔离workspace、有限Owner/Reader/费用接口；本提纲不创建或授权任何H。
最终源须由Root在接收同行数据包后固定：
- 两输入具体索引和选择规则；不按未来label/收益挑选；
- 原train/calibration/evaluation样本与真实label的完整pins、暴露历史；
- ridge feature、全部训练样本/步数或精确解法、终端锚点与原模型source；
- 各完整suffix次序、费用/状态输出、数值库及误差计算；
- 固定“成功/不获证/失败”门及输出schema。
缺项不填合成值，继续保持proposal。现8公开fixture和两个已观测训练context均不能变成新heldout。

## 9. 与本次QVI源码的关系
finite_jump_backup.js与qvi_fixed_witnesses.js只诊断比较性、共享noise、资源缩放和utility anchor的代数边界，不执行上述PEN实验，也不训练critic。
本稿提出的真实prefix接口检验“实际状态→固定任务critic→付费控制”的缺口；主文连续QVI仍需另外的filtered model、全噪声表示、停止边界、h族和全域误差条件。
