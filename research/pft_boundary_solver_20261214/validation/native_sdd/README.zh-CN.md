# 只传统计量的 SDD 原生接口：ROG 实际验证

2026-12-14。固定提交 `25cd3427e015c2a751617d6f6501c55cc375f951`，tree `de44cda6c655cbf92bedb8b3e1ca4449ae82c3e7`。这次实际运行完成了构建、完整项目测试、三份冻结统计输入及规定的 fix/fmt；所有阶段退出码均为 0。原始结果与归档按字节核验，不用先前行数据见证路径的结果代替新接口运行。

## 结果与范围

`just test -p codex-hepta-neuron` 实际输出 **334 passed、0 skipped**，nextest 计时 6.984 秒。冻结资格脚本执行三份输入：正常统计声明退出 0；非对称 Gram 退出 1 并返回 `AsymmetricGram`；不满足 SDD 的 Gram 退出 1 并返回 `NotDiagonallyDominant`。27 项检查全部成立。

两份真实宿主统计先分别导入 `HeadSddMomentsV1`，再合并并求解。原生进程收到的是统计整数、样本 ID、共同约定、prior 与来源声明；请求里没有行数据、seed 或 probe。该接口检查的是一个满足声明条件的凸二次问题，不能由这些检查推断数据诚实、样本所有权或隐私。SDD 是这里接受的充分条件，合法的非 SDD 行数据 Gram 仍可能被此受限接口拒绝；原 `from_rows` 路径保留自身语义。

实际候选 head digest 为 `8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`，与先前实际行数据见证原生候选完全相同。最大 normal residual 为 `52565451900715008`，单位为 Q72 整数；统一每 action 系数误差上界为 36 个 Q24 word；精确 delta 平方为 `312585986475541`，单位为 Q48 整数。三 action 的独立 Fraction 核对分别落在 32、32、36 的整数误差界内。非 action 通道、固定误差预算和固定 delta 预算均保留。

本次没有重新执行旧 consumer、旧来源 reader、三阶段 peer 数学求解或准备步骤。输出中出现的旧 consumer 计数仅是冻结参考记录；本次 `consumer_executed_in_this_run=false`。候选没有安装，也没有执行动作。

## 实际执行记录

ROG 隔离目录为 `/run/user/1000/pft-sdd-conformance-20261214-v1/repo`，包含 `scripts`、根 `justfile`、`codex-rs` 和冻结统计资格目录。执行前逐份核对全部五个 native 源文件及资格输入 manifest，工作树为 clean。

| 阶段 | 实际命令范围 | 退出码 | 命令耗时 |
|---|---|---:|---:|
| 构建 | `cargo build -p codex-hepta-neuron --example head_sdd_compile` | 0 | 4.916947 s |
| 完整项目测试 | `just test -p codex-hepta-neuron` | 0 | 12.119871 s |
| 三份统计输入 | 冻结 `stats_conformance.py run` | 0 | 0.064138 s |
| scoped fix | `just fix -p codex-hepta-neuron --example head_sdd_compile` | 0 | 8.609940 s |
| 格式 | `just fmt --base e57464dc4df042e6ec18303d4d27e2db3748d15c` | 0 | 0.150226 s |

资格脚本内部计时为 0.023250 秒；五阶段及附加只读二进制检查的本机总 span 为 25.951175 秒。这些是小资格问题的执行时间，不是训练性能比较，也不含全部调度、源码抓取和回收开销。

控制 job 为 `1a2754934f6-10ced-19efd`，最终 `succeeded`、exit 0、输出完整且持久。工具链为 rustc/cargo 1.96.0、cargo-nextest 0.9.111、just 1.58.0。构建和 fix 保留了工作区原有的未使用 `imbl` patch 提示；未修改依赖或锁文件来消除提示。

## 源码与格式阶段

执行资格脚本 SHA256：`1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2`。正常请求 57,164 bytes，SHA256 `a45fa6d51359b4646752fec185693385e1511bcb1a2f4d302487d90c79216ead`。

`25cd342-fix-fmt.patch` 为 31,400 bytes，SHA256 `00c4b7451778c8c66c0adf99052f6bc942691b8c73bbad36d52ddc38a820a51c`。涉及 example、ridge wrapper、SDD 模块及测试四个文件；`lib.rs` 未变。`SOURCE_STAGE_ATTESTATION.json` 明列执行前与格式后的逐文件 SHA，不把格式后的不同字节冒充此前编译输入。仓库规则要求 fix/fmt 后不重复测试，本次遵守该顺序。root 将对补丁逐段审阅后整合。

执行前与格式后源码副本均以 `.rs.txt` 保存，内容字节不变。原 ZIP 与 manifest 保留原样。

## 同一个二进制的跨平台条件

实际运行的是未 strip 的 debug 二进制，16,461,792 bytes，SHA256 `3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399`。`file`、`readelf` 和 `ldd` 原输出均已保存。

该文件是 ELF64 x86_64，解释器为 `/lib64/ld-linux-x86-64.so.2`；动态依赖为 `libgcc_s.so.1`、`libc.so.6` 和 `ld-linux-x86-64.so.2`。实际引用的最高 glibc 符号版本为 `GLIBC_2.34`，并不要求与 ROG 主机的 glibc 2.43 完全相同。目标 Colab 仍须检查架构、解释器、库和所需符号；本文件的 ROG 成功本身不能算成 Colab 执行成功。

后续运输评估使用无损压缩，不 strip、不重新链接原二进制。云端阶段另留原始资源身份与实际结果，不修改这次 ROG 记录。

## 可复核文件

原 ZIP 为 80,849 bytes，SHA256 `bf5f48249a4d51d9ab9ce141c0c338b7cbb54dcda8e7f28e50946db357754063`；manifest 为 17,298 bytes，SHA256 `562a2339e0cda465859b7098dd053a04476630dd24ffa1005b49266ffe502abc`。全部 51 个成员的名称、bytes 和 SHA256 已独立检查，空 stdout/stderr 也保留并参与核对。

`attempt1/extracted/conformance-results/` 保存三组原 stdout/stderr 和完整 `results.json`；`attempt1/extracted/` 另存各阶段原日志、计时、工具链、源码绑定与 ABI 输出。`attempt1/ARTIFACT_VERIFICATION.json` 记录归档回收检查，`VALIDATION.json` 汇总本次实际结果。
