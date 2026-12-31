# Progress-tail NDU V1 输入、输出和执行契约

本接口接受已由调用者建立语义的确定性 progress graph。每个决策节点包含零到十五个 ordinary service 动作，以及一个持续 WAIT 到共同期限的宏。接口不从图本身推导 WAIT 交换条件，不授予执行模型的权限，不证明全局神经权重最优。

## 输入

ASCII，字段间一个 TAB，每行 LF，末行必须 LF；不允许空格、CR、空行、额外记录。总计最多 2,097,152 字节，每行最多 512 字节。非负整数使用十进制规范表示，禁止前导零、加号；所有摘要和浮点位模式使用小写十六进制。

```text
HEPTA_PROGRESS_TAIL_NDU_V1
BIND model_digest state_digest objective_digest graph_context_digest
PROFILE delta_bits rho_bits lambda_bits beta_bits M_bits R_bits
GRAPH layer_count node_count edge_count_including_macros initial_state 10000000000
```

示意代码块中的空格表示 TAB。四个 BIND 均为 64 位十六进制摘要，PROFILE 六字段均为 16 位 binary64 原始位模式。它们作为绑定信息原样返回，摘要真实性由调用者核验。新 monotone-range V2 constructor 必须接受 profile，并且 delta 恰好为 1，M 不超过 4。使用 beta 的原准入条件；本接口的每个原子转移是确定的，条件方差为零。

节点 ID 从 0 连续排列，layer 非递减；所有层必须非空，初始节点在第 0 层。最多 40 层、4096 个节点、每层 128 个节点、16384 条边（含全部宏）。每个非末层节点：

```text
NODE id layer service_action_count
TAIL id signed_terminal_ticks wait_fee_ticks
ACTION id ordinal full_service_fee_ticks next_id
```

ACTION 行按 ordinal 从 0 排列，数量恰为 service_action_count；它可为 0。每条 service 边必须进入紧接的下一层。末层节点的 service_action_count 必须为 0，NODE 后只有 `TERMINAL id signed_terminal_ticks`，没有 TAIL 或 ACTION。

费用均为非负整数 ticks，terminal 为 `0` 或规范负整数，拒绝 `-0`。每单位效用为 10^10 ticks。转换 binary64 之前先与 profile 的精确 dyadic 边界比较；费用不得超 R，损失不得超 M，绝对 tick 数不得超 4×10^10。转换后保留向外舍入区间。

令当前层为 l，共 L 层，剩余 n=L−1−l。宏值定义为 S_0=terminal，S_{k+1}=g(S_k−wait_fee)，k 从 0 到 n−1。g 是 `(1+rho)u+lambda log(cosh(u))=x` 的唯一负域逆解。ordinary service 的值为 `g(V(next)−full_service_fee)`。宏已包含完整 WAIT 尾段，**不再额外套一层 g**。调用者必须将相同的 holding、派发、清理、资源和期限语义编码进服务费、WAIT 费及 terminal；Rust 不重新解释这些字段。

## 输出

probe 不接受命令行参数。工作量预算 10,000,000，控制时限 30,000 ms。成功计算后先完整构造不超过 8,388,608 字节的输出，再向 stdout 写出：

```text
HEPTA_PROGRESS_TAIL_NDU_RESULT_V1
BIND digest0 digest1 digest2 digest3
INPUT input_sha256
PROFILE delta_bits rho_bits lambda_bits beta_bits M_bits R_bits
COUNTS layers nodes edges_including_macros
ROOT initial opt_lo opt_hi policy_lo policy_hi gap_upper completed_operations root_gate_met
NUMERIC center_point_calls linear_backups cosh_terms log_terms geometric_nodes tail_scalar_steps
AUTHORITY DENY_ALL
STATE id layer selected opt_lo opt_hi policy_lo policy_hi
ACTION id ordinal action_lo action_hi
TAIL id remaining_steps tail_lo tail_hi pruned_by_service refined
```

ROOT、NUMERIC、COUNTS 各一行；STATE 按连续 ID 排列。末层 selected 为 `-`，并且其后无 ACTION/TAIL；其它节点 selected 为 service ordinal 或 `TAIL`。每个非末层 STATE 后依次输出所有 ordinary ACTION，再输出恰好一条 TAIL。两个区间端点和 gap 均为 17 位小数的科学记数法 binary64 文本。标志严格为 `0` 或 `1`。root_gate_met 是 gap_upper≤10^−8 的结果；成功退出不保证该标志为 1，部署调用者必须独立拒绝未过门的结果。

ordinary action 的区间使用下游最优值区间；policy 区间独立传播完整已选策略。宏代表固定的唯一 WAIT 路径。粗尾上界不超过最好服务下界时可以保留粗区间并标记 pruned=1；非线性未剪枝尾段逐步细化并与粗区间求交，refined=1。线性宏使用几何和，不逐步调用点解。两个标志不会同时为 1。gap_upper 由根最优上界减完整已选策略下界后向上舍入，并截于 M。

NUMERIC 记录算法诊断，不是 MAC、FLOP、总 CPU 指令或实际模型调用数。成功时 completed_operations 表示全部通过检查的共享 ticks。沿用的原始 tick 函数先将 counter 加一，再调用 checkpoint；因此失败时 Error 中这个同名字段包含触发拒绝的最后一次 tick，不等于已完成算法操作数。例如预算只差一 tick 时，它会比预算多一；预先取消时首次检查记录为 1。诊断计数器在进入相应 primitive 前增加，故失败时也可能包含尚未完成的 primitive。主 counter 覆盖解析校验、所有服务/尾段、向外区间运算、点解和独立 policy 传播；有界扫描、摘要、分配、格式化及 I/O 是未表示为该 counter 的宿主开销，计时仍必须覆盖它们。

输入、数值或资源拒绝时，probe 不向 stdout 写策略；stderr 和非零退出保留原错误及计数。I/O 故障可能造成传输不完整，接收方必须先完整验证退出码、记录形状、绑定、数量、区间、所选索引、gate 与 DENY_ALL，再接受输出。任何错误不允许采用输出前缀作为可执行计划。

## 调用者保持的约束

交换定理只适用于已审阅的确定性、负效用、统一 delta=1 场景，且需要严格的 holding 交换不等式及交换后资源/配额可行性。WAIT 获得新信息、补充资源、改善报价，或存在路径依赖的未入状态信息时，不能直接套用约化。宏 STOP 只是选择 WAIT 尾段；物理执行仍逐槽 WAIT，并在期限执行清理。实时联合 owner 还须持久化 tail mode，避免恢复后改变已选尾段的语义。

本候选尚未执行编译、数值资格或性能比较。之前的完整有限 DAG 求解器、真实 holding27 的负结果和固定门限保留；新方法的工作量、精度与完整费用收益由独立预声明试验决定。
