# 实际 owner Rust point 到严格经验区间的绑定

状态：源码准备；尚未执行这批新增 Rust 或区间接收。原 59-pass 只属于旧 bc45090。
本包同时接入已独审的 controlled owner-fit 生产入口；不将其称为完整 CellUpdatePort。

## 1. 实际来源与观察接口

FrozenOwnerTerminalJointV1::observe_numeric_from_owner_v1 只接收原私有候选、真实 LedgerWriter、action、证据时间和原 WorkControl。
它调用一次原 evaluate_terminal_joint_from_owner_v1，随后从这一次的实际 estimate 导出 count、Q32 raw reward、η 和 point 的原 F64 位字。
未接受 caller prediction、外部点值、外部 continuation、预训练 artifact 或 caller cost。
该特定 owner profile 的唯一终值边界 continuation 精确为正零；每个原子必须仍指向私有边界。
导出之后再次重验真实 owner dataset，并在同一个 deadline/cancel 下检查结束。

原 owner 最终使用检查、原 atom/配对关系及 DENY_ALL 不变。观察对象只返回不可变借用，原 estimate 的 numerical_error_bound 与 population_error_bound 继续为 None。
公开的派生记录可以被外部复制或伪造，脱离实际运行与源码身份时没有来源权威。本门必须同时接收原运行回执、原日志及对应源码。

## 2. 精确数值与身份

参考输入只含正整数 count、reward_q32_raw、continuation_f64_bits、eta_f64_bits 和 point_f64_bits。
位字是16字符小写大端hex，避免十进制浮点往返；原 reward 使用 i64 十进制整数，精确实数为 raw/2^32。
eta=0.7 的测试使用它的实际 F64 位字，不能改成精确 7/10。参考目标把 reward+continuation 当精确实数相加，因此 Rust 加法的舍入也计入最终误差。
JSON只编码整数和固定hex，不嵌入未转义任意ID；最大192KiB。完整输入SHA256与实际 owner output digest一同进入新 observation digest：

    SHA256("hepta.owner-terminal-joint.numeric-observation.v1" || owner_output_digest || input_sha256)

独立接收应从原日志重建全部6条，核原输入SHA，再按真实 Rust 定义重算 joint atom estimate、两action model、target、point output、owner contract/binding/output、observation。
StableId使用u32大端字节长度；pair集合先u64数量，再按原 outcome ID 顺序逐字段编码。不能把所有长度统一改成u64。
source 的 probability_q32_raw 仍为最大余数近似，严格CE参考只用整数count/N。
全model摘要需要两个action完整来源组；不能只用某一action摘要代替整个model。

严格参考使用已冻结 empirical_entropic_interval.py 原源：192bit网格、exp40/log96、固定域η∈[2^-10,16]、η跨度≤32、N≤16384、K≤1024、成功宽度≤2^-100。
它的旧门不重跑。新门仅对本次真实Rust输出给严格CE与point绝对误差区间，区间很窄不要求一般F64点恰好落在其中。
该误差不包括总体采样、自然任务、critic/状态近似，也不自动写回生产数值字段。

## 3. 五个新测试与六条原观察

数字测试复用现有真实 DurableLedger、LedgerWriter、签名 Generator/Observer/Evaluator fixture。
固定五episode：read取(-1,+1,+1)，abstain取(0,0)；先真实freeze再fit。
三个η为2^-10、实际F64 0.7、16，分别查询两个action，共六条输出。覆盖小η log1p、较大跨度log分支及恒定零目标。
原输出前缀 HEPTA_OWNER_NUMERIC_V1；source/target/owner声明、全部与选中原pair、count/source membership和所有原F64位字均输出。
fixture签名键只属于测试，不新增生产信任。来源事件、单位和原子确实经过当前owner实现，但不是自然随机样本或生产现场数据。
第二个数字测试核不足工作准入、已有cancel和真实correction后旧候选拒绝；不靠sleep验证deadline。

controlled owner-fit使用原61行生产候选，ROOT将原3项Agentd测试行为移入Bellman既有owner fixture子模块：完整artifact相等和ledger不变、预算/cancel拒绝、旧时间与真实correction拒绝。
这些测试只依赖Bellman及ledger，故无需新建Agentd测试目标；原Agentd候选仍保存为研究源码原件，不宣称已执行。
已有59测试不删改，新增2个numeric和3个controlled，预计完整Bellman JUnit64个非跳过结果。

## 4. 资源与工程门

数字观察的保守结构准入为 source_rows+5*samples；原point本来声明 source_rows+4*samples，导出至多一个atom单位/样本。
实际循环末检查使用 base_work+atom_count；这是结构控制，不是CPU指令、内存峰值或跨多次调用累计计费。
JSON分配、hash和owner I/O为协作边界检查，不能声称抢占式硬实时。完整CellUpdate的内存/失败成本回执仍另做。

在固定原workspace执行一次 just test --locked -p codex-hepta-bellman-operator --success-output immediate；此显示选项只使原成功测试输出可回收，不另跑collector。
收齐原JUnit、stdout/stderr、六条观察及位置后，继续原 scoped just fix -p 与 just fmt --base。
保留所有实际patch；测试身份属于fix之前的源，不在格式之后追加重复测试或回填已通过。
固定工具、45分钟job、36分钟helper、原nextest重试策略、清理与完整原件合同沿用已实际成功的owner门；不提高CPU/内存/云profile额度。
独立严格接收在原件到达后另按一次有界只读门执行，不重跑Rust、模型、RNG或旧实验。

## 5. 仍开放的范围

本门只关闭固定owner经验目标的实际数值来源绑定及这些原始点的误差观察。
完整NDU递归continuation、tilted-weight数值误差、自然总体校准与策略收益、CellUpdate生产接线、失败计费和全模型准入各自仍需证据。
通过控制/数值门不等于共享神经权重全局最优，也没有将HIA整数核扩大成浮点tensor后端。
