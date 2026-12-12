# 原始状态语义与公开特征通路的一次有限回放

目标是核对已经用于权重研究的原 16 个开发环境、8688 个状态，是否忠实于实际 fit11 任务使用的源程序。该实验不生成新世界，不重新计算隐藏表示、信念概率、Continuation Q 或价值函数，也不修改参数。

## 固定数据与源码

原任务 `SOURCES.json` 的 SHA256 为 `3e6b151f79d9517566a9ac6b6095804c8cabbf4ff8e08cc1d7840937bb8d29f6`。它绑定全部 13 份原源码；实际 fit11 IID/OOD 的 JOB 均绑定该 manifest，以及各自原 640 行采样表。本实验只使用此前已选定的每个表前 8 行，并核对完整 public 对象与原图一致。

采样 schedule 的 digest 按原 `joint_job.validate_worlds` 定义：只去掉 `id`、`packets`、`packet_sha256` 三个身份/内容字段，再对 sort_keys、紧凑分隔符、禁止 NaN 的 JSON 计算 SHA256。完整 public 相等检查仍然保留。执行前静态 peer 发现原稿误把 schedule digest 写成完整 public digest，已在任何语义执行之前修正；没有删去身份门。

只装载 `legacy_task.public_features` 和 `joint_task` 的 `validate_public`、`initial`、`legal`、`due_request`、`successor`、`public_features`。这些函数使用原 AST，不导入实验入口或 Oracle。原 MM 转换器只改变 MatMult；选入函数必须不含 MatMult，故这里不存在被省略的矩阵变换。完整原源码仍逐文件验证。

## 严格核对项

1. 按原 `value_graph.build` 的 DFS push/pop 与 action 顺序，枚举全部非终止决策状态。到期观察分支顺序固定为 failure、y=0、y=1；无到期观察时只有 None。比较完整有序 state keys、完整状态对象、初始节点和稳定 tick 排序。
2. 对每个状态核对原 6 位合法动作 mask、完成观察历史的因果时间，以及 STOP/SUBMIT 的终止和 pending 清理效果。
3. 对 WAIT/READ/REPAIR 核对每条已有边的分支顺序、目的节点、tick+1 和标量 F64 fee 字。无观察的概率1与到期失败概率f按公开输入核对。两条观测概率保留原始文件身份并检查有限非负，但不重新计算；不能宣称整个概率 law 已资格通过。
4. 从原函数构造 43 维公开特征，逐 F64 字与 X85 的前43列比较，合计373584字。X85 的真实顺序为 public43、mass33、bank9；charges 是 public 的第3列（从0计）。完整 X 数组的 dtype、shape、字节长度与 SHA 同时核验。

## 数值范围与解释

该任务的费用累积、时间和公开特征包含标量 F64 加减乘除，不能称为纯整数检查。本地 profile 固定 NumPy2.3.5、53-bit binary64、little-endian、FE_TONEAREST；原 producer 是 Python3.14.4，本地 Python版本会如实记录。即使逐字回放成功，也只建立这批实际输入的标量通路一致性，不建立两个运行环境在 BLAS、tanh、sigmoid 或矩阵指数上的一般等价性。

READ 在完成边界观察隐藏符号，目标是固定 deadline-six 符号。REPAIR 清除 broken、收费并推进时间；它不等于物理过程 reset。STOP/SUBMIT_0/SUBMIT_1 不自动等于金融 Call/Put。该核对不能将这些命名近似升级成用户所需数学结构已闭合。

## 单次预算与完整性

v1 owner 在本地缺少 /proc/self/task/<pid>/children 时失败。Owner输出目录为空且科学输出不存在；冻结控制流在打开STDOUT/STDERR之后才调用Popen，因此可确认科学子进程没有启动。最终owner回执也失败，完整v1 owner成本未知，不能填0；失败及独立环境观测保留。

v2采用固定源码审计范围的一次普通单child owner。科学源字节不变；所选离散函数不调用进程创建。完整已等待child与owner为20CPU/30wall验收，child原18CPU/27wall协作门、19/20CPU软硬limit、28wall alarm不变。异常清理仅针对本次Popen明确返回的独立进程组，最多5秒，计入成本且失败不可通过。不使用procfs、不宣称未知后代的运行时完整枚举或一般subreaper隔离；这是明确缩小owner保证范围，不改变数学结论或科学成本门。

Owner强制非优化解释器，完整source/protocol/work/RESULT/COMPLETE_COST绑定，退出、失败文件、输出核验均在完整成本快照之前。快照之后仅写读小收据、打印和退出。此前所有输入与原source closure在v1完整冻结包已持久；v2另封源码和协议，并在最终完整结果中一并保留v1失败。
