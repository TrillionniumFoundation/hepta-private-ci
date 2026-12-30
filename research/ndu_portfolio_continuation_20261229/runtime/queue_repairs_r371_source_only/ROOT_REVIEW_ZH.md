# R371 两项队列修复：已审源码，正常门尚未运行

第一项在现有 SQLite 事务读取真实排队行之后，先比较输入 id 数量，再决定是否进入复制、排序与精确多重集合校验。它减少不合基数请求的额外复制/排序，仍保留全部相同长度的身份校验；不声称避免 RPC 解析或数据库读取。

第二项在 exact dispatch 已出现 rollout 错误且 release 再失败时，同时保留原 QueueServiceError 和完整 ThreadStoreError。成功 release 仍返回原错误，仍且仅 release 一次，未增加恢复、重派或强制解锁。

Root 全文阅读全部生产差异、新增回归、实际 start/dispatch/read-rollout 调用路径、原字段与 app-server 错误映射。额外固定读取 absolute-path/src/lib.rs，确认新集成测试使用的 test_support::PathExt 为公开模块。未将未改动大模块的逐字保存称作 Root 全文语义重审。

完整原件分别保存在两个 ORIGINAL_SOURCE_BUNDLE.json；APPLY.patch 是可直接审阅的精确差异。Root 独立重建四个后像：reorder 55 项、双错保留139项字节/差异核对零失败。这194项不是 Rust测试或编译。

新增三个回归定义均未运行。normal TEST→FIX→FMT→CAPTURE 待可用执行环境完成；保持既有 Rust1.96.0、just/nextest、锁和特性。公开错误 enum 新 variant 的仓外穷尽匹配兼容须另行处理；已读 app-server 使用 fallback 映射。

两个候选均冻结于 fc44989916a2832869db235845924ad403825b2d 的源码。未修改共享生产 checkout，也没有主分支部署；后续应用须核完整前像或新测试路径确实不存在。SOURCE_ONLY 状态在真实正常门完成前保持。
