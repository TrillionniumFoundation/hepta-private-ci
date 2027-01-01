# Cell runtime 执行回执

本轮关闭两个具体工程缺口：ProgramCell / PhaseBelief 接入既有 mixed typed owner，以及结构 canary 拒绝累计退化计数回退。实际测试已通过；原始编译失败、测试失败、重试和最后的 scope guard 失败全部保留。测试通过、驱动终态、源码格式化、远端发布分别记账。

HIA 与 Colab 的独立执行回执见 [affine_native/README_ZH.md](evidence/affine_native/README_ZH.md)。根代理已独立核对 136 例完整 native transcript、两个各 32 例的同产物正式运行和云端产物／释放回执，见 [ROOT_HIA_EVIDENCE_REVIEW.json](ROOT_HIA_EVIDENCE_REVIEW.json)。这些核验没有增加 native 调用或云端样本，也没有证明产品 owner 已迁移。

## 固定身份与发布状态

测试基线为 `079a89e8b0dc18b7b3ac67614453c6badc859322` 加冻结补丁。Mac 首次源码物化因 GitHub 连接超时以 exit 128 结束，没有运行测试；随后在 ROG 既有缓存旁建立独立源码目录和独立 target，使用 Rust 1.96.0、just 1.58.0、cargo-nextest 0.9.154，未修改旧 checkout 或旧 target。

以下提交已由根代理远端回读；详见 [发布记录](PUBLICATION.json)：

| 内容 | 已发布提交 |
|---|---|
| Canary 累计退化计数修复与四项测试 | `5115d1e237e80d2a017700680c9fcda7bec729d1` |
| Mixed kernel 接入、六项测试及 canary 测试格式化 | `182ac07d7949ec0bdc4d5740bdea86dd04ade1a3` |

发布分支为 `codex/cell-runtime-rsi-audit-20270101-e6465`。本回执尚未取得合入 `main` 或 CI 通过的证据，不能把分支已发布写成主分支已验收。

## 执行结果

“执行案例”按该次 JUnit 的 unique cases 计；skip 未执行，retry 是同一案例的额外物理执行。完整命令、日志身份和阶段结果见 [SUMMARY.json](evidence/rust_cell_runtime/SUMMARY.json)。

| 阶段 / 命令 | 执行案例 | 通过 / 失败 / 跳过 | Retry | Exit / 说明 |
|---|---:|---|---:|---|
| Canary red：`just test --locked -p codex-hepta-plasticity` | 90 | 89 / 1 / 0 | 1 | 100；原实现仅增加新测试 mod 注册，恰好累计计数倒退案例失败 |
| Canary green：相同命令、相同测试字节 | 90 | 90 / 0 / 0 | 0 | 0 |
| Mixed V1：neuron whole crate | 0 | 编译阶段失败 | 0 | 101；一个测试模块的 `assert_eq` 宏导入歧义造成 15 个 E0659 |
| Mixed V2：neuron whole crate | 518 | 517 / 1 / 1 | 1 | 100；首个 posterior 的精度 oracle 假设错误 |
| Mixed V3：`just test --locked -p codex-hepta-neuron --success-output immediate` | 518 | 518 / 0 / 1 | 0 | 0；六项新增 mixed 测试均通过 |
| `cargo check --locked -p codex-hepta-cell-roles -p codex-hepta-intelligence --all-targets` | 不执行测试 | 两个 consumer 全部编译通过 | 不适用 | 0 |
| `just fix --locked -p codex-hepta-neuron -p codex-hepta-plasticity` | 不执行测试 | 十个候选文件字节不变；另有一项范围外自动修复 | 不适用 | 0 |
| `just fmt` | 不执行测试 | canary 新测试的调用、断言排版及尾逗号变化 | 不适用 | 0 |

Neuron 唯一 skip 为既有 E64 私有 ZIP fixture 测试；未新增跳过项。四轮实际测试分别有 91、90、519、518 次物理 attempts，合计 1,218 次；跨两个包共 608 个不同案例。重复执行不计为新增案例。根代理独立解析原始日志、JUnit 和源码的结论见 [ROOT_EVIDENCE_REVIEW.json](ROOT_EVIDENCE_REVIEW.json)。

### 保留的失败及修正

Canary red 与 green 使用完全相同的四项新测试。Red 唯一失败为 `topology_canary::regression_tests::cumulative_regressions_cannot_be_erased_before_finish`，自动重试后仍失败。修复后除该案例外，还验证拒绝不改变 receipt、相同 sequence 可提交修正观察、无效 evidence 不污染累计 frontier，以及延迟一次补记多个退化仍允许但超过原预算后保持 terminal abort。

Mixed V1 只补显式宏导入。V2 的失败来自冻结候选要求每个 posterior 都有 sub-Q24 部分：该 fixture 首次由均匀 prior 与单一 F32 likelihood 得到的 posterior 恰好可精确 Q24 表示。V3 明确断言首次可表示、后续两次非零时间传播至少有一项不可精确 Q24 表示，并保留完整 typed/mixed checkpoint 相等检查。没有删除精度要求或改变数值内核。

## 驱动终态与范围恢复

V3 的测试、consumer 编译、fix、fmt 各命令均为 exit 0，但 **V3 wrapper 的最终 scope guard 为 exit 1**。原因是 scoped Clippy 同时删除了范围外旧测试 `hepta-plasticity/src/generator_v3.rs` 的一次冗余 `receipt.clone()`。该自动修改原始 diff 已保留，随后在本轮独立目录将该文件逐字节恢复为测试时固定 HEAD；独立 reconciliation job 为 **exit 0**。该范围外修改没有进入发布补丁。

原驱动的 `source_changes` 仅追踪十个候选文件，不能解释为整个 checkout 没有额外变化。真实终态见 [TERMINAL_RECEIPTS.json](evidence/rust_cell_runtime/TERMINAL_RECEIPTS.json)，恢复细节和原始 diff 保存在证据包的 `package_v1/`。没有将 wrapper 失败改写成成功。

## 测试、fix 后与最终源码

十个候选文件的三个阶段逐文件 SHA256 均在 [SOURCE_MANIFEST.json](evidence/rust_cell_runtime/SOURCE_MANIFEST.json)。八个 neuron 文件和 canary production 三阶段完全相同；仅 canary 新测试在最终格式化时改变。

| 文件 / 阶段 | SHA256 |
|---|---|
| `cell_mixed.rs`：tested = after-fix = final | `305676ef021c2ac1a9e8669e8eee16717e421e6b4c169d654a15770914679c7f` |
| `topology_canary.rs`：tested = after-fix = final | `b82be27247a0020790ab32a707e672d3db008d5295c93ded13278165f9e735ff` |
| `topology_canary_regression_tests.rs`：tested | `3806dd4770fd5b1b78bd0b03d2afeb9be6e7cde04b7783d0cfcb8976c0789581` |
| 同一测试文件：after-fix | `3806dd4770fd5b1b78bd0b03d2afeb9be6e7cde04b7783d0cfcb8976c0789581` |
| 同一测试文件：final | `3f57586231af19d9f5e9d778309df60c4c90f6bb1e9cc3d286bb9d3bc7dff771` |

最后差异是调用与断言的排版及尾逗号，不能只描述成“一处长断言换行”。按仓库指令，**最后格式化之后没有重跑测试**；最终源核对和原始证据独立解析不计为再次执行模型或 crate 测试。

## 原始与公开证据身份

| 归档 | 大小 | SHA256 |
|---|---:|---|
| [公开可复查包](evidence/rust_cell_runtime/rust_cell_runtime_evidence_v1.tar.gz) | 250,348 bytes | `9ea4f6238317f1f60ca7395cb2515c990c3d976de1f08db82805dbc12055de3a` |
| 私人原始包 `cell_runtime_raw_evidence_v1.tar.gz` | 260,425 bytes | `f4b57e449027e698470831a31825c30383bed0ed3e54220aec2763ae81a39b9a` |

两包均有 94 个普通文件。公开包只将 **8 个日志/环境文件中的 72 处 operator home 路径**归一化为 `<OPERATOR_HOME>`；源码、JUnit、数值和失败/retry 记录未编辑。完整原始字节及 host 回执单独保留。不能将公开路径归一化副本冒称为完全未变的 raw；[MANIFEST.json](evidence/rust_cell_runtime/MANIFEST.json) 对每个成员列出 original/public SHA 与替换次数。

## 兼容性与资格边界

新增 `CellMixedKernelV1` / `CellMixedCheckpointV1` public enum variants 对下游穷举 `match` 有源码兼容性影响。本轮更新仓内已发现的穷举分支，并编译上述两个 consumer；外部 consumer 仍须检查自己的穷举处理，不能由两个包通过推导所有外部用户兼容。

Canary 的 `regression_count` 对外 observer 明确为截至当前 sequence 的累计退化步数。提供逐步增量的 observer 必须先形成累计值；累计回退会在状态和摘要链修改前被拒绝。一次观察可以补记多个延迟发现的退化，超过原预算仍 abort。`successful_steps` 保持既有语义：符合计划约束的已接纳观察数，可能包含预算内退化。

Mixed 测试使用真实文件 journal、witness 和 typed owner，但 observation transport 仍是 fixture。它验证本地内核组合与恢复，不授予 daemon startup、真实设备 effect、parent cutover、权重采用或产品任务收益资格；本轮也没有取得 HIA 完整 owner 路径资格。不同内核能够共处一个 owner，不等于通用 RSI 或全部 blocker 已闭合。
