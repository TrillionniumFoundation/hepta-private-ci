# 当前 HIA 服务能力的实际只读观察

本目录记录本轮从已部署服务读取的 manifest、成本 schema 和 buffer/lease 生命周期说明。完整原始返回和终态已保存于私密 Library；这里只发布能力投影与原件 SHA，不公开运行主机、账户或控制任务身份。此次没有执行候选编译、VM、native、evaluation 或 adoption。

服务明确支持 Core v1 至 v9。初始简写语言目录停在 v8 不能解释为 v9 不受支持。当前选中的 parser、renderer 和 compiler worker 仍由 hosted Python 承载，direct backend 的目标为 x86_64；`whole_worker_self_hosted=false`，native assembly core 和 native stdio frontend 未被选中。因此，已有原生数值核和机器码产物不能推出当前服务整套已 HIA 原生化。

## 对 Cell 开发的直接约束

1. 原有 `acquire_slot/invoke_lease/release_slot` 已能表达保留产物的消费生命周期；后续 cell 接口应接入它，保留版本、lease 和实际输入输出。future-only rollback 不会让已取得的旧 lease 自动消失。
2. 现有一函数独立 refinement 只覆盖指定 unsigned、acyclic、scalar 入口，最多 64 ops 和 16 blocks；声明明确不含 borrowed/foreign 入口。另有独立的二至四函数直线 scalar-call profile。不能把两者推广到 Gaussian 的大 foreign buffer 或全系统安全证明。
3. Buffer workload 的逐字节回读、分配边界与失败记录可以支持特定有限面板的实际资格，但不等于全部输入上的独立 lowering 证明。要求后者的既定任务不能通过换 profile 或取消要求来变成通过。
4. 成本未知项按 null/incomplete 保留。服务 schema 的外部 model/discovery 时间和 token 字段不能替代训练、验证、通信、存储、迁移、恢复、维护及真实执行差额的完整成本记录。

因此当前可继续推进的是精确绑定的原生 cell 入口和原 owner 消费链；全服务自举、foreign-buffer 独立精化、跨平台 ABI 与完整部署收益分别保持独立验收目标。具体机器可读边界见 [PUBLIC_CAPABILITIES_R0.json](PUBLIC_CAPABILITIES_R0.json)。
