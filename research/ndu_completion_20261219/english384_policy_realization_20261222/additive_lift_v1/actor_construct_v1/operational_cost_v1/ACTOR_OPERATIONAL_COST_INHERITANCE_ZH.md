# Actor 同动作与原 NDU／风险／时钟的继承边界

## 1. 结论与实际范围

原 common-clock profile 已为每次 router/critic 查询预留8个critic HEAD和4个control读出。新actor正好实现这条原查询算术路径。在同一固定费用模型内，不能再把这8个HEAD当作8个task-output HEAD重复加费。

240行Reader/selector资格仍只验证固定公开输入上的动作实现；它没有执行完整服务状态机，也没有证明真实部署符合原duration=1或无新增加载、调度和失败成本。因此score-erasure操作等价不能自动写成物理部署的零额外费用/时延等价。

本报告仅使用缓存源码及保留图字段，0新actor/Reader/DP/flow/训练/H调用。Root通知retained verifier唯一执行通过；本作者没有再次执行它，也未把该通知冒作另一次独立actual读取。

## 2. 源码和原账

固定actor源包cb908a7677b25223e9579304bdba45d0f5f09c03。关键原件：
- common_clock_reference.py：18142B / 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed。
- english_pair_fit.py：10797B / 6daad6bb2cff740ec70d4383c770e07ec0cc4a2e24c282e6c7bc4f39549a25b4。
- actor_reader.py：6124B / 66fadc253e3c445684473d6001d0bd4ade86e257234d393c359042290d166c52。
- CONTRACT_ZH.md：9865B / ab993f50d37b29d4fa84d59c7574a2069493e0c1bfce3486016d0d9b4672ad2e。
- BUDGET.json：2979B / 830ff6cd1e33c99276864c9b06586141ef24d06392960e60e792e8d44e5b97f0。

reference第12—22行：post-prefix deadline=9；五维资源为(encoder,task_reader,critic_reader,control,preference)，总额(4,2,24,12,2)。router/critic均占(0,0,8,4,0)。

start_next第247—276行完整预留该向量、增加query次数，并固定duration=1与held_P。finish_success第287—327行结算used/held、clock加1，只有收到4分数才进入select。selected_action第330—340行要求paid returned query；unique legal max，否则slot3。commit_selection仍把root槽0解释为收费后的compiled-LR，不能换成免费fixed_LR comparator。

terminal_reference第381行起的费用为
encoder/32 + task_head/1024 + (router+critic+preference)/4096。
8+4是同一query服务内部资源，并非8个task_head/1024。router≤1、router+critic≤3是原账限制。

english_pair_fit.critic_projections（第213行）遍历4动作×2侧；critic_scores（第218行）做4个control和第三次含bias的RNE。新actor_reader从8个真实HEAD重载同一系数并复用原函数。

read_all直接使用保存的select状态，末尾明确transitions=0、flow=0、selector=240。1920个HEAD及960control是240点离线资格总量，不是某条在线路径的全部调用。它未通过这些返回完成start_next/finish_success生命周期。

保留图queried节点0已声明router、duration1、held=(0,0,8,4,0)；choice节点1的ticket_kind为offline_oracle_symbolic_not_actual_model_readout。nominal_failure_law=null不能被升级为实测无故障保证。

## 3. 同策略继承的精确条件

固定同一有限根law、条件分支核、原任务readout和assessment。原表策略pi与参数策略hat_pi须满足：

1. 完整可达公开输入与legal mask上返回相同slot；主张全候选图等价时须覆盖全部相关choice。
2. 擦除raw score和模型内部审计字段后，公开历史、任务包、P/held_P、clock、used/held/remaining、paid/committed outputs、pending service、合法菜单及下一状态相同。
3. 原task HEAD及预测不变。8新HEAD仅作critic排序，不能替代任务readout或P。
4. 新查询占用原8+4资源、duration1及query fee，其他服务、prefix、setup/失败/中断口径相同；没有未登记在线操作。
5. 新score/内部投影只依赖当前已可见输入和固定参数，不引入未来包、标签或audit ID，且不改变条件law。若下游另用raw score决定停止、预算或P，须另证。
6. 共享key始终使用同一actor；不能按节点ID换参数。

由前向拓扑归纳，匹配状态中的服务核、返回、预留和结算相同，choice选择相同后继，故每world操作轨迹、任务输出和终端错误相同。终端费用及assessment也相同。

再反向归纳：terminal值同，choice选同后继，service使用相同条件均值及同held_P、duration的F_E，故所有节点值相同。真正起点须保留完整prefix递归运输，不能以无条件平均取代。逐输出risk由物理law的tower相同，不由NDU变换代替。

因此定理只需要操作状态/收费同态，不需要raw logits等于teacher Q或新旧logits相同。240行slot全匹配建立一个重要前件；它不单独证明第4项的实际部署事实。

## 4. 已覆盖与未覆盖的成本

在本固定profile内，新权重实现的是原已收费query，不新增一个无账本查询层。以下工作必须另按真实范围表述：

- 本次势训练、三Gram、scale、导出和240点资格是离线构造工作。若目标仅评价参数冻结后的推理，须明确离线边界；若评价含训练的完整程序，就须一次或按已声明摊销计入。
- 模型加载、artifact验证、搬运、调度、FFI和失败清理，只有原服务价或共同setup明确包含才算已覆盖。
- 参数角色/字节相同与算术循环数相同不证明相同墙钟时间或故障law；600秒H帽、整次构造0.864秒和retained checker11秒均不是duration=1的标定。
- 两个真正task-output HEAD、preference、refine和2个prefix encoder继续原账，不能因actor构造成功而移除。

可安全称“在原声明query成本/clock profile下实现同一固定表策略”；尚不能直接称“真实完整部署已零额外成本并保持收益”。

## 5. 纯费用扰动界

原流是F_E(y)=4Ey/[4+(1-E)y]，E=exp(4ad)，y∈[-4,0]，不是现金平移算子。额外费用若计入终端账，须先从终端G减去K再递归，不能直接在根减K，也不能因为两个程序都付K就声称差值不变。

假设K(world)≥0，仅增加终端费用，不改动作、law、任务输出、clock、P和可行性，且新旧值同在[-4,0]。由单调性反向归纳d_h=V_h-V'_h≥0；再用
F'_E(y)=16E/[4+(1-E)y]^2≤E
得到service的d_h≤E_h sum_o p(o|h)d_ho。沿有限树展开，

0≤d_root≤E_mu[Gamma_terminal K]，

Gamma为原路径祖先E之积。故最大Gamma≤Lstar时loss≤Lstar Kmax。

原profile的2段prefix总指数2/16，post-prefix最长9且4a≤3/32，完整路径指数≤31/32。因此Lstar≤exp(31/32)<3，可用loss≤3Kmax；Kmax>0时可写严格小于。原最多3次query，若每次额外费κ且setup费κ0，则Kmax≤κ0+3κ，充分界为3κ0+9κ；这不表示每path实际恰好3次query。

盒条件必须保留，例如逐world K≤4+G。超出共同值盒不能继续套原导数界。共享actor不需重新优化或拼接，因为这里仅评价同一完整策略。

## 6. 时延扰动与严格改善

同一held a服务延长δ≥0时，
∂_d F_exp(4ad)(y)=aF_exp(4ad)(y)[F_exp(4ad)(y)+4]，
绝对值≤4a。

假设延长后仍是同一轨迹、分支law、任务结果和held_P，全部服务可完成，actor输入仍有相同动作保证，并且新旧值位于共同盒。令E'=E exp(4aδ)。分解
F_E(m)-F_E'(m')=[F_E(m)-F_E(m')]+[F_E(m')-F_E'(m')]
给
d_h≤E_h sum_o p(o|h)d_ho+4a_hδ_h。

K、δ非负保证子差非负；若允许有符号变化，应另用绝对值包围，不能直接沿用这条单侧式。运输乘子是原duration的E，不需把额外δ再次计入祖先放大。

同时有终端费用时：
d_root≤E_mu[Gamma_terminal K
 +sum_{h在原path}Gamma_before_h·4a_hδ_h]。

原Gamma<3、a≤3/128且每path额外总时长≤Dmax时，粗上界为
3(Kmax+3Dmax/32)。

这不是原9时钟profile自动许可额外δ。实际时间增加可能改变clock/P年龄、legal菜单、remaining、32control及deadline。一旦改变，旧240行覆盖和同动作前件可能失效，必须按新输入重新接合。末服务原本正好到deadline时，任意正δ都可能使任务缺失、风险从0跳到1；不能以“δ小”套不变轨迹界。故障/观测law改变也不在本界内。

若原完整起点的策略下界为L_pi、比较程序上界为U_base，新实现损失上界为B_pi，则
L_pi-B_pi>U_base
足以保持strict lift。未知费用/时延不能填0。若baseline也改实现，须分别界定；Riccati下共同费用不自动抵消。仅给baseline加非负纯费用而其他不变时，原U_base仍可保守使用。

相同任务输出和完成状态、相同物理law下，费用本身不改变错误，risk精确继承，即使NDU下降。时延、预算、失败或观察改变导致输出不同后，risk不继承；utility小损失也不能替代风险门。

## 7. 最小真实接线

沿原query slot实现：
start_next预留8+4与held_P → 固定8HEAD+4control → finish_success结算 → 原selected_action/commit_selection。
原task HEAD、preference、refine和prefix不变。不把240点离线循环当一条online rollout。

需据实绑定：8HEAD角色和encoder identity、当前800输入和mask、query ticket、开始/结束状态、真实调用/cleanup及声明服务成本与时长的意义。若采用更细实测资源或物理时间，新增setup/query开销应用明确surcharge或新profile表达，不能用score-erasure隐藏。

目前结论限于有限FIT64固定公开策略表示与整数参考实现；不能升级为自然多模态模型、原生Cell live或物理价格已闭合。本文未新增数值执行。ep11仅对非负K/δ下的局部递推和原Γ运输作纯符号交叉确认，不作为本源码全文同行审阅。
