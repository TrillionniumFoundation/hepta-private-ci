# actual_joint_ndu_bundle_v1

这是已接收 partial checkpoint 的实际模型功能验证包，不是可行性恢复或训练试验。固定点 d0827d… 来自独立接收 PARAMETERS 的 endpoints[1]；原 θ0 为677d…，质量状态仍79/96、θF=null。

## 实现内容

joint_ndu_bundle.py 保持原16块827123 F32参数、完整四输出与76-head catalog，建立六个质量代理以及 net-terminal/raw-weight 两类目标输出。质量前向一次捕获detach参考；另一张目标图复用同一参考。公开相同的text分支复用同一个state/actor tensor，而不只是检查前向数值相同。

saved_forward_tangent.py 从实际保存的F32中间量和同一权重独立展开三个预定自由方向的F64切向量；它不运行额外head或codec。另有独立physical-leaf反向把两个mass通道及共享alias累积到40个canonical raw-policy坐标。这里使用math.tanh恢复policy中间值，有明确固定容差，不宣称Torch F32 backward逐字等价。

verify_joint_functional.py 固定八context、16图、96个完整参数VJP和24个actor-only VJP。完整前向字节共58,365,696 B；每context保存三目标的完整两类cotangent、原生梯度全块SHA、方向投影和全部数值对账。不得从梯度hash恢复或复用未保存的训练方向。

run_joint_functional.py 是唯一拟执行入口，完整输入/源两次pin、真实cgroup准入、总进程时间限制、实际输出前缀封存均在源码中。未正常退出或数值不符不会被改判成功。

## 当前交付状态

本作者只写源、读文本、算元数据身份并create/fullfetch不可变Git blob，零模型/codec/VJP/测试执行。INPUT_TEMPLATE.execution_binding_complete=false、runtime.affinity=[]；入口明确拒绝这个模板直接执行。ROOT只可按PROCESS_TEMPLATE列明的两个字段绑定新具体INPUT，之后另核完整身份并唯一启动。

102件输入/源共19,450,928 B；八个原ZIP已达8,829,309 B。当前Colab private 8MiB输入、45CPU/60wall协议不适用。工作合同180CPU/240wall、含发布188CPU/250wall，1GiB真实cgroup、单CPU、nice15；这些是上限而非预计完成时间。ROOT决定合法载体，不修改当前未知云作业或旧恢复试验。

## 文件关系

- INPUT_TEMPLATE.json、INPUT_INVENTORY.json：完整既有原件与source pins，含91个只读原件和11个新namespace文件。
- SOURCE_CLOSURE.json：4新模块和6个逐字继承的已审模块。
- FIXED_MENU.json、WORK_BUDGET.json、PROCESS_TEMPLATE.json：固定所有调用/比较/字节预算与正常/失败分支。
- THEORY_ZH.md：两通道、公开alias、质量捕获、原目标与实数代理边界。
- RECEPTION_PLAN_ZH.md：原终态和全产物独立接收范围。
- CORE_POINT_AND_ACTOR_CHECK_DELTA.patch 与 RUNNER_ACCOUNTING_AND_SEAL_DELTA.patch：相对早期已读稿的完整文字差分，旧稿保留。

功能成功仍不关闭17个κ、不建立θF、不证明硬codec/Hamilton/Q32/分区变化的导数，不是Rust MP1/HIA部署互操作证明。真正三臂NDU/mean/resource训练继续受同一正常共同θF和完整原门约束。
