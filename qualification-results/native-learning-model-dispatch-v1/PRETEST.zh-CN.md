# 复用原真实 ModelUpdate admission：PRETEST

共享 helper 提取既有 count 的原生 AuthorityLeaseRegistry 发行、protected-clock 时间调用、create-only intent/request/Dataset、verify_use、dispatch witness 和 ADMITTED 原件持久化。原 count prepare/submit/finish 接口保持；CountAttempt 只是相同字段结构的别名。固定 count 的五个 schema/operation/destination/scope 字符串及 finish 原文已做只读字节核对。

来源验证仍由原 opaque typed owner 承担，helper 没有新 Memory/Artifact/signature owner。共有 closed profile 中 ToolState 尚无可用构造器，下一阶段只能从真正 FrozenToolStateDatasetV1 与 typed request 绑定后开通。外部请求不能指定 module、role 或 operation class。

实际派发前先核 source current 和真实 model lease；witness 的撤销锁只覆盖原 durable admission，不覆盖子进程管道等待。原 child 同步发送每轮仍检查当前性，终态/失败原件与全部 postcheck 保持。任何途中失败都不触发补发。

本阶段无新增程序/模型/child 执行，尚未运行 Rust。需根端现有真实 count update/cold restore/Artifact/revocation gate，以及已新增 Tool 传输与 codec 数据 gate 通过后 just fmt；当前 PRETEST，不能写为已通过。
