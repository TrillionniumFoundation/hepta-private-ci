# 冻结 task decoder 与公开信息 Bayes 下界

## 范围与证据

只核已接受 FIT64/common-clock 源码、已有公开 packet 结构和 Root 返回的终端统计。
无新 Git/H、encoder、task-head、训练、teacher、policy oracle 或 flow 调用。
56-cell 实际统计由 Root 在其已验收完整图上计算；本 agent 未重新读取该6.38MB原件。
本 agent独立核了关键源函数，另实际完成一次纯公开数据整数模秩检查。
结论限定 uniform FIT64 和已声明成功服务 law，不是总体 Bayes 风险或生产泛化结论。

原图：blob a43374a736bd27cc74cfe3710dd5a77849de6eae；6376979B；
SHA256 2f5501706b13eeb33b79fd33de6ee1b649a4e1fec7cec74093505a87f426df09。

## 二元标签、原共享任务头、风险

REFERENCE_OBJECTIVE.json 明确任务是两扇 named gate 的最终记录状态：closed=0、open=1。
common_clock_inputs.load_saved_inputs 从原 fit.outcomes.jsonl 的 terminal 读两个0/1。
episode_id只是离线核对键，不是运行时特征，也不是任务类别。

english_pair_reference.task_fit 使用64world×2side×2level的256个原384维packet。
每个 target=(2*y-1)/16。一套共享 W,b 分别导出左右TASK_HEAD，两个value_q24和bias_q24严格相同。
task_catalogue 存原整数head结果；预测为 int(score_q24>0)，零分判closed。
common_clock_reference.terminal_reference 中，已返回risk为输出与标签不等的指示；
未返回包括Abstain一律risk=1。terminal utility为两错误之和的负值再减已结算名义费用。

因此已证10/64、11/64首先是冻结task decoder与原合法动作流程下的风险下界。
它自身不证明任意使用同信息的decoder也必须犯这些错误。

## 可观察分组没有混入标签或world ID

以下是 common_clock_graph.PhaseGraph 的实际源语义：

1. __init__ 对所有world核同一 p_table[history]，故state_view中的true_P在本profile是公开history的函数。
2. 同原始text必须对应同384 packet，同384词必须对应同保存task score。
3. root_partition只取两段prefix原文、side和确定性prefix packet。episode ID仅进入support。
4. event(payload)按canonical(payload)去重。event ID仅编码公开payload等价类，编号不新增统计信息。
5. node key=canonical([program,events,state_view,query_x])，不含support、label或episode ID。
   同key的support相等断言是接合检查，不是以隐藏标签另划cell。
6. 每个service的split key只有state_view(after)、公开event序列和query_x。
   world ID仅用于累积同key成员、核分支质量守恒。
7. Refine在返回时披露该侧full/continuation/packet；head是当前packet的确定性score/bit；
   preference是固定公开history表；所选动作本身公开。
8. labels只影响terminal离线assessment，不影响此前transition或partition。

state_view的clock、ledger、outputs、queue、program、status等都是公开动作/返回的递推。
固定LR程序没有choice，first_error=None；其内部state不会提供私有细分。

## fixed_LR终端与最大公开信息

定义Imax为I0两段prefix及side、左右Refine返回的full/continuation、这些文本的确定性packet。
fixed_LR_emit在prefix后执行fullL、fullR、headL、headR，并在原deadline内交付。
终端transcript保留Imax；其score、bit、P、clock、ledger和状态均由Imax与固定程序决定。
故固定LR终端partition与Imax的partition相同，既不遗漏旧I0，也不细化到隐藏标签。

原策略只能依不同顺序看到Imax的一部分，再附加已知确定函数和自身公开动作。
此命题限定冻结成功服务law，不含未知失败过程、额外外部信息或另一个I0。

## 从已接受risk恢复经验Bayes计数

对完整交付cell，质量n、预测b_j、条件风险r_j：
e_j=n*r_j为整数；label=1计数n1_j在b_j=0时为e_j，在b_j=1时为n-e_j。
无需恢复每个audit world的label。
该cell任意二元decoder的最小错误质量为min(n1_j,n-n1_j)；求和除64。
随机化不能进一步降低这个条件0-1最小值。
两个输出函数可独立选多数类，所以联合公开信息decoder能同时达到两个坐标floor。

Root实际：248路由节点，56终端cell（48×mass1、8×mass2），恰覆盖64world且不重叠；
原错误质量(10,11)，上述min之和(0,0)。
结合源码partition证明，有限FIT64最终公开信息没有剩余标签歧义。
10/64、11/64不是原始信息本身不可约的下界。
这还不是原共享384仿射+C+Q24任务头的0-error证书，也没有部署lookup。

## 原384任务接口需要另行聚合

任务head仅接当前一侧384词，不接另一侧、raw text、history、side ID或audit ID。
所以联合transcript的0不能自动升级成原接口的0。

从固定LR各terminal的encoder_return(side,level=1)[4]取原384词，再重聚合n、n1：
- 联合full384+384检验encoder压缩后是否仍区分标签；
- 逐侧full384检验单侧输入是否混合相反标签；
- 共享384 decoder必须跨side对同词作相同输出，不能暗中允许两个不同classifier。

设共享key x的两侧计数为n_s(x)、n1_s(x)。
各坐标放松floor是sum_x min(n1_s,n_s-n1_s)。
同一decoder能同时达到它们，当且仅当没有任何key的左右严格多数类相反。
共同最小总错误质量为sum_x min(n1_L+n1_R,n_L+n_R-n1_L-n1_R)。
这些仍是任意可测decoder放松，不是仿射或定点可实现证书。
缓存纯函数reaggregateFullTaskInformation(terminals,events)实施此闭式统计；尚未对实际图执行。
调用者先绑定原图pin和已核终端可达闭包；分组只用公开原文或384词，ID仅核覆盖。

## 本agent实际完成的公开packet/rank检查

从已封PUBLIC_PACKET_RANK.json的240 choice绑定与原controls[3]/[4] refined flags：
左右各16prefix、32full；每侧prefix/full无词值别名；64个full跨side全部不同。
实际检查480个side-membership、64个完整384词分组，无标签输入。

合并64×384 full整数矩阵一次65521模高斯消元：
rank64，首64列minor determinant mod65521=39954，行交换0。
254次试除验证模数为素数；1920次逆元幂乘、22560次归一项、732480次消元项。
所有乘法严格小于65521²<2^53，V8整数运算精确。已缓存完整可读源码及结果。

所以一套无界连续共享线性head可对64个full packet指定任意响应。
若Root聚合确认每个full词标签纯净，连续符号分类可统一正缩放进原L2球，bias可取0。
不能据此称Q24可行：过小响应可能舍入为0，必须另外给出定点margin、原C和真实reader证书。
也不能据秩声称旧200步平方loss已充分，或保留其目标±1/16幅值时必满足C。

## 新head的状态影响与最小重评估

common_clock_reference.start_next禁止paid_mask非0时再router/critic。
common_clock_graph.query_input强制paid_mask=completed_mask=0。
EmitPair固定headL→headR后terminal；第一头之后只有第二头，没有后续query。
所以新task score不进入后续query_x32，先前actor决定保持原输入与路径。

但paid_head_return的score/bit、state.outputs、terminal risk和utility确会改变。
旧完整图的事件/状态字节及pin不能照搬，旧NDU/Q/风险最优值也不能继承。
可最小化为重新物化受影响的head返回、下游状态和terminal assessment，沿同law重新备份flow；
无需为此重复encoder。若要求新policy最优值，才需在新值下重新解oracle。
仅换完整LR的head时，先独立评估固定LR足够检验新的decoder质量。
旧adaptive policy涉及prefix/full组合，full-only0不保证其prefix输出改善。
现有已接受actor、旧负结果、旧taskhead与价值证书保留原字。

## 精确缺件与下一接合

本agent无实际完整graph，只缓存source、公开packet/rank、actor88输入和Root56-cell摘要。
Root已有图时，可直接从56终端按实际384词重聚合，不需新外部读取。
若从原数据重建：
- fit.owner_inputs.jsonl：59232B，SHA256 b6e9d1f7c0a7b2509179de5efbfdd056ae5162b7249b8155799c279b5ab2f5d7。
- fit.outcomes.jsonl：10112B，SHA256 212fc39fffc004c3b99c7a5ee80ea7baee4f7d4e275e285104c32390fd98898b。
- FIT_TASK_SCORES.json：3027B，SHA256 6234212b5686546b156b2f6cb6cbac49f4d9d4b40b3632427c44ed1fbd46b651。
- FIT_ACQUISITION.json：47188B，SHA256 35f33c2d68561f99813e6500ab5f289475900e88515bb22c19579d1221f06101，
  逐world/side/level绑定原256packet。

原路径/dev/shm/ndu-english384-reference-282018167c22-v2/run_v1。
archive映射blob90e0910f6fd0a6bbf858c31e20a00241c7e14d7b，2037262B，
SHA2561ee3c8aa31823c74f9cf929aba60d7adc16996a549fa36f0ce2710feefe18148。
本稿没有请求或自行执行这些读取。整数监督只供离线FIT64，不是部署actor或task reader输入。
