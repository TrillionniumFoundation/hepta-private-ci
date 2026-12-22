# §9C.1 / §9C.2 冻结协议独立静审

## 身份与结论

已完整读取 main `/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/PROTOCOL_9C1_9C2_V1.md`，9857 B，SHA256 `28acfc5cc00ef97eace0e4a65f179b86a98f168754b8184bb13066cd6899df73`。原字保存在 [PROTOCOL_9C1_9C2_V1.original.md](PROTOCOL_9C1_9C2_V1.original.md)。初始源码身份为已冻结 §9B full tree `8a93482db2f40823ed85ddbdb7a16adedb122411`、codex tree `0c6ac7368da92e1b0d6964357a185526cdf1ad88`；本文不重复重建或功能测试。

协议级未见阻断问题，可以继续隔离实施。这个结论不表示新增代码已经正确、编译或测试通过；代码候选尚待稳定后逐字审阅。实施者和 root 已收到及时反馈。

## 已明确、不可放宽的范围

1. §9C.1 是实际 published g2 下的精确一次后代目标输入：固定原始 g1 数值合同，新的 scope 通过原 Generator 新关系和真实新 grant 对全部原成员授权；旧 g2/V1 依赖仍需当前有效。Target、dataset/manifest 元数据和历史 ACK 都不是新授权。
2. 原/new host 来自同一原生 Memory/consumer/workspace composition，仅目的和 scope 变化。新参数 scope 不能改写原 g1 数值坐标、schema、lambda 或原授权 verifier，也不能由另一个 store 的同名 receipt 填充。
3. 双闭包按完整语义成员及每行数值核对，不只比 G/B。换 wrapper 不新增成员；不同 Decision 的等值行仍是不同来源；遗漏、额外成员、同 key 改值拒绝。
4. §9C.2 的 installed observation 只对应由 owner 实际持有并用于 Q24/native head.evaluate 的 readout 模型；不等于 canonical CNS、完整 CellDefinition/bundle 或已存在 population run 安装。
5. 实际 running g2 source frontier 与后代训练 closure frontier 分开。新 scope 输入准备成功不意味着 g3 fit、publication 或 adoption 已开放；将来安装资格仍须绑定真实 runtime epoch/CAS。
6. File journal 和独立 witness 必须是真实授权 File handles。恢复文件不能提供路径、trust root 或可信当前指针；来源失效不抹去已提交历史，也不自动恢复使用资格。
7. pending 必须先持久准入再执行实际 head；完成前再检查来源。未知/崩溃中的原 operation 不通过换 ID 自动重演。成功提交后丢 ACK 应从同日志读回原身份，而不是再执行 forward。
8. 首片不增加生产 g3 fit、publish、adopt，不改变旧 V1、同 Cell Split、Selection 或 FinalUse 语义。

## 已定位的实现核查点

以下是源码审阅必须检查的实现义务，不是仅凭协议已经发现的运行错误。

- **真实消费**：原 `shared_ridge_publication.rs::predict_ridge` 先 take 内部 loaded capability，再实际来源复验、`with_head`、identity features、`head.evaluate`，随后复验并归还 capability。新 slot 必须运行其实际持有的同一模型；不能只记 installed 标志或返回调用者提供的结果。
- **文件独占**：原 `hepta-neuron/src/witness.rs::FileAnchorWitnessStore::open` 使用 `File::try_lock`；这本身不应被当作同一 open-file-description 的 dup/try_clone 一定互斥的证明。协议承诺的同进程重复 descriptor、同一文件被当作不同角色、错误文件对和跨进程独占，需要新 owner 按平台实际语义明确落实。
- **提交顺序**：journal durable frame 与 witness CAS 的任一部分失败必须保留 indeterminate 状态。只有核到真实 witness 高水位与完整 frame 对齐才能承认历史提交。不能在缺失已见证历史时从日志尾或 caller expected checkpoint 自行重建高水位。
- **容量和 epoch**：begin 先预留 completion 所需日志/witness容量；溢出和损坏不得产生可服务新状态。同模型重开/retire 的 epoch 必须单调，旧观察不能因内容相同重新有效。恢复未决操作的阻塞/不可用性须如实报告，不能冒称任何崩溃后都可立即继续服务。
- **当前时间**：原 load/predict 接口是显式 `now:u64` 的 fixed-time direct-owner 语义。新检查不得把 journal 中保存的旧 now 或 ACK 时间当作本次 host 当前 now；若仍用一次调用固定时间做前后检查，报告应保留这一范围，不声称跨 await 的实时撤回、过期或跨存储原子性。
- **当前性和历史分离**：任一旧/新 Memory 撤回、Ledger 更正、artifact/ancestor 失效或存储绑定错位后，服务 capability 关闭；历史记录及原 ACK 身份继续可读取。冷重开不能凭“之前成功”跳过原 owner 的当前验证。

本协议提出的真实 owner 正负例足以形成有意义的首片资格矩阵；仍应以实际候选、明确平台和真实测试终态决定是否完成。本文没有运行该矩阵，也没有把同进程 owner 冷重开预先称为 A/B 跨进程证据。
