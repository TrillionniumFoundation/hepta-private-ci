# C1 检索学习切片：原任务结果、共享 writer 与恢复资格

日期按纽约时间为 2026-12-31。此报告接续原 [DEVELOPMENT](../../docs/DEVELOPMENT.md) 的 C1-PROMPTED-MEMORY-RETRIEVAL-RANK，不新建全局计划。论文、数值核、原 owner 组合、独立任务收益和 RSI 分别验收。

## 已执行的结果

| 原身份或新切片 | 实际结果 | 资格范围 |
|---|---|---|
| 原 Stage2，9e729 加 34 个 overlay | 942 run：928 pass、14 fail；另 7 skipped；原 exit 100 | 原失败完整保留，不合成“942 全通过” |
| 五处 canonical test-parent 修复后的 12 项资格 | 11 pass、1 fail；just test exit 100、outer exit 1 | 剩余为真实 control socket 的 SUN_LEN；原 373 skipped 是未选中用例 |
| 同源码新 worker 的两项 CLI 资格 | 两项各 PASS 一次、选中 skip 0；test exit 0 | 新 worker 含两 profile；完整构建/测试源码身份和 JUnit 已收回 |
| 共享 retrieval writer + Ledger 历史只读组合 | 23 pass、选中 fail/skip 0；test exit 0、outer exit 0 | 原 Stage2 workspace + 12 候选文件；保留原 current_read 两处 overlay |
| 短 socket 第六 fixture 的后续准备 | cache preflight 失败；test/fmt 0 | 不是单例测试失败；没有覆盖原 11/1 记录 |
| 已受测 12 源的 scoped lint 准备 | cache preflight 失败；fix/fmt/test 0 | Clippy 未完成；没有用“未运行”表示通过 |

最后两次准备期间，先前独立 target 已不存在。原 source guard 与源码复制成功，随后按原预算门停止；缺失原因未确定。继续验证采用明确的新执行身份与实际环境，不修改原作业回执。

## 共享 writer 与历史只读的实际通过

唯一组合 run 为 `73d66a48-d773-449f-a56b-7b33accf4bcc`。nextest 本体 6.128 秒；含编译的 test 命令 233.444254 秒；外层 256.493718 秒。原输出中的 444 skipped 均为过滤的用例，不能计入成功数。

真实资格核对了原签名链/SQLite retrieval、同一个 Arc writer、配置互斥、同文件 owner 重开、A 后继续提交 B 的 A 历史读取、exact replay、真实 witness 写失败及 source drift。原源全量库存前后 SHA256 都为 `fcd28949a6421f6f9e9828449bda91fdbb9b908ae586ee6b1003ebc3e282a5c4`；原 checkout 没有被修改。

`just fmt` 改了允许集合中的 5 个 Agentd 文件，测试运行在这些格式化后的实际字节上。根逐项阅读格式差异并将精确字节推至 [PR 8921 的 d0f4fb91](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d0f4fb91eb6539645f9f42ba000ce602146c59da)。[PR 8922](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8922) 的历史只读源码保持单独身份。

这次是组合工作区资格。Ledger 的 lib.rs 与 production.rs 保留原 Stage1 的 current_read export/module，不能把结果改称某个未修改的 PR checkout、当前 main 全仓或 Linux 的通过。两个 PR 仍为 draft，scoped lint 尚需完成。原始实际计数及完整受测字节清单见 [组合结果](c1_retrieval_actual_r1/PUBLIC_RESULT.json) 和 [源码清单](c1_retrieval_actual_r1/TESTED_SOURCE_MANIFEST.json)。

## CLI 两项 PASS 与收集器失败分开保留

源码固定 `9e729709548e47714dac2fb6bd0cd24b0893f2f8` 加原 34 overlay，47 份输入 guard，Rust/cargo 1.96.0、just 1.58.0、nextest 0.9.143，macOS aarch64。新 worker 527,825,200 B，SHA256 `6578c47fe13985a0b3048fec21bad232eae90fea4dac4a5fbed2b4416a5023be`，本次实际构建 314.768995 秒、exit 0；测试后 hash 不变。

两项分别为原 lattice CLI 和 stopping CLI 经真实 Agentd 消费已注册 head 的测试。两项各 PASS 一次，nextest run `7048c7b1-ce38-4012-b0e8-2d290d91d5b9`，用例计时 11.494 与 0.661 秒；test 命令含编译 133.902180 秒、exit 0。314 项是过滤用例。

原外层仍是 exit 1：收集器在 CARGO_TARGET_DIR 下寻找 JUnit，而原 nextest 配置写到了 workspace/codex-rs/target/nextest/local。后来仅读取已生成的真实 JUnit、两项 PASS、原日志与 47 源并核新 worker hash，没有新构建或重跑。原 JUnit SHA256 `6b5b2a873e908ba75dd27d2dd202687cd7a14dd53f4184baab69394d16f1f085`，与原 run ID、测试窗口一致。

原运行结束时旧 worker 的 hash 曾核对不变；后来旧共享 target 不存在，是另一时点的观察。两者不互相覆盖。[公开结果](c1_cli_recovery_r1/PUBLIC_CLI_RECOVERY_R1.json) 和 [只读收集修正](c1_cli_recovery_r1/POST_RUN_RECONCILIATION_PUBLIC_R1.json) 保留完整范围。93 成员的原始私密 ZIP 按 437,175 B、SHA256 `0dace2802ab71f4e66914812e2a1ae44ce0f86a98b36ad2569ae980480c7b960` 下载核验，原 outer 1 没有被改成 0。

## 这使 C1 前进到了哪里

共享 writer 解决了原两个 owner 配置无法组合的问题，历史查询解决了原 assignment 在之后继续写入后如何从同一 ledger 读回。它们没有自动填上其余四条关系：

1. 检索 append 的已知提交/未 ACK 状态要穿过 core、wrapper、State 和 control socket；String 错误不能承担这项信息。
2. 原 retrieval assignment、实际序列化且送达的 context、physical request、原 RunStart/Decision 与独立 Outcome 要显式 join；字符串相等或同内容摘要不能代替关系。
3. 内容 decoder 先证明 exact source/revision/delivered subset，再区分机械引用检查、语义任务效果和可校准的观察符号。
4. 延迟 correction 必须进入既有 Observer/ledger lineage，再产生有原来源和当前权限的候选，最后由独立评价及原 artifact owner 采用并在后继普通调用实际使用。

本轮正在实现第 1 条的版本化 typed carrier；原 schema2 和旧方法语义保留。根另已写出原 DurableInferenceControl 的借用式 terminal/capture read 草案及 7 个真实 journal 测试：先拒绝 poisoned owner，再核原 capture 与物理记录，保留失败、取消、Lost/Unverified 等历史状态。该新草案尚未编译或执行，不能继承上面的通过数。

这些修改沿原所有权边界完成，不新增全局 ledger writer、信任源或事实数据库。HIA 负责可验证的数值计算，原 owner 负责真实输入、操作、预算、时钟和结果；这一分工适合继续构建可分化 Cell 系统。

## h/a 数学资格与系统学习仍分开

另一唯一实际 Linux/Python 运行完成 1800 个 posterior、1800 个 joint-history、54 个小状态完整策略枚举，共 18,972 棵策略。它解决已知观察律下成功额度 h 与尝试额度 a 的有限 Bellman 参考。原 outer 1.342 秒、源码/协议/RESULT 哈希及 73,673 项保存结果只读检查见 [R1 结果](finite_attempt_reference_r1_results/RESULTS_ZH.md)。

该数学结果不产生真实 query、decoder、认证费用、当前权限或系统 RSI。未决 physical attempt 不能被当作已解析失败；一次读取失败不能恢复预算并重派。下一步采用新 HIA 环境时必须保留新的环境和执行身份，旧云端未执行的记录不被替换。

## 保存与公开范围

该 GitHub 仓库实际为 public。上述公开 JSON 是必要执行事实的摘要；原始带账户路径的运行记录保存在私密材料中。h/a 当前公开视图已在 `77da1661` 修正，7 份原始记录逐字保管，旧 Git 历史没有改写，旧对象仍可能包含原元数据。

原 Library 第 4 版的全部 102 个成员已逐字保留，另加入七组原始执行 ZIP 与根的只读核对/发布回执。Library 第 5 版已实际保存成功：336 个成员、3,177,426 B，完整 ZIP SHA256 为 `f81cad6488e9fec6712e664ec3d4dfea830cc1f7807844271918aad86c0153f0`。根直接读取原 JUnit、终态和 CLI 只读恢复记录，核对 12/23/2 三组的用例身份及计数；封包没有重新执行测试。本文不是全部 blocker 闭合声明，也不把外部研发者写代码等同于 Hepta 已经递归改进自身。
