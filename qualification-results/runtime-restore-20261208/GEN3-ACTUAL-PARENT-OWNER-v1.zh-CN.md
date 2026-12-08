# Gen3 父模型与同址 Artifact owner

状态：本阶段仅为源码 PRETEST，未执行模型、训练或发布。

`ReadoutSourceParentV2` 现在有两个封闭的 host 持有形式：原 `Borrowed(&ResearchReadoutArtifactOwnerV1)` 和新的 `Managed(&RefCell<ResearchReadoutArtifactOwnerV1>)`。原 Borrowed 调用、source-session 原件和 Artifact wire 均不变。Managed 不创建第二个 Artifact owner，也不接受调用方 current 布尔值。

每次普通父模型检查只在同步调用内 `try_borrow` 实际原 owner。完整模型与全部原 full manifest 保存在原不可外构造 parent 中；每次当前性检查仍读取真正 signed CURRENT、实际 withdrawal registry，核全祖先投影与继承 Dataset，再在所有完整哈希之后获取新的 protected time 复验当前 head、原 authority 与每一祖先的时间。

后续 publisher 持有这个同址 owner 的短可变借用时，可显式传 `&actual_owner` 给 `current_description_for_owner`。该入口先比较真实对象地址：Borrowed 必须是原引用，Managed 必须是原 RefCell 内的对象。它复用同一完整验证逻辑，不会因为持有引用而跳过 CURRENT/withdrawal/时间。这样避免在一个真实发布操作内部递归借用同一 RefCell。没有裸指针解引用或 unsafe；地址仅用于拒绝其他对象。

纯末端时间检查也有相同对象约束的形式，供之后在实际源/ModelUse 入点使用。它继续明确只是一段已验证不可变材料的时间检查，不代替当前 Artifact 读取、真实 Memory/Dataset 或数值权限。

本阶段只让后续 ModelUpdate 与发布可以共享同一个 owner。普通 gen3 训练、授权版本连续性、实际全部来源读取、完整 gen3 材料、发布及冷恢复尚在接线，继续 NO_ADOPTION。
