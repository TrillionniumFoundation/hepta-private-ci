# E1 完整六路径切片：Root 审查

接受进入后续完整源码组合。Root 已全文阅读三处生产改动、完整新增 persistence 实现、新增测试辅助文件、原 Memory 测试模块接线、原两 episode transport 测试差分和本切片说明；另有 Chain 对生产和测试两次独立审查。该接受只涉及源码，未继承任何旧编译或测试通过。

固定输入：`SOURCE_IDENTITIES.json` 7,024 字节，`174a150c13245034950e294053f97eeeab47ccc84f39524b89f43420786e95f7`；`SOURCE_DIFF.patch` 30,006 字节，`5fb765d45408d89bc5445f177dd08437337666533375299b5e5857be905cdbe8`。4 个旧路径依赖 D-c 最终覆盖层，另有 2 个新路径。后续 Root 全层组合检查独立重新核对全部前后字节和补丁。

## 实际改进

新增显式库级 `run_local_state_label_and_save` 先检查真实 Native owner 与既有 sealed writer 的 owner 一致，预留有界槽，再调用原教师方法。成功返回新 private join 后，在首个保存 await 前，把完整原 Native 对象的 Arc 放入同一个 Source Entry。此后丢弃包装结果或保存 future，调用者仍可经原 owner 的有界列表找回原 live source 与同一 Native Arc。

预留计数和 Entries 使用同一 Residents 锁；旧公开 stage 也计入预留。未转移预留可以释放，已落入 Entry 的未知提交不被自动驱逐。旧 Entry 附加 Native 结果核对完整文档、private join、完整序列化输出、状态和 close；已有原 Arc 保留，不能用另一个相似输出替换。

教师结果和保存结果分别返回。保存异常不把已经发生的教师调用重写成未发送。保存超时独立于原教师预算；原 prepare/save/query/commit 路径保持原实现，`submitted` 之后不会因 query(None) 再写一次。取消或超时后的 phase 与 ACK 同锁读取，已有 ACK 优先于取消标签。

## 测试定义的准确含义

原真实 transport 场景仍只有 2 个 episode、2 次 LocalRead、2 个 mock provider 回复、2 个明确测试 FinalUse claim。新的 foreign-writer 调用在进入原 Native journal/教师路径前拒绝；原请求总数断言保留。新增 Memory 断言使用原实际 SQLite fixture、实际 sealed writer 和明确 cfg(test) verifier，没有把 mock 回复描述为真实商用模型训练。

测试明确丢弃在真实 prepare 之后暂停的 `Box::pin` future，并只通过原 owner 找回 source 与 Arc。之后第一次 save 由真实测试 verifier 拒绝，留下 SubmittedUnknown；恢复 verifier 后 query(None) 仍不允许再次 save。这个场景验证 prepare-await/drop 和真实权限错误边界，不证明进程崩溃或 SQL 在取消之后才提交。

原 D-c 训练调用和断言仍保留，但它使用自己的 Memory/权限 fixture。E1 成功保存没有自动授予 Replay/ModelUpdate，也没有直接采用训练 candidate。原有限实验关于 heldout loss 的结果不能提升成 heldout 动作成功，更不能提升成通用模型提升。

## 仍然开放的接口

默认 CLI/daemon 没有安装新的 writer；跨进程不能序列化一个 Arc 就获得能力。真正生产 bootstrap、当前生产 issuer/verifier/consumer、独立 ModelUpdate 授权、完整 teacher 生命周期冷恢复和长期容量回收均继续 OPEN。在原教师方法尚未交付 fresh private join 之前丢弃 future，仍只得到原 Native journal 的不确定性记录，不能借 E1 宣称新私有 join 可恢复。

当前六路径切片依赖同次组合里的 Worker import/dev-dependency 修复，以及真实 Agentd spawn/Running generation 修复。完整组合仍须执行原 formatter、graph、实际测试发现、完整 suite 与原后续门；这些状态现在都是未执行或受原启动 UNKNOWN 阻断。
