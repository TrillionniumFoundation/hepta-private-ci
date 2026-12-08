# 消除已测量的嵌套 Memory 重验：未测试源码阶段

父线 v5b 原正链总计 116.282 s，冷 prior preview 的真实 Replay 期限仍拒绝。其 scope 33.079240302 s：完整 Dataset 准入 6.956138453 s，8 次 Dataset current 共 11.597065327 s，4 次 prior current 共 12.700466622 s，callback 9.494405067 s；Artifact 7 次 CURRENT 读取仅 0.312506803 s，4 次 owner 核验仅 0.000050989 s，14 次 Memory 检查 10.981599045 s。嵌套时段重叠，不能相加。真正热点是重复受保护 Memory/current/clock，不是磁盘 Artifact 本身。

本阶段只做两项可逐调用点检查的合并：

1. 将 initial request 的完整来源校验/JSON 组装拆成私有纯数据函数。原 initial_count_request 入口保留原前后 current 检查。两个 restored 回调使用纯组装和纯 prior 字节绑定：外层 combined scope 仍先验 Dataset+Artifact+Memory、之后保留全部四种 postcheck。preview 回调只有有界纯计算；实际回调在纯组装后仍必须经过 PreparedCountDispatchV1.submit 的新鲜 source current、真实 ModelUpdate 和 durable admission，随后原进程各检查保持。没有 I/O、await、spawn 或外部可观察 effect 被移出门禁。
2. common with_current_source 初始 refresh 已完整执行真实 Memory、读后时点 Artifact、candidate 完整 manifest/eligibility、尾 Memory。之后仅构造借用字段/closure，再进入消费回调，因此去掉紧接着的一次重复完整 refresh；回调后的新 refresh 和失败 fence 保留。此处既没有缓存跨 scope 的 current，也没有删除回调执行边界或 effect 门禁。

预计 preview 的 Dataset current 8→4、Artifact CURRENT 7→4；这只是控制流预测，收益必须由保持原 30 s Replay、25 s worker、60 s ModelUpdate 的下一新 realm 实测。新鲜时钟修正的读后门仍保留，本阶段不为性能删除该检查。
