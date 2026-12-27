> Integration note: production fixes were published to main at `5856de889c00228937033eb31539485e67934990`. Historical branch snapshots below remain explicitly frozen. New T4/T5 results are reported in the parent README.

# 当前 main 的最小集成审查：generator 上下文绑定

审查基线：`0de78184cdf6892155b0ca6e9b15789409c3c99c`。
候选分支：`cell-system-20261226-3aaa@42a5717d4c79f04160998724c8efb3b3eb366475`。
本审查只讨论功能正确性、兼容性与实际测试，不分析密码算法安全性。

## 建议

本轮最值得直接集成的是 **V3 generator 的无条件 policy/profile 上下文一致性检查**。它是明确的六行生产修复，既有错误类型足够，不增加 provider、不改变默认后端，也不依赖其他研究分支增量。

限定变更为：

- `codex-rs/hepta-plasticity/src/generator_v3.rs`：新增六行 guard 与四行独立测试模块声明。
- `codex-rs/hepta-plasticity/src/generator_v3_context_tests.rs`：新增 168 行、六个功能回归测试。

合计 +178 / -0。不要整分支覆盖 main，也不要为这个问题一并引入 objective provider 或 head-bank。

## 缺陷及修复行为

现有 `ParameterGeneratorProfileV3::mutation_policy` 的字段说明要求 policy 绑定当前 artifact/window。`authorize_parameter_mutation_v1` 的逐信号授权也会验证两者精确一致。然而 `canonicalize_profile` 只在 signal 循环中到达这些相等性检查。`signals=[]` 时循环为空，于是来自另一个 artifact、window ID 或 window digest 的内部有效 policy 仍可能生成当前 profile 的 `NoChange` 候选及 generator/coverage 结果。

这是生成契约不一致。没有据此证明已发生运行时越权参数变更；实际 no-change 没有参数 delta，后续 owner、selection、adoption 边界也有独立职责。

修复在 `verify_parameter_mutation_policy_v1` 后加入：

```rust
if profile.mutation_policy.selected_artifact_digest != profile.selected_artifact_digest {
    return Err(ParameterMutationPolicyErrorV1::ArtifactMismatch.into());
}
if profile.mutation_policy.window != profile.window {
    return Err(ParameterMutationPolicyErrorV1::WindowMismatch.into());
}
```

`ProposalWindowV2` 的相等性比较同时覆盖 ID 和 digest。完整调用顺序仍然是 header 检查、policy 内部完整性检查、新上下文检查、norm/scale/signal 规范化和逐信号授权。并非所有错误都被新的 guard 提前覆盖；既有 header 为空或尺寸越界的错误仍先返回。

`verify_generated_parameter_candidates_v3` 通过同一 generator 重算，V3 coverage builder/verifier 又经过该重算，因此这一个入口修复覆盖了生成和重新验证的一致性。无需更改公共数据格式、digest framing、候选排序、数值核、参数预算或后端选择。

## 独立验证历史证据

本次直接读取 Git blob、解析 JUnit，而非仅转述 README：

| 对象 | 核查结果 |
| --- | --- |
| 当前 main 的 generator 源码 | SHA256 `fc8534e24299d4aaa3a3281e720ebe1764c6db4d2f3819a071c1e70e3a0a327e`，与历史原版完全相同 |
| branch 修版源码 | SHA256 `964f1fc9ba5085871b17e3fad361f89aaad1ec4d9d6f2b6fa93d4400eb898d82`，与历史已测源码完全相同 |
| 新测试模块 | SHA256 `499d55be5bca580456fc94070be5e6a43e4fb80e5a8fcd1ac471859f095c17da`，与历史证据相同 |
| original.junit.xml | 6 项；三个独立 empty-signal 上下文测试失败；另外三项通过；无 skip |
| fixed.junit.xml | 86 项；0 failure、0 skip；与 receipt 的计数和文件摘要一致 |
| `hepta-plasticity` 与 `hepta-types` 子树 | 历史 `26eb2d6` 到当前 `0de78184` 没有差异 |

历史证据的可信点：保留了真正的原版失败断言、完整修版 crate 测试和首次收集路径错误；源身份可与当前 main 对齐；测试经过真实 just→nextest。局限是它来自既有 ai395 执行，不能冒充本轮新执行，也不是全工作区或所有平台验证。

新增测试覆盖：空信号的 artifact/window ID/window digest 三种错误；非空零/非零资格迹的既有拒绝行为；四种有效 coverage terminal 的保持；policy 完整性错误先于上下文错误。测试直接调用真实生产函数，没有 fake provider 或替代数学实现。

## 回归与兼容性

对原本合法且上下文匹配的 profile，生产算术、候选内容和序列化代码完全不变。非空 signal 的错误本来已被拒绝；新增影响集中在空 signal 和多个同时无效条件的错误优先级。

需要明确的兼容影响：旧版本曾接受的“不匹配 policy + 空 signal”记录，新版重算会拒绝。这是有意修复，应保留历史观测原样并标注旧版语义，不能改写历史 qualification 输出以假装从未发生。带多个错误的 profile 现在可能先报告 ArtifactMismatch/WindowMismatch，调用方若精确匹配错误顺序需更新预期。

无需新增 Cargo 依赖或修改 lockfile。Bazel 的 `codex_rust_crate` 默认 `src/**/*.rs` 已包含新增测试文件。原模块偏长但本片只是六行 guard；独立测试文件符合仓库测试组织规则。

## 为什么另外三片不优先捆绑

1. **objective_canonical_handoff**：正确方向是传递真实 host-admitted objective，并校验 provider 返回三个目标输入未被替换。但它增加公开 trait 参数，涉及七个文件与约 472 行，研究 README 明确没有生产 provider。引入它不能宣称 canonical 七 owner 闭环已经完成。
2. **ordered_head_bank**：为实际有序 2–32 个数值头建立新的模型身份，Cell readout 接受 5–32 维；有真实输出/顺序/预算/恢复测试。它更像明确能力扩展，源码 +713/-38，影响运行身份和新 admission/grant，不能把七个数值头当作七个认知职责。
3. **native_profile_consumer**：研究记录已验证部分真实 native 调用与 Rust 消费，但 root review 明确 `production_admission_verified=false`、`default_backend_changed=false`。它还需要真实服务版本、完整目标/owner/evaluation 材料与接入路径，不能通过测试 provider 填齐。

## 本轮实施与验证状态

实施与原始运行记录保存在 `../validation/generator_context`。已保存原版、仅加测试的 red 版、精确候选 fixed 版以及测试源，逐一记录源身份。该目录 `FINAL_VALIDATION.json` 已完成：修复已应用主审工作树，两份文件与本轮实际测试文件完全一致，未提交或推送 Git。

标准工作区 `just test` 的首次新执行在测试前因未缓存的无关 `crossterm` Git patch 而 exit 101；它不算回归红灯。接着使用同一 justfile、shell adapter、run-nextest 脚本，在原样两个生产 crate 的隔离工作区验证；官方依赖缓存逐个与当前 Cargo.lock 的版本和 archive checksum 对照，未编造依赖或改动依赖源码。隔离工作区去除了无关 members/patches，并保留原 workspace package、sha2 声明、lint 和 profile。nextest 对不在该隔离树中的其他 workspace package override 先返回配置错误，随后仅移除这些不适用的配置组，保留默认/local profile 和 JUnit 设置；原始失败完整保留。

该隔离验证可证明本片和本 crate 的实际行为，不等于完整生产 workspace 的依赖解析门已经通过。

本轮新执行结果：

| 阶段 | 结果 |
| --- | --- |
| 原版生产逻辑 + 新测试模块 | 6 项中 3 项预期失败、3 项通过；其余 80 项因显式 test filter 未选择；exit 100 |
| 修版完整 `codex-hepta-plasticity` | 86 项全部通过；0 failure、0 error、0 skip；exit 0 |
| 实际工具版本 | Rust 1.96.0、just 1.51.0、cargo-nextest 0.9.154 |
| 隔离依赖与源码 | 80 个当前生产 crate 文件逐字节核验；10 个真实 registry 依赖的版本和 checksum 与主线 Cargo.lock 一致 |
| 当前仓库 `just fmt` | exit 0；两份 QA 文件 SHA 未变化；最终 Rust 源与已测字节一致 |
| `git diff --check` | exit 0 |

按照仓库规范，fmt 后没有重复运行测试。原版/修版 JUnit、stdout/stderr、阻塞与配置调整记录均完整保留。这一局部 bug 已达到可提交状态，提交与推送由主审统一完成。
