# 固定五状态双通道 H/M 缓存资格

本目录保留原 Source02 纯 JavaScript 探针及其冻结协议，并记录一次原环境实际执行。`STATUS.json` 是当前范围状态；`FROZEN.json` 和 `PROTOCOL.json.status_at_freeze` 的 `not executed` 保留原冻结时点。

实际结果为 passed：3 个头、27 行、117 个 Q 标量、729 个精确稠密全策略参考系统、27 次成功 forward、18 次成功 observe、36 次终止行拒绝、14 项显式负例。完整 1579 条事件在 `raw/EVENTS.json`，实际终态在 `OUTER_TERMINAL.json`，入口/预算计数在 `raw/RESULT.json`。

候选用固定的 H/M 与策略见证直接填写和检查权重，候选策略求解次数为 0；729 个稠密求解全部属于参考端。此目录只覆盖 prior=1/2、odds_base=3、steps=[1,2]、5 个内部状态及三个固定目标。通用多通道编译器、冷进程、HIA/CoreVM、原生 owner、真实任务与同目标能力提升仍需各自的资格。

`probe.js` 暴露 `runMultiObservationProbe(meta,onRecord)`。原资格在 functions.exec managed V8 isolate 中调用，meta 绑定源 blob `dfff81207798cac8ca3b9b7fd2abd598fdfd378b` 和协议 blob `96a18a13e57665b8758ab458f46a6f816ed32fcd`。调用会执行整个冻结资格，不是通用在线 API。未经新执行协议，不应把其他环境运行记作本次 managed V8 证据。

`raw/<profile>/HEAD.json` 是原函数返回对象的可读 JSON；`HEAD.canonical.json` 是从实际 forward 的 head_id 直接提取的规范序列化文本，不含末尾换行，可与加载器的字节相等性约束核对。目录没有冷进程加载资格。

详见 `RESULTS_ZH.md`、`SOURCE_REVIEW_ZH.md`、`SAVED_EVIDENCE_CHECK.json` 和 `PUBLIC_MANIFEST.json`。完整回调副本与函数返回事件在保存前逐条相等；此公开目录只保留一份完整事件数据，避免重复。
