# A4a：raw-profile 内部 learner port 的独立复核

## 结论和范围

**PASS_SCOPED_REVIEW；没有发现需要阻断这次限定抽取的功能或数据一致性问题。** 当前改动把既有 ridge raw-action learner 的五项调用收敛到私有接口；原公开入口、permit 的具体类型和已有持久化格式保持相同。证据支持原 raw-profile 历史字节可由新代码回读，以及新委托路径通过已有定向门禁。它不建立 A2 数值更新的 durable attempt，不建立任意 learner 或共享 encoder/训练行证明的通用框架。

本复核只读源文件、原测试日志与保存工件，**未重新运行测试、训练或 native 数值实验**。独立检查脚本及机器结果与本报告同目录。审阅所依据的是固定对象，环境恢复后再次读回的 CHECK.py 和 REVIEW_RESULT.json 与原记录相同。

## 固定对象

| 对象 | 固定标识 |
| --- | --- |
| 产品来源 | `83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a` |
| 作者 31 文件证据树 | `d721589f7b03d3bf056bc6c7ac43db1cd38281f9` |
| PROVENANCE.json SHA256 | `56055bc383d9fa53ff6aa88819331b6c9c0ea66101f68b1701fe3ce93caf985a` |
| baseline 原测试 source manifest SHA256 | `c4ff57227c659a5f486de0c2356b3f362bc2abd639bbf003a642d1ca8d74873c` |
| new 原测试 source manifest SHA256 | `7b26c3efbf8a146f7541dddf0352ffc406f67b2fce4f28dd36bc7d8f9508fed9` |
| 独立 CHECK.py SHA256 | `feed19fbda40b19547316001b0875b2397faa1fee4589a74f59822bb8eec7ad6` |
| 独立 REVIEW_RESULT.json SHA256 | `52949884d2cddb32053cb9dad6699cdd49d1111ddebc12790d5745cd13844f63` |

## 真实产品接线

新增的 `RawActionOnlyLearnerPortV1` 位于私有模块，`pub(super)` 仅供父模块使用。五项委托分别调用既有具体 `CellHeadUpdateLearnerV1` 的请求检查、admission material、attempt receipt、candidate artifact 和 `CellUpdatePortV1::propose`。代码未接受调用者提供的新 codec 或新的任意 profile。

`preview` / `admit` 的公开签名和公开 struct 定义逐文本相同；permit 仍持有原具体 learner，preview/run 才短暂借为内部 trait object。原授权/消费者检查、预算、material、validator、completion 和 frame store 没有被这一抽取移动或替换。独立比较确认 19 个关键 profile 文件字节相同，包括 source-set profile 全组。

最终四个产品文件共 228 行新增、9 行删除。training 核心为 13 增、9 删；原测试文件增加 3 行注册；私有 port 62 行；兼容性 probe 150 行。此规模包含测试代码，不应把 237 行都描述为生产运行逻辑。

## 兼容性证据与独立核验

baseline 在原产品实现上运行真实 ridge fitter，记录 `fit_attempted: true` 和真实 candidate。probe 在 permit.run 前复制 admit-only journal/witness，完成后再复制 completed journal/witness，同时保存 request/admission/completion/artifact 的完整 canonical 字节。baseline 自身先回读这些历史副本；new 的冷读只打开副本并核对 readback/re-encoding，不创建 learner、permit 或新授权。

独立脚本核验两工作区各 233 个保留产品来源条目、baseline 246 和 new 247 个源码条目，以及完整的 31 文件交付清单。8 个历史 fixture 的作者清单、实际 baseline 字节和交付副本全部匹配。各阶段 receipt 所列 fixture 也完全相同。审阅前后原 fixture 与交付目录均未变化。

| 作者已实际执行的阶段 | 原日志结果 | 本次复核判断 |
| --- | --- | --- |
| baseline export | 1 passed / 0 failed / 0 ignored | 原 fitter、admit-only 和 completed 字节确实生成并保留 |
| new cold read | 1 passed / 0 failed / 0 ignored | 新代码回读原 8 个文件，字节与 canonical 结果一致 |
| new raw gates | 17 passed / 0 failed / 2 ignored | 候选前向、NoUpdate、retention 错误、consumer/授权、预算、lost-ack、process exit、file lock 等既有定向门禁通过 |

最后一行的两个 ignored probe 正是前两行已经显式单跑的 probe。17 是 Cargo 测试条目数量，包含子进程辅助测试，不代表 17 个独立科学样本，也不代表整个 workspace 测试覆盖。冷读本身不调用新 learner port；其与已有 live gates 的证据作用不同，应分别保留。

## final fmt 的边界

作者 final fmt 后没有重新执行测试，机器结果明确记录 `tests_rerun_after_fmt: false`。独立比对确认 training.rs、training_tests.rs 和 learner_port.rs **与实际运行测试时逐字相同**；仅 compatibility probe 的排版变化。因此运行逻辑有原精确字节测试证据，最终排版后的 probe 不能被描述为重新实跑通过。

| 最终文件 | SHA256 |
| --- | --- |
| cell_head_training.rs | `b33aa0858249acfe91460d1822f617953e5d88a057c365547d68eb5bdd6da621` |
| cell_head_training_tests.rs | `981671dfd509febe6ae005484c060fb480eab598e3b520c0e47ba3dad1be046d` |
| cell_head_training_learner_port.rs | `d50b7475ea5918ef76fb015efcd30bb46b3bfae45be896d180e92d350d914b0b` |
| cell_head_training_compatibility_tests.rs | `6be4ac9cd8765c135e3b8d3f1859a7de231772ddc1cfade2d87c9ccda8cac51a` |

## 仍需保持的结论限制

- 只有原具体 ridge raw-action learner 实现了新私有 port；这不是任意数值学习器的持久化合同。
- 历史 journal/witness 的冷读不延续原授权，不重启原 attempt，也不把历史副本转换成可转移许可。
- probe 的 FixtureAuthority 使用真实 CellOwner 历史，但它仍是受控测试策略；不能外推为 production Memory 权限验证。
- 本次独立审阅核对保留的产品来源 registry 和每个本地字节，没有重新从 GitHub 拉取全部 233 个文件。
- A2 durable attempt、恢复后重新执行/去重，以及数值候选 adoption 仍未由 A4a 关闭。后续扩展必须另定 profile、codec 与恢复语义，不应借此兼容性结果宣称完成。

独立复核耗时约 0.040 秒，仅用于读取和比较既有文件；它不是科学实验成本。报告中的测试时间、测试计数及结果全部来自作者已经封存的实际执行证据。
