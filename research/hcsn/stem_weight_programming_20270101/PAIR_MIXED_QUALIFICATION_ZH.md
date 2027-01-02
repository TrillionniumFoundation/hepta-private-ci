# Pair + Mixed 当前组合 Rust 资格报告

## 结果与计数

| 冻结源与测试门 | 通过 | 跳过 | 退出码 |
|---|---:|---:|---:|
| a613 Pair 基线定向门 | 7 | 554 | 0 |
| 独立 Mixed 候选 Pair + Mixed 定向门 | 13 | 554 | 0 |
| Mixed 候选默认 neuron 全包门 | 566 | 1 | 0 |

六个新增 Mixed 测试包含在后两行内，计数不可相加为不同能力。这里的 566 是本轮默认 Rust 门，独立于历史 HIA feature 的同数字结果。

最终 scoped just fix 与 just fmt 均退出 0，源码零改动；final_source 的八文件逐字节等于 tested_source。最终质量命令后没有重跑测试。

## 源身份及隔离边界

固定 repository commit：a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4；完整 codex-rs tree：a38a14d443fed860bade20cb49beaa6ae8f9dd98。

五个 path 依赖 crate 完整物化 599 文件：hepta-neuron 284、hepta-infer-core 46、hepta-cognitive-types 24、hepta-types 66、utils/hia-native 179。Cargo manifest/lock、nextest 配置、runner 和必须的根 HIA fixtures 均固定到同一提交。工作区只是足够支撑所选 crate 和 Cargo discovery 的源子集，未冒称整个 repository checkout。

基线实际 11,672 源文件，测试前后身份：
d4133f17f7c9525d1a40960dd4608c6c6a4aeacca0d98f6cbf23b733e5084a86。

Mixed 使用另一独立 source 和 target。11,675 源文件在测试前、测试后、最终 fix/fmt 后身份均为：
20bd766cfee637531f1d7f250f9ad0062a38740ee22b451813e78ae3a535677d。

旧 rust-source-main54 checkout 及旧 target 未修改。复用旧文件必须满足完整 current Git blob；缺失字节从固定 a613 GitHub 原件获取。本地物化 Git commit 261084c964e5fb172794f477fb423152357ac92d 只用于格式化范围识别，并非 repository 的 a613 commit。

## 实际命令

基线与候选均先执行：
```
cargo metadata --no-deps --format-version=1 --locked --offline
just test -p codex-hepta-neuron --locked --offline -E 'test(phase_pair)'
```

候选继续执行：
```
just test -p codex-hepta-neuron --locked --offline
```

最后执行 nextest list binaries-only 收集九个可执行文件身份，以及：
```
just fix -p codex-hepta-neuron --locked --offline
just fmt
```

binaries-only 没有执行测试。九个 binary 完整 SHA256/尺寸见证据归档内 candidate/evidence_final_quality/TEST_BINARY_IDENTITIES.json。最初 gate RESULT 的 test_binaries 空数组来自可选采集器转义错误；此显式 nextest 清单是已补全的权威身份，测试与源身份判定没有依赖那个空字段。

工具：rustc/cargo 1.96.0、cargo-nextest 0.9.154、just 1.58.0、Linux x86_64。资源限制四核、8 GiB、Cargo 四任务；使用 offline/locked；无 GPU。

## 两次前置失败均完整保留

第一次基线 exit 96，未编译：全局 nextest 配置引用五个尚未物化的其他 crate 测试 binary。第二次 exit 101，未编译：Cargo 找不到声明的 utils/image/benches/prompt_images.rs。检查全部已物化 Cargo manifest 后补齐三个实际 workspace 声明目标。

补充均使用 a613 精确原件；没有改配置、lock、阈值或写 stub。第三次真实基线门通过。两次失败的原始命令与 stdout/stderr 在归档内。

## 唯一跳过项

`multimodal_f32_input::tests::e64::saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet`

这是既有 Rust 属性：
```rust
#[ignore = "requires the original E64 private ZIP fixture and its accepted whole SHA256"]
```

源 codex-rs/hepta-neuron/src/multimodal_f32_e64_tests.rs，Git blob 4d3d5a2f3943b19dfd6df5853cfae5b84c83aae3，SHA256 9962498c529be2e81b0f13b21beb99294d3572da0fef5c8b15739457fce1afc2。候选未改此文件。全所选 crate 只有这一 ignore 属性；默认 nextest 状态输出没有打印单项 SKIP 行，名称和原因通过实际源、模块注册链和完整源身份确认。

## 格式与保护源

初始 just fmt 对八候选中的四文件产生纯格式差分，完整见 INITIAL_FORMAT_ONLY.diff：24,336 B，SHA256 6037d9f4c8cd3ffc5f4e963e80592c2cc3203d4089559d9e2272aaef7511c006。

测试后的 scoped fix/fmt 零改动，POST_TEST.diff 为空。十一保护原件始终不变：Pair program/numeric、两 fixtures、ProgramCell、journal codec/transition/main、binding、role、BUILD。本目录 PAIR_MIXED_SOURCE.json 与归档内 candidate/evidence_final_quality/PROTECTED_CHECK.json 给逐文件身份。其余提及的初始fmt、测试及最终质量文件也保存在该归档的 candidate/ 下。

FINAL_SOURCE.json SHA256：6098b0f8d0a6654d8e087993f0af705aae9a5dd622dd7711560552eb2c08c6f2。
PATCH.final.diff SHA256：c9d94fa8f6df1b68ac2a811051547fba45d204efdb1f3fc8093e745ed4440792。

## 发布回执

根代理按正常 CAS 三阶段发布并独立读回八文件全部字节和 Git blob：

1. A dispatch：c1b4b64bb388241b9ea50b585f4495e6c2530fba。
2. B Mixed journal（不注册尚不存在的 recovery）：f391f74877c287bd22a1dded08194b47c615d047。
3. C recovery 与注册：5d7cd63d0b8b4fa4c33e41bc99dfe81def5be0a2。

根代理推前检查并发 main 的 Rust tree 仍未变。此段明确引用根代理的发布/读回回执，本子代理没有推送。

## 结论边界

本轮闭合已发布八文件的 Pair 到 Mixed 分派和默认 Rust 回归门。它验证有限联合状态/Program、typed/mixed journal 一致性、冷恢复和拒绝契约；没有在此资格中测试 HIA native feature，没有建立开放语义、全模态生成、真实设备执行或完整 RSI 的能力结论。后续 exact-clone/value-head 必须采用新的源身份与必要门。

## 完整日志与明确标记的路径投影

ROG 原始无改字节归档：
`RAW_QUALIFICATION_LOGS.tar.gz`（保留在原运行库）

36793 B，SHA256 1c95754bfd51fa3deba008afa5c7cf6ffe250f443ac080691469467d9a6f8df7。包含 35 个完整日志/结果/身份文件。

本目录 evidence/PAIR_MIXED_QUALIFICATION_20270101.tar.gz：37023 B，SHA256 5a0fda54a3ab2ea38cb726366b4a30f5f2dd7318114ed86555baec31a928df2c；展开目录 public_projection/。它只替换两个精确任务目录为 <A613_BASELINE_DIR> 与 <MIXED_CANDIDATE_DIR>，明确标记为投影，不是原始日志。

PAIR_MIXED_EVIDENCE.json 列每个原件与投影的字节数、SHA256 和替换次数。完整大 source manifest 与 Cargo metadata stdout 保留 ROG，其身份也在清单中。

| 原始 stderr | Bytes | SHA256 |
|---|---:|---|
| baseline/evidence_baseline/pair_baseline.stderr | 4576 | 1a9c8e29ec120b9284024a86f13ecc1204981da4a089fa6fd01a20d23087963a |
| baseline/evidence_baseline_attempt2/pair_baseline.stderr | 1203 | 6d9831faa1804f0e4f64cc298be8d2ad1213447baa687fd2d1cd69329e0f1aaf |
| baseline/evidence_baseline_attempt3/pair_baseline.stderr | 4722 | 8607cf76f38776699ea4b1746290d6d03df589addfd7b15dc8281f11edc14672 |
| candidate/evidence_candidate/package_regression.stderr | 84087 | 72bb2e2549a415d4198d0cb1276420eb5c670f5ae9f72f07e12a6371b77ed892 |
| candidate/evidence_candidate/pair_mixed_targeted.stderr | 5805 | f6448bac77e0b069edbc7dbd4e9b13b61d2aaf344658da0d4b51e23e307933be |

所有相应测试 stdout 确实为空。默认包 stderr 完整 84,087 B 已归档，未只保留 RESULT 的 tail。
