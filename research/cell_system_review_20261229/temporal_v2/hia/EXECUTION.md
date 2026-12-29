# Stage D：完整 V2 limb Core 的实际 admission、构建与执行 gate

日期：2026-12-29。本目录为独立 Stage D 证据；本次只写 `temporal_v2/hia/`，没有修改已冻结的 `HIA_LOWERING.md`、Rust、安装、权限或 profile。状态：**候选已通过 admission，shared ELF 已构建，evaluation 在 verification 阶段被拒；512 条向量已准备，0 条 native workload case 已执行。** 被拒路径已停止，没有降 claim、替代执行或 adopt/slot 操作。

## 1. 可直接引用的结果

| 阶段／claim | 实际结果 | 精确边界与证据 |
|---|---|---|
| 完整候选 | `core_admitted=true` | 一函数、7 基本块、421 条静态 Core 指令，包含完整 102 轮恢复除法；不是最小乘加 helper。[候选返回](receipts/06_candidate.job.response.json) |
| `core_admission` | `proved` | `hepta.hia_program.verify_program` 对实际 canonical Core 的 admission predicate；不是整个语言的安全定理。[Core verify](receipts/07_verify_core.job.response.json) |
| `behavior_equivalence` | `proved`，方法 `canonical_core_identity` | **仅为自反性：base 与 candidate 的 canonical Core 字节相同。不是 Rust/i128/oracle 等价证明，也没有运行 golden。** 同上。 |
| shared emit | `completed` | `hia-direct`；`llvm_codegen_used=false`，`external_assembler_used=false`，`linker_used=true`，`native_execution_observed=false`。[emit 返回](receipts/08_emit.job.response.json) |
| `encoding_check` | `proved` | `complete_native_rederivation`：同一安装实现重新派生对象与链接映像并核对实际字节；共同实现缺陷仍可能保留。[native verify](receipts/09_verify_native.job.p0.response.json) |
| `lowering_refinement` | `unsupported` | 当前 Agent machine-validation 只接纳 scalar entry，本例是 borrowed-byte entry。独立 Core→machine 语义证明未取得。[精确 evidence](receipts/09_lowering_evidence.read.job.response.json) |
| 首批 128 例 evaluate | `rejected` | `E_HIA_CLAIM_REQUIRED`，phase=`verification`，缺少 exact proved `lowering_refinement`。[原始拒绝](receipts/10_evaluate.job.response.json) |

真实拒绝中的关键字段原样为：

```json
{
  "status": "rejected",
  "error": {
    "code": "E_HIA_CLAIM_REQUIRED",
    "phase": "verification",
    "message": "missing exact proved acceptance claim: lowering_refinement",
    "details_artifact": null,
    "retry_action": "correct_input"
  }
}
```

`correct_input` 不授予删去 required claim 的权利。冻结的 [objective.json](objective.json) 从创建 context 到 evaluate 一直要求 `core_admission`、`behavior_equivalence`、`encoding_check`、`lowering_refinement` 四项。当前没有满足最后一项的 receipt，故没有继续执行其他批次。

## 2. 已实现的源码与 ABI

[generate.py](generate.py) 共 353 行，只使用 Python 标准库生成明确的 v9 Core JSON 和冻结数据；没有调用 Rust 或运行 HIA。生成源是 [candidate.core.json](candidate.core.json)。服务接受后的 [candidate.canonical.core.json](candidate.canonical.core.json) 已通过 `hia_read` 的原操作完整分页取回，本地字节 SHA-256 与服务 artifact 一致。

`temporal_v2_step_be(readbuf, mutbuf) -> u32` 的输入恰为 40 字节：signed-128 BE 状态 16 字节、signed-64 BE Q24 drive 8 字节、u64 BE tau 与 dt 各 8 字节。输出恰为 24 字节：完整 signed-128 BE 下一状态与 signed-64 BE Q24 投影。源码以 u64 承载规范化 32-bit limbs，符号单独保存；v9 中没有使用不存在的 i128/u128 类型或宽算术 opcode。

实际构造保留：

- `|X| <= 2^64`、`|drive_q24| <= 2^27`、`1 <= tau <= 86400000000`、helper 的 `1 <= dt <= u64::MAX`。
- 3-limb 状态幅值／分母；3×2 limb 乘法计算 `tau*abs(X-D)`，检查第五暂存 limb 为零及最高有效 limb 小于 64。
- 固定 102 轮恢复除法，保留完整商和余数；最后按 b 与余数的异号情况修正一单位，得到完整加权平均的 exact signed toward-zero 结果。
- Q24 投影独立输出，完整 16-byte Q61 状态仍保留；没有以投影替代权威状态。

输入／输出长度检查先于读取；域检查先于计算；最终状态范围检查先于写出。返回码为 0 成功，1 长度，2 状态，3 drive，4 tau，5 dt=0，6 内部范围不变量失败。6 是本候选的内部故障哨兵，按域内算术设计应不可达；本次没有取得 HIA 全域不可达证明。拒绝路径不写输出。

workload 声明的 borrowed wrapper 最大 extent 是 64 字节，使逻辑长度错误的 41-byte 输入、25-byte 输出也能交给函数的长度检查。逻辑合法长度仍是 40/24；该 wrapper extent 没有改变数值输入域。输入和输出由正常 borrowed snapshot runner 提供独立存储。

### 公开时钟与 helper 端点分别陈述

当前生产 [temporal_trace_v2.rs](../../../../codex-rs/hepta-neuron/src/temporal_trace_v2.rs) 的 SHA-256 为 `e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61`。`validate_frontier` 拒绝零时钟并要求递增；沿正常公开路径生成的 prior 时钟至少为 1，因此公开路径的最大 elapsed 是 `u64::MAX-1`。

本候选是单坐标算术 helper，保留更大的 `dt=u64::MAX` 合同。新增该端点的 golden 只说明 helper 数据准备覆盖它，不把它称为正常公开时钟路径可达。候选也不承担 frontier 身份、sequence、checkpoint digest、loss、持久 owner、恢复或采用的完整职责。

## 3. 冻结向量与实际执行数

完整 [workload.json](workload.json) 和 [golden.json](golden.json) 保留 **512 条记录**，这不是“512 个互不相同的数值输入”的断言，更不是通过数量。记录来源为：

| 来源 | 准备记录数 | 分批位置 |
|---|---:|---|
| 已有 Rust oracle 常量表 | 52 | part0，全部保留；没有重跑 Rust |
| `reference_vectors.json.gz` 的 3,822 行中确定性抽取 | 384 | part1..3，各 128 |
| helper `dt=u64::MAX` 的 7 状态 × 3 drive × 2 tau | 42 | part0 |
| 两种完整 toward-zero 余数修正 | 2 | part0 |
| 长度／数值域拒绝 | 13 | part0 |
| 固定种子的直接整数 oracle | 19 | part0 |
| **合计** | **512** | **4 × 128** |

golden 使用直接任意精度分子 `tau*X + dt*(drive_q24*2^37)` 和向零整除，独立于候选的差分／limb 除法结构。已有期望值在准备时与该直接公式核对；每个 workload case 冻结返回码、输入完整字节 digest、输出完整字节 digest。合法输出保留完整状态和投影；拒绝 case 的输出保留初始 `0xa5`。这些是**数据准备检查**，没有运行 Core VM 或 native workload。

live artifact profile 的 inline 上限为 65,536 字符；完整 workload 为 249,946 字节，因此生成四个正常大小的 artifact 输入批次。part0 为 62,554 字节，part1..3 各 62,637 字节。全部原始记录和批次对应的全局下标保存在 [source_manifest.json](source_manifest.json)，没有更换输入域或删 claim。

**仅 part0 被保留为服务 workload 并绑定 context／evaluate；part1..3 只在本地准备，未创建 context、未提交 evaluate。首批在 verification gate 被拒。512 prepared；0 native workload cases executed；0 native comparison passes。**

冻结的独立来源摘要：

| 来源 | SHA-256 |
|---|---|
| Rust oracle 源码 | `81c19b44083d5d54afce723af18beb3d212d42fd6bac57aa774984001f4a5ed2` |
| reference gzip | `54cccfca109128fae456d297c4a4385900f7612b64743bbf51727c618410c9c2` |
| reference 解压 JSON 字节 | `be37062b11c07e7fc130ec820e7043a79ce39a523fef6555063056e39e14834c` |

## 4. 真实 artifact 身份及取得范围

完整 `{id,sha256,uri}` 与 profile pairs 已集中保存在 [EXECUTION.json](EXECUTION.json)。下面列出核心链：

| 对象 | ID | SHA-256 |
|---|---|---|
| 输入 Core JSON | `a-c725eedc95524379a06d301fb35f227d` | `e87fd4c4ec9126178141a9ed8f46069a0c38a014d9ad6ca224f90098ed146f04` |
| admitted canonical Core | `a-23b2780dbbd64a1db75650687ebbe02a` | `931b2641ecba373c65c5d40f7d0d98d327e7ce408fd093a818d76a3930236be7` |
| context | `ctx-e0c18085cbf24dbba17c99078302063e` | `73edb526ec667a6c0ccc8480dcf840f7e8bc6aaa9781576a57ca14317767a226` |
| Core verification receipt | `a-68ac1eef8a254e3a873926de85d52ee8` | `db6b6c27d2b94700a382d3092257c6bce95090ffa0201635eb870e3cb8cbdc5a` |
| build receipt | `a-03a03a6f1f9d4c60b3cabd9abbd88790` | `3d9fdb4771f9ce708c98454a3271b4b7c6f1cee675bfba97c2c6e28b16043a99` |
| object | `a-231384e9cf9447f7901c7eebe85dc235` | `0d8da0fbe1e91bc5c54c8755cc676d0fccb58cb4f17512884649357dda100e54` |
| shared native artifact | `a-88f5440a51d24c53b6748086eb040e59` | `6a7130d4acf35689766eb87b4b68327459ba34f36acfa09b5a6a8cf50ed0a1f7` |
| native verification receipt | `a-18742d1087714f7dbf0d37fa8c0f0f10` | `a53bd974f52bf0022482670861eb1cf733a2c0fe483218e4d247c39b6becf883` |
| unsupported evidence | `a-07451f81edc54eac998f01285474015c` | `0d381d2c213fd286d7e2218857ac48ba6282534021ed10b5bf7668e84f4fd726` |

服务 catalog 为 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。默认 validation pair 一直为 `hia-validation-v1` / `df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b`，没有换成另一个 profile 绕过拒绝。

从实际 build receipt 读取到：ELF64 `ET_DYN`，native artifact 30,112 字节，machine text 17,227 字节，函数 frame 4,128 字节；动态导出为 `temporal_v2_step_be`，未解析导入为 `abort`；GNU ld 2.42 负责链接已生成对象。`c_codegen_used=false`、`rust_codegen_used=false`、`fallback_used=false`。[本地脱敏 build evidence](receipts/08_build_receipt.sanitized.json)

取得范围必须区分：**canonical Core 的实际完整字节已取回并校验；native object／ELF 本地只保留服务返回的身份、build metadata 与 encoding-check receipt，没有下载其二进制 payload，更没有直接加载或执行。** 不宣称 binary read 被拒，本轮没有额外尝试下载。build receipt 的服务原 artifact 保持原身份；本地解析副本仅将完整用户 HOME 前缀换成 `<HOME>`，因此该副本不是原 artifact 字节 digest 的载体。原始 verification unsupported 与 evaluation refusal 未改写。

## 5. 实际 jobs 与请求恢复

所有以下 job 的原 host 均为 `x230`。每个 accepted 结果均跟踪其原 job 到最终 worker response，没有用新 key 重启未知操作。请求与响应保存在 [receipts/](receipts/) 的同编号文件中。

| 编号 | 操作 | 实际 job ID | 最终状态 |
|---|---|---|---|
| 01 | source artifact | `1a2c0dd48e7-49c7-13815` | completed |
| 02 | cost-policy artifact | `1a2c0de0c33-49c7-13846` | completed |
| 03 | objective artifact | `1a2c0ddaacd-49c7-13837` | completed |
| 04 | workload part0 artifact | `1a2c0def70a-49c7-13871` | completed |
| 05 | context | `1a2c0dfcb42-49c7-13896` | completed |
| 06 | complete candidate import | `1a2c0e0c9ee-49c7-138d1` | completed; admitted |
| 07 | Core verification | `1a2c0e1cc88-49c7-13907` | completed; admission + reflexivity |
| 08 | shared emit | `1a2c0e27118-49c7-13923` | completed; not executed |
| 09 | actual-native verification | `1a2c0e3abcf-49c7-1395b` | completed; encoding proved / refinement unsupported |
| 10 | part0 evaluation | `1a2c0e5a767-49c7-139b4` | rejected: E_HIA_CLAIM_REQUIRED |

取回 canonical Core 的 read job 为 `1a2c0e2ee15-49c7-1393a`，完整 stdout 共 59,039 字节，四页均保留；build receipt read 为 `1a2c0e4f7b5-49c7-1398d`；unsupported evidence read 为 `1a2c0e652dc-49c7-139d8`。

context 没有资源 reservation。冻结预算为 4 个候选、256 MiB、native wall 15,000 ms、total wall 900,000 ms；实际只有一个源候选尝试。外部模型／发现成本标为 unknown/null、incomplete，没有填成零或声称净收益。baseline/candidate 使用同一 Core 和同一 native artifact，只为资格尝试；本次没有性能优化收益结论。

## 6. 精确拒绝与最小验证器需求

unsupported evidence 的实际 `reason` 是：

> Agent machine validation admits final shared ELF with scalar entries only

同时 `queries=[]`、`solver=null`、`validation=null`。其中 `deadline_met=false` **不能据此解释成一次 SMT 超时**：本轮返回的具体原因是 entry projection，不是求解后发现算术反例或超时。

当前真正命中的 gate 是：Agent 只准 unsigned scalar acyclic entry 与空 foreign manifest，而实际 build 绑定 `[["temporal_v2_step_be",64]]`。不能因底层 artifact profile 名含 `single-borrow` 就认为 Agent 已暴露该能力。

若要用保持原 claims 的合法流程继续，至少需要正式审查并发布能覆盖**这一确切候选**的独立验证支持：

1. **双 borrowed range 的入口与内存模型。** 支持本例 `readbuf,mutbuf -> u32`、各自 pointer/length、逻辑 40/24 字节与 wrapper extent 64；证明 read-only 输入未改、输出独占、不别名、v9 BE 全范围访问、拒绝路径无写入，并绑定实际 ELF wrapper。只删除 foreign-entry 拒绝条件不够。
2. **固定有界循环与源规模。** 处理本例 102 轮循环、SSA 回边值／资源保持、正计数器递减和终止，以及 421 条静态操作。当前 scalar profile 的无环／64-op 条件不覆盖它。7 blocks、4,128-byte frame 和 17,227-byte text 已在现有相关大小限额内，本例没有要求凭空扩大这些限额。
3. **本程序实际算术／机器操作的独立语义。** 审查 u64 checked 乘加减／移位、显式进借位、wrap 两补码编码、select 与对应 emitted x86 指令，建立 limb 范围、不溢出、完整商余数和最终舍入的联系。无需新增 i128 opcode 才能表达本程序；但现有 admission 和 encoding rederivation 不提供这一证明。
4. **精确 receipt 消费。** 由受支持的独立 checker 对这份 Core、对象、最终 ELF 与 ABI 签发 `lowering_refinement=proved`，随后正常 evaluate 才能消费同一冻结 objective 所要求的四项 claims，并与完整 golden bytes 比较。

第 1 项是本轮实际遇到的拒绝；第 2、3 项是按源码和已发布 profile 对继续支持范围的审查需求，不冒充本轮已运行出的第二、第三个错误。这些需求属于独立验证器的后续工程，本阶段没有实现或发布这些扩展。此阶段停在原 gate，没有添加白名单、扩大 profile、删除 claim、切换 direct execution 或占用 adopt slot。

## 7. 冻结与复核

交付入口为本文件和 [EXECUTION.json](EXECUTION.json)。[SHA256SUMS](SHA256SUMS) 固定本目录全部交付文件的相对路径和 SHA-256（不包含摘要清单自身）；清单自身摘要在交付消息中提供。

源码生成可在另一份保持仓库相对目录结构、且独立来源摘要相同的工作副本中，用 `python -B research/cell_system_review_20261229/temporal_v2/hia/generate.py` 重现。该命令只生成数据和 Core，不执行 Rust/HIA；不要在已冻结交付目录重写文件。正常 HIA 调用的全部实际参数已在 `receipts/*request.json` 保存；未知操作继续观察原 identity，不能把重放这些请求当作已获新的执行资格。

**最终边界：完整域 limb 源码与实际 admission／emit／encoding 证据成立；Rust/oracle 行为等价、native 有限向量执行、独立 lowering refinement 与完整 Cell HIA-01 仍未闭合。**
