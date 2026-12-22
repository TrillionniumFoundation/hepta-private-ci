# C3/C4/C5：最终源码、运行资格与独立复核

本记录接续原生产静审，给出已经执行的组合门槛和最终源身份。原静审中“Agentd 尚待运行”保留为历史快照；当前组合已通过库 429 项及 Agentd 79 项正常测试。原 C1/C2 基线已发布为 `f30c1bcddb5184c645f02368e242c5a51bbd174f`。

## 1. 当前完成的行为

原始 g1 继续定义累计 ridge 优化目标，实际服务的 g2 提供父模型和非 action 参数。C3 只安装求解后的 action 权重与 bias，其余 value、uncertainty 及阈值来自实际 g2；求解诊断 head 不充当候选 payload。实际 slot wrapper 检查同一 Memory/Ledger 组合、两套来源授权、slot/epoch、无 pending、固定统计快照和预算。错误或取消关闭消费者。

无参数变化仍保留原累计成员。实际测试经过第三条唯一行、C4 `NoParameterChange(fitted)`、按值回收原状态、第四条唯一行及重新授权/拟合；没有为了跳过 NoChange 而丢弃新数据或扩大旧 grant。

C4 的真实工件发布保留原 g1、实际 g2 predecessor、g3 payload、来源及累计快照。C5 将其接入持有原 journal/witness 文件对的 registered owner。普通推理可在 fit capture 与 publish/adopt 之间追加 tail；实际采用仍要通过当前模型 CAS、epoch、无 pending、selector 验证和真实来源检查。持久 AdoptG3 完成后才由真正加载的 g3 执行原生 forward。后验失败、取消或重开不能悄悄回退到 g2。

冷恢复从原工件与独立保留的可信 registration identity 重建当前 owners。B 进程不复用 A 的 Memory Arc，也不重新 fit、sign、publish 或 adopt。readback 复验当前来源后返回原完成输出，不重复 forward。

## 2. 源码阅读与机械变换

Root 已完整阅读 C3 数值实现与六项数值测试、实际 slot fit/来源实现及八项新集成测试；C4 六个完整生产模块；C5 十一个完整生产文件、lib exports 及七个完整测试源文件。原始 C5 tests-v2 补丁 SHA-256 为 `497bc9da9a0611c38b2aca065bd6c984f6a35f5bf837ba1bd4b99f8e461f6301`。这些独立输入和组合修改前后原字均在封包中。

最终 whole tree 为 `2d6a8a440bc65764d6386013a894352fbaff4ca1`，codex tree 为 `57dd37d2332a8b84b07bc8e54da2ff95d7887ecc`。相对 C1/C2 有 41 个源码/测试路径变化，其中 27 个新增。完整清单 SHA-256 为 `d8af1ffa67749e6ab24ba70386674119da2b2b1763e9c7cf82dc20f5ec02acea`。

Root 的独立检查读取了实际 13,630 条源路径，共 216,255,233 字节，核对每条路径的模式、字节数、SHA-256 和 Git blob，并重建基线、库测试、Agentd 测试、Clippy 后及最终五组 whole/codex tree。完整清单身份核对不等于声称逐行语义审阅了全部 216 MB。

库测试到 Agentd 测试之间只有九个 Agentd 测试文件新增或调整，neuron/intelligence 输入未变。之后 Clippy 仅保留两个新测试文件中三个 unused import 删除；旧 compaction 文件两处建议已还原原字。最终 41 个选定文件中 24 个发生 rustfmt 变化。Root 使用同一 Rust 1.96 rustfmt binary、原配置及精确参数，在独立输出目录逐字复现这 24 个转换。未重新运行功能门槛，也没有把删导入统称为格式化。

## 3. 原始运行与失败均保留

| 事件 | 权威 job | 实际结果 |
| --- | --- | --- |
| 正常库门槛 | `1a29c5ce1ac-d253-82c1` | 429 PASS，0 skipped，exit 0 |
| `--no-run` 编译准备 | `1a29c5ffbb5-d253-8318` | 与仓库默认 `--no-fail-fast` 不兼容，exit 2，未进入 Rust 编译 |
| Cargo 编译准备 | `1a29c62603f-d253-835a` | 两处测试编译问题，exit 101，未执行测试 |
| 正常 Agentd 门槛 | `1a29c6a70d7-d253-8441` | 79 PASS，4 默认 skipped helper，exit 0 |
| scoped fix | `1a29c6d9477-d253-84a1` | exit 0，明确机械改动 |
| fmt | `1a29c726258-d253-8530` | exit 0，24 文件格式转换 |

实际编译失败是未声明的测试 `pretty_assertions` 导入，以及测试关闭 store 时试图从 Arc 移出 self。修订使用已有内建断言及唯一 Arc 的 `try_unwrap` 后关闭；没有新增依赖、修改生产权限或用克隆 owner 避开真实关闭。

Root 对完整 gate.log 与 JUnit 逐项对照，429 和 79 个通过案例的集合完全一致。Agentd 的 17 个新增 active 是 C3 八项、C4 三项、C5 六项；四个 process helper 仍按正常配置记为 skipped，由相应 parent 测试内部调用。

首版 root 检查器错误要求 durable worker stdout 包含全部案例，因此 job `1a29c7bdad8-d253-860c` exit 1。实际 runner 把完整日志写入 gate.log，只在 worker stdout 打印 START、RESULT 和末尾文本。修正的检查器校验原 RESULT 对完整日志的身份绑定、全量 log/JUnit 和所显示尾部，job `1a29c7d84a0-d253-8632` exit 0。这个失败属于检查器的输出布局假设，原功能结果与源码未改变；两版检查器及原退出都保留。

## 4. 封包及可复核范围

归档 `HEPTA_READOUT_DESCENDANT_C345_20261221.tar.gz` 为 10,388,928 字节，SHA-256 `581db983d3be1f4af657e60a64ae13b6007494372c6a58b7825f8e27ba8872ee`。包根为 `readout-descendant-c345-v1/`，438 个普通文件，包括 437 项单一清单与清单自身。Root 逐成员对照归档、磁盘原件、大小和摘要；job `1a29c7f5114-d253-865d` exit 0，无遗漏或额外普通成员。

实际成功测试中断言不同 A/B PID、原文件重开及当前 owner，但正常 Nextest 不保存成功子进程 stdout，临时数据库也已清理。封包没有那些 12 次新子进程的原 PID 输出或原数据库，不会声称包含。原源码、完整测试日志、JUnit、权威退出、输入与最终源码均保留。

## 5. 尚须另行证明或实现的范围

本片实现的是同一个 Cell 的 native readout g2→g3 一跳。C3/C5 的 fit 持有 `&mut slot` 跨 await，已验证 capture 和采用之间的推理尾增长，尚未验证同一 owner 的 fit Future 运行中并发 execute。多 Cell 并发、用户前台延迟和多主机吞吐没有被这组正确性测试测量。

A/B 用例是正常 A 完成后 B 冷重开；真实 Future 取消不是整机断电或全部 fsync 时点的崩溃注入。当前来源前后读取是顺序观察，不是 Memory、Ledger 和 artifact 三个存储的原子撤回。固定文件身份也没有证明全局 slot 唯一性或 WAN 迁移。

现有 selector 验证决定是否接受选择输入，尚未提供生产 selector issuer，也没有把正向 held-out 效用和 Trillionnium-Chain 的实际奖励消费接成同一闭环。`SignedSelection` 有效、工件已发布或模型已采用，都不能单独替代“有用工作”评价。

因此这次通过不能推导出 g4/任意代续训、完整 CellDefinition/canonical CNS 已采用、全部模型 BP 可替代、真实质量提高或新的 foundation model 已形成。这些目标继续保留可执行的单独验收条件。
