# CellSplit 最终格式化补丁的独立静态核验

## 结论

最终补丁 `99ec7bbee77ad40c043ce71bbc634ff4cd441aea696c4d986b9a59328591da1d` 与已执行行为测试的格式化前补丁之间，未发现行为修改或范围外 Clippy 产品修改。生产差异只有 import 排序；测试差异为等价的局部类型别名和格式化。持久化实现及迁移文档逐字节相同。

本核验没有运行 Rust、远端命令或任何行为测试，没有改动四个候选源文件、既有 qualification 原件或运行记录。

## 独立重建过程

从固定基线 `7b19b2269f57776d464d0f5364dd601a2765ba2b` 的四个 Git blob 分别写入独立 `pre/` 与 `post/` 目录。对 `pre/` 应用原 `source.patch`，对 `post/` 应用 `post-format-source.patch`；两路 `git apply --check` 与 `git apply` 均成功。

| 输入 / 输出 | SHA-256 |
|---|---|
| 格式化前 `source.patch` | `f4625fc88727e64cdcb6316380033f044e07aea73e84b52ff6935ce69db1af2b` |
| 最终 `post-format-source.patch` | `99ec7bbee77ad40c043ce71bbc634ff4cd441aea696c4d986b9a59328591da1d` |
| 本目录 `RECONSTRUCTION.json` | `f335a1934083dd509015abd006f4a185f124de8b55e1703420a869b4af82ae70` |
| 本目录 `pre-to-post.diff` | `4ac7a62aa6fd62ca3ffb82909b66c50a66017d581cf3f6344a45bd06fb577d1e` |
| 原件 `POST_FORMAT.json` | `92a60f9c9a9d89bac48209eecfd0ad7b81a62ecf85a7209a7828781df9ca1ea1` |

重建后的四个 `pre/` 源 SHA 与 POST_FORMAT 的 `before_behavior_tests` 完全一致；四个 `post/` 源 SHA 与其 `after` 及最终工作树逐字节一致。工作树的 tracked diff 仅含这四个既定路径；最终 `git diff --check` 退出 0。

## 逐文件判定

| 文件 | 格式化前 → 最终差异 | 核验结果 |
|---|---|---|
| `codex-rs/hepta-runtime/src/cell_split.rs` | 仅将 `use persistence::SNAPSHOT_VERSION;` 排到相邻 `PersistedSnapshot` 导入之后 | 这些直接 import 绑定相同名称；未改变表达式、控制流、返回值或权限处理。 |
| `codex-rs/hepta-runtime/src/cell_split_persistence.rs` | 无 | SHA 始终为 `c639661c3eab9a4203f9f70d774a4207396d66df05a5f00d4f21c5ec3fb8ce39`。 |
| `codex-rs/hepta-runtime/src/cell_split_tests.rs` | 函数局部 `type PlanMutation = fn(&mut CellSplitPlanV1);`，数组的原 fn 指针类型改用该别名；两处单表达式 assignment closure 由格式化器加 block；其余折行/尾逗号 | 别名未引入新类型或额外泛型；两处 assignment 仍返回 unit。测试名、cfg/ignore、数据、断言、分支、调用顺序、阈值及故障标记未变化。 |
| `codex-rs/hepta-runtime/CELL_SPLIT_MIGRATION.md` | 无 | SHA 始终为 `4223d706ee7cef24243e0f0f2b2f48130acaa1d56392ed206b946e51df727fac`。 |

## 行为证据边界

本地归档 `native_evidence_ef27/pre-fmt/combined/source.patch` 与格式化前输入 SHA 一致；其 normal/fault 运行记录也显式绑定 `f4625fc…`。最终 `POST_FORMAT.json` 记录两轮 scoped fix/fmt 退出 0、`tests_after_fix_fmt = 0`。

因此合并说明应保留两个层次：**格式化前原件取得实际行为结果；最终原件完成 fix/fmt 和独立静态等价审查，未重复行为测试。** 本记录不把前者改写为后者的实际运行，也不从文件系统故障注入推导断电实测或整体 RSI 功效结论。
