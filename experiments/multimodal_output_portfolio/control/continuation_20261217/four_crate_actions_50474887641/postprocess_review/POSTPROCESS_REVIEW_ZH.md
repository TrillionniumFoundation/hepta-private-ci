# 四 crate CI 50474887641：实际 fix/fmt 五文件窄审

## 结论与范围

本次实际 71,973 B / 1,567 LF 行补丁已完整静读。五个文件均可从当前观察提交 `30bdd336e8cbaa0bf84f9cc66519f448e425fd89` 的真实前像精确应用；逐 hunk 正向重建、逆向还原与 ZIP 内 before_test / after_test / after_fix / after_fmt / final 文件完整字节身份核对相符。本范围未发现需要拒绝该后处理补丁的语义变化。

这是对原正常 CI 产生的字节与改动的静态审阅。本次没有执行归档代码、Rust AST、编译、测试或格式工具，没有修改工作树、Git tree/commit/ref，也没有启动 H 任务。它不把原测试通过结论移到五份后处理后像。

## 实际来源与测试边界

- 正常 run：`50474887641`；工程 event：`b16de36239db44f9feddb5aa0fe320b65ec431d8`。
- 测试产品 source：`8bb7cbbd3a7f6febd787b23226546614663a245c`，tree：`ababcc866f75f6a965f6c2412b4d185b2755acd3`；format base：`e47f45d15d08381d606d7f10c87109f3b0358979`。
- 完整原 ZIP 由 ROOT 接收并保留，本次从 `/tmp/hepta_ndu_20261217/ndu_four_crate_originals_50474887641.zip` 只读解析相关原件。实际有 2,477 个 ZIP members；本次没有重复宣称全 2,477 个成员语义或全 manifest 验收。
- 原 receipt `gate/execution_receipt.json`：1206780 B / SHA256 `0d61b25c481b5ba81df5881994be1780a4542b6583686be158fd961912eb84fd` / Git `a9d6a8e9891ff7111d4b9e371b02d9c1bf3fd48a`。本次结构解析所需字段，未把此结构读取称为 1.2 MB 原件逐行人工审阅。
- JUnit 原件 147120 B / Git `217b1ac69e3f8f116fab63e61d471010b83743a1`：独立 XML 解析为 **691 testcase，0 failure、0 error、0 skipped**。nextest 原 stderr 明确另报 **7 skipped**，不包含在这 691 个 XML case 内；本次没有从汇总编造七个名称，也不称全部 698 项已运行。
- receipt 的 `test_source_unchanged=true`、`tests_passed=true`、`fix_exit_zero=true`、`fmt_exit_zero=true`、`gate_passed=true` 均是原件字段。before_test / after_test 空补丁，五个被改路径当时仍为原前像。
- **`postprocessed_content_tested=false`、`patch_requires_review=true`** 均保留。后像不能借用原 691 个通过的测试作为已重测依据。

## 五个前像与最终后像

| 路径 | 真实当前前像 / 原测试字节 | CI 最终后像 | bytes |
|---|---|---|---:|
| `codex-rs/hepta-agentd/src/shared_terminal_observed_training.rs` | `484c4fe1b06fd34309e9f282fc3f1dc405b51a9b` | `a72df5f1b64fb929693c05148a69a391a838df71` | 4786 → 5119 |
| `codex-rs/hepta-infer-core/src/native_capture_journal_tests.rs` | `339123dd75d47ebab67f6b32d791d968965bde1c` | `9fedee3347fd61f6f03832eda335e236c453052d` | 17575 → 17687 |
| `codex-rs/hepta-intelligence/src/lib.rs` | `4f2850a72742ef64545c88d3657556b89ff12e1c` | `6372c11131f5de8371f3bb98a346e21eadd3f506` | 14131 → 14363 |
| `codex-rs/hepta-intelligence/src/route_a_group.rs` | `11034211e18a394e2337e11eb5077ea21f9ba4df` | `dcd6e94911e6275b803269ad381d4dc615b03dce` | 23529 → 26897 |
| `codex-rs/hepta-intelligence/src/route_a_group_tests.rs` | `0cc9668284b864bb97a221537b50bbb752dc0147` | `7521e598794b073a78ddff10058be8bcc276c942` | 16011 → 18970 |

五个 mode 均为 `100644`。没有本补丁中新建、删除或重命名文件。当前分支若之后推进，ROOT 应再次核这五个前像；本报告不赋予任意后续 HEAD 的自动应用资格。

## 唯一 clippy 改动及兼容依据

`gate/stages/after_fix/source.patch` 完整 974 B，Git `98322a46427cb0f38e9b8bf7cfcbf7ca32d08400`。它只有 `shared_terminal_observed_training.rs::finish_control` 一处：`and_then(|work| work.required_units())` 改为 `and_then(codex_hepta_bellman_operator::TerminalCellFitWorkV1::required_units)`。after_fix 该文件 Git 为 `c924dbeb761f470dad1b606cf5b44167ad0c841d`；另外四文件 after_fix 仍是前像。

本次另正常取得并全文读当前 `codex-rs/hepta-bellman-operator/src/owner_terminal_observed.rs`，Git `51b42dca2ca29c70a583771f74d7c093d2e61302`（165 行），以及 lib 的实际公开 re-export 段（Git `b7388f706bc62a1095c0614a1b20b8c670fead20`）。`TerminalCellFitWorkV1::required_units(&self) -> Option<u64>` 只是返回私有 `required_units` 字段；Agentd 的 `fit_work` 是 `Option<TerminalCellFitWorkV1>`。

因此旧闭包与方法引用接受同一 `&TerminalCellFitWorkV1`，返回同一 `Option<u64>`，没有捕获状态。此前 `outcome.is_ok()` 守卫、None → missing observed fit work、`control.checkpoint(units)`、错误映射以及只剥夺成功 candidate 的 `reject_candidate` 顺序均保留；原 fit Err 和 observation 不因此变成零成本或被覆盖。本判断来自实际方法与完整调用块，不只依据 clippy 标签。

## fmt 的逐文件语义分类

1. **Agentd observed training**：除上面唯一方法引用替换外，只展开结构体、调用参数与链式表达式；source 获取、真实 fit、记录 work、校验与控制顺序不动。
2. **infer-core native capture tests**：四处断言换行。历史 capture 的旧 usage、当前 pending 的冲突、fenced generation 和未重派断言均保留；没有删改测试。
3. **intelligence lib**：原 grouped public re-export 展开为同一组逐行 re-export；可见 API 名单和模块关系不变。
4. **route_a_group**：导入、签名、结构体、条件、返回表达式与 iterator closure 的标准格式化。完整 candidate 顺序、checked arithmetic、Q24→Q32 换算、baseline 规则、共同 query、窗口检查、unknown/原错误 Hold、预算及原 Group preflight 调用保持原语义。几处单表达式 closure 的花括号去除不改变表达式求值。
5. **route_a_group tests**：完整两叶的头值交换、uncertainty 扩大 baseline、旧 trace-only 阴性对照、unknown cost/bound、过时窗口、late quote、真实 journal 重开和 pending/replay 不重派断言均保留。三个实际 head/control 的调用顺序、clock 数列、fixture 整数和原错误值未改变。

全补丁 25 个 hunk 已严格按行号、旧/新行数及完整 context 正向和逆向重放。重建后像的 SHA256 与 Git SHA-1 同时等于 ZIP 实际字节；不是只比较短 index。

## 交付与后续

本包提供完整实际 after_fix / final 两份 patch、五个完整后像、独立身份/重放记录与原件字段摘录。61 项最终数据检查全通过；一次审阅器 JSON 对象键顺序比较导致的假阴性，以及早期输出截断与随后完整重读均在 checks 中保留，没有修改候选字节以消除审阅器错误。

ROOT 可在 fresh 五前像仍相同时独立应用。没有修改任何候选科学源、门预算、旧 run 或当前 canonical status。这份核对不产生新的测试成功。下一次正常 source-bound 工程验证如包含这些后像，应按实际回执陈述；无需为此静态审阅重复运行原 source 的 691 项。
