# Current120：经验证源码进入实际生产路径

本提交把原 Current120 胶囊的 **120 件同一字节源码**放入仓库实际 `codex-rs/` 路径，包含 75 新增、45 修改，分布于六个 crate：hepta-agent-protocol 3 件、hepta-agentd 66 件、hepta-infer-core 19 件、hepta-infer-worker-host 11 件、hepta-learning-artifacts 16 件、hepta-learning-ledger 5 件。源码没有在晋升时再改写，也没有替换正在运行的服务。

## 行为与架构

这批已分层开发的代码连接原检索操作、cognitive learning 协议、同一长期 owner 的只读／提交接口、typed retrieval delivery 与原进程执行、selected startup 的内容／当前性绑定，以及 artifact 撤销前沿的持久化与冷恢复。完整原字节与旧版映射见 `PROMOTION_MANIFEST.json`。

原 owner、operation identity、截止、预算、撤销和 journal 继续控制外部效果；历史记录不能自行重新派发。核验过的物理集成路径把原检索 ACK 送入一次真实 Codex 进程，冷历史再次提交被拒绝。它没有把研究 ranker、Gaussian 候选或新参数自动设为线上模型。

这些接口依赖协议、消费者和 owner 的相同版本。前期已经按 134／140／Current120 的明确切片开发与审阅；本次将最后冻结的生产集合原样、原子地纳入路径，避免只放入导出声明或一侧消费者形成中间不一致版本。

## 晋升前的精确条件

原基线为 `da321d218b4bb5444322873aa05080b9a8cb50c5`，Codex tree 为 `bc6bfdf1f5be91ebd688dc77a025228402d74afb`。晋升前最新父提交的 Codex tree 仍逐字相同；45 个原父 blob／mode 匹配，75 个新增路径缺失。基线以来外围变动只在 .github、research 和 tools/hcsn，原 HIA、依赖锁、构建脚本、配置保持。并发科学结果继续保留。

胶囊 SHA256 为 `b1864a256d3bbf390c23c4ff63e9a24b9290c88b7b2377d0ef4cece12866bf88`。120 件完整内容已重新核长度／SHA256／Git blob／mode，并与原 publication manifest `1483966e3085be9e8dfceb83b3dffb23a4866d37` 全部一致。该旧 manifest 的 refs_updated=false 只描述旧准备阶段；本提交才将这些内容纳入实际生产路径。

提交以新父树为基，限定修改清单，使用 expected-head CAS、force=false；不覆盖未列路径或并发提交。Gaussian 43 与新 49 文件候选和这 120 件实际路径交集均为空。后继 Gaussian 仍须按自身原源码与最终组合执行资格，文本不冲突不能替代测试。

## 三层验证各自保留

1. **Current134 原分层门：** R1 原 2,395 个非 ignored 身份中 2,383 PASS／12 FAIL；R2 在不改原 Rust 源和产物的条件下补齐原 fixture，原 12 个身份单独 PASS。原失败和 8 个 ignored 属性保留，没有一次新的 2,395 项全绿运行。
2. **Current140 R3：** 原最后源码摘要 `6fcdb4f1803e6f08060bbb9690b39260ebb442bf940c35e8d0e5c43108df448c`；R3 实际 14 个库回归和 1 个物理集成通过。120 件晋升内容逐件来自这一原末态。独立审阅记录置于本目录。
3. **Current120 R1 当前集成：** 原 run `53257250874`、commit `55b05c53f17cdedb61f1c78bfde5c7cd0e12eb15`，完整当前源码守卫、fmt、tests-Clippy、Codex 构建、192 模块＋2 平台组件 B1/B2/B3，以及精确 4 Neuron＋1 physical 测试通过。完整原 117 成员和两套独立 reader 已保管，[资格详述](../current120_qualified_r1/QUALIFICATION_R1_ZH.md)。

历史证据没有合并成一轮虚构的全仓测试。晋升过程本身未再次执行编译、模型或 native，也未扩大 feature 范围。记录证明这份冻结源码在上述门中的行为，不宣称任意后继 main、所有平台或所有任务都通过。

## 尚需完成

Gaussian 完整 checkpoint／原 worker 正常和失败终态、宽域 ACT 原生门、F2 真实科学生产消费者、真实不同任务采用新参数和全成本净收益继续分别推进。当前改变的是研究源码与生产路径之间的发布距离，不是对自主 RSI 完成度的重新命名。

