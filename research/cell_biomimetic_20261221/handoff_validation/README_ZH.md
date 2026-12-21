# A5a 原候选交接：原始证据与离线复现

日期：2026-12-21。本目录保存实际 temporal 研究 crate 的交接资格及其可复现输入，不是七类细胞的统一性能实验，也不是 Agentd 在线采用或 RSI 通过记录。

## 1. 真实结果及口径

最终测试门为归档内的 `round4/`。它调用原 `just test` 入口，只选择 `codex-hepta-temporal-durable-research`：

| 门 | 实际运行 | 实际结果 | nextest 过滤/跳过 |
| --- | ---: | --- | ---: |
| 普通测试 | 17 | 17 passed、0 failed | 2 个 ignored cold 测试 |
| 独立进程 cold 门 | 2 | 2 passed、0 failed | 17 个普通测试 |

JUnit 分别记录 17 和 2 个 testcase，`skipped=0`；nextest 筛选掉的用例不进入这两份 JUnit，不能把两种 skipped 口径混写。原文件为 `round4/live.junit.1.xml`、`round4/cold.junit.1.xml`，完整命令及工具版本在 `round4/RESULT.json`，控制台摘要在相应 `*.stderr.txt`。

17 个普通测试包含 3 个材料/请求测试、4 个完成记录测试、6 个 durable training 测试及新增的 4 个 handoff 测试。2 个 cold 测试分别读取原历史 journal 与原候选 handoff；它们不是两次新增训练，也不是统计独立的学习任务。

新增 handoff 检查覆盖：真实 Completed/Candidate 到严格 native head 的转换与原数字输出；错误 attempt/material/baseline/metric/input pins 的拒绝；generation、feature 和已知训练 source 约束；空、仅 admitted 及无候选完成历史不能产生 handoff。独立 cold 程序读取同一批已经留存的真实字节，没有构造新的训练 fixture 或重新调用 credit。

Cold 日志记录 `new_credit_calls=0`，候选和 baseline 各执行 2 次 Rust head evaluation。`RESULT.json` 保留整个 retained 树在 cold 前后的 bytes/SHA 清单，并记录完全相同。此处“native”指原 Rust 产品类型及数值执行；本目录本身没有新增 HIA native 调用。

## 2. 原候选在此评价上更差

`round4/retained/handoff-candidate/HANDOFF_EVALUATION.json` 保存原 material/completion/candidate/native 的摘要、两个真实 generation 的 feature batches、逐行 Rust 输出和目标。

| 描述性量 | 原 baseline | 原 candidate |
| --- | ---: | ---: |
| action logits + value 总平方误差，Q48 整数 | 719355482472448 | 768833505722368 |
| 同一误差，除以 `2^48` | `2617/1024` | `2797/1024` |
| 最大绝对误差，Q24 整数 | 16777216 | 18874368 |

两行目标均为预设的零，候选误差更大。实现如实返回该结果，没有自动判优；原一次 credit 更新仍保留为原历史事实。评价新增数值调用不能重新计作训练、独立样本或有益改进。

`declared_evaluator_id` 和输入 `source_receipt_digest` 是调用者提供的数据。接口可以绑定这些数据、拒绝已知训练 source 重叠、验证代际和数值一致性，但它没有独立认证 holdout 的生成过程、人员身份、任务抽样或统计独立性。原报告显式标记 `descriptive_only=true`、`statistical_independence_authenticated=false`、`grants_authority=false`。一个新的 evaluator 字符串不能消除这些限制。

## 3. 没有丢弃的早期结果

| 记录 | 观察 | 处理与限制 |
| --- | --- | --- |
| `round1` | `--offline` 缺少 `const-oid v0.9.6`，exit 102；尚未执行测试 | 另存 `fetch/`，补齐原锁定依赖。lock 前后 SHA 相同；复现工具不自动联网 fetch |
| `round2` | `serde_json::json!` 内计算数组表达式缺少括号，编译 exit 101 | `ROUND3_INPUT_DELTA.json.gz` 保存准确修改及 pin；没有把编译失败称为测试通过 |
| `round3` | 普通门通过；两个 cold 用例同时打开同一 journal，出现 `Busy`，nextest 重试后通过并标成 flaky | 保留原 panic、重试和通过日志；它不是无重试的 clean cold gate |
| `round4` | 共享 journal 的 cold 门改为 `--test-threads 1`；保存逐行 Rust outputs 和实际 JUnit 位置 | 17 + 2 通过，无上述 Busy 重试；以这一冻结输入作为最终 A5a 测试门 |

R3 修复编译表达式。R4 修改测试证据导出和 cold runner 的串行策略，并保留原数值来源；这些输入单独存档，不能把 R4 结果套到更早或后续修改过的源码上。

## 4. fix/fmt 与测试时源码分开保存

测试后的 `finalization/RESULT.json` 记录 scoped `just fix -p codex-hepta-temporal-durable-research --locked --offline` 成功。首次 `just fmt` 退出 2，原因是独立 workspace 缺少仓库要求的 `.github/format-frozen-artifacts.json`。

随后按原 revision 恢复该 manifest 及它引用的 **13 份封存历史文件**；没有改写格式化规则、删掉冻结记录或绕过要求。准确文件名和 SHA 在本目录 `FORMAT_SUPPORT.json`。`format_retry/RESULT.json` 记录再次 `just fmt` 成功。

最终源码与 round4 测试快照有 4 个文件不同：

- `codex-rs/temporal/handoff.rs`
- `codex-rs/temporal/handoff_tests.rs`
- `codex-rs/temporal/training_tests.rs`
- `codex-rs/temporal/training_wire.rs`

`format_retry/FINAL_SOURCE_FILES.json` 保留 5 份完整最终源码，包括未发生上述差异的 `lib.rs`，并与 `format_retry/RESULT.json` 的摘要对应。所有 finalizer 记录明确写明 `tests_rerun_after_fix_fmt=false`。最终交付源码已做 fix/fmt，但 **17 + 2 的执行证据属于 round4 的 as-tested 字节**。修复/格式化完成不产生新的测试通过声明；本次整理没有再次运行这些 Rust 测试。

复现工具只把 as-tested 版本写入 `workspace/`。后续 finalizer 内容保留为原始证据，并在 `PREPARE_RESULT.json` 中列出已验证的差异，不静默覆盖测试时源码。

## 5. 精确复原链

基线是仓库既有的 `combined_sources.zip`，内容为七个依赖相关 crate 的独立投影 workspace，含原 runner、lock 和第三方依赖来源；不是整个 monorepo。A5a 组合顺序为：

1. 校验固定 `combined_sources.zip` 及内部 `REPLAY_MANIFEST.json`，读取 473 个 source 文件。
2. 应用 `PREFORMAT_OVERLAY.json.gz` 中 32 份准确内容。
3. 应用 `ROUND3_INPUT_DELTA.json.gz`，并核对 parent overlay pin。
4. 应用 `ROUND4_INPUT_DELTA.json.gz` 中两份准确内容。
5. 得到 **476 个文件**；全集、每个文件长度及 SHA 必须与归档 `round4/SOURCE_MANIFEST.json` 完全一致。

`RUN_HANDOFF.py` 的准确源内容在这些 overlay 中；原执行日志及 source manifest 在 tar 证据包中。本目录的 `RUN_SCOPED.py` 便于阅读 runner，复现器使用 overlay 还原的版本，不自动采用当前仓库中可能后续修改的 Rust 或 runner 源码。

| 固定输入 | SHA256 |
| --- | --- |
| `combined_sources.zip` | `f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097` |
| `PREFORMAT_OVERLAY.json.gz` | `bc19f78f1121f319644dd8cdfcce0cbb79009b61990808c57741efa838385370` |
| `ROUND3_INPUT_DELTA.json.gz` | `8938665fc745a3c939371e56b6576bdaad47f3fd249802554531c4cea1924e1d` |
| `ROUND4_INPUT_DELTA.json.gz` | `031e42e8672a5913c9a58b5a0dc15dea62c4a3b7c5dfb7f49b4efe6a51214497` |
| `A5A_TEST_EVIDENCE.tar.xz` | `0ae17166115137fb7bc5b9f026f03922bdee14efe73cffc641fc0d7d9e9f2981` |

证据包内部 `ARCHIVE_MANIFEST.json` 逐项列出 1184 个证据文件；加上 manifest 自身共 1185 个普通文件。完整包 SHA 和内部每个 bytes/SHA 都要通过，cold 阶段的 retained 记录还须与归档实际文件一致。摘要提供固定字节身份，不代替作者身份或科学结论认证。

## 6. 默认只 prepare/verify

在仓库根目录执行以下命令。`--dest` 必须是**尚不存在的新目录**，其父目录应已存在；相同目录不能被重复覆盖。

```bash
python3 research/cell_biomimetic_20261221/handoff_validation/REPLAY.py \
  --dest /absolute/existing-parent/a5a-replay
```

默认操作仅使用 Python 标准库：校验固定输入、拒绝重复/非规范/越界或非普通归档成员、恢复源码并逐项验证历史 source manifest、检查原 cold 字节、保存结果。它不执行归档中的代码，不调用编译器，不运行 Rust/native/训练，不安装工具，也不发起网络请求。

| 新目录内的路径 | 内容 |
| --- | --- |
| `workspace/` | 与正式测试清单相同的 as-tested 源码 |
| `inputs/` | 本次使用的原 zip、tar 和压缩 overlay |
| `original_evidence/a5a/` | 已验证的原日志、JUnit、retained 字节及 finalizer 记录 |
| `SOURCE_MANIFEST.json` | 重建源码的完整 bytes/SHA 清单 |
| `PREPARE_RESULT.json` | 输入、基线链、匹配结果、原测试命令、finalization 差异和本次零测试调用声明 |

可选 `--profile a5b-v1` 或 `--profile a5b-v2` 会再应用对应 A5b overlay。只有与 A5b **实际** `SOURCE_MANIFEST.json` 完全相同的字节组合才会接受；详见 [A5b README](../temporal_publication/README_ZH.md)。V1 与 V2 各自绑定输入，不能互换通过声明。

## 7. 只有显式 `--run` 才执行测试

运行模式仍创建新的目的目录，完成上述检查后才调用还原的 `RUN_HANDOFF.py`。原 runner 使用 `just test --locked --offline`，普通门 3 个线程，独立 cold 门 1 个线程；没有改成直接 `cargo test`。

需事先准备实际安装的 Linux x86_64 工具：Rust/Cargo 1.96.0、just 1.58.0、cargo-nextest 0.9.154，以及原 lock 所需的离线依赖 cache。原 runner 再核验版本；`--toolchain-bin` 要指向实际 toolchain 的 `bin`，不能提供 Rustup shim。复现器不下载或安装缺失依赖；缺少内容时停止并保留失败结果。

```bash
python3 research/cell_biomimetic_20261221/handoff_validation/REPLAY.py \
  --dest /absolute/existing-parent/a5a-new-execution \
  --run \
  --toolchain-bin /absolute/installed-rust-1.96.0/bin \
  --nextest-bin /absolute/installed-tools/cargo-nextest \
  --just-bin /absolute/installed-tools/just \
  --cargo-cache /absolute/existing-cargo-cache
```

运行模式把给定 cache 下的 `registry/` 和 `git/` 复制到新目录的 `runtime/cargo-home/`，不复制凭据或宿主 Cargo 配置。Cache 不得与目的目录相互包含，也不得包含符号链接。复制可能占用与原 cache 相当的空间；这样不会向原 cache 写入新记录。临时文件、编译 target、新 fixture、runner 日志和新运行结果均放在新目录中。

依赖应由调用者按合法来源和原 lock 事先准备。`--run` 不执行 `fetch`、`fix` 或 `fmt`，也不替换旧归档。新执行产生新测试证据，并不自动拥有旧机器的耗时、环境或科学结论。

这里的 offline 是 Cargo 依赖解析的明确配置和参数；它不是操作系统级网络隔离，也不是本次已实测全部测试程序零网络活动的声明。

## 8. 验收范围

Prepare 成功证明可从封存输入恢复同一源码及原证据字节；它不证明源码在当前机器上重新编译通过。显式 run 成功才是当前机器对 as-tested 输入的新一次 scoped 测试结果。

本次已对 `a5a`、`a5b-v1`、`a5b-v2` 三个 profile 实际执行默认 prepare/verify，分别恢复 476、480、480 个文件；写后读回与原 manifest 一致，输出的 manifest 自身也保留原始字节。还核对了重复目的目录被拒绝、现有结果保持，以及 canonical A5b 的 25 份最终 Rust 源码与归档相同。记录见 [REPLAY_PREPARE_CHECK.json](REPLAY_PREPARE_CHECK.json)。该检查的 Rust/native/训练调用均为 0；显式 `--run` 分支本次没有执行。

另一位 agent 已独立静态审阅固定输入、路径与归档处理、写后字节绑定、不覆盖语义、默认不执行代码及显式 run 的参数；结果为 `PASS_STATIC_REVIEW_ONLY`，没有发现 blocker。该审阅没有运行 replay、Rust 或 native，不能替代新环境下显式 run 的实际结果。

A5a 的成果是原 Completed 候选的只读交接、真实数值解释和评价输入绑定。A5b 的真实 Artifact owner ACK 证明相应发布事实，仍不能替代质量评价、selection、activation 或普通 Agentd 采用。它们都不证明七类分化最优、通用泛化或递归自我改进。
