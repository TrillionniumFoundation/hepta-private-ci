# HIA 价值选择核固定执行协议

固定value_select六标量/40操作/单块及720例；源码生成阶段只写Core/工作负载与参考期望，不编译、不执行HIA。u64工作负载使用Python完整十进制JSON，后续传递原始UTF-8；不得经JavaScript Number解析再序列化。

本轮已读实时manifest d05cf5c7…、catalog61325aad…、v6 opcode b79a92bf…及backend/compiler/target/validation独立profile。direct-linux-x86_64.v1接受整数/布尔标量，独立native范围限制6ABI字、1函数、≤64操作、≤16384栈；当前源在该声明范围内，实际是否准入以工具返回为准。

新上下文与原completion gate分开，绝不重发其尚未知的原cost-ledger读取身份。先发布全部源码/freeze并逐字回读，才按唯一request_key保留新source/workload/objective/cost-policy→context→candidate→Core verify→shared emit→exact ELF encoding/lowering verify→完整evaluate。

预算max_candidates1、max_model_tokens0、max_memory_bytes268435456、max_native_wall_ms15000、max_total_wall_ms180000。它是720例标量正确性和机器对应资格；按现有授权CPU执行。没有神经训练或GPU资源预约，也不创建后台续研任务。

冻结目标metric=artifact_bytes、allow_unchanged=true、min_improvement_ratio0、required core_admission/encoding_check/lowering_refinement、require_net_benefit=false。以同一候选作为未修改基线进行完整一致性评价；不把相同artifact通过解释成优化收益。

外部model_tokens/model_wall_ns/discovery_wall_ns均未知null，external_costs_complete=false，expected_invocations0。工具自己实际观测到的资源照录，但不因此补造全会话成本。没有adopt或rollback动作。

每个accepted/unknown返回只跟踪原host/job/request，真正terminal、exit、stdout/stderr完整性与双EOF单独核实。第一次失败保留当前源和原输出，任何修复使用明确后继版本，不能在原轮换输入继续。

保留精确Core、对象、ELF、所有SMT义务/证明范围、原生和参考逐例结果、完整测量字节及归档清单。拒绝或unsupported不能称失败程序，也不能改写为证明通过；合格数据不代表真实critic误差、四模态质量或生产消费者闭环已成立。

