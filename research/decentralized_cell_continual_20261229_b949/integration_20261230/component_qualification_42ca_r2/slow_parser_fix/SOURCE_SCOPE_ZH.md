# 原始 nextest slow 进度的最小解析修复（源码冻结）

基底为已归档原 run 52898434824 的证据提交 `3092ee073b4cf15bfeff5141843f5c4efdf26e4c`。本提交只修改组件编排器 named_cases 及一个标准库 import，新增独立离线控制和本说明；不改任何 Rust、原默认全范围工作流、原7个通过测试的源码、分支/时间预算或原失败记录。此源码提交时尚未执行；后续结果另行归档。

原官方日志由完整23成员ZIP实际解码取得：adoption含三条 `TRY 1 SLOW [> 30.000s]`，每条随后为对应完整binary/name的PASS，Summary为 `3 passed (3 slow), 15 skipped`。这不表示第二次尝试。旧解析器拒绝Summary注记；仅改Summary仍会被原泛TRY拒绝。

新解析仅接受完整的首次尝试slow格式。它须处于唯一RunID/Starting/Summary之间，binary和name是固定预期集合，同case尚未PASS，阈值正且严格递增，最终PASS用时不低于其最后阈值；Summary slow数须等于出现slow进度且成功的唯一case数量。其他TRY、FAIL、FLAKY、未知/重复/缺失PASS或错误来源仍拒绝。原文件名、64MiB读取界、bytes/hash、profile、总数及固定命令/源码/CLI身份的外层门不变。

新增四个Python测试函数读取本次原114046B与58891B日志作为正例，首先核对冻结SHA、原run/source/退出码。反例只在临时目录内改写其副本并标明是解析器控制；没有新Rust、CLI或模型执行。所有原件执行前后散列必须一致。原8个编排控制一并回归，预期总数12项；不把子断言/反例变体累加成额外顶层测试。

该修复不会让原GitHub job从failure变success，也不会把原cases=false或未启动fix/fmt改写为已通过。后验验收应输出独立报告。任何后处理必须另建固定原3a173源码的对象，仅运行原范围fix→fmt，保留其差分；不能复测7Rust、不能将后处理标成原job中的阶段。
