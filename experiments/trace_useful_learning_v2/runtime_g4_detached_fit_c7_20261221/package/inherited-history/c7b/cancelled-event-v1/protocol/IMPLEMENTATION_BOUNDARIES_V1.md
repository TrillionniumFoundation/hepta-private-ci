# C7.1b 实际实现与验收边界 v1

本说明绑定未格式化候选 candidate-v1，编译及功能结果尚待正常门槛返回。基线为 C7.1a 最终 whole tree 185e8a7bfa6df822e00f41c2338d381555f12823 / codex 6a33972c6bcad2250344a647c4befb8ca50063d7。候选 whole tree dd31f65e5225448e9ae16717793f01d17f5c2360 / codex 42b005128face48debb33dfed01975191b859116；13,639 路径全清单 SHA256 04ae84f8d979d78de913f02ffb2012ed4f273980a96147eafd88db07a8d7f09f。完整补丁 a60199199d67bd7dfb30f46064bbd781ca98c81e2ee7587c0ae93445f1bd0ec6 包含 8 生产路径与 5 测试路径。

## 实现与实施前草案的准确对应

`RidgeG4InputOriginV1::Pending` 实际保存 `Box<FixedAnchorRidgeStateV1>`，不是草案伪代码的直接内嵌值；这是存储形态，不改变来源合同。Prepared 不实现 Clone，内部 actual Memory Arc 和 capture Version 不公开构造。公开回收方法只按值返回数值成员、原 scope 声明及累计矩；它不会保留一次 g4 授权为永久有效权限。

草案中的“准备”是同一个实际 owner 的受独占借用操作，不是跨 Memory、Ledger、artifact、journal 的原子事务。Memory 授权使用内部墙钟；Ledger/artifact 使用本次显式 now。前后观测之间仍可能出现外部状态变化，当前实现没有跨存储撤回 fence。

未 poll 的 Future 不执行函数体，不变更 owner 或按引用传入的 Prepared。若调用者按值把 Pending 数值状态移动进一个 Future，再丢弃这个 Future，Rust 正常所有权析构会同时丢弃该状态；本说明不承诺自动退还已移动的参数。

## 四个身份与三层证明义务

| 身份或层次 | 实际来源 | 当前片的用途 |
| --- | --- | --- |
| 原 g1 anchor/profile | g2 原始来源的真实 profile | 固定正规方程、schema、动作集合及 lambda |
| g2 原始成员域 | 当前真实 parent 的 Ledger/consumer/principal 坐标 | 稳定 Decision/event key 与旧 state index 重验 |
| 当前 g3 参数 | Registered owner 实际持有的 loaded g3，加 durable AdoptG3 | 当前 head、namespace、epoch 与 inherited R3 |
| g3→g4 exact target | 同一个 owner 当前重算的 C7.1a 目标 | 限定新 Replay purpose，不授予读取权限 |
| 原 Replay 授权 | 原 host 实际重新读取 | 全部累计 R4 成员 |
| 旧 g2→g3 授权 | 实际 loaded g3 的保留闭包 | 全部 inherited R3 成员 |
| 新 g3→g4 授权 | 私有同 Memory/consumer composition | 全部 R4 成员与 exact 原 Generator 新 relation |

把 R3 视为 key→row 映射。Pending 首先必须在当前 g2 域下保有原 index，并逐 key/value 包含 R3；不能只比较样本数或累计矩。原 scope 完整重建和 exact merge 得到 R4 后，新 scope 编译出的 row map 必须等于 R4，同时从原 g1 contract 重新构造的 HeadStatistics 必须相等。

因此，同 Decision/event 只换 wrapper 不产生新成员；相同 key、不同 row 被拒绝；不同 Decision 即使 row 数值相同也保留。新增 R4\R3 不被错误要求加入旧 g2→g3 grant：它需要原 scope 与新 g4 scope，而旧 g3 的实际 R3 闭包继续独立有效。

## 失败与取消

prepare 在第一个 await 前取走实际 loaded g3，只在全部重读及后置 target/native 检查成功后还回。进入这段之后的 Err 或真实 Future cancellation 会关闭 runtime consumer；durable AdoptG3 历史不被抹去。测试只使用真实 SQLx worker 进入普通诊断 span 的观察器，生产没有暂停 hook。

revalidate 在任何 await 前消费旧 Prepared 内部状态。输入的 capture epoch/Memory 域不符时，该输入关闭；调用者的版本错误若在尚未取走 runtime 前发现，不要求关闭一个仍然有效的当前 runtime。协议没有把“每个拒绝”都描述为“运行实例必须永久关闭”。

普通 completed inference 只增长 tail，不改变当前模型 CAS；同 capture Prepared 可以继续完整复验。显式 epoch advance 或冷恢复使旧 Prepared 失效。回收纯数值状态后，可在新的真实 epoch 下提交一个重新验证的请求；这不是复用旧 installed capability。

## 有界输入与成本口径

跨层总声明预算把 base g2 算两次，并计入 inherited 原 scope、旧 g3 scope、Pending 原 scope、新原 scope、新 g4 scope；重叠可重复计数，总和最多64。声明 record 数最多65,536，每份非空 relations 和 receipt records 最多4096。实际读取仍保留原单源1 MiB限制；联合继承依赖最多64。

这些是保守输入/依赖上界，不是 RSS 上界，也不是全部重复前后 I/O 的上界。旧 g3 的真实前置检查已经发生后，才拒绝超出新片声明预算的请求；不能把“新增来源读取前拒绝”写成“任何 owner I/O 前拒绝”。完整矩重建用于精确一致性，没有训练速度结论。

## 六个新增 active tests 的设计范围

1. `g4_three_scopes_preserve_g1_moments_and_continue_after_reclaim`：实际采用 g3 后准备4成员；比较 g1 whole reconstruction、成员与 index；普通推理 tail 后复验；同成员新 wrapper 去重；数值回收、释放真实 Ledger 借用、追加第5个 Decision、真实同进程冷重开、重新授权与准备。
2. `g4_rejects_old_authorization_missing_conflicting_and_dropped_members`：旧 scope、旧 relation、不完整新授权、同 key 改特征、跨层超声明预算、Pending 丢掉 inherited R3。数据与签名来自测试的真实 owners/fixture authority，不制造公开能力类型。
3. `g4_rechecks_each_authorization_layer_and_ancestor_expiry`：原 g2、旧 g3、新原 scope、新 g4 分别真实撤回；新原/新 g4 对同 Memory 的另一 grant 仍有效；g1 ancestor 到期拒绝，历史采用保留。
4. `g4_old_epoch_and_another_actual_memory_namespace_cannot_revalidate_input`：旧/fresh epoch 参数组合，另一个真实 Memory/native namespace 的等值 g3。跨域用例同时改变 namespace/Memory，不夸称是只改变 Arc 的单变量隔离测试。
5. `g4_actual_new_scope_future_cancel_closes_input_and_runtime`：prepare 与 revalidate 的 unpolled/实际新 g4 SQLx worker 窗口，取消后输入和 runtime 的准确边界。
6. `g4_pending_forward_does_not_authorize_training_and_cold_recovery_fences_input`：真实 durable Begin 后取消；尚未冷恢复的 closed/pending owner 拒绝准备；真实恢复追加 Aborted+EpochAdvance，旧 Prepared 失效，新请求可重新准备。

仅发布 g3 未采用、消费者不匹配、原 Ledger 换域等原有验收仍由同一完整 decision_replay_binding 门槛中的既有测试覆盖。当前新增测试并未逐个重新隔离所有已测变量。这里的冷重开为同进程真实文件/owner 重开，不是新增独立进程或断电资格。

## 下一阶段仍未实现

本片没有 g4 fit、candidate payload、V4 artifact、g4 cold restore 或 AdoptG4。C7.2 独立数值 adapter 来自另一个 C6 基线，不能把它的单独门槛当作本组合已验证。下一阶段须在实际组合全树上，把本片 opaque Prepared、实际 g3 head、固定 g1 数值副本接到 prepare/compute/complete；需要新的联合 gate。没有跨 Cell 并行规模、实际学习收益、foundation model 或 PoUW 结算结论。
