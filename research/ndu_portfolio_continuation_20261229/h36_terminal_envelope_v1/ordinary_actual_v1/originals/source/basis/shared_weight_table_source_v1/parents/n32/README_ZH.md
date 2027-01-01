# H36 共享逆函数表 N32：完整 SOURCE_ONLY 接线包

本包添加一个独立的只读后端。它将原 h1 求解器在固定33个结点的完整真实返回组成有向逆函数表，再按原 H36 图、原费用与完整政策逐边求包围。
原 source129 的每件原文及身份均保留在 basis/h36_p256_full_graph_source_v1；原 owner、decoder、source129 和已准备的旧 ordinary8 都不修改。

## 本版的实际状态

生产11文件935行已经完整封存；普通8方法254行仅为待执行源码。作者没有 AST、import、求值、测试、模型、provider、BUILD 或 Git ref 写入。
共享表数学已独立审阅并获 ROOT 接受；实现方向也已接受。最终源码接受、ordinary实际和真实完整图实际仍是不同门，均不能从本文推定通过。
本包 AUTHOR_METADATA 仅为作者的身份、补丁重建与账表核对，不是独立源码审阅。

## 入口与输出

公开入口为 h36_p256_table_graph_v1.evaluate_graph(controller, *, expected_source_generation, work, trace)。
调用者必须提供原真实离线 I/S 控制器及其 READY owner，保持同一个 Work、绝对 deadline、完整快照、来源、输入与费用语义。
新 scope 保留完整原 scope，并冻结 source129、新11源、原 h1 完整记录和表的身份。摘要只作身份，不证明自然校准或模型真实性。
TableGraphEvidence 明确 DENY_ALL、OFFLINE_REPLAY_SUPERVISION_ONLY、actual_owner_policy_feasibility_proved=false、true_policy_regret=None。
lower 是声明图完整政策的值；真实 owner 额外可行性、未来 replan、共同语义、自然律覆盖或在线净收益未由此闭合。

## 数学和实现边界

原 h(u)=(1+rho)u+lambda log cosh u、P256参数和域门不变。公开 N32 固定，只尝试33个真实 h1 调用，不重试或接受外部表。
表曲率外扩、两个端点的全部整数余数、原风险区间宽度和每槽 tick 费用全部进入包围。
完整图含2478结点、7844服务边、真实TAIL各WAIT槽及完整lower政策。最多45848区间查询全部留存。
所有结果 raw 端点及 raw gap 的分母为2^256；这与原每计算单位10^10费用ticks不同。
当全部实际门通过时，当前声明图 gap 严格小于1/1000；此处不是完整真实策略 regret。
逐槽表包围与同一 child 政策的原仿射包围相交，不重新使用旧binary64最优值。

## 预算与原件

WORK_AND_RETENTION_V1.json 给出42项不重叠源码预算：最大新增 Work 93353062，原总帽100000000不变，旧消耗不清零。
Meter.step 上界206271、硬帽260000；物理费用、CPU、墙钟和逻辑 Work 分开保留。
正常完整集合56件，分项帽合计23331328B，原字硬门32MiB。原 h1、表、所有query端点、索引、节点块、政策和source/owner前后原件均留存。
文件原字帽不等于heap、私有tensor、外部归档或异常字符串上界。Runtime监督仍须按真实结果完整保留失败与partial。
设计V1节点4476B的推导更正为4531B，4608B硬门不变；源码预算也重算。设计、旧测试及精确delta都在history/patches中。

## 阅读和普通验证顺序

先读 METHOD_AND_INTERFACE_V1_ZH.md 与 WORK_AND_RETENTION_V1_ZH.md，再按三个patch组读新增代码；每个逻辑组均小于500行。
DEPENDENCIES_V1.json 定位原真实h1、Work、source、owner、policy和费用接口；SOURCE_FREEZE_V1.json列本包全部非自身原件。
ORDINARY_BINDING_V1.json固定test_table_graph.SharedTableTests的8方法和6个低层import roots。它使用原MODULE_UNITTEST，不附新runner。
普通测试仅一次N1 fixture、计划2次原h1，检查端点/余数、TAIL、共享DAG、完整lower路径、预算拒绝和晚失败原件。
普通测试不执行公开入口、N32完整图、真实owner、Torch或模型。公开入口仍须原I/S真实对象、私有原件与原依赖布局；不能用这个低层fixture替代。

后续由 ROOT 独立审阅具体源码，再由 Runtime 唯一绑定执行与发布。本包不预写通过、实际计数、实际耗时或收益。
