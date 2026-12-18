# Learning Ledger 实际工程门：原件独审

结论：固定源码的默认 whole-crate 工程入口实际通过；JUnit 中 136 个测试全部成功，两项 currentness 必要测试均唯一通过。
完整 nextest 日志另外记录 1 个默认跳过的 opt-in 增长测量。因此不能表述为全部 137 项均运行，或整个源码范围没有跳过。
测试后 just fix 实际 exit0 且未改源码；just fmt 实际 exit0，仅产生下列两个已静审的排版后像。后像未重新测试。

## 1. 固定身份

- run 50387340004 / job 155455848880 / attempt 1；正常 push event 76fec80a035a90493dea129461afaea267f6add8。
- tested source 4989800740e6e2935a5f4c2c3973fa960e23717c；tree fb4dc3e4633a357f8d963f990d8edb15192cc1ab。
- fmt base f60f82132080aec361d4d1c40734c493c015d8c0；实际 RUN 8cbc4044a5265835864748559c3a1cbdf9ff191e 有 64 针、1220547 B。
- artifact 17272878215；ZIP 2280878 B，SHA256 f4f13b97cb2624e74b8d1fe46b6008a12bec60970423ad4382c743c190da91d2，Git 867d2ded10473a2777928de0b5710fd5623b4d58。
- ROOT 已通过正常 Mac H 单次 GET 收全，再仅从 canonical 本地文件读取；本 agent 没有重复 HTTP、重新执行 receiver、测试或模型。

## 2. 完整归档与本次独审范围

ROOT 实际 data-only receiver 1a28b781261-774e-67eb 与 verifier 1a28b788e6e-774e-67ef 均成功。
ROOT 逐原件执行了 ZIP CRC、完整成员与源身份核验：548 文件、9327678 解压 B；542 manifest 项，加 manifest 自身和 5 个外层文件。
完整 report 0a1c1aebeaab3efd9eaa1d48441dd48e5732e216（354547 B，SHA256 2a88aa12a6bb6991015a9332c44045ca61443134957232e796590cc69c77392c）保留 2466 项实际核对，全部 passed。
本 agent 在明确只读 H 授权下，按固定 version 完整取回 report、RECEPTION、execution receipt、JUnit、manifest、原 test/fix stderr、最终 patch 和两个实际后像；各分块及全件 SHA/Git 独算，再 create_blob 原文回读相等。
另外完成 1484 项纯数据对应关系核对：完整 manifest↔RECEPTION、46 命令/日志、64 针×5 快照、实际前后像及逐 hunk 完整重放；另将全部 136 PASS 行与 XML 对齐。
这里不冒称本 agent 又解压一遍 ZIP 或逐件执行 CRC；完整 ZIP 的实际执行证据来自上述 ROOT reader。原始结果与次级对应核对分别保留，不把计数相加成独立科学检查数。
原 data-only 尝试 1a28b6dd2c5-774e-6793 的地址空间请求失败没有被删除。成功 Mac 版本明确 address_space_limit_enforced=false，无物理内存硬界主张；不把先前预稿的 RLIMIT_AS 声明当作已生效。

## 3. 测试、默认 ignored 与命令事实

原 JUnit aab7cb33243ba2be934217f9b5572c6d035922f6：28174 B，全部 136 个唯一 classname/name；failure=error=skipped=0，classname 均为 codex-hepta-learning-ledger。
两项必要叶分别为 dataset_use_waits_for_exact_acknowledgement_and_recovers_without_reappend、acknowledged_correction_still_invalidates_the_old_dataset_after_recovery；原 XML 名称含完整 production::tests::dataset_currentness_tests 前缀。
原 stderr 10e6bf081554507ebe5095271f3853a31543d8df 的 136 条 PASS 与 XML 一一相同，没有 FAIL/RETRY/TIMEOUT 行；其总结明确为“136 tests run: 136 passed, 1 skipped”。

未运行项是 production::tests::growth::signed_product_history_curve_append_lookup_reopen_and_exact_retry。
固定 source 的 production_growth_tests.rs（c2389252d758ed80d3606dbc6ca92f17e266175e）明确标记 ignore，要求显式 --ignored；这是 64/256/1024/4096 记录的签名增长测量。
已全文读该文件，且检索全部 20 个固定 *_tests.rs；此名称只有定义，未在实际 XML/PASS 行出现。它不是父测试调用的子进程 helper。
实际 process_death_between_ledger_and_witness_reconciles_without_redispatch 已在 XML 成功；其固定源码用 --exact 调另一个 crash_after_ledger_sync_before_witness_child 并断言 exit31，不能据此补称 opt-in 增长测量已执行。
门的实际 receipt 仍 gate_passed=true；这满足其已报告 JUnit 条目门。若正文“whole crate 无跳过”被理解为包含原 ignored 测量，则该更强表述不成立。本包保留默认入口范围，不放宽测试门或自动补跑。

| 原阶段 | 完整实际 argv 的业务部分 | elapsed 秒 | exit | group_absent |
|---|---|---:|---:|---|
| test | just test --locked -p codex-hepta-learning-ledger | 51.652387857437134 | 0 | true |
| fix | just fix -p codex-hepta-learning-ledger | 11.597150564193726 | 0 | true |
| fmt | just fmt --base f60f82132080aec361d4d1c40734c493c015d8c0 | 0.2650942802429199 | 0 | true |

46 条命令均完整 completed/exit0/group_absent。原 profile、retry 和包范围未改。
工程 helper 发布前 wall 65.153888048 秒、aggregate reaped CPU 59.533604999999994 秒；各 maxRSS 是独立进程高水位，不可相加成同时峰值或物理上限。
命令公共窗口 2040、test1200/fix600/fmt120、cleanup2、final capture90 的原合同未修改。外层取消与最终出版完整性边界仍保留。

## 4. 可由 ROOT 采用的实际后像

| 路径（codex-rs/hepta-learning-ledger/src/） | 测试前像 Git | 实际最终后像 Git | 后像 B |
|---|---|---|---:|
| dataset_currentness_tests.rs | 50278ad12ddfa5b403e54b344ea6e36acbdb8cc4 | a89a184a145fa485e03f7fbc203e9a767c96f772 | 7097 |
| production.rs | d3e1c333a252a995b65872be90696882e92a6dd0 | 9aad63abbdc01eb2b7ab534c7e0b696742709dcc | 48848 |

完整实际 patch 445cfbbce03e039d6ebef3caf61ebfa791fa14e9：2244 B，SHA256 c5753a5509d4ed1b8f005dcc59483ea702857f198010e4cbf20e03db9588d14b。
已完整读全部 3 个 hunk，并以真实 before 原文重放至实际 after，逐字相同。
测试文件仅将两次调用分行和加入不改变实参的尾逗号；production.rs 仅把两个 path-qualified mod 声明排序，两个路径、模块、后续 pub use 都保留，没有 macro_use/算法/authority/断言变更。
before_test、after_test、after_fix 全 64 针未变；after_fmt 与 final 全 64 针逐项一致，只有上述两个路径改变且没有 untracked。
ROOT 应先核当前实际前像，再采用这些真实后像；不得覆盖已经另行升级的版本。
postprocessed_content_tested=false 保留。静态认定此差分为格式化不等于后像已重测；当前ness 实际通过只绑定测试前固定 source。

## 5. 保留边界

本次关闭固定 Ledger 源的默认工程门和原件接收；未关闭 opt-in 增长测量、其它后续产品提交、自然任务收益或全部 NDU/encoder 目标。
签名/currentness/恢复用例的成功不赋予新权限，也不改变 unknown 成本、最终用权或生产启用要求。
全部临时下载 capability 只经正常消息交 ROOT，没有写入 Git。所存源文件都是原字数据，未 AST/import/exec。
