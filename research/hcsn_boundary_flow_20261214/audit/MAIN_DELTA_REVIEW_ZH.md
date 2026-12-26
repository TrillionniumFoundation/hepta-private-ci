# main 更新后的增量审计

日期：2026-12-14。完整初始树为 03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa；研究期间观察到 main 到达 c88fb902634ee664a1598649d815648bb00eccfe。完整 compare 记录表明前进 9 个提交，只有两个路径的内容改变。未将这个新主线合并进当前独立研究分支。

## 1. 覆盖身份

| 项目 | 内容 |
|---|---|
| 原主线 Git tree | 11dd9a616b3558766bf679888bf7c23b76298c32 |
| 新主线 Git tree | 32969b23a873f7826a5ad7ebaa2ac6407f9f3f73 |
| 最新树跟踪条目 / 不同 blob | 12,576 / 12,356 |
| 最新树不同 blob 总字节 | 175,119,797 |
| 本次额外读取字节 | 143,083 |
| UTF-8 文本路径 / HCSN 命中路径 | 12,330 / 201 |

两个新文件的原始 bytes 已取回，并分别核对 Git blob SHA 与 SHA256。[增量脚本](audit_main_delta.py)将它们代入初始完整路径清单，从底层 blob、mode 和目录排序重新构建全部 Git tree，结果与新 main 的树 SHA **完全相同**。因此“其余路径未改变”得到完整树身份的支持，而不只依赖路径名搜索。

完整证据：[compare](main_delta_c88fb902/compare.json)、[新清单](main_delta_c88fb902/main_tree_manifest.csv.gz)、[增量摘要](main_delta_c88fb902/inventory.json)。

## 2. 修改内容与影响

| 路径 | 新 blob SHA | 静态审阅结论 |
|---|---|---|
| codex-rs/hepta-memory-retrieval/src/engram.rs | 5c142d729393429b278596135c16a770f60793ee | 召回图索引、Q32 settling、稀疏选择和分批摘要计算 |
| codex-rs/hepta-memory-retrieval/src/engram_tests.rs | 881b2b1e5464c3a8b42cfa8dc3af49b775ed9e26 | 原算法差分参照、校验错误优先级、摘要 framing 与交替性能试验 |

主实现将图节点 ID 解析为本次借用期间的序号和出边区间，避免复用可变公共快照的陈旧地址或摘要缓存。settling 仍先完成所有 raw 加法，再统一执行活动选择；按 canonical 源序散射保持每个目标原来的 Q32 加法顺序。逻辑遍历计数在跳过不活动源之前计算，因此实际省略计算不会悄悄减少原账面边数。

移除展开函数内部的节点数量截断有一个关键前置条件：settle_engram 已在展开之前拒绝整个快照超过 policy.maximum_nodes 的情况。因此这项改动不能单凭局部 diff 解释为绕过上限。源代码和新增测试均保留该前置检查。节点/边的 canonical 校验、缺失端点与重复边错误顺序也有独立旧实现参照。

摘要计算改为分批送入已有 Digest32Builder，字段顺序保持；新增平面编码参照检查跨块尾部修改和关系/支持项 framing。候选 top-k 先 partition 再排序，序号在已经规范排序的节点/边中承担原 ID 的确定性 tie-break。

这些修改属于现有固定点记忆召回路径，没有修改 HCSN Call/Risk 核、边界、积分器、训练器、HeptaRuntime provider 或 HIA 后端。原报告所列 HCSN 模型和产品集成结论在这个最新树上仍适用。Engram 的整数 settling 与本轮连续自由边界动力学属于不同算法，不能把其性能试验算作 HCSN 训练加速。

## 3. 验证边界

本增量审计完成文件读取、身份验证、完整树重建及改变逻辑/差分测试的静态审阅。当前本地环境没有 cargo、rustfmt 或 just，本轮没有运行这些 Rust 测试，也没有把 ignored 目标机基准的源码当作已执行结果。没有为了补审而修改生产文件。
