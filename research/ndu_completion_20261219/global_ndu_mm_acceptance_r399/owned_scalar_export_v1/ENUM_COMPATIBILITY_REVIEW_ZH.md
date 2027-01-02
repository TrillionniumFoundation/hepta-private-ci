# Owned scalar exporter：已发现消费者的枚举兼容性补充

## 结论

在本补充列出的固定 main554 消费者及最终 exporter 后像中，没有发现因 ExportOwnedScalars / OwnedScalars 新变体而遗漏的穷举 match 分支。没有据此修改已封 331f41f 源包，四个新测试仍 UNRUN；没有运行 Rust、H、CI、模型或 candidate。

固定源码 ref：554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。
原 exporter 包：331f41f637284f90ad153c450cf5094fe0898fba，1158869 B / deb002d9de833cde65e9ec036109bf6ff18e9b92aed3caaf838883f5f56ae03e。

## 可支持的发现范围

原索引来自默认分支 da78cabda41d6a52614c0c37e3c89d6b6bc7d6c9 的两个完整命名搜索，不是 main554 全树枚举证明。共60路径，其中56为Rust源码。本补充把56路径都绑定到固定main554全文：原缓存23件、补取33件；共712825原始UTF-8字节。四个文档/索引路径不作为Rust消费者或新语义信用。

检查内容是这些完整文本中的相关别名、match位置以及实际消费语句。新增33件中的17件有match关键字，1470行合并上下文逐段读过；另16件未发现match关键字。完整原文保留不等于对所有文件进行全功能语义审阅。SCOPE_MAP逐项列出原始身份、机械匹配位置与实际阅读区间。

本地旧promisor checkout无法提供补充固定树保证：一次cat-file只读意图触发其自动对象获取，因ENOSPC退出128。该事实仅说明这条取源路线失败；已停止使用该checkout，没有把失败当文件不存在，也未删任何资料。之后均用既有原件和GitHub固定ref读取。没有宣称全仓、所有feature或下游外部crate已经穷尽。

## 真实匹配结论

| 位置 | 相关行为 | 后像结论 |
| --- | --- | --- |
| shared_terminal_runtime.rs / execute | 穷举 Request | 已有 ExportOwnedScalars，调用同owner同步 exporter 后构造 OwnedScalars |
| shared_terminal_runtime.rs / finish_reply | 穷举 Reply，准入变化后的恢复分类 | OwnedScalars与原只读Snapshot/Dataset等同属None恢复凭据，不制造写ACK |
| shared_terminal_runtime_protocol.rs / call | 入队前特定request验证 | ExportOwnedScalars先validate_bounds，再try_send进入原64槽队列；不是出队后才校验 |
| protocol.rs / recovery | 穷举 Error而非Request/Reply | 错误enum未改，此匹配不受两个新变体影响 |
| authored_stopping.rs | 两个Reply match | 原特定回执之外均有_拒绝 |
| native_terminal_learning / capture_recovery / durable_learning | 原prepare/commit/history消费 | 包含Ok(_)或相应兜底，不漏新Reply |
| native_cli_shared_learning | 原历史Decision ACK | 条件HistoricalAppend之后有_拒绝 |
| native_retrieval_durable_learning | (CaptureProfile, Reply)匹配 | 两个CaptureProfile均有(_,Reply)第二分量兜底 |
| plasticity_learning_producer | ProducerHandle两路径与proposal回执 | 其match为另一enum；Reply使用let…else拒绝 |
| runtime及三组historical/credit测试 | Snapshot等待 | Busy、Snapshot之外有_失败分支 |
| 其余发现的测试match | 字段索引、fixture类型、其它Result/enum | 不枚举被扩展的Request/Reply；具体区间保留 |

本次同时重读新请求类型、exporter主体及协议后像。新reply内部类型不会要求旧Reply增加Clone/Eq派生：原Reply无这些派生。新请求边界仍使用真实reader4096条合同、严格排序与非零单位；没有新任意阈值。该检查不代替Rust类型、借用、Send或宏展开的实际编译结论。

## 后续正常门

原NORMAL_GATE_PLAN保持：最终完整checkout/原锁和正常合同，先 just test --locked -p codex-hepta-agentd，再 just test --locked -p codex-hepta-infer-worker-host，全部TEST完成后才 just fix -p codex-hepta-agentd 与 just fmt。不改变原门、features、权限，不在fix/fmt后重复测试。

实际正常编译会覆盖该固定最终快照默认配置中的具体穷举匹配；本补充不是PASS或可替代门。新增canonical信用为0，source-only修复为0，原七路径after保持原字。
