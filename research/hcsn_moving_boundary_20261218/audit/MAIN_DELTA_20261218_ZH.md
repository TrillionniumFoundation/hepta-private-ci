# main 后续增量审计：2026-12-18

## 1. 固定范围与结论

本报告补充 [固定基准的全仓审计](REPOSITORY_AUDIT_ZH.md)，不改写其审计基准，也不把一次增量检查称作重新逐行审计当前全仓。

- 基准：1c9bba2f4add855f5f47bde99d340bad3b7ab731。
- 本次目标：009f20254945e6a3b7220c9f43a22a0522d35940。
- 读取时间记录：2026-12-18 10:06:15 UTC，即 America/New_York 05:06:15。
- 端点关系：ahead=17、behind=0，merge-base 为基准；目标的第一父提交直接就是基准。
- 完整净变化：3 个文件，新增 543 行、删除 0 行，全部位于 codex-rs/hepta-evidence。
- HCSN、NDU、weight_edit、continuous_time、HIA、learning-rule 及本研究目录没有端点净改动。

目标是合并 PR #8586 的提交，主题为 provider turn 证据快照读取。17 是 Git 图中新可达提交数，包含该分支多次同步 main 的合并；不能说成 main 顺序新增了 17 组独立功能。本次 first-parent 推进是一笔直接合并。

[不可变端点比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/1c9bba2f4add855f5f47bde99d340bad3b7ab731...009f20254945e6a3b7220c9f43a22a0522d35940)、[目标提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/009f20254945e6a3b7220c9f43a22a0522d35940)。完整 17 条提交元数据、3 文件清单、两端 blob 身份及树证据见 [MAIN_DELTA_20261218.json](MAIN_DELTA_20261218.json)。

## 2. 清单完整性及截断处理

先调用 github_compare_commits，实际返回 3 文件、17 提交统计；too_large 为 null。本报告没有把 null 解释为 false。

再读取原始 compare API 第 1 页，per_page=100：commits 长度 17，与 total_commits=17 相同；文件清单仍为 3，远低于 300 文件上限。响应也未提供可以当作明确无截断证明的 too_large 标志。因此又独立比较两端 Git tree，而非仅相信这 3 项或依赖文件名筛选。

采用非递归树读取：子项的 SHA、mode、type 全同，整个子树即不变；只继续读取不同的子树。实际读取的 8 个响应全部明确 truncated=false：

| 比较目录 | 基准直接子项数 | 目标直接子项数 | 变化范围 |
|---|---:|---:|---|
| 仓库根 | 56 | 56 | codex-rs |
| codex-rs | 166 | 166 | hepta-evidence |
| codex-rs/hepta-evidence | 4 | 4 | src |
| codex-rs/hepta-evidence/src | 37 | 38 | 下述 3 文件 |

没有新增或删除整个目录而未展开的情况；树差分的叶节点清单与 compare 文件清单完全相同。完整性由树对象比较支持，不是把“前 300 文件”当成全量。机器记录保留 8 个完整树响应，便于独立复核。

基准根树为 2723bd3a1aeb6e654440d7e96e1e5e544c3a166d，目标根树为 9a0e008f1af426c41160e814aaaafeb3031f6d50。

另外读取未变化的 research 树 941f00d5e58ab70c03efd035d01fecb62c368498：只有 1 个直接子项，truncated=false；其中没有 hcsn_moving_boundary_20261218。因此本研究目录在这两个 main 快照中都不存在。本笔主线合并没有携带本研究目录，远端研究成果发布不能因此被写成已合入 main。

## 3. 全部三个文件的实际改动

已读取三份完整补丁，并获取两端现存文件的完整正文；返回 blob 与树对象一致。新增文件在基准端不存在。

| 文件（均位于 codex-rs/hepta-evidence/src） | 状态及行变化 | 内容 |
|---|---|---|
| lib.rs | 修改，+5/-0 | 导出 ProviderTurnEvidenceSnapshot，并注册新增测试模块 |
| provider_store.rs | 修改，+106/-0 | 新增按精确 thread/turn、在同一 SQLite 读事务中查询已存 provider 尝试的快照 API |
| provider_turn_tests.rs | 新增，+432/-0 | 6 个 Rust 测试函数，检查查询范围、pending/terminal、上限拒绝、重开读取、WAL 快照及原有解码校验 |

新读取方法 read_provider_turn_snapshot 要求非空 thread/turn，max_attempts 为 1..=1000；先读两张表的全局序号上界，再按序读取匹配尝试。查询多取一条以识别超限，超限报错而不返回静默截断的前缀；逐项复用原有权威解码，并核对记录绑定与查询一致。

这些序号是诊断上界，不是持久分页或血缘令牌；记录数上限不等于字节预算。无 receipt 代表证据待定，不能推出没有执行或没有花费；空查询也不能证明物理尝试为零。实现及说明均没有赋予训练或付费许可，也没有启动 provider、派发训练、改变预算或改变学习规则。

新增测试的定义已静态阅读，本次未执行 Rust 测试、构建、数据库操作或 CI 验证，因此不对测试是否通过作新结论。此处审查是改动内容与研究相关性的检查，不是该数据库功能的全新生产认证。

## 4. 对本轮研究结论的影响

| 研究相关范围 | 增量结论 | 证据 |
|---|---|---|
| HCSN、神经元、连续时间动力学 | 未改动 | 完整净变化仅为上述 3 文件；hepta-neuron 子树 SHA 不变 |
| NDU | 未改动 | hepta-ndu 子树 SHA 不变 |
| 权重编辑、可塑性及学习规则 | 未改动 | hepta-plasticity、hepta-learning-artifacts、hepta-learning-ledger、hepta-contracts 子树均不变；新增补丁不改变更新或采用合同 |
| HIA 执行、算子 ABI 与训练 | 未改动 | 本次全部新增代码仅为证据读取和测试，没有 HIA 调用、算子或训练实现 |
| 本研究源代码及实验结果 | 不在此主线增量中 | research 子树相同，本研究目录在两端均不存在 |
| provider 证据可观察性 | 新增有界读取接口 | 可以整理已记录的某次 turn 尝试，但不能代替实际 GPU 分配、计费或训练收据 |

这一增量没有改变本轮关于可解动力学、BP、局部编辑、HIA 原生接入或多模态证据缺口的结论。原有固定基准审计仍准确描述其基准；本报告补上到指定新目标的完整净变化，不将研究分支发布与主线采用混为一谈。

## 5. 方法及限制

全程使用只读 GitHub API 获取指定对象，没有本地 git fetch、切换分支、合并 main、重跑实验或更新远端引用。机器记录保留新增可达提交的完整元数据清单；没有声称逐个审计这些提交的全部中间历史树，结论针对两个端点的净内容差异。

首次本地写清单时执行器短暂断连，工具明确返回写入失败；API 结果仍保留在工具会话存储。恢复后从原读取结果写出本报告及清单，没有重建丢失的实验数据，也没有重复实验。读取清单的完整性不依赖本地执行器状态。

main 后续仍可能继续推进；本报告只覆盖这两个不可变 SHA，不能作为对任意未来 main 的持续审计声明。
