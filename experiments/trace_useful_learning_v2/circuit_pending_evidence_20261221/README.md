# Source-aware Circuit：待完成验收的源码快照

日期：2026-12-21（America/New_York）。本目录保存已经写出并在 Linux 编译过的 Circuit V3 完整增量，以及真实测试中断记录。完整 25 项行为门槛尚未通过，快照中的 Rust 文件尚未安装到研究分支正常生产源码路径。

## 保存内容

`CIRCUIT_SOURCE_V3_PENDING_20261221.tar.gz` 包含 12 个完整 Rust 源码/测试文件、单一增量补丁、真实原始日志、权威进程状态和实现说明；外部 MANIFEST.json 对应包内全部其他文件。源码基线 tree 为 `5dd083b3898d8160eb4eb46a186013dad83f0546`，候选 tree 为 `d665b6003d9b2ba1efde7159d18b18f471da9866`，补丁 SHA256 为 `38a4aa361667d8da512772299c5d53069e827c556df4d131fffe6ff8376808bd`。

代码通过真实来源加载器取得模型，复用现有 native 路由和 Automation Circuit V2 owner。它把不可复制的决策 frame 与实际 Decide ACK、原 fence、选定 child 绑定，并在当前来源复核后执行真实只读 Exit。错误和被轮询后取消的 future 关闭消费端；历史 ACK 保留，但不能单独产生新的可执行 frame。

## 实际验证

| 记录 | 实际结果 |
| --- | --- |
| 既有 native route 基线 | 6/6 通过 |
| 既有 Automation V2 基线 | 8/8 通过 |
| 新生产模块 V1 | 编译完成，旧回归 13/15 完成后被 SIGTERM 中断 |
| 完整 Circuit V3 | 25 项均编译完成，执行被中断，0 项完成 |
| 同 V3、4 测试进程续跑 | 依赖构建期间被取消，未完成测试 |

权威记录均保留原退出状态；取消原因未确定。旧基线通过不能替代新候选验收。没有使用未保存或来源不明的旧二进制冒充测试，没有把 macOS 结果预先写成 Linux 通过。

## 成本与范围

selected-only 只指数值求值跳过未选择的 child。来源、Memory、Ledger 和 artifact 的当前性检查仍多次遍历完整 roster；没有常数时间授权或实测 WAN 加速结论。本实现使用固定 library 时间输入、generation-2 首跳 readout、单轮只读图，没有 native 动态时钟 actor、任意图训练、模型晋升或完整 foundation model 结论。

本快照中的 owner 冷重开仍保留内存 pin/request/frame。随后独立审阅确认：把恢复模块和 Circuit 模块放入同一测试目标，并不构成新进程 restore→Circuit 的端到端证据。联合实现正在另行补这条路径。恢复 R2 测试夹具额外 SlowPath 与两动作契约不一致的问题也已独立定位；该问题不回写本 Circuit V3 历史快照。

下一步验收以实际联合源树、平台、完整行为结果和 scoped fix/fmt 差异为准。此快照用于保存可审阅的工作和失败证据，后续正式实现报告将引用具体通过的版本。
