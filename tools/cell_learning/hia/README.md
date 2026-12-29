# 有界 HIA Q24 affine raw-row adapter

此目录实现一个明确已知的两输入、一输出变换：

`z = 1.5*x - 0.25*y + 0.125`，其中 Q = 2^24。

source 的精确整数点积先朝零截断，再检查输出 Q24 整数是否在 [-8Q, 8Q]。它对应固定 Python `transform_rows_q24` adapter 的逐行操作；它不传输 Q96/Q72 统计矩，也不执行 ridge 更新、表示学习或大模型训练。

## 实现与 ABI

`affine_row.core.json` 是 HIA Core v8。实际使用已发现的 scalar target / backend / lowering profiles，包含 20 个操作。安装版本、schema、opcode 和 target 文档保存在 `research/cell_federation/hia_transport/discovery/`。

| 项目 | 精确值 |
| --- | --- |
| Q | 16777216 |
| L = 8Q | 134217728 |
| 合法 unsigned wire | 0 到 268435456 |
| C0 = 3Q/2 | 25165824 |
| C1 = Q/4 | 4194304 |
| bias = Q/8 | 2097152 |
| OFFSET = (C0-C1)L - Q²/8 | 2779565395017728 |

ABI 为 `affine_row(u64 ux, u64 uy) -> u64`，其中 ux=x+L、uy=y+L、返回值=q+L。输入必须先通过两个 checked subtraction guards；输出在截断之后再经 checked guard。即使 guard 的返回值不被使用，其 trap 效果也必须保留。

有效输入下，P=C0*ux 位于 [0,24Q²]，N=C1*uy+OFFSET 位于 [79Q²/8,111Q²/8]，均可由 u64 精确承载。P-N 恰好是 affine Q48 分子。比较 P 与 N 后选择正确的非负差值；另一条 wrapping subtraction 的结果不会成为 magnitude。对 magnitude 右移 24 位，再恢复符号，因此负数也朝零截断。若 magnitude 的截断值大于 L，输出 guard trap；否则返回的 offset 编码处于 [0,2L]。

这段推导针对所列 Core 操作语义。它不是 Core 到 ELF 的独立语义 refinement 证明。

## 实际原生证据

原始 `workload.json` 冻结为 62 cases，覆盖合法角点、正负截断边界、输出范围边界、非法输入和固定随机行。baseline 与 candidate 使用同一 immutable ELF；两臂各 46 返回、16 trap。目标是 `artifact_bytes`，结果为 `unchanged`，不构成速度或净收益实验。

追加 `cancellation_workload.v3.json` 使用独立 context 和 job，包含三项用途不同的案例：正 case 0 是输入 guard 的隔离案例，负 case 1 是非法 u64 wire 编码拒绝案例，case 2 是有效控制。两臂各 1 返回、2 trap。追加测试没有替换或重跑原 62 cases。

正 case 0 的 wire 输入为 `[268435457, 939524102]`。按当前 Core 的精确整数算术核查，假设仅移除两个输入 guards，其余 checked 乘法、加法和输出范围检查均不会失败，朝零截断结果为 Q/8；因此该案例可区分输入 guard 集合是否被整体删除。由于两个输入均越界且 x guard 先执行，它不独立隔离 y guard。

负 case 1 的负 signed offset 被模 2^64 编码为 `[18446744073709551615, 18446744073038462970]`。即使删去两个输入 guards，现有的 `int.mul.checked(c0, ux)` 仍会首先溢出 trap；它不能据此隔离输入 guard。原 `recovery_v3/ORACLE_RECHECK.json` 中 `output_without_input_guards_q24` 表示未编码、无限精度 signed 参考 dot 的 Q24 截断值，**不表示当前 u64 Core 删除 guards 后的输出**。该旧字段和全部原始 source/workload/measurement/validation 字节均保持不变，精确乘积及范围核查写入 `research/cell_federation/hia_transport/CANCELLATION_INTERPRETATION_V2.json`。

**没有执行任何删 guard 的 native 版本。** 上述删除 guards 的路径判断是 Core 算术层面的核查；真实 native 证据仍是原有带 guards 的两个独立执行。

两次使用的 ELF 字节 SHA256 相同：

`61d21120d92fc43df6ad678ee4b3b1e2b960e6b67a7c24da1955472d7f60376b`

ELF 为 13720 bytes，object 为 1496 bytes，machine text 为 719 bytes。实际执行 host 为 HIA 的 `x230`，build host profile 为 Linux x86_64 / LP64 / SysV AMD64。Mac 仅用于数据恢复与 Python 复核，未在 Mac 运行该 ELF。

完整记录在 `research/cell_federation/hia_transport/`；追加记录位于其 `cancellation_v3/`。原 Core、两个 workloads、两个 context、两个原 evaluation job、build receipts、verification receipts、measurements、完整 cost ledgers、ELF 与 object 都有独立身份。原始输入中的 `18446744073709551615` 保留原始 UTF-8 数字文本；原 62 cases 的 index 42、44，以及追加 case 1 均实际 trap。恢复流程没有把这些 workload 或 measurement 数字经 JavaScript Number 重编码。

## 验证边界

`core_admission` 为 proved，`encoding_check` 为 proved（complete native rederivation）。额外请求的 `lowering_refinement` 为 unsupported：

`E_HIA_SAFE_CORE: operation lies outside Safe Core: int.mul.checked`

该失败及原 proof assumptions / evidence 完整保留。有限原生返回与 trap 对照通过，不把它升级成所有输入上的 Core 到 ELF refinement、完整 HIA 语言安全、native Q96 统计运输或训练证明。未调用 adopt，未修改 runtime slot。model/discovery 外部成本仍按 service ledger 保留未知值；没有据此声称净收益。

## 恢复、失败记录和复现

临时 Linux 工作区丢失后，原 source/workload 的精确 UTF-8 与 HIA immutable artifact 哈希一致，其他原始 artifacts 从服务取回。原 `generate_inputs.py` 源文件未被恢复；`generate_inputs_recovery_v3.py` 是明确的新恢复版本。它重新生成同字节 Core，并调用 SHA256 固定的 `transport.py`，对原 62 rows 与追加 3 rows 复核。

恢复生成器 v2 曾误用 `warmup` 字段，独立追加 context 在 admission 阶段因缺少 `warmup_iterations` 被拒绝。该 v2 source、workload、请求与拒绝回执保存在 `failed_attempts/` 和 `recovery_v2/`；它未产生 candidate 或 native evaluation。v3 按已读取的 schema 修正。最初 Mac 相对 executable 请求被拒绝的记录也保留。

在包含已固定 `tools/cell_learning/transport.py` 且安装 NumPy 的仓库中：

```sh
python3 -B -E tools/cell_learning/hia/generate_inputs_recovery_v3.py
python3 -B -E tools/cell_learning/hia/verify_native_evidence.py
```

第二条命令验证现有原生记录、所有精确 SHA256 绑定、逐行返回/trap、两个 u64 MAX 原文位置及 gzip roundtrip；不重新执行 native job。其输出为 `NATIVE_VALIDATION.json`。

## 无损归档与仓库大小门

仓库新增 blob 上限为 512000 bytes。两个完整 cost ledgers 在交付树中以 `.json.gz` 提供，gzip mtime=0。Mac recovery 原件保留未压缩版本。`ARCHIVE_MANIFEST.json` 分别记录未压缩 bytes/SHA256、压缩 bytes/SHA256 和 roundtrip；HIA artifact SHA256 只绑定未压缩字节。验证脚本在原 JSON 不存在时自动读取同名 `.json.gz`。这保留完整原始数据，同时满足现有大小门，不修改 allowlist。

`research/cell_federation/hia_transport/DELIVERY_MANIFEST.json` 列出本交付的文件哈希，Mac recovery 顶层同时保存相同清单；该交付树只包含 `tools/cell_learning/hia/` 与 `research/cell_federation/hia_transport/`，没有缓存或超限 raw JSON。
