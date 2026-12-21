# B32 补充上下文后的最终判定

原逐文件 notes 记录读取当时的理解和“待核”问题，保持原字节。本文件给出后续上下文结论，不增加文件覆盖数。

## provider 观察唯一键

0007_provider_effect_evidence.sql（Git 3e0aca59d1e2f9e60335ec372f60045fe36dde5c）全文确认 ACK 与 uncertainty 的唯一键按内容定义，记录不可修改；0008_provider_effect_ack_source.sql（b8f3e0533a2f9295931cd370302f4f00f14191bd）全文只增加来源列。它们支持报告 F32-01 的“新观察需独立身份”判断，不支持把旧 payload 行的存在当成当前状态已经合法恢复。旧 NULL 来源、原 dispatch 隔离与 UNKNOWN 保守边界仍保留。

## paired-process 串行调度问题排除

固定 nextest.toml（b4d157a15341bce7a32d6a1eb7003787d3ede138）全文的 95–96、126–129 行已经把 paired_process_product 配到 max-threads=1 的 hepta_durable_capacity。notes/045.json 中关于 static Mutex 和 nextest 的文字是当时待核问题，现已排除，不计新缺陷、不准备补丁、不归因任何过去超时。

## paired-process 清理责任确认的范围

unix_process.rs 全文、unix.rs 1–180 与 288–330、supervisor.rs 1–130、runtime.rs 全文显示进程句柄与探测线程的责任分开。标准 Child 的 drop 不自动 kill/wait；pair fixture 本身没有失败路径的专属收尾 owner。该静态结论只表示没有源码保证，不表示已经观测到活进程、泄漏、OOM、测试超时原因或远端资源状态。

应保留 supervisor 被主动 drop 后由新实例 adoption 的产品语义。若修复测试 owner，应独立覆盖已获进程，避免用生产 Supervisor 的全局 kill-on-Drop 破坏恢复。

## qualification 容量不是漏写的读取上限测试

qualification_tests.rs 1172–1274 明确将追加成功后更窄 query/verify 拒绝写进测试。报告单列 C32-01 为写入成功与冷可用性承诺的接口决定，不声称已有测试失败，不通过放宽读取边界或删除历史解决。

## 当前 peer 与执行状态

本包语义阅读由本代理完成。曾向其他代理请求可选的回溯状态所有权静态补审，但在本文件冻结时没有将该请求计作已通过的独立 peer。ROOT 接收仍待执行；本批项目、数据库、Rust、模型、H/native、测试和 ref 写入均为零。元数据程序只读取字节、JSON、分段及集合。
