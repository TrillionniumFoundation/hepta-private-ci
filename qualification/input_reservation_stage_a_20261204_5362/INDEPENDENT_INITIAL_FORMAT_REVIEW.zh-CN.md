# 输入预约 Stage A：初始格式化独立差异审查

结论：**通过。没有发现语义变化或 P0/P1；可以在该格式化版本上继续原计划的 scoped fix / 资格门。** 本次仅读取原始文件、核对摘要、审查完整 diff，并在独立 Git index/object 目录重算树；没有运行 formatter、编译或测试，没有改动作者源文件。

## 精确输入

- 原源码清单 SHA-256：`b246339abaf1592ddf9e4edc798d58a46a7ec1c9ad628acc1846dd2855df78fe`。
- 原 prepare + fmt job：`1a243d2b661-e37d-ca78`；本报告没有重发该 job。
- 实际 `initial-format.json` SHA-256：`d17989b74f6d674b665e0ccb1b3500484d49323b9a235e759e1a96d248f4ec7b`。
- 原命令：`just fmt --base HEAD`，receipt exit 0，wall 0.6479620959144086 秒。
- Formatter baseline commit：`dccfdf6e1e651dfb3ff97f5ea1b94e1bfe03f4eb`。
- `formatted-source.json.gz`：57,763 bytes，SHA-256 `bc4981d8c8fb357dddf49ed6e29f431c72ade8acdfce221e8d669deeedd97594`。通过单次有界 read 取得完整 bytes，核长度/摘要后解压。
- `formatted.tree.json`：2,423 bytes，SHA-256 `bf3034687d62d5ea1458247345236f83295c2878cc09ad909f88d99a6f402581`。
- 实际格式化树：`89251cb71813e0e3da067c3232e09c7879bacc9e`，11,791 entries。

## 文件与语义核查

导出恰好包含原 12 Rust + README 这 13 个路径，没有新增或遗漏。全部 before SHA 与先前独审的本地草稿相符，全部 after SHA 与两个原生 receipt 一致；13 项 mode 均保持 0644。

仅以下六个 Rust 文件变化，完整统一 diff 共 708 行均已阅读：

| 文件（相对 codex-rs） | 实际 delta |
|---|---|
| hepta-agentd/tests/decision_replay_binding.rs | 方法链、参数、错误模式断行和文件末换行；真实 Memory 调用、字段值与断言不变。 |
| hepta-learning-ledger/src/error.rs | match 模式断行及等价表达式块；错误 code / 文本不变。 |
| hepta-learning-ledger/src/input_reservation.rs | 同一 profile 比较表达式改为一行。 |
| hepta-learning-ledger/src/input_reservation_core.rs | 原 match 结果加等价块、参数和方法链断行；head/索引条件和返回值不变。 |
| hepta-learning-ledger/src/input_reservation_tests.rs | use 组展开为同一完整路径集合；布局、尾逗号、等价 closure 块。全部 fixture 值、mutation cases、7 个测试名和断言次序不变。 |
| hepta-learning-ledger/src/ledger.rs | tag 10 的 event-kind 分支加等价表达式块；返回 variant 不变。 |

其余六个 Rust 文件与 README 完全没有字节变化。无 API、签名、字段布局、domain、tag、预算、拒绝逻辑、权限或 writer 入口的变化，也没有删减或跳过测试。

## 整树范围复核

以原 carried source parent `9bfe80870a8d712f855609232e3a6056ff0d4137` 执行 read-tree，在**独立** object directory/index 中仅替换上述 13 个已声明路径，然后 write-tree。重算结果精确等于原生 `89251cb71813e0e3da067c3232e09c7879bacc9e`。

这不仅比较了 candidate 的六个变化，还验证了全部路径组成：没有将格式化范围外的修改混入资格树。没有修改 root 工作区 index 或对象库。

本地逐项记录、完整 diff 和导出保存在：

`/tmp/hepta-reservation-stage-a-review-5362/format/`

其中 `scope-verification.json` 记录独立整树重算；本报告不将 Git 元数据复算称作原生测试，也不改变 Stage A 原独审关于生产认证、live permit 和 Memory typed-guard 覆盖边界的限定。
