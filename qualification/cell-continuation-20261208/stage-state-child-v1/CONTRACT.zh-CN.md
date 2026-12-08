# 同一 Artifact 的公开 stage 状态进程接缝

本阶段延伸现有 stateful_tool_loop_v2 的 Artifact、完整来源表示、精确 learner 和 public_process 启动边界。原七个 public 源文件保持原字节；新公开闭包为十文件，新增 stage_belief/stage_identity/stage_child。启动器只接受注册的旧七文件或新十文件 profile，不能让 caller 选择任意模块或夹带 owner/数据库/私有配置/原 PLAN。这里是代码和 stdin 的声明边界，不是 OS sandbox。

原 Artifact 外壳仍为 hepta.public-stage-cas-artifact.v2，完整 schema/identity/checkpoint 三字段。新 identity 独立绑定十文件和原声明 runtime，新内部 checkpoint 为 conditional-memory.v3。migrate 仅接受经过完整 SHA 和重算的旧七文件 Artifact；continue/restore 仅接受同新 epoch 的完整 Artifact。显式 prior_artifact_sha256 绑定 canonical JSON 加末尾换行的完整原件。不存在隐式旧校准/旧模型迁入或补造 native 标签。

每次请求必须提供全量 public body 原字节及每体 SHA、完整 prior Artifact、新 identity 和 ordered read/stage/read descriptor。child 不读取环境数据文件，不接收私有 world/config/receipt 未加盐摘要、原 owner attempt/PLAN、任务目标或 native 权限声明。stage descriptor 本身不是托管证明；真实 host 应先借用合法当前 source 并从 typed 原件验证窗口。此接缝只重新验证公开关系，native_authority=false，qualified_risk=null，NO_ADOPTION。

迁移和续更新均重算 prior 和 current；恢复重算完整 current 一次。成本记录应包含实际执行的所有派生，不只最终状态的数学计数；返回的进程内计时不含导入/stdin 读取/末端响应编码，owner 外层完整子进程 CPU/wall 才覆盖这些部分。失败原请求保留，不自动重试。

冻结五项 ABI unit 检查：真实旧 Artifact09 的迁移→续入14→完整恢复和派生成本；完整 prior 字节/epoch 不可绕过；完整 source/window 和严格 stdin；十/七文件闭包与私有多余文件拒绝；处理中实现身份改变不发布 Artifact。测试在同一测试进程内调用 API，不称三次冷启动或新环境实验。后续真三冷进程必须另冻结协议、源码/输入、记录完整流与 PID。

全部输入来自已经封存的14次真实工具回读。预期4probe+1stage→4probe+2stage，兼容映射始终24；本阶段不增加辨识信息，不运行新工具/神经模型/heldout，独立科学N=0。同更新算法向 ordinary adaptive 开放，不宣称分工或七类体系收益。
