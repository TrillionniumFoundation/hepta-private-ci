# Gen3：完整父参数进入实际 ModelUse / ModelUpdate 拟合路径

状态：PRETEST。源码已接到真实 owner API，尚未运行 Rust gate 或这条 gen3 拟合，也没有发布、冷恢复、行为采用或收益结果。

`train_continued_goal_error_v2` 只接收已实际准入的累计来源、原 `PreparedFreshGoalErrorRuntimeV1` 和受限训练计划。此次封闭 profile 限定 gen2→gen3；原数值预算最多 5,000,000µs，不能用通用 V1 API 的 20 秒上限。旧 V1 fresh-zero 入口不改变。运行映像完整哈希应由普通命令在新 source-session / Dataset 签名前完成；本函数消费同一进程保留的原 FD，全部 preparation 时长继续进入总账。

实际顺序是完整原件 create-only 保存 → 两项独立 ModelUse / ModelUpdate 原 Registry 返回与 admission → 一次真实 Memory / SQLite Replay 范围 → 同一 Artifact owner 的只读借用 → 实际 learning writer 与两个 Dataset cut → 最内模型和来源时间门 → `continue_numerical`。数值 helper 直接复制完整父 1024 weights 和 bias；原固定 mean=0、scale=32 不变。新 native Dataset 必须包含旧来源及至少一项新真实来源。每一步梯度前均再入两模型权限及 opaque source-entry，不能用缓存布尔代替。

父 Artifact 原完整 bytes、父 readout 原完整 bytes、所有祖先 full V2 manifests、新 Dataset freeze、完整特征/反馈来源、行、runtime、source-session 全原件和新的实际 grant 返回分别保存。它们都进入精确训练意图或其来源摘要；ModelUse / ModelUpdate binding 使用同一个意图。真正传给数值 helper 的 parent bytes 再与该 immutable source-parent 比对，避免另一个描述性模型被传入。

返回分开保留 numerical model/error、实际 Progress、ModelUse 后置检查、ModelUpdate 后置检查、父 CURRENT/withdrawal 后置检查、Dataset 和 Memory 后置检查。数值已返回而后置检查失败时不丢模型/计数，但 `checked_original` 拒绝资格。后续归档失败仍尝试持久化实际 return，保留部分文件和错误；没有自动重拟合。若连最初的意图写入或 runtime preparation 都未完成，仍由普通进程原输出记录该失败与总时长，不把它计成零成本。

下一阶段还需要 typed gen3 完整 Artifact material、沿实际 parent publication / signed CURRENT / independent floor 的采用前存储接线、冷读重建，以及普通 CONTINUE 命令。现阶段只允许报告这条实现是 PRETEST 的真实 API 接线；不能报告 gen3 已训练、已采用或系统收益。
