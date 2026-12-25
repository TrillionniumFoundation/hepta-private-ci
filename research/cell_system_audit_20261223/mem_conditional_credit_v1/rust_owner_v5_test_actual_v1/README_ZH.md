# MEM 条件信用 owner：V5 原完整 Neuron 测试结果

本目录发布一次真实完整 Neuron gate 的原始关键结果，不改变该次源码或重跑测试。

## 实际结果

原 h job `1a2a783a002-d253-1ab04` 已 exit 0。原 Nextest UUID 为 `1d0ead7b-fa73-402b-a2b2-195f81cf0099`，完整日志报告 **403 tests run: 403 passed, 0 skipped**，7 个执行二进制，XML 中6个非空suite；无重试。17项新增 owner 测试每项恰好一次通过，已经包含在403内。

编译日志显示8.46秒，Nextest原汇总11.483秒。h supervisor原开始至结束20277毫秒属于同一运行的外层实时时间，不能与上述嵌套时间相加，也不等于CPU或monotonic active。原unit已回收，CPU、RSS、I/O、完整active测量继续为null，不填0。

根收集器 `1a2a7864120-d253-1ab63` 实际 exit 0，独立核完整162914B stderr、82239B JUnit、原request/start/exit/witness及新front。17项名称、403 XML testcase及单一UUID一致。

## 精确源码边界

测试父提交保持 `39d15a87b7b075578e1f837be9cbe26edb4d3055`。实际准备清单为 `80f53c4c3af65c4ac36fe047405b115a29424aee3a6554bb3e0573966f05e073`；26 owner overlay加11 inherited A共37份源，完整18485父路径加24新路径、40项守卫均在原前后不变。完整frontier SHA均为 `cc2ca2d5034ac9d87ce6a52c395be0cf3c59fc5ab19d348b47afa45d2dee1595`。

本次V5仅把测试辅助目录实现改成标准库，保留先前E0433编译失败及应用脚本对0644权限误假设的独立失败；实际源权限0600未变。该次测试并未执行后续非Unix专属测试修复，也未执行最终fix/fmt后的字节。后续最终清单必须分别保留tested与final来源及完整差分。

## 验证含义

这些用例检查写入来源、first/latest祖先、实际返回留存、pending恢复、原截止、累计信用、放弃/释放和预算边界；测试中的端口是明确的字面夹具。本403项不是21次真实HIA组合的资格，也不是任务收益或RSI结果。Stage A的583和Stage B的5属于各自原运行，存在覆盖重叠，不能与403相加为独立样本。

Linux没有编译 `cfg(all(test, not(unix)))` 的零写测试。对其中tempfile引用的标准库候选已另行静审，未据Linux结果宣称Windows通过。

本目录包含原关键JSON、完整stderr和JUnit。完整多阶段源、runtime与失败历史将在最终owner封存包中逐项留存；当前测试结果不被未来文件覆盖。
