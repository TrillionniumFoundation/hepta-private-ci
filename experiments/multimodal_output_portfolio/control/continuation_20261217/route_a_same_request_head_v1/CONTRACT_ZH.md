# Route A 实际同输入 scalar 调用：源码候选合同

状态：仅源码/静态文本候选，未 AST、import、编译、运行测试或模型。ROOT 独占应用、工程门、H 和 ref。
基线 c1c36c8752b350a8a3be16cf2aa52e0cc440279a；最终设计97851c1d527cc25126e6ff1b241f7ee5ccd9965c及独审970223cbc5cce3e3c819ab379c3b1f075a5f7b71。
本包不改 Z 两源、冻结四臂、已排队工程事件、依赖、权限或原 journal wire。

## 1. 实际 caller 与共同输入

新增 RouteACellInputV1::execute 真实调用 enter_cell_step→infer_cell_with_clock→decide_cell→commit_cell_step。
其中私有 BoundHeadControl 由当次真实 Prepared 建立完整 expected feature request；先与收到的完整 request 全等比较。
它实际调用 CellHeadV1 的 checked i128/Q24 数值核，然后才调用所供真实 NeuronInferenceControlPort；不是创建假 SharedFeatureBatch/伪 encoder forward。
原 head::evaluate 共用提取后的31行算术，旧 shared-batch 绑定、action digest、输出检查保持。
scalar 成功与原 native Result 分别保留；scalar 失败不派 native，但真实 head 工作及错误仍在本次观察中。
新增调用路径明确存在；canonical Agentd 默认生产入口没有在此包被自动切换，真实 raw producer/host artifact 准入仍须接入。
这不是仅增加getter，也不是已闭合四媒体生成、训练导出、Group决策或全局NDU。

## 2. profile、角色与状态

新profile = 原F32WordCellProfile + n + 新后缀域；D_A=D+5n+9≤512，5≤n≤256。
后缀为presence、五个实际n维状态、两个u64各3个BE24 limbs、projection_count:u32的2 limbs；None全零。
sparse.rs仅增29行crate-private追加方法，检查原digest/长度/范围/activity/eligibility-L1，不开放checkpoint构造或修改。
实际owner frontier/context检查仍在原prepare内；新数值向量将projection_count显式绑定，不修改旧checkpoint摘要域。
新bundle在任何owner准入/dispatch前要求n等于native.width及runtime.state_width，None首轮也不例外。
head的cell/generation/encoder/width/action-count均核；定义的encoder/schema/宽度必须等于新profile。
角色依赖顺序为profile→scalar head→derived bundle；derived bundle包含原drive definition的完整semantic digest与scalar head参数摘要。
原runtime.head_digest继续表示drive角色；调用者必须让真实owner准入bundle.definition()，构造器本身没有授权效果。
base.bind仍核原words、generation、完整ordered mask、字节长度、时间和remaining；不截断或以hash替代实际feature。

## 3. 成功、失败与只读恢复

RouteACellAttempt保留原Cell Result；OwnerAfterControl的原错误/原返回不剥离，旁边保真实同请求scalar观察。
观察含完整feature request、bound scalar结果或具体head错误、单次scalar单调elapsed、原native Result（如实际调用）。
elapsed只覆盖scalar算术及结果绑定，不是CPU/RSS/全部分配；原native receipt的时间、成本、摘要不改写。
prepare/复制/raw producer工作及完整内存成本未实测；未来NDU费用必须补齐或保unknown，不能从本返回自动补0。
原admission后的dispatch时间门仍实际采样；native控制口须在scalar工作后再次检查自己的lease/deadline。
观察时remaining不被重写，不代表排队后永久可行；commit采样不保证后续fsync/ACK/effect时仍有效。
完成后的execute重放只回原durable CellDecision；没有新head/control/写入，历史scalar缺失不会重新计算。
recover必须显式持有原私有scalar观察，全等核原pending request及bundle，且scalar成功、native调用已发生。
随后仅调用原recover_cell_inference，用pending.snapshot重建、核完整request/deadline并读取原native结果；不重新执行head或native。
原观察目前不durable，也没有序列化构造入口；进程终止丢失它时，scalar仍未知，本包不伪造恢复。
未测queue仍UnmeasuredQueueCost并保pending；panic/强杀不保证返回观察，错误本身不证明无工作。
新增scalar的action_logits不改变原decide_cell策略；旧drive/confidence不当value/uncertainty，非负uncertainty仍不是误差覆盖保证。

## 4. 两个必要真实 fixture 叶（尚未执行）

route_a_head_consumes_owned_state_and_replays_without_redispatch：
真实CellOwnerJournal+FileAnchorWitness，显式人工projector/head，D=43、n=5、D_A=77。
第一次从None完整77值比对，并核head实际消费与native control所收完整request相等；手算value raw=Q/2+90。
drop/reopen后同operation仅重放，journal字节不变；改变prefix冲突；第二operation从真实checkpoint取全五向量/limbs，value=3Q/2+90。
两值差Q来自实际temporal[0]，可检出“状态只入摘要没入head”；另检查None首轮错n/encoder拒绝与dispatch过期不计算head。
route_a_retains_head_work_and_native_errors_without_redispatch_or_cost_zero：
native返回Indeterminate但原receipt可只读恢复；保原head观察，跨journal重开，恢复不重派且过期强制abstain。
实际journal委托wrapper仅注入post-control queue写拒绝，要求OwnerAfterControl保原Ok receipt、scalar同时保留；重开后未测queue仍拒绝且不read/redispatch。
fixture是接口/生命周期回归，人工参数不是自然模型训练或科学收益；旧Cell/F32/Sparse/head测试全部保持。

## 5. 差分、工程与未闭合事项

五Rust共77,481 B；新增core322行、tests289行；原sparse只+29、head提取共用核净+7、lib只+6。
完整差分+671/−18（含算术块移动），合同另计；无Cargo/BUILD/new dependency或include-data。
现sparse原551行，追加放在其私有字段impl内以免开放字段或复制状态内核；新核心322行低于500。
ROOT应另冻真实source后的whole codex-hepta-neuron正常test→scoped fix→fmt，绑定两个新叶及原相关叶；本包不启动或宣称通过。
仍未闭合：authenticated大encoder producer、真正共同训练权重、scalar耐久读回、完整费用和Group consumer、媒体decoder/停止与共同噪声合同。
本地数值接口的确定性不推出信息充分性或全局近优；既有common-profile/global residual义务不填假值。
