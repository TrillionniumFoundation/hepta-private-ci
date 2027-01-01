# Remote control：按连接代次接纳 outbound 完成通知

状态：SOURCE_ONLY。原生产交错已按源码定位；没有 Rust 执行或生产事故声明。

本包固定 8baf4a9d8d9867770b44947a9149796a4412a8d6 / tree 43d01774d049eb0fb2b973f84c09db280d661a0a，保留完整前像、完整两后像、最小统一 diff、全部适用规则、正常门入口以及实际 caller 原文。已观察研究头 6a73ca5268748a9a21d749c705f0021f375916ef 的目标文件逐字相同，新测试路径原始 404 已保留。这个接合不等于该研究头的完整依赖资格。

生产修复只给 outbound 完成结果附上原 ConnectionId，在相同 key 已属于新连接时忽略旧完成。当前连接结束与不存在 map entry 时的 stream 清理均保留。两文件总差异 207 行（203 添加、4 删除）；不改变原锁、权限、期限、容量、错误或取消发送合同。

新增两项真实 ClientTracker 回归见 REGRESSION_DESIGN_ZH.md。正常顺序为 just test -p codex-app-server-transport → just fix -p codex-app-server-transport → just fmt；实际全部 UNRUN。没有 cargo test、过滤、改 feature/lock/sandbox，也不在 fix/fmt 后自行复测。

SOURCE_FREEZE 绑定每个完整成员。STATIC_SOURCE_CHECKS 只做文本、身份和补丁正向重建，不是 Rust 测试。support 里的 websocket/mod 原文有明确部分阅读边界；没有把全文抓取计成全文语义覆盖。此修复包不给 canonical 新增计数；七份审计正文将以独立 ledger 交 Root 接合。
