# Natural400 单坐标 pilot：首次实际恢复失败

正常作业 `1a2b169a695-d253-2dbd1` 实际 exit1，输出 complete/durable，没有超时。共享 C 恢复尝试1次、返回0次；pilot、QP、银行新观测和模型运行均尚未开始。失败发生在 `Recovery.load` 的唯一快照选择：宽松后缀同时匹配了 `snapshot_004464_train_observations` 与 `snapshot_004465_case_complete_train_observations`。

完整失败保全成功，原始ZIP1,485,914字节、SHA256 `518df2ca351d40199369ed7436f81bdd83e4076e0a1ac8efb3c6374ada2b6219`，共93成员。根分23个固定版本分块完整取回并保存到本目录。科学进程约1.842秒；外层约2.040秒。这些是失败前置成本，不能当作训练或权重编辑结果。

修复仅将名称谓词锚定到原 `snapshot_%06d_%s` 的完整语法，保留唯一性拒绝。旧首败、原始源码、先前静态审查和全部记录保留；新版本需重新冻结后单独执行，不能把此结果重标为通过。
