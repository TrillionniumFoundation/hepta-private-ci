# 共享 writer V1R1：修正测试导入，并更正先前静审结论

## 已确认的问题

固定 0e2 与较晚 f1f2880faee67f7d4d65aee897a35acc04cd9211 的 Agentd Cargo.toml 全文相同：4,856 B，SHA256 35ac40d3a3a82f3c5cc7ed104caf6ecdd2325b02862b867f74ea6f039bc5ec16，没有 pretty_assertions 的直接或 dev 依赖。原两测试中也没有该导入。

我方 V1 候选在 cognitive_retrieval_learning_tests.rs 和新 shared_terminal_retrieval_learning_tests.rs 各加入一行 use pretty_assertions::assert_eq;。在原 Cargo 构建合同中，这个新外部 crate 路径没有直接依赖来源，构成需要先修正的静态构建阻断。新上游独立 R0 的报告明确采用 std::assert_eq；它引出了本次交叉复查，但不是我方源码验证或 Rust 执行结果。

因此，root 先前“声明范围未见新的确定阻断”的结论已被本次具体观察修正。原 Page、原六源码、完整原 patch 与原 root/peer 报告均保留，不覆盖或删除这次遗漏。原作者随后独立确认同一 Cargo 缺口；Ledger history 的独立 crate 已有 pretty_assertions，不受此项影响。

## 最小修正

仅将这两个文件的该行替换为 use std::assert_eq;。三个生产文件、bootstrap 测试、Cargo.toml、Cargo.lock、原 fixture、所有测试体和断言参数逐字未变。新旧 assert_eq 的相等比较条件保持；失败诊断的展示不要求相同。

窄差分为 +2/-2；相对原固定仓库，完整 patch 的 +506/-41 和生产 +64/-18 不变。原六个新测试的用例身份及八个旧测试仍保留。此修正只处理已确认依赖阻断，不宣布所有编译问题已排除。

本包包含六份完整 V1R1 源码、完整 patch、窄修正 patch 和固定来源及检查清单。新源码仍为 SOURCE_ONLY，未导入、编译、格式化或执行。原 just fmt 与 just test -p codex-hepta-agentd 必须取得真实结果后才能改变资格。

## 两套候选需要统一，不能叠加发布

较晚 main 文档登记另一套共享 writer R0，来源 f011f614ad0b60f0bea0e71ac86bfcc0fab27747 / PR8921：七 Rust 文件、+576/-37，生产 +51/-14，保存的 git apply 检查实际退出0，但 Rust编译/测试/fmt仍0。我方是六文件候选，两套多数正文 pin 不同，不能把对方的 git apply 结果转授给我方，也不能同时套到相同生产路径。

后续 typed carrier 应选择一个明确组合基线，吸收有用测试义务并保留两套原始来源，再完成原工程门。这里没有改 PR、main、HIA 或任何生产分支。

## 原审阅与来源

- 原 V1 完整包：https://chatgpt.com/space/page_3a38c9f37ef48191b346a32a1ef591a4
- 原来源全文：https://chatgpt.com/space/page_0dc05b3b44bc81919ae1affcba58d654
- 原 root增量报告（其共享 writer 无阻断结论由本页更正）：https://chatgpt.com/space/page_af3adfe0d914819182c2c8de77e5ab1a
- 最新固定 Cargo：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1f2880faee67f7d4d65aee897a35acc04cd9211/codex-rs/hepta-agentd/Cargo.toml

本次实际动作只有原文回读、源码修改稿、纯文本比较与保存。Rust、Owner、Provider、H 进程、科学运行和 Git 源码发布均为 0。本地执行器随后一次 pwd 已恢复可用，原 Rust/just 可执行文件仍未发现；该环境变化不补齐上述工程门。
