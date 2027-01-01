# Role qualification binding 修复验证

> 本文保留注明基线的审计记录；后续推送、组合测试及当前研发计划见同目录上一级的综合审计。原始完整日志随用户保存的独立证据包提供。

## 改动与原理

`RoleQualificationHarnessV1::new` 原来只分别validate definition/profile，再比较role。它没有要求definition、capability profile与metric profile的objective一致，也没有要求capability中的evaluation-profile digest等于实际metric profile的content digest。原fixture自身就在这些字段上不一致。

候选补丁增加一个私有 `validate_bindings`，复用已有error类型。在constructor、`evidence_bundle_digest`、两种qualification共享的 `collect_components` 入口执行。这样public configuration在构造后改变时同样被拒绝，而且在owner重载/执行前就结束。API、schema、owner与注册表均未扩张。测试fixture改为从实际metric profile导出对应字段。

新增两个测试，每个遍历四种漂移：definition objective、capability objective、metric objective、evaluation-profile digest。第一个验证constructor拒绝；第二个验证legacy qualify、typed independent-evaluator qualify、evidence bundle三个入口均拒绝构造后的public字段变化。

## 精确来源与补丁

- Baseline：`c163eab353dd98356bfe4a7c7d5dd99355f91943`。
- 远端隔离worktree：ROG `/home/qian-qi/hepta-cell-783604-roles`。
- `codex-rs/hepta-cell-roles/src/role_qualification.rs` 原blob `c09e9e39850840a5c05b4d622c14a6188a47446d`，最终blob `fe332235c30cbea7709f3150f5e2fad03de385cb`。
- `codex-rs/hepta-cell-roles/src/role_qualification_tests.rs` 原blob `32f754dd4c3b47ddc2d32d06b36c923b507a4ba4`，最终blob `ef15cab5f0d40d32705ed4771e8cffb69ad7dd4c`。
- 最终patch：`patch/role_qualification_binding.patch`，2 files，147 insertions、13 deletions。

原文件blob在overlay之前通过git hash-object核验；运行中的red source保持固定，red终态确认后才叠candidate implementation。最初等待其他任务占用Cargo cache锁，后来正常获得锁并完成；没有终止其他任务，没有混用red/green源码。

## 执行结果

| 阶段 | 命令与job | 结果 |
|---|---|---|
| 红灯 | `just test --locked -p codex-hepta-cell-roles`，job `1a2d0a12ddb-5600-be` | 20 tests，18 passed、2 failed；exit100。恰好两项新增回归失败。constructor对错绑objective返回Ok；consumer未按objective错误拒绝。 |
| 绿灯 | 相同命令，job `1a2d0a571a8-5600-f4` | 20 tests，20 passed、0 skipped；exit0。 |
| 格式 | 在`codex-rs`目录执行原`just fmt`，job `1a2d0a5f364-5600-fa` | exit0；最终两文件blob与绿灯前candidate一致，无额外文件差异。 |
| 整合检查 | 本地现有checkout执行`git apply --check patch/role_qualification_binding.patch` | exit0；只读检查，未修改parent工作树。 |

环境使用repo要求的Rust 1.96.0；`CARGO_BUILD_JOBS=2`，本轮独立target为 `/home/qian-qi/.cache/hepta-cell-783604-target`。遵循repo的just/nextest默认执行方式，未直接运行cargo test。nextest local profile会重试失败用例，所以红灯日志中有两次失败尝试；统计仍是两个失败用例。

原始日志：`patch/red-test.log`、`patch/green-test.log`。远端完整job终态：`patch/validation-status.json`。验证过程中出现已有的unused `imbl` patch以及NDU `JointProtocolError` dead-field warnings；没有更改这些无关文件。

## 证明范围

已证明此一致性缺陷能在原实现复现，候选修复通过受影响crate的全部默认测试，并保持格式和基线可应用性。本轮没有把全仓库测试、HIA native feature测试、部署、纵向学习或RSI能力计为通过。提交与推送由root代理统一整合；本子任务没有写远端。
