# Stage A 原输入预约：实际资格结果与发布映射

本结果文档在原生执行结束后编写。冻结的 README 保留了执行前计划的历史表述；以下以实际 command receipt、JUnit 和完整源码字节为准。本次完成的是原账本的永久输入预约、编码与旧消费者隔离，没有完成实际 worker 的首次因果证明。

## 已通过的实际命令

| 范围 | 原生结果 | 命令总墙钟时间 | 原作业 |
| --- | --- | --- | --- |
| `codex-hepta-learning-ledger` 包的默认测试选择 | 实际执行 138 项全部通过；1 项既有 ignored 测试未执行 | 98.910 秒 | `1a243e59682-e37d-cbd3` |
| Agentd `decision_replay_binding` 集成目标 | 8/8，0 失败、0 跳过 | 541.054 秒 | `1a243e77706-e37d-cbe9` |
| 最终 scoped `just fix` | exit 0 | 85.462 秒 | `1a243f0b5a5-e37d-cc44` 内部命令 |
| 最终 `just fmt --base HEAD` | exit 0 | 0.570 秒 | 同上 |

两个测试命令均使用原项目 `just test`，`--locked --offline --retries 0`，测试线程 2。命令时间包含编译，不能作为训练速度数据。原生测试与最终修复均使用 2 CPU、4 GiB 上限，没有 GPU、教师付费请求或长时间训练。最终修复/格式化后没有重跑测试。

Ledger 原始 nextest stderr 明确报告 `138 tests run`、`138 passed` 和 `1 skipped`。未执行的是既有 `signed_product_history_curve_append_lookup_reopen_and_exact_retry`，其原始 `#[ignore]` 要求在目标主机显式使用 `--ignored` 执行签名写入增长曲线。本次没有运行该手动曲线。JUnit 包含 138 条已执行用例、没有 skipped 节点；这一 JUnit 字段不能推导出整个包没有忽略项。本段在发布前纠正早期事后报告的“全包 0 跳过”表述，原始回执、stderr、JUnit、源码和测试选择均保留不变。

两份 gate、最终源码清单与只读核对均证明：12 个 Rust 文件和冻结 README 的 13 项内容/模式与通过测试的版本完全一致。原生完整树是 `9577917474c3d44a5591179a6d7c59c1d636f11f`，共 11,791 项。

新增账本用例实际覆盖永久 episode 占位、撤销/冷恢复后的历史精确回放、旧 Decision 与预约互斥、错误 predecessor/profile/长度、真实 DurableLedger 文件、不产生旧 dataset/outcome/unlearning 来源、完整与畸形 codec，以及合法 RetrievalAssignment。Agentd 新用例使用实际 Memory/Source/current Replay grant，证明预约不能被旧 relation adapter 冒充成已完成 Decision。

## 保留的两次原失败

首次 scoped fix 的原作业 `1a243db01ae-e37d-cb25` exit 1；内部 clippy exit 101，300.636 秒。新 Agentd 测试误导入该包没有声明的 `pretty_assertions`，导致编译失败；当时没有运行测试。审阅后只移除这个导入，保留该文件既有标准 `assert_eq!` 风格，不增加 Cargo/Bazel 依赖。原失败源码、命令、错误日志与精确修补已归档。随后新候选先运行 initial scoped fix/ready fmt，再进入上述两个测试门。

最终原作业 `1a243f0b5a5-e37d-cc44` 的 wrapper exit 1，不能记成成功。它在两条实际 fix/fmt 均 exit 0 后执行 `git diff --cached --check`，该检查 exit 2，只报告冻结 README 第 36 行多一个 EOF 空行。只读后续作业 `1a243f3178c-e37d-cc5d` exit 0，核对两份 passing gate、最终 13 项源码、最终 fix/fmt receipts 和真实 whitespace 报告；没有修改源码或重跑测试。

发布 checkout 单独去掉 README 末尾的这一个换行，并保留完整冻结原文。`POST_QUALIFICATION_DOCUMENT_DELTA.json` 逐项记录原文/发布文档 SHA。12 个通过测试的 Rust 文件没有任何发布后修改。两次 clippy 自动触及的既有无关代码均按原始字节和原实际 mode 恢复，原机械 delta 和恢复记录仍保留。

## 树和证据可复核性

发布父提交是实际存在的 `266e3644dc02f13bfdf39193f2b6f9666780c788`。原生执行基线来自相同完整源码组合，但不含父版本的 27 份事后资格说明；发布映射保留这些父文档。完整原生树的所有项目都进入发布树，唯一不同的原生项是上述 README 换行；新增项目均为父文档或本次事后资格材料，详见 `SOURCE_PUBLICATION_MAPPING.json`。

完整 native 证据归档 775,920 字节、92 项，SHA-256 为 `b903c04b33fc71496a495dd26c82cd88b7dda2ccd4aa9779f822508ae8557d1a`。它包含原始失败与后续候选的命令、日志、JUnit、配置、runner、源码导出、完整 Git 树、独立源审查和真实原作业终态；不是用新测试覆盖旧失败。归档按有序分片保存，`native-evidence/PARTS.json` 给出重组顺序与每片校验值，归档内 `MANIFEST.json` 逐项校验解包内容。

这些事后材料自身不冒充原生输入。原生资格只覆盖明确的命令和字节，没有替代远端主分支 CI、修改主分支、创建 PR 或合并承诺。

## 仍待后续切片完成

Stage A 的公开上下文和身份字段是结构断言。没有生产 Generator 验签预约入口，没有 private fresh ACK，没有真实 RunStart/capture/worker completion 的封闭链路，也没有 V3 的生产后置签名或保留全部祖先的下游消费。

正在独立推进的 Stage B 针对原 LedgerWriter 的新签名域、实际 backend/trust 验证、原 witness 的 fresh ACK 与历史精确查询；它的资格必须由自己的实际执行取得。后置 Decision V3、真实 Memory→Cell 来源授权、模型采用与最终使用、隐藏留出任务的增益和费用、Chain 真实支付 owner，以及 teacher-free foundation model 的能力证据也不能由本次 138+8 个用例推导出来。
