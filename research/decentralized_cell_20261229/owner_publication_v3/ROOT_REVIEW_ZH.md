# CellHead 发布与冷读取：v3 独立审阅

日期：2026-12-29（America/New_York）。这是固定的 v3 阶段记录。

## 行为和权限边界

PreparedCellHeadPublicationV1 把 ridge 载荷、学习合同、统计量及来源绑定到现有 LearningArtifactOwnerService 持久发布请求。轨迹批次须合并为候选实际使用的统计量；重复和替换 provenance 会被拒绝。重试复用原请求，历史 ACK 不授予当前权限。

LoadedPublishedCellHeadV1 从实际 snapshot/payload 冷加载，并在每次预测时刷新 CURRENT、撤回和 manifest 状态。外部语义权限与 source-use 的真实性仍由 host 提供，digest 不等于凭据或 FinalUse。

## 实际验证

原始 v3_agentd.log 为 90,576 字节，SHA256 为 801b91eabeb3e43ffb663f97755e803e92c9a7f92d7a8f1a7f49510d21d24f8f。根代理按固定远端版本取回，逐块及整体摘要均一致。

真实 nextest 结果为 **6 passed / 0 skipped / 2 binaries**；测试运行 15.565 秒，构建加执行 2008.520786 秒。覆盖来源和 lineage 替换、过期和载荷损坏、撤回后拒绝预测且保留 ACK、重试、重新打开 owner 后从固定文件预测，以及 Native/MCP 轨迹的 provenance 和精确合并统计量。冷加载发生于同一个测试进程，不是独立进程崩溃恢复；来源行为是测试夹具，不是独立用户在线训练数据。

构建使用 manifest 记录的 desktop Git HEAD 上的固定源码 overlay。目标基线是 7c8a68eca88bdc9b1317553f2ab3836e49b7af26，上游为 380dc7fabb66e6516cfb79bb6a2a55d2039009fe。本结果不适用于尚未验证的 main489 Temporal V2 合并树。

## 测试后 lint 的逐字节范围

严格 scoped just fix 实际退出 0，耗时 1150.002868 秒；随后 fmt、fmt check、diff check 均退出 0。既有警告仍存在，不声称零警告。

测试后有三处文件变化：trajectory 测试两处 closure 改成方法指针；支持文件使用 inline format；compaction host 两处 PoisonError closure 改成方法指针。根代理比较了前后测试源，并从固定 main489 读取 compaction 原文件、核对 Git blob 后确认只有所述替换。随附两个 patch；断言、夹具和发布实现未改。

rust_validation_v3.json 的原始 needs_review_of_post_test_changes 结果保留。REVIEW.json 记录等价 lint 审阅；已测源码 gzip 和发布源码 gzip 分别保存，不将发布字节改称逐字节已测。

## 后续工作

真实 CognitiveStore/Fleet grant wrapper 的 v4 与 main489 兼容性验证另记源码和运行身份，不预告成功。真实采用、独立用户、训练行语义真实性、跨 store 原子授权和 PoUW 结算仍需对应证据。
