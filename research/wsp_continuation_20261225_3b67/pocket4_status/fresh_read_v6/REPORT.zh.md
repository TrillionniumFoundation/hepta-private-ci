# Pocket4 新现场只读刷新：2026-12-26 纽约时间03:54及04:02

三份状态文件由一次有界官方读取取得，工具区间为08:54:05–08:54:59 UTC；各文件内部时间为纽约03:54:24–03:54:30。之后04:02:33另作一次独立、有界的服务与执行错误观察。它们不是同一原子快照。

## 当前训练、登记与行情

- RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2，和前次01:48读取相同；仍为HOLD_NEW_TRAINING_FORWARD_WINDOW。
- current_blockers仍含HOST_FULL_MEMORY_PSI_PRESSURE和TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。可用内存11,125,714,944B高于声明8GiB门槛，但full-memory PSI avg10=36.09、avg60=26.42；不能把可用内存足够推成已获工作准入，也不据本次读数归因具体进程。
- 当前捕获段QUOTE=0、FAILURE=8，均SOCKET_CONNECT_FAILED；CAPTURE_UNAVAILABLE，当前无新鲜报价。当前段与前次58次失败的段不同，8小于58不表示累计故障下降或恢复。
- calendar报告为常规外汇周会话之外，未来窗口不满足；它同时明确不证明节假日、实际数据可用性或交易权限。当前窗口和此前十一月候选窗口分别记录。
- evaluator当前active_prediction_workers=0；累计REJECTED=71、observed=1005、censored=3431，包含已关闭计划，不能称为新测试样本。

当前control仍指向同一8fe51f35…候选。新读取其既有登记receipt，manifest SHA仍为4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9，登记adapter SHA仍为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。receipt为原十一月历史事件，NO_FORWARD_TRIAL、future_observations=0；当前引用未变不意味着新完成训练。本轮没有读取或重新hash基座/adapter实体，因此不声称实际权重字节已重新核验。

## E5启动拒绝仍可观察

04:02:33纽约时间的两次固定systemctl只读查询和最后24条execution journal观察完成，可信原作业succeeded/exit0、stdout完整且durable。execution为activating/auto-restart，ExecMainCode=1、ExecMainStatus=6、NRestarts=61947。gateway为active/running，NRestarts=7790；gateway active本身不是行情恢复证明。

24条有界执行日志中3条明确含IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID，最近一次约04:02:21。只保留固定谓词、原消息/记录digest和时间，不输出账户、订单或消息正文。这是E5拒绝仍出现的当前证据，没有重新扫描ledger、查询broker、制造completed、取消或补单，亦没有获得恢复交易的授权。

## 范围与原件

本轮读取3个当前状态文件和1个所引用的历史登记文件；额外执行2次只读服务查询与最多24条执行日志读取。0模型权重读取、0前向/训练、0broker请求、0订单、0服务/lease修改。状态报告的automatic_trading=false与broker_orders_sent=0原样保留，并非由本观察设置。

每份原状态均保存完整版本、大小及SHA。公开JSON使用字段白名单；私有原回执、状态原字、读取请求、有限诊断源码、可信终态和一次ROG旧索引读取失败保留在独立私有包。原03:54状态和04:02服务时间与更早证据分开，不用新读取改写旧结果。
