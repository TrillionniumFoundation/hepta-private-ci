# 授权 P 更新与联合 Riccati DAG：正常门和生产提交

## 已完成的交付

生产分支 research/ndu-f32-encoder-joint-main-a09-282018-v1 已从 f607f1d8464fac190aa1aae909edffc96a949dfd 更新到 [4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6)，最终 tree 为 24d73e6981ca70fc57380140a76adcaa54a6bd32。

17 件最终 Rust 文件与真实 fix/fmt 后捕获原文完全一致。10 个提交逐个回读，实际 changed lines 均低于 500；两件较长测试文件按完整函数边界分阶段添加，既有模块的注册和消费端接线在最后提交统一启用。分支只在全部提交核完后作一次非强制、带 expected parent 的更新。

## 正常资格

| 阶段 | 真实结果 | 原 job |
|---|---|---|
| 初始 V4 准备器 | exit 1，目录检查发生在创建之前；尚未写源码或编译 | 1a2bb7eb252-49c7-4faf |
| V4.1 准备器 | exit 0；只修这一目录检查，更新两件宏导入 | 1a2bb7fca34-49c7-4fdf |
| Caller | PASS_HEPTA_CALLER_CLOSED_SET | 1a2bb812574-49c7-501d |
| Scoped test | 305 run / 305 passed / 0 skipped | 1a2bb864247-49c7-50c8 |
| Fix | exit 0；测试文件四处 redundant clone 删除 | 1a2bb880861-49c7-510f |
| Fmt | exit 0 | 1a2bb8a30fe-49c7-5164 |
| Capture | exit 0；17 文件双读、无源码写入 | 1a2bb8afa31-49c7-5187 |

测试包是 codex-hepta-ndu。此前包含另一个 crate 的 348 项门与本次作用域不同，不能直接用总数比较覆盖。此次包含原授权偏好、F32 refinement、后继 Emit ACK 和 13 项 DAG 测试；它仍不包含后续 EpisodeWorkAccount 或 HIA counted-port 候选。

正常顺序是 test→fix→fmt→只读 capture。fix/fmt 后没有追加测试。Cargo、Bazel 锁、仓库规则和格式化工具的 13 项固定输入未变；无须由本增量触发 Bazel 刷新。六个新生产模块为 352、119、281、387、222、235 行。

## 原件和独立复核

ACTUAL 各分片无分隔拼接还原 2,917,263 B / f98c168c482dbfc9503b37171f81c11e4fb665dc4ebf97eeae66c4557510ef83，即原 blob 246776f780a744d61760aaa8073581ff380f1ff4。75 原成员包括全部实际请求、原始工具返回、终态、完整 stdout/stderr、读流页、repair result、1,070,678 B 捕获、13 份 fix/fmt 差分及最终 17 源。

SOURCE_V4 与 SOURCE_V41 保留未执行时的两版完整冻结。之前 V3 的首次 E0659 编译失败与离线 Git 原件已在相邻 combined_offline_v3 目录交付；该失败没有覆盖或删除。

Root 的 404 项复核属于原件一致性检查：lossless u64 身份、前驱完成次序、持久双 EOF、逐页字节、17 源双读、全部补丁正反重建和固定输入。它们不是新增 Rust 测试。初次独立解析漏掉 nextest 在 1–99 前的左侧空格，导致一个统计检查误报；原误报和精确修正分别保留，没有因此重跑测试。

## 本次代码解决的边界

P 更新走原真实 authority、FinalUse 与 bounded payload consumer，保留原 subject/state/revision/费用/时钟约束。DAG 按真实联合 counts 求 continuation，保持完整合法菜单、公共后继身份、失败前缀及终值费用一次计算。后继节点必须按自己的区间重新检查选择，不能复用根节点的 strict 标志。

原 62-node 集成中的 graph、P、ledger 工作报告仍是局部计数。这一提交未把它们改称统一 episode 预算。统一 private account、真实 HIA host 联调、自然多模态模型和未知条件 law 的学习属于继续推进的后继。

本目录不声明 required GitHub CI 已成功或 PR 已合并。CODE_PUBLICATION.json 保存这次真实远端更新；ROOT_QUALIFICATION.json 给出精确资格范围。
