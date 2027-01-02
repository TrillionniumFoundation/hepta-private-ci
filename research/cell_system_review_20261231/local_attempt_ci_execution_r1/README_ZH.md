# LocalAttempt 固定 Rust 1.96.0：原 CI 首次执行与独立读回

## 实际结论

源提交 `47c0e41b80ee2ee238d6dc299bb4df094e2ff3f9` 的新 push CI 已在 attempt 1 完成。固定 Rust 1.96.0 实际编译了独立 std-only 参考契约，10 项 Rust 测试全部通过；44 条冻结 wire 向量得到预期的 8 条接受和 36 条拒绝。五个子命令均退出 0，无超时。

这闭合了 LocalAttempt 参考契约的实际编译与故障验证。它不是生产 Cell/NDU owner 已安装的证明；没有修改七字段 CellExecutionCostV1、增加 Cell journal opcode 或将缺测值写成 0。

## 原执行身份

| 项目 | 原值 |
|---|---|
| Run / job / attempt | 53252209988 / 164911860770 / 1 |
| Artifact | 18447820152 |
| Source commit | 47c0e41b80ee2ee238d6dc299bb4df094e2ff3f9 |
| Source tree | 2359c5848bd5bdb9ca0a00ca6e6b0982392c9515 |
| 原执行 ID | cell-rsi-d053-local-attempt-gh-53252209988-1 |
| GitHub 运行开始 / 完成记录 | 2027-01-02T05:08:22Z / 2027-01-02T05:08:39Z |
| 编译器 | rustc 1.96.0 (ac68faa20 2026-05-25) |
| 编译器 host | x86_64-unknown-linux-gnu |
| Workflow | .github/workflows/local-attempt-frozen-20270101.yml |

[原 GitHub run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53252209988)

原 `RESULT_LOCAL_ATTEMPT_R1.json` 为 10,009 字节，SHA256：

`9696757ace50e75d16bfa90f50ab73d41bd66b1d4415c8f3cdc3df30a476d28a`

原 ZIP 为 3,174,940 字节，SHA256：

`3fb5b02ae8557a3bf3c25927ad9354b4191bc09886b0844872468bdf49fc13cc`

GitHub artifact 工具返回正规 file 引用，随后通过 Library prepare_materialize 和官方 transfer helper 下载。ZIP 本地实际 SHA256 与 GitHub artifact 元数据 digest 相同。最小 Git 发布包只保存 ZIP receipt 和原始文本证据，完整 ZIP 位于 receipt 指明的工作区路径与 backing file 引用中。没有收到 library_file_id，不虚构 Library 页面链接；GitHub artifact 的七天留存也未被当成永久保全承诺。

## 原测试与时间口径

两个 Rust 编译命令均为 `--edition=2024 -C overflow-checks=yes`；第一个另有 `--test`，按 `--test-threads=1` 运行。第二个产物读取冻结的 `WIRE_VECTORS.tsv`。

10 项测试覆盖缺少 intent/证据、容量与溢出、observation 不可改价与重标记、不完整前缀、四阶段及拒绝成本、u128 wire 往返、未决 intent 不得变成免费重试或零成本、完整 intent 绑定、非规范 wire 拒绝，以及 Unknown 与 Measured(0) 区别。测试名与实际 stdout 原样保留。

44 条 wire 来自先前冻结的独立 Python 有限关系和字节 oracle。本 CI 未重新运行该 Python 模型，没有将同一组向量计为新增科学样本。实际 Rust stdout：

`{"status":"passed","records":44,"valid":8,"invalid":36}`

wire 驱动编译有 13 条 dead_code 警告：它只使用 codec，未使用同模块账本 API。原 stderr 完整保留，退出 0；测试编译 stderr 为空。不声称零警告。

原 runner wrapper host wall time 为 354,129,106 ns，各子命令时间保留在原结果。这些构建/测试宿主计时不能填入 Cell/NDU 的真实调用账单。

## 独立读回与原字节

`verify_ci_readback_r1.py` 只读原 ZIP、冻结 capsule 和工作流，不导入或执行归档内 Rust、Python、ELF。实际独立读回退出 0：

- 27 个唯一安全路径与 CRC 完整读取；19 个输出清单文件全部核对字节数、SHA256、Git blob SHA1，包括两份 ELF。
- 六份编译/验证输入与冻结 capsule 逐字节相等，14 份 capsule 文件固定身份匹配。
- 两份原 manifest、执行工作流的原字节相等，项目 toolchain Git blob pin 匹配。
- source commit、tree、run、attempt、执行 ID 相同；原结果中前后输入、复制后输入、前后 manifest 与归档实物相同。
- 原 compiler/test/wire stdout、五个子命令输出和退出状态匹配，原 GitHub decoded log 的固定摘要匹配。

两份 ELF 实物已独立重哈希。rustc 自身摘要由原 runner 记录，但 ZIP 不含 rustc，因此本读回明确没有对编译器实物二次重哈希。

`original/` 文件按 ZIP 原字节保存，JSON 没有 parse/stringify 重写。run/commit response 保存 connector 返回 content 文本；jobs/artifacts 是 connector 结构化结果的 JSON 快照，未冒称原 HTTP 字节。`GITHUB_JOB_LOG_DECODED.txt` 明确为 decoded 文本，不是日志 ZIP。空 stdout/stderr 和重复输入源码没有在最小文本包中重复保存，其完整字节及摘要均在 ZIP 和原 output manifest 中。

冻结 capsule 的 `rust_compiled:false` 与 `rust_tests_executed:false` 是冻结时事实，未覆盖；本目录独立记录后续成功执行。

## 保留边界

新增 HIA 调用 0，模型调用 0，独立 histories 0；独立读回执行归档 ELF 0；GitHub rerun 请求 0。旧 Q61 admission Rust 1.96 R2 的未知远端作业没有被重放、替换或宣称解决。

生产 owner 仍须把 phase 与真实物理调用绑定，持久 intent 先于执行，采集实际成本并持久化 observation，缺测保持 Unknown，价格转换使用版本化契约。键为 epoch、intent_id、phase；参考账本不能阻止 owner 将同一物理调用错标为不同 phase。空账本 Measured(0) 也不证明四阶段覆盖。

冷恢复时原 Cell journal 尚未健康，不能依赖正在恢复的同一 journal 先记 replay 成本，仍需外层恢复 owner 或独立见证成本通道，保留原 checkpoint、CAS、见证和校验顺序。本次没有生产 Cargo/just test 资格，没有授权执行、预留预算、价格换算或自动重试权限。

