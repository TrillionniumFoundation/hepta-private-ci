# R3 后继独立包成员元数据任务：新资源计划

原 R3 failed/1、release failed/2、随后历史 bound 保留。最新官方 inventory 已实际返回 assignments为空、占用数/速率为0；原key仍无released终态，不改写历史。
已发布原“仅复用R3资源”诊断从未submit。唯一已批准插桩reconcile实际给出 FIXED_RUNTIME_NOT_FOUND，精确源位为 _assignment:709；它未重现旧 BOOTSTRAP_OPERATION_FAILED，旧错误原因仍未留存。
这是新的独立元数据目标，不重交R3完整模型科学。只分配一次同账号、T4 STANDARD、research-3600s-128m-v1新owned资源；不采纳他人现存assignment，不轮换账号。
payload完全不变：固定 Git b72181830c80b0b7892fefed54113ddee6744a75，inventory.py 87,856 B，SHA55f96b4a7bbb133020da0e8c6cdada2a98b0ed36a5edf84631b40cb4f9b099fd。12171名表、代码与错误规则不改。
内部alarm35秒、provider job60秒；控制面的select/create/bind/submit/observe/fetch/release实际费用另记。程序0权重、0 Torch/NumPy/model import、0模型/原生算子调用、0网络请求；上传代码/状态/下载工件的正常控制面网络不在“程序0网络”声明中。
新provision/science各固定一个key。create未知只查同key；submit未知只查同key/job，不换key、不重试原R3、不自动再allocate。
只有当前选择为eligible_new_runtime，且实际create返回owned_runtime=true、runtime_submit_attempts=1、正确T4/shape/profile，才绑定新kernel。bind必须owned_kernel=true且exactcontract匹配；任一不满足即保留真实状态并停止。
正常cleanup沿未改的官方 _release：先核同endpoint所有ledger无active/unknown，且仅owned kernel且idle；fsync release_unknown/attempt1后唯一unassign，随后只读确认released。此受支持路径要求新endpoint仍存在。
完成后先收实际provider终态、两个声明工件及stdout/stderr完整size/SHA/EOF，然后立即对新provision正常release。只有官方终态phase=released才称释放完成；generic失败/unknown保留并按同key观察，不修改账本、认证、权限或资源上限。
若新endpoint在release前也消失，正常管理器会拒绝。保留provider缺席证据和旧key未终结事实，交原维护路径处理，不通过手改state或专用旧key命令冒充清理。
旧 R3 provision仍未确认released，不是本任务重用目标。新任务接受门不抹去该债务。结果用于确定缺失/额外成员性质；仅信息收集成功，不是Torch ABI/Omni资格或模型收益。
当前仅byte准备，未allocate/submit。根审阅发布本计划后按唯一请求执行；所有失败与实际控制成本保存。
