# 显式 HNMF 夹具修订：唯一剩余物理续行用例通过

## 实际结果与源码范围

固定上游 `940591e536be9246361b7aa846f15993f1ac767b` 的 12,041 个源码路径投影、85 个候选文件中，仅将物理续行夹具的检索模式显式设为 `CognitiveRetrievalMode::HnmfRequired`。原 `Context::seed` 已产生 HNMF 上下文；此次修订使夹具配置与其实际输入一致，生产端对兼容模式的拒绝逻辑没有改变。

本次独立执行的唯一完整测试目标为 `codex-hepta-agentd::native_retrieval_physical_continuation`，其中 `original_retrieval_ack_reaches_one_real_turn_and_cold_history_cannot_send_again` 实际 **1 PASS、0 FAIL、0 skipped、0 retry**。原始 JUnit、nextest 摘要、进程终态和已保存源码摘要一致；外层退出码为 0，18 个阶段均退出 0，原进程组均确认终止。nextest 为 1.284 秒，含封套、复制、编译、核验和保管的外层 stdout 耗时为 877.844 秒。

## 变化与验证

补丁只增加 `with_cognitive_retrieval_mode(CognitiveRetrievalMode::HnmfRequired)`。候选夹具 Git blob 为 `59caf3f118a646d56c79ff8f7abdf7d0cb911f14`，609 字节补丁为 `179ebb0562c92681b15e4f0316a43211f9d47416`。实际 `just fmt` 和 `just fmt --check` 都成功，夹具字节未再变化；本次为修改后的集成目标重新构建并固定了一个测试二进制。两个生产二进制复用此前已核验的原文件，完整 SHA、原 inode、模式、源码以及原资源在执行前后保持一致；本次没有重新构建这两个生产二进制。

测试保留原真实 owner、Unix 交接、原始检索 ACK、一次真实 turn 与冷历史不得重新发送的断言。此次成功仅说明该完整用例在固定投影中通过，并不证明所有可设想的物理失败情形或整仓所有平台通过。

## 历史结果分别保留

此前五库实际 1,323 项 PASS，但外层因摘要解析器没有接受 `(2 slow)` 而退出 1；其两项原 ignored 测量未运行。随后原七项集成中六项 PASS、这一项因模式不符 FAIL，外层退出 1。这些原失败和原件均保留。本次没有重跑 1,323 项库测试或六项已通过集成，不能把三次执行拼成一次全门无失败的结果。

## 原始证据与保存数据复核

本次原目录的完整直接证据命名空间没有 `FAILURE.json`。独立只读保管将 112 个原证据文件与一份清单归档为 113 成员，逐成员 CRC/SHA、原证据字节及元数据前后核对通过；归档为 46,355,775 字节，SHA256 `5d489d17d7bc51218b5d6d092ac7480fd81014d78d618801ab8ff4cf95ee2d0b`。该全包已在执行主机保管，向 Library 的完整转移另行记录；不能将尚在传输的副本称为已存齐。此前 R2 的完整失败归档另保留，不重复嵌入本包。

`review_saved_hnmf_single_r0.py` 只读取固定 SHA 的 JSON/XML 与进程回执。其生成的 `HNMF_SINGLE_CASE_R0_RESULT.json` 是去标识公开结果；该复核不执行 Rust、模型或测试。实际源文件和补丁可按上述内容寻址对象复核。

## 后续当前树资格

相同夹具修订已单独绑定到固定当前树 `3c3ad76133539a319d9687719cbee6719d52f203` 的 118 文件组合，其他 117 文件未变；该增量对象为 `d7ecda2dcc7e4bdf2be1d217e953ad9d56a54ee3`。当前树组合仍需自己的格式、编译、同源二进制和相关测试记录，不能继承本次固定 940 投影的资格。
