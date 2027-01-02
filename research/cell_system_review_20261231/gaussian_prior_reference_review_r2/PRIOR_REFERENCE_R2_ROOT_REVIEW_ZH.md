# Gaussian prior reference R2：根审阅与执行范围

会话日期2026-12-31，America/New_York。原R1的run53287665678、artifact18462284728失败记录保持；本版为独立reference-only原执行，不续跑原目录。

## 已核修订

Root读取47件完整Git文本，并逐件核本地长度、SHA256和Git blob身份。相对原失败归档中的published_capsule，46件载荷中39件字节完全相同，7件是控制、清单或修订说明。全部source、prototype、inputs、CONTROL_PLAN及native接受false模板保持原字节。

准备阶段增加create-only的stages父目录；阶段自身的create-only目录和原输入生成方式保持。服务监督增加仅供stop_original使用的失败终态判断。原Id、Description、InvocationID、ExecMainPID、pidfd及持有的原cgroup仍参与识别；最终须实际观察原组为空或已移除。

Root以AST核旧成功终态谓词完全相同；整个run_service及其余10个held函数逐字相同。仅identity、stop_original派生，新增original_failed_terminal；cleanup_failed只有stop_original一处调用。失败清理不会成为计算成功资格。无法读回、身份不符、路径替换和未知终态继续拒绝。

新r2工作流、胶囊路径、工作目录及operation key独立。内部r1 schema和service前缀保留，通过新run ID和新protocol摘要唯一绑定。工作流只允许attempt1和指定提交标记；本次只发布reference工作流，未发布native工作流。

## 本次准入

原51标准参考例及13成功例的完整状态字检查保持；后续78-call native计划没有提前执行。CPU120/125秒、地址空间512MiB、服务2GiB/1CPU/64任务、阶段180秒及外层190秒保持。原51例包括13成功、24结构拒绝、7兼容拒绝和7数值拒绝；长度拒绝发生在算子之前，应按原记录分别计数。

Root语法/身份/差分检查实际退出0；没有新增reference、native或systemd执行。完整函数复用与静态检查只支持本次执行准入，不能替代新的真实终态、保存件或数值结果。原件读取后仍需独立核每个实际返回、完整输入输出与服务闭合，再冻结reference接受。
