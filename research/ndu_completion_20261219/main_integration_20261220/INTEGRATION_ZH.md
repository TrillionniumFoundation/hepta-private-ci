# 主线与 NDU 研究的持久化整合

日期：2026-12-20。本文首先记录固定合并输入和代码决策；合并源码的实际测试结果另附原始执行记录。

## 固定输入

- 研究父提交：`284a3f3a1845e7b03062aab2bdc3801dcfb31c7e`，已包含两条后续研究线、独立审计、数学核对和 CPU 检查源。
- 主线父提交：`e833fb60650dc4c79dd7c9b68e11ccc27fa62494`。
- 实际共同基线：`47601b765ac1f6831bb0403a64cb42200729850b`，由 GitHub compare 返回的 merge_base 核对。该基线后 main 有 13 个提交。

采用原生 Git `merge-tree --write-tree --merge-base` 对固定快照作三方整合。研究父提交中更晚的研究文件逐一保留。唯一发生文字冲突的文件为 `durable_control.rs`；具体路径与输入保存在 [MERGE_SCOPE.json](MERGE_SCOPE.json)。公开提交保留两个父提交，既不覆盖 main 的 feature grant / Sequence Reader / Cell population 增量，也不覆盖研究线的 local candidate completion。

## 同一日志的三类恢复空间

主线加入 neuron feature journal，研究线加入 local candidate journal；它们与原有 native capture journal 共用同一 `inference.control` 文件及容量上限。只合并字段和事件前缀不足以完成整合：三类未决操作已经占用的恢复空间必须共同计数。

设日志已持久化字节为 J，capture、local candidate、neuron feature 的待完成预留分别为 C、L、N。普通追加使用

\[
J+\lvert e\rvert+C+L+N\le M.
\]

一种 journal 发生状态迁移时，只替换该种的预留为 next 值，其他两种保持当前值。因此完成一种操作可以消费并释放它自己的空间，同时保留另两种恢复容量。

| 追加入口 | 使用的总预留 |
| --- | --- |
| 普通 request / native event | C + L + N |
| capture event | C_next + L + N |
| local candidate event | C + L_next + N |
| neuron feature event | C + L + N_next |

统一 helper 明确接收三项预留，不在底层隐式重新添加旧值。各项相加使用 checked arithmetic。只有 write / flush / sync 成功后才更新内存 journal；原有未知持久化结果的 writer fence 保留。

冷启动按各自原始前缀 replay，并在普通 source settlement 后更新 local candidate 的来源观察；结束时验证 J + C + L + N。capture Begin 与 local Prepare 原有的两行最大事件余量检查同时计入另外两种预留。native 新执行准入也在扣除三种已有恢复预留后检查该余量。

这些改动合并容量和恢复语义，模型选择、真实 owner、授权、外部调用和任务效用仍由既有接口负责。函数测试不能替代实际四模态生成质量或原始 v4 云端训练对账。

## 验证范围

主线新增 Cell population CLI 的既有 Python fixture 使用未排序的七个 head，而生产 `Population.validate` 要求 cell_id 严格递增。源码审阅发现该 fixture 的首次 install 会被拒绝。本轮将同一名单排序，保留生产校验和全部既有断言；这一发现来自执行前审阅，不冒充已经观察到原子进程失败。三包 Rust suite 不会自动执行这个 Python 脚本，因此另需构建 native CLI 并实际运行其四个子进程用例。

新增组合回归覆盖同一 owner 上三种未决记录、交错完成、重复完成的幂等性和冷启动 readback；容量边界 fixture 检查无关追加不能消费别类预留，以及各类终态写入可以消费自己的已预留空间。

已完成的旧最终研究源两包测试为 285 passed / 1 skipped，它不包含本文主线增量。合并后需在另一隔离 checkout 以固定源码执行 core、worker-host、neuron 的必要 scoped 测试，先后记录源码及锁文件身份，保留全部失败和跳过项。未取得这一结果前，不将旧成功移作新源码的通过证明。

## 发布原件与仓库大小规则

在固定合并提交对 main 运行现有 blob-size checker，检查了 1,638 个改动路径，首次退出 1；六份历史实验原件或完整逐项数值结果超过 512,000 字节。这些原件的既有清单、admission 和冻结读者绑定了精确路径与字节。本轮按仓库已有“intentional large checked-in assets”机制登记这六个精确路径及 SHA-256，保留其内容与复现接口，规则的全局大小上限保持原值。完整资产清单及原大小见 [LARGE_EVIDENCE_ASSETS.json](LARGE_EVIDENCE_ASSETS.json)。

本轮新 Qwen 结果在发布时采用无损 gzip，解压后与运行原件逐字节一致；其原件和压缩件身份均保留。规则修正后的实际检查结果另外记录。
