# PRED R1 的 HIA 193 模块后继资格

日期：2027-01-02。此文件是 [R1 默认后端报告](REPORT.md) 的独立后继证据；R1 历史报告和其中的失败记录保持原样。

## 已取得的结果

当前固定 HIA 工具链完成 **193 个模块和 2 个平台组件**的真实构建。随后，同一份已发布 PRED R1 补丁在 `hia-native` feature 下运行原 `codex-hepta-cell-roles` 整个 crate，结果为 **28 pass / 0 fail / 0 skip**。使用该 feature 下新构建的原生产 rlib 链接现有资格执行器，真实生产者正例仍 Accepted，7 个字段篡改反例全部拒绝，执行器二次消费仍拒绝。

这闭合了 PRED R1 补丁的当前 HIA feature 验证缺口。范围是生产者、角色适配器、状态回执桥和实际资格执行器；**durable owner writes = 0，business outcomes = 0**。193 模块均完成构建不等于 193 模块各自全部功能测试通过，也不等于 B4 全门或全仓门关闭。

## 冻结的工程源码

受测工程输入固定在 `79e7114083ea185227c98df70ecda2505b87f0f9`。PRED 的 4 个最终 R1 源 blob 与主干发布 `1fe6825160733003c27d63f6248a0a9cd7b8050c` 一致：

| 源文件 | 受测 blob |
| --- | --- |
| `codex-rs/hepta-cell-roles/src/adapter_context.rs` | `7b582fca3d6940a3e21ac6d0b341828e76c16118` |
| `codex-rs/hepta-cell-roles/src/predictor.rs` | `8e00745473b21e1a9a581631aa16c0aeee63407d` |
| `codex-rs/hepta-cell-roles/src/predictor_tests.rs` | `d7ffe261492a0c397e62a8b3f3898a90fc2b5f48` |
| `tools/hcsn/predictor_contract_20270102/qualify_executor.rs` | `02aea126c7bab16a50f6e7fbafdb75ef46225df2` |

本次没有修改这些源或增加测试反例。16,473 个固定工程文件加 2 个新增 Rust 文件，共 16,475 个受测工程输入，在当前 HIA 构建前后逐字身份相等；Rust HIA 回归也独立保留并比较 source before/after。完整绑定与原始快照内容在 [HIA193_SOURCE_BINDINGS.json](HIA193_SOURCE_BINDINGS.json)。

## 真实编译器来源与当前 HIA 构建

当前 `hia/toolchain.json` 锁定 Hepta revision `dc7c2d68440cc030426054e19665b6f20a85290a`。通过原保留的 Git pack、index、reverse index 和 shallow 边界恢复本任务独立 Git checkout；没有修改原目录或制造提交对象。实际 commit 对象 SHA 与 GitHub 可读取的同一 [Hepta 提交](https://github.com/TrillionniumFoundation/Hepta/commit/dc7c2d68440cc030426054e19665b6f20a85290a) 相符，tree 为 `4d61e95c141b8bfe27dc668a64954e0be8e26a41`。

恢复后 `git fsck --full --no-reflogs --strict` 通过，3,546 个 tracked 物理文件逐项匹配原 Git blob，含 untracked 的 clean 检查通过。原 pack 等输入在复制前后逐字未变。编译器物理清单为 981,744 字节，SHA256 `942224e18434f00301519c33ea35b5a30847e0cfb39bc2bcc1c3b84a77e37b53`。构建前后再次验证全部编译器文件和 clean 状态。

使用固定工作区的原 `hia/build.py`，保持其 revision、clean、源身份、receipt 和 allocator 检查。没有复用旧 native192 输出，也没有修改 HIA build gate。原程序真实重建 B1、B2、B3；三代 produced SHA256 均为锁定值：

`515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`

原 build exit 0，原 build report 状态 built，native-selfhost，193 个模块名称与当前 lock 的集合精确相等，平台组件数为 2。原 build report 为 1,156,041 字节，SHA256：

`a8ba953c10e1a3b8c1416db3d5460c7c9ce797628749867c1a8f792e24eec43b`

[HIA193_BUILD_MANIFEST.json](HIA193_BUILD_MANIFEST.json) 是明确标注的公开派生清单：保留原 report 身份、当前 lock/build/helper 哈希、全部 193 模块与 2 平台组件的 source/core/library 哈希、三代构建结果。原 report 的主机本地路径留在私有原件中。PRED 概率组件 `world_model_probabilities` 的本次 native library SHA256 为 `dfa1368872283c2a263cecd9a8ec8f31ee10cc41d227b7fdd3bd43e4c0bd4331`。

## 原 Rust HIA 资格运行

工具链仍为 Rust/cargo 1.96.0、just 1.58.0、cargo-nextest 0.9.151。执行原仓库命令：

```text
just test -p codex-hepta-cell-roles --lib --locked --offline --test-threads 2 --retries 0 --success-output immediate --features codex-hepta-cell-roles/hia-native
```

28 项测试全部通过。随后以 `codex-hepta-learning-artifacts/hia-native` 构建原生产依赖，并从 Cargo 的真实 compiler-artifact 输出取得 4 个 rlib，编译及执行原 R1 资格程序。该程序调用真实 `fit_transition_model`、`predict_transition` 和公开的 `AdapterRoleQualificationExecutorV1::execute_step`。

| 检查 | 本次 HIA 结果 |
| --- | --- |
| 原生产者合法预测，经实际执行器 | Accepted；回执与明确标示的 fixture 状态字节相符 |
| synthetic 标记篡改 | 拒绝 |
| mean outcome 高于、低于生产者域 | 两者均拒绝 |
| 分支 count 为零 | 拒绝 |
| 重复 next-state ID | 拒绝 |
| 缺少、超出 Q32 总概率质量 | 两者均拒绝 |
| 同一执行器二次消费 | 拒绝 |
| durable owner 提交、业务效果 | 未执行；计数均为 0 |

本次 native 执行器为 52,782,992 字节，SHA256 `76ee2f17f0bf82456518f0bcc71821a44673aa2d5d3fa58a0f9e99e5e63eb98c`。全部链接 rlib、每项原测试名、原日志哈希、退出码和结果记录在 [HIA193_PUBLIC_RESULT.json](HIA193_PUBLIC_RESULT.json)。公开副本显式省略主机 argv；原 stdout/stderr/JUnit/argv/RESULT 保留在私有原件。

本次 HIA 是修复后的独立资格。原 R0 编译失败、R1 基线 1 pass/7 fail 和原执行器 7 个非法 Accepted 仍属于此前的默认后端身份；未将其改称 HIA 前像对照。

## 运行身份和资源

| 任务 | HeptaRuntime job ID | 请求 digest |
| --- | --- | --- |
| 原 Git 对象恢复与 3,546 文件验证 | `1a2d6ae13f3-2493-21ba` | `41dbbb13d9d4bdde698bf277de6e903bdf9b8d415fd11d651ef03fa40d69a5bd` |
| 当前 HIA 193 构建 | `1a2d6afe2f7-2493-21dd` | `d8b460621e5dfd14be7c7fcbb8419a777da62222f48d199feaadee359f16994a` |
| 原 Rust HIA 回归与实际执行器 | `1a2d6b1757f-2493-21fd` | `288673b30007a05da2c921f24386c98c6d0789b8c965d4e5b62a88937ac49842` |

后端为 HeptaRuntime ai395 CPU，不是 Colab/Kaggle。源码恢复、构建、回归均有独立任务身份。构建和回归自动重试 0；科学子进程限制 CPU 600 秒、AS 6 GiB、单文件 512 MiB；构建子进程 wall 840 秒，外层构建/回归各 wall 900 秒、CPU quota 200%、MemoryMax 8 GiB。构建观测耗时约 20.87 秒、crate 测试命令约 16.79 秒，仅记录验证过程，不作性能对比。

## 原件托管与剩余问题

[HIA193_EVIDENCE_MANIFEST.json](HIA193_EVIDENCE_MANIFEST.json) 标识 **440 个原文件**：恢复、构建与回归的原始日志和结果，原 build report，原 native JSON receipts，以及完整固定源码清单。全部 **2,368 个 native 输出文件**另有逐项身份清单。原件归档明确不包含编译器 pack、完整编译器源码、Cargo 缓存、target、执行器或 native 二进制实字节；保存其实际哈希与原 receipts，不能宣称完整二进制托管。

原远端 ZIP 为 1,654,063 字节，SHA256 `dc76e8fb3d2d28fdcb22d7368cf864b08abe9b32cd16e80043289035b1027779`。回收后逐项验证了 440 个原文件的字节数和 SHA256，以及 ZIP CRC。私有托管包另外保存原任务控制回执，未进入 Git。归档首次任务在 ZIP 已完成后打印摘要时使用了不存在的模块名而 exit 1；这一控制失败保留，随后独立验证了完整归档，科学构建和测试没有因此重跑或更改身份。

仍需独立关闭公开 count 与各 branch probability 的精确归一化一致性，以及真实观测经 posterior/state 进入 durable 业务 owner 的接线。本补丁不认证训练来源，不重新认证 estimate，也不证明生产决策收益或 FBSDE 重构必要性。
