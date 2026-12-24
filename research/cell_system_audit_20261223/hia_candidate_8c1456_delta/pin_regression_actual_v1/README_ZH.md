# 实际源码指纹回归：before 8通过/1失败，after 9通过

原h1a2a7a9b9c4-d253-1b0ec实际0、无timeout/cancel、stdout195B/stderr0完整。内部原before进程exit1保留，只有新加的源码指纹检查失败；after进程exit0、9项全部通过。before与after共享当前producer/helper/pins/新9-test字节，唯一被比较差异是Rust的原旧指纹与新指纹；before为独立五文件副本，after是实际隔离工作区。该工作区在两次运行前后保持不变。

原9-test子进程共18次test invocation，不是18个不同测试。没有Cargo、Rust、tokenizer引擎或模型调用。原60s总限/30s子限/90s外限不变，RESULT与末尾OBSERVED均满足原截止。原每个用例TemporaryDirectory按原代码清理，不声称保留已清理的临时fixture。原始source与差分见上级专项及固定8c1456 Git源码；执行日志和精确输入在本目录。

后续完整Rust、从当前源新建example、原5case互操作及fix/fmt独立执行；本次九项不替代它们。
