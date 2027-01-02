# Pair clone 与价值头：固定组合资格报告

## 实际结果

- pair_clone_value_targeted：    Starting 27 tests across 9 binaries (554 tests skipped)；     Summary [   0.196s] 27 tests run: 27 passed, 554 skipped。
- package_regression：    Starting 580 tests across 9 binaries (1 test skipped)；     Summary [   9.841s] 580 tests run: 580 passed, 1 skipped。

27 与 580 是重叠执行范围，不能相加为独立测试数。相对已发布 Mixed 的 566 项，本轮新增 clone 9 项及 value 5 项。

## 源身份

Git 基线：5d7cd63d0b8b4fa4c33e41bc99dfe81def5be0a2。
材料化构建清单：11688 文件；它是路径、模式、Git blob、字节数的清单身份，不是 Git commit。
测试前后及最后 fix/fmt 后，完整清单 SHA-256 均为 7601852ffaa19250863856a5d1fe7617b9b66fe9201d6aeec4d107455b089f5c。
22 最终文件均等于受测字节；POST_TEST.diff 为零。7 个保护原件未变。重叠 lib.rs 与 phase_pair_program.rs 以共同基线三方合并，保留两位作者接口。

## 命令与原始记录

    cargo metadata --no-deps --format-version=1 --locked --offline

    just test -p codex-hepta-neuron --locked --offline -E 'test(phase_pair) | test(program_cell::clone)' --success-output=immediate

    just test -p codex-hepta-neuron --locked --offline

    cargo nextest list -p codex-hepta-neuron --locked --offline --cargo-metadata <PAIR_CLONE_VALUE_DIR>/evidence_candidate_attempt2/metadata.stdout --message-format json --list-type binaries-only

    just fix -p codex-hepta-neuron --locked --offline

    just fmt

最后 fix/fmt exit 0，未改变受测字节，之后没有重跑测试。9 个实际二进制的 SHA-256 在 TEST_BINARY_IDENTITIES.json。

首编译 job：1a2d4337c86-5600-37c0；修复后门：1a2d435517c-5600-37ee；最后检查：1a2d436541f-5600-3810。

首编译 exit 101，测试未开始。31 个 E0659 全来自三个新增测试子模块的 assert_eq 宏歧义。修复只在 rejection、recovery、value 三个测试文件各增加一个 pretty_assertions::assert_eq 显式导入；未改变生产逻辑、断言、数据或阈值。首源身份 dcf08d2539dde8f0dc9310fa3ae63877225729d398754d95c986a0f3e7767d44，失败原日志及三行修复完整保留。

## 唯一跳过项

multimodal_f32_input::tests::e64::saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet

requires the original E64 private ZIP fixture and its accepted whole SHA256

该 ignore 已存在，源 Git blob 为 4d3d5a2f3943b19dfd6df5853cfae5b84c83aae3，本轮未变；没有新增 profile 排除。

## 原始证据和投影

定向和默认包使用两个独立新目录，各 61 个运行原件，共 122 个。全部归档 162 条记录；其中 96 个 binary journal/witness 在公开投影中保持原字节。

成功用例 stdout 由 nextest 转印在 runner stderr；runner stdout 为空。8 条 PHASE_PAIR_GATE_CASE 和 4 条 PHASE_PAIR_GATE_GAIN 保留原行，不经 JavaScript 数字解析 u64。

- RAW_QUALIFICATION_LOGS.tar.gz：174786 字节，SHA-256 d5c59b4cd4404d1dd78d3eccdd252f4e93baac57570c71f5ab0b8a60ac9aace3。
- PUBLIC_QUALIFICATION_PROJECTION.tar.gz：175125 字节，SHA-256 c4cea93248dc463926463595dd4855b1ef9b593acb3c837ab582f726fe8abece。
- EVIDENCE_MANIFEST.json：103542 字节，SHA-256 9d22408b6ff6f7ffde5e96ddcb124482b77df1ab9529f9c519fe274258076ea8。

投影只替换本任务绝对目录前缀为 <PAIR_CLONE_VALUE_DIR>。逐文件原始/投影 SHA、替换计数、完整日志及大 metadata 的远端位置均在清单。原件始终留存于 ROG；临时目录重连丢失后已按哈希恢复交付缓存，不重跑实验。

## 边界

默认特性门，没有 HIA native 特性资格门或 GPU 执行。两个 shadow 子代继承联合状态及 Program 状态，重新绑定 generation/身份，能够独立推进并冷恢复。父代未被替换，资源与真实动作权限没有复制。
clone × value 交互使用同一 17 系数 artifact 绑定新 config，继承时价值逐位相同，随后不同传感观测产生独立分化。
嵌套 Program 负例检验完整 payload 绑定拒绝，不单独隔离证明每条 sequence/time 判断。固定 Poisson 世界案例支持这些案例的数值符合性，不构成所有参数或开放世界能力的普遍证明。
本门不证明真实设备任务完成、通用语言/全模态 foundation model 或开放式 RSI 已实现。
