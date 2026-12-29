# Recorder 最小独立修补候选

原 robust v2 数值/原日志/原 LAST 全部保留。此候选不修改已完成诊断，不重跑100行敏感性或exp/log。旧 recorder 原字另存 original_recorder.py。

唯一行为变化：event 先产生局部序列化字节，write_all 与 fsync 均成功之后才把不可变 bytes 设为最后完成事件；last_event 属性每次从这些原字解析一个独立对象。后来调用方修改原 row 或修改属性返回的对象，都不会改变原日志事件身份。原成功路径 JSON 格式、计数和写入限额不变。

写入或 fsync 失败后不承诺事务回滚。已写的部分/完整尝试后缀保留，最后完成快照与 complete_bytes 留在旧成功点；close 对长度不符明确失败。本片不增加恢复、自动重试或覆盖旧日志，不声称任意并发调用安全。

固定十例只用小临时目录和故障注入：两种引用变更、两次连续事件、Unicode转义、序列化拒绝、字节限额、17字节部分写失败、完整写后fsync失败、invoke成功返回引用变更、invoke失败快照。各例先保存实际 journal hex、LAST、counter、exception及close结果，随后断言。qualify_recorder.py 当前只写源，未import/compile/运行；后续必须root完整Git发布与明确授权后，使用新目录唯一执行，10 CPU秒、15秒alarm、256MiB、1MiB单文件；外层20秒。
