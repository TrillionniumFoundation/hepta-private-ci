# 持久顺序helper：首轮真实执行失败与后续工作

首轮实际执行 **未通过，整批接受0条**。准备阶段已完成10件源码的逐字核验、6个Python模块的AST检查和16组纯wire控制；这些准备通过没有替代真实在线会话验收。

## 发生了什么

helper完成bootstrap并返回READY。owner在第一条query的`send`首次检查截止时间时触发`SEND_DEADLINE`，查询尚未写入pipe。外部owner退出码1，日志完整持久化；helper经清理取得wait4，exit-9，拥有的进程树为空。没有自动重启或补发。

| 原始记录项 | 实际值 |
|---|---:|
| 完整发送的query | 0 |
| 已观察reply | 0 |
| 已接受query | 0 |
| pipe write次数/字节 | 1 / 881（bootstrap） |
| intended stdin保存字节 | 1364（包括未发送query） |
| stdout / stderr | 8175 / 0 字节（owner） |
| helper完整wait4 CPU | 0.095331秒 |
| owner自身CPU前缀 | 0.095510737秒 |
| owner墙钟前缀 | 8.699959746秒 |

owner自身前缀截止于最终回执编码前，不含其最终写入、同步和退出；它不是整个任务的端到端成本。未完成真实路由查询，不能据此报告native吞吐。原回执的`native_invocation_unknown=true`保留，没有改写为成功或以推算代替原观测。

## 已定位的计时范围

[固定owner源码](../native_persistent_sequential_helper_prepared_v1/source/sequential_owner.py)在query开始就设置1秒截止，随后创建并同步两份snapshot、pending记录；`send`还先保存和同步完整意图帧，再检查时间并写pipe。这确认持久化准备也计入了1秒窗口。原程序没有逐次fsync耗时，无法把整个延迟归因于某一次fsync。

后续版本将明确区分持久化准备、pipe往返和回复验证/留存的耗时，保持全局115秒主截止覆盖全部工作；buffered receive也要检查晚到响应，最终接受仍依赖exit0、完整raw、176个快照和源/输入/运行时后验。新版本会单独冻结，失败原目录和原回执保持不变。

## 当前研究进度

独立静态peer核对的是异常不能导致误接受的路径，没有声称1秒真实性能通过。此次实际失败与该静态范围分别保留。生产Runtime generation lease、真实body接线和独立多运营商验证仍待完成。

同时，联合205候选的44件新源码已保全，296/300路由及280/284目标数仍是条件性计划。准备49件文件的逐字检查已通过，当前执行548个输入与运行时只读预检；候选原生执行和完整新策略收益分布完成前不记为目标达成。

[私有完整原件与准备提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/fe4580b252589dd04ea27016d0535d934eac9cd9)包含根进程准入、请求、start/status/read全文以及联合候选准备。私有原数据不复制到公开仓库。
