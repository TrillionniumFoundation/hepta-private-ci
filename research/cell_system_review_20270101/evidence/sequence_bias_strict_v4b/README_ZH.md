# Sequence bias：新三输入 HIA ABI 的严格数值资格

日期：2027-01-01。**新增的 `bias_q(bias, delta, quotient)` 三输入 ABI 已在原严格要求下取得 `core_admission`、`encoding_check`、`lowering_refinement` 三项实际通过，并完成原生执行及完整独立读回。原双输入接口的 shift/division 独立降低证明仍未通过。** 两个接口的资格不能互换。

本次结果是一个数值原语的限定资格。当前 baseline 与 candidate 是同一份 Core、object 和 ELF，正式结果为 `unchanged`、`adopted=false`。本报告不把它计为性能提升、生产采用、任务收益或 RSI 改进；本次 V4b 尚未接入生产 materializer/owner。

## 1. 实际完成范围

| 路线 | 实际结果 | 可计入的资格 |
|---|---|---|
| 原 V1：两个输入，取幅度后右移 8 位 | Core/encoding 已通过；独立 lowering 拒绝 `int.shr.checked`；严格 evaluate 拒绝 | 原失败保留；以前单独完成的 421 例数值执行不是本次新增严格资格 |
| V2：两个输入，改用 unsigned 除以 256 | 新 Core/ELF 实际生成；Core/encoding 通过；lowering 拒绝 `int.div.checked`；严格 evaluate 拒绝 | 精确数学等价不等于当前 checker 已支持；严格 workload 调用为 0 |
| V3：固定二进制阶梯 | 具体构造 216 ops，超过原 64；421 对整数模型零差异 | 可行性研究；没有创建新 context、请求 emit 或申请正式 refinement；未证明所有预算内表达均不可能 |
| 初始 V4：三输入、长导出名 | source intake 完成；完整 workload 67,159 字符，超过公布的 inline 65,536 字符上限，工具报合同不匹配 | 保留原拒绝；没有更改 intake policy、删例或移除 expected |
| V4b：同一三输入合同，专用导出名缩短为 `bias_q` | 源 1,906 B、34 ops、一函数一块；全部严格 claim 通过；485 例完整执行、逐值核验通过 | 本次新增受检 ABI 的限定资格 |

V4→V4b 仅改专用导出名。485 组参数与期望值逐项保持一致；workload 从 67,159 B 降为 58,914 B。Core、ELF、context 和证明均使用新的独立身份。

原 objective 的 220 个字节保持不变，SHA-256 为 `c479aeba224c0ab2d72fe38aba08fb854312177a8cfc407fb96c954cf6770823`：

```json
{"schema":"hepta.hia.agent.objective.v1","metric":"artifact_bytes","required_claims":["core_admission","encoding_check","lowering_refinement"],"allow_unchanged":true,"min_improvement_ratio":0,"require_net_benefit":false}
```

其中允许 `unchanged`、不要求净收益是原合同的既有设置，本次没有降低它的三项证明要求。

## 2. 数值合同与全输入推导

设 `U=2^64`、`L=2^27`。前两个 u64 字分别解释为补码 i64 的 Q24 bias `B` 与 Q32 delta `D`。原有效更新条件是：

\[
|B|\le L,\quad D\ne0,\quad D\equiv0\pmod{256},\quad |B+D/256|\le L.
\]

接受时返回 `B+D/256+L`，范围为 `[0,2L]`；其他输入返回 `u64::MAX`。这个值是正常返回的拒绝哨兵，不是有效更新，也不是 native trap。

新增第三个输入 `q` 不受信任。HIA 同时要求：

\[
q\le2L,\qquad (256q)\bmod U=|D|.
\]

第一个条件保证 `256q≤2^36<U`，因此第二个条件就是普通整数的精确相等，不存在模乘法别名。仅凭低 64 位乘积相等不能排除 `q+2^56`；两个检查都必须保留。接受时按 `D` 的符号使用 `q`，正好得到精确的 `D/256`。合法 `B` 与受限 `q` 使中间和处于 `[-3L,3L]`，不会因补码回绕产生伪接受。

宿主为原 421 对输入准备 `q=floor(abs(signed_i64(raw_delta))/256)`，包括 `i64::MIN`。这个准备规则的正确性不被当作信任前提：错误商仍由 HIA 自身拒绝。独立 oracle 使用 Python 无界整数和普通乘法，未复制被验证实现的模乘法路径。

完整推导、实际 opcode/type 集合、V3 计数与原双输入 compiler 扩展要求见 `PROOF_AND_SCOPE_ZH.md`。

## 3. 全部数值观测

| 输入组 | 唯一输入 | 有效更新 | 拒绝哨兵 |
|---|---:|---:|---:|
| 原 421 对输入，加宿主准备的商 | 421 | 16 | 405 |
| 错误商负例 | 64 | 0 | 64 |
| 总计 | **485** | **16** | **469** |

64 条负例来自 16 个原有效输入，每个分别使用 `q−1`、`q+1`、`q+2^56`、`u64::MAX`。每类恰好 16 条。它们是同一数值合同的边界覆盖，不是新增独立环境任务或学习样本。

baseline 与 candidate 各记录 485 次原生调用、485 次 VM 执行，预热为 0、重复为 1。独立核验对 **970 次原生调用和 970 次 VM 执行的 1,940 个数值**逐项比较，并核对每一行的原参数、返回状态、Core/ELF 身份和重复报告条目。全部一致。每个原生侧分别有 16 次有效更新、469 次哨兵返回；不能把 485 次正常返回写成 485 次有效更新。

`INDEPENDENT_VALUE_ROWS.json` 保存全部 485 行的十进制参数、期望值与四路实际值，避免查看器把大于 `2^53` 的数字按 JavaScript Number 处理。原 workload 的 JSON 文本从 intake 到读回均保持原字节。

原生的两个实际子进程均报告退出码 0、完整执行和终止确认。最终 evaluation 的原任务状态也读回为成功、退出码 0、输出完整且未截断，没有自动重试。没有为收集结果重新运行 native evaluate。

完整 measurements 为 **30 页、1,915,002 B**，SHA-256：

`5e96d05729e6649208634b33f7d94c293ae7742a368e0b38bd87a2b4f7489f1b`

独立审计同时检查逐页 cursor、artifact 引用、原后台任务的输出偏移/完整字节，以及整份 artifact 摘要。重复列出的 native/reference 报告不被再次计作新调用。

## 4. 正式证明的对象和范围

实际 validation profile 是 `hia-validation-v1`，摘要为 `df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b`；实际服务域是 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`。原 64-op、16-block、单函数限制保持不变。

独立 checker 的五项原始 SMT 查询全部回读并校验摘要：

| 义务 | 实际结果 |
|---|---|
| 调用条件非空 | `sat` |
| 机器内存访问在模型界内 | `unsat` |
| SysV 栈对齐和保存状态 | `unsat` |
| 所有输入到达终态模型结果 | `unsat` |
| Core 到最终机器码的返回/abort/调用者字节一致 | `unsat` |

实际 Z3 为 4.15.4。其 binding SHA 为 `47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61`，library SHA 为 `56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3`。`LOWERING_MODEL_PROOF.json` 保留原始 assumptions、unproved obligations、checker source 身份及五项 solver 结果；五个 `query_*.smt2` 是精确原件。

`encoding_check` 使用同一实现重发射对比；独立 `lowering_refinement` 则使用识别出的 Core/x86/ELF 模型与 Z3，没有以 producer 重发射充当独立 refinement。它仍依赖该 Python checker、模型、solver、真实调用者的 SysV/栈条件及 loader 假设。没有给出 Python checker 的内核级 soundness 证明、完整硬件 ISA 证明、并发/信号/侧信道性质或执行授权。

数值 measurements 自己的 `universal_equivalence_or_native_refinement_proved` 仍为 false，这是有限执行记录的范围。正式 lowering 资格来自另外绑定的原始证明回执，不能把有限样本通过改写成 SMT 证明。

### 关键字节身份

| 对象 | 大小 | SHA-256 |
|---|---:|---|
| V4b source | 1,906 B | `f2143f63cbdf09a75a0f2cb0f4c0b7e724d16a8f0918ed123a98a112cdb530ec` |
| V4b workload | 58,914 B | `9f40891da1335239f66880ca4ee4f22106bb504b4de46ccb9ba12f461aecd329` |
| Core | 4,006 B | `509927ca3ab9c0141589d8ef7537fed70c8bdc94bc93139b62eb21ee76ecd1e9` |
| object | 1,976 B | `b480db9609c8c3ea4a720e49255f4f119644558121878701615a9bd2a5bee325` |
| 最终 ELF | 13,712 B | `e51807e4f690df7c89e4c6db81c4577283b99b41c713c3f9a64ed1e2cd79298a` |
| 独立 lowering evidence | 31,627 B | `3baef468ed6d076f9f814caf4f732746670ed6140f9ad8e7fcaf85bb871d7465` |
| evaluation receipt | 2,233 B | `0581fa3d87b7386ad60eb796b050da9db95ceca30d37f19713914926fab72d37` |

context 是 `ctx-61d1e04523c14e5197b3ce88a3ab6686`，摘要 `a364502479b5c1920b416b8888b3b2e7c0354ec7df95be8a8c38b262e8f08782`。其 manifest、原 source import 请求、实际 build、三项 verification 与 evaluate 的身份均经交叉核对。

## 5. 成本账本的完整性与边界

完整 cost ledger 为 **30 页、1,932,673 B**，SHA-256：

`4ed04d9c99d9a727349732dab39a4cac8c00e8eb363ceed6a7fbaad5a893314e`

快照包含 8,710 条保留记录：4 条明确标注当前 context，8,706 条没有 `context_id`，0 条具名列出其他 context。记录序号跨度中有 2,230 个缺口；本报告仅核验这份保留前缀，不据此宣称获得了完整全局运行时历史。其状态统计为 8,697 completed、13 rejected，不能全算作本次任务的成功或失败。

| 被观察的成本 | 精确纳秒 | 归属和包含关系 |
|---|---:|---|
| 本 context 在 evaluation 之前的四次 HIA 操作 | 8,490,304,095 | import、Core verify、emit、native verify；逐项和与账本一致 |
| 按原 request ID 精确辨认的 source/workload/context 准备 | 2,227,510,175 | 原账本中这些三条的 context_id 为空；这里只辨认明确匹配的三条 |
| evaluation 到报告生成 | 5,857,780,070 | 包含参考执行与原生子进程等开销 |
| 两个原生子进程 wall time | 522,452,818 | 已包含在 evaluation 中 |
| 970 次被测 native 调用时间之和 | 1,926,546 | 包含 ctypes FFI 开销，已包含在原生子进程时间中 |

这些是嵌套成本，不能重复相加。两个相同 ELF 的 artifact_bytes 都为 13,712，改进比例为 0。调用时间既没有被用来主张加速，也没有用作学习收益。

独立 desktop 辅助准备批次的观测是 71,406,781 ns，包含 V3/V4 构造、oracle 和文件 I/O；短导出名转换的子进程是 52,329,307 ns，其中内部校验和文件 I/O 为 5,208,125 ns。本地准备 manifest 的 3,166,467 ns 是另一独立观测，未被改写为 desktop 值；两者 source/workload 身份完全相同。它们都不是纯商转换的单次成本，也没有执行 native kernel。

账本明确保留 `external_costs_complete=false`、`full_search_cost_complete=false`、`net_optimization_benefit_proved=false`。discovery/model wall time、model tokens 和 adoption 成本的未知值仍是 null；后续读回成本也不完全包含在该快照中。完整保存了账本字节，不等于所有端到端成本都已测量。

## 6. 失败和修正均保留

`FAILURE_AND_BOUNDARY_INDEX.json` 索引旧 shift 拒绝、V2 division 拒绝、V3 具体超限、初始 V4 intake 拒绝及本次成功资格。

measurements 第 10 页的 stdout offset 65,536 曾出现 `UNAVAILABLE`，随后从同一个已成功结束的原任务、同一个偏移补齐；没有重新运行数值任务。cost ledger 第 23 页实际直接返回 `completed`，没有返回后台 job。首次本地审计错误地要求每页都有 worker report，因而退出 1；修正后的审计分别核对“后台任务输出”与“同步完成响应”的原件，第二次退出 0。原初始脚本、失败回执和最终脚本均保留，未补造 job，也未更改正式 profile 或 solver。

其他局部状态读取命名错误、只读检查错误也保留在私有原件中。成本统计最初使用了容易被误解为全局历史的字段名，最终已改为保留前缀统计；原先文件保留，算术数值未变。

## 7. 交付和复核

公开目录保留 source、原样 workload、逐值结果、Core、验证回执、原始 lowering 模型证明及 SMT 查询。完整 tool 请求/响应、输出字节、完整 measurements/ledger、native ELF/object、安装 manifest、源观察以及原 V1 的完整 270 成员旧档案保留在私有归档中。

公开 build receipt 只在六个明确路径字段中替换安装根和 worker-state 根，并重新格式化 JSON；其余值保持原样。`PUBLIC_COPY_MAP.json` 列出每份原件与公开副本的摘要和变换。精确私有路径映射随私有归档保存。公开的脱敏 build receipt 不能冒充原 build receipt 的字节摘要。

在完整原件归档的根目录可离线运行：

```sh
python3 check_complete_evidence.py
python3 check_cost_scope.py
```

这两步只读取原件并生成独立核验报告，不重新调用 HIA、solver 或 native kernel。最终完整归档有逐成员摘要清单和外部归档摘要，父任务负责持久化与发布。

下一步的最小生产接入需要单独检查固定主线的 `hia-native` 构建、FFI、feature/dependency、runtime source identity 与 owner/consumer 门禁。不能把这里受检 `.so` 的资格直接转写为另一个 archive、Rust 最终可执行文件或实际 production materializer 已通过。
