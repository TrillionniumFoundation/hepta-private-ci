# Leased Rust：continuation 2 实测证据

本目录保存本轮的**真实首败、修复后的测试结果、精确源码、完整原始日志和最终规范化差异**。所有构建和测试通过 HeptaRuntime ROG 的受支持进程入口执行；使用项目锁定的 Rust 1.96.0、just 1.58.0、cargo-nextest 与 ci-test profile。

共同基线为 `2b5e3f2282dc0e17880a15b62428d5bcfd5c70fa`，tree 为 `65e37bf51563a9f3d369c169b56d1aac6dacfdc7`。后续源码以每一阶段的包和逐文件 SHA256 固定。它们是基线之上的未提交工作树增量，不冒充原始 commit 的内容。

## 实际结果

| 阶段 | 实际结果 | 含构建耗时 | 证据 |
|---|---|---:|---|
| 固定基线 plasticity | 4 PASS，273 skipped | 341.862 s | stages/00_fixed_runtime_baseline.json |
| 固定基线 successor | 2 PASS，37 skipped | 31.764 s | 同上 |
| 固定基线 fmt check | exit 0 | 1.182 s | 同上 |
| V1 原始首跑 | Cargo exit 101，20 个 E0659，尚未运行测试 | 11.442 s | stages/01_v1_initial_compile_failure.json |
| V1R1 | 11 个 nextest 条目 PASS，372 skipped | 9.421 s | stages/02_v1r1_pass.json |
| V2 + generic readback | 8 个 nextest 条目 PASS，379 skipped | 5.062 s | stages/03_union_v2r1_pass.json |
| scoped just fix | exit 0 | 19.153 s | stages/04_scoped_fix_final_fmt.json |
| 最后 just fmt | exit 0 | 0.496 s | 同上 |

V1 的 20 个错误均为嵌套 owner/update 测试通过 glob import 导入断言宏导致 E0659。V1R1 只增加显式 `pretty_assertions::assert_eq` 导入；首败源码和完整日志独立保留，没有通过删除错误或放宽断言改写历史。

V1R1 的小型固定模型完成 **575 个独立 Python 全状态/探针 F64 对照**，最大绝对误差为 **6.661338147750939e-16**。后续默认 smoke64 单独核对 **37,380 个实际 F32 参数**，完成 **1,664 个独立 Python F64 对照**，最大绝对误差为 **4.440892098500626e-16**。这是给定配置与序列的差分验证，不是全域误差定理、训练收益或任务能力增长证据。

后续 8 项仅包含：

- 新增默认 smoke64 oracle 1 项；
- 新增 leased readback 3 项；
- 原 Sparse readback 3 项，用于保护泛型化前的兼容性；
- 修正 rollback 负例 deadline 后，重跑真实新进程父测试 1 项。

已经通过的 575 项 oracle 没有重复运行。上述 fresh-process 父测试的重跑有明确原因：旧负例可能先因期限过期而失败；修正版保持 deadline 有效，并精确要求 `StateTransitionRejected`。

## 真正的新进程恢复证据

**不能把 child helper 的独立 PASS 当作一次恢复实验。** 没有 `HEPTA_HCSN_LEASED_TEST_CHILD` 时，`hcsn_leased_fresh_process_replay_child` 会直接返回；nextest 的 11 个成功条目包含这个辅助入口。

真正的新进程证据来自通过的父测试 `hcsn_leased_fresh_process_replays_and_continues_all_state_bits`：

1. 父进程通过真实 journal/owner 提交两个事件、取得完整 typed checkpoint，写出 prefix，并计算第三事件的预期状态。
2. 父进程 drop 原 journal，使用 `std::process::Command::new(std::env::current_exe())` 启动独立测试进程，指定精确 child 名称及 fixture 路径环境变量。
3. child 冷开 journal、逐 typed checkpoint 核对 prefix；执行保持 deadline 有效的时钟回退拒绝，再通过 owner 提交第三事件，写出 `continued.bin`。
4. 父进程要求 child 成功退出，并核对 `continued.bin` 的完整编码和再次冷开的 journal snapshot 都等于预期 checkpoint。

这些 owner、跨进程和 readback 测试使用确定性的 **width-4 fixture**；默认 width-64 模型由另一组完整数值 oracle 覆盖。两种证据的范围不同，不应合并描述成默认模型的生产部署测试。

## Readback 与权限范围

新增 readback 用例验证完整状态 bit 不变、只读读取不推进 witness、保留原 typed pending request，以及不同 immutable profile 被拒绝且不会 repair。旧 Sparse 用例保护 acknowledged history、witness 复核、未确认完整 suffix / torn suffix 不被确认或修补等行为。

测试使用真实生产 owner / journal / witness 实现，但 `NumericControl` 是明确的 **test-only numeric inference passthrough**。本目录不证明真实 HIA/inference 适配器、live population split、跨器官路由 cutover、在线权重采用或闭环 RSI 已完成。

## 最终 fix 与格式化

按仓库 AGENTS，最后执行：

```text
just fix -p codex-hepta-neuron --locked --profile ci-test
just fmt
```

两项均实际 exit 0。没有在 fix/fmt 后重复已通过测试，最终源码通过独立的规范化 manifest 绑定，而不是宣称最终字节重新跑过测试。

Clippy 改写了 golden 源中的 331 个数值字面量，并移除测试里一个无用 clone。静态复核扫描 617 个数值 token；331 个改写解析出的 IEEE-754 F64 位值全部不变，完整位序列摘要见 normalization/review.json。smoke64 二进制 fixture 的 SHA 保持不变。其余变动为项目 formatter 的排版、模块/导入顺序及 BUILD 格式化。两条既有 warning 留在原 cell_temporal_split_fault_tests.rs，未扩大修改范围。

normalization/changes.diff.gz 是完整规范化差异；stages/04_scoped_fix_final_fmt.json 同时列出测试前与规范化后的逐文件 SHA，以及 13 个变更路径。没有 scope 外的 tracked 修改。

## 文件与校验

- SUMMARY.json：精简机器可读结果及证据边界。
- stages/：原始结果 JSON、权威 durable terminal 回执，以及组合包 metadata 被身份 guard 拒绝的记录；没有重复的 MCP 工具包装回显。
- sources/：V1、V1R1、实际通过测试的 union、最终规范化版本的精确 gzip JSON 包。每个条目包含 path、bytes、sha256 与内容；缺少 encoding 时按 UTF-8，`encoding=base64` 时先解码再验 hash。
- sources/identities.json：源码包与逐文件身份。
- logs/：完整原始 stdout/stderr 字节，以固定 mtime 的 gzip 重新封装。空日志也保留。logs/identities.json 同时记录压缩文件和原始解压内容的 SHA256，不能用 gzip 封装差异误判原日志内容变化。
- normalization/：完整差异和静态位值复核。
- MANIFEST.json：发布文件的逐文件字节数与 SHA256。

完整的命令参数、时长、退出码和日志摘要保存在各阶段 JSON 中。原始 V1 compile failure 与其后的成功阶段严格分开。组合 metadata 首次把短 head 写入完整身份字段，guard 在修改源码前拒绝；修正只把派生包身份固定为已经验证的 40 位 commit，没有弱化 guard、改变源码或放宽数值阈值。

本目录不把 ROG 重复 Git/docs 物化作业记为通过。根代理已在完整当前工作树独立执行文档门；相应完整树资格由那份单独记录承担。

