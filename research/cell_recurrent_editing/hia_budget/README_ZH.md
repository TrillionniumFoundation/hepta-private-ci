# 精确编辑最小范数预算的 HIA 原生比较内核

本包实现并实际验证 `compare_rational_budget(a,b,c,d)`：比较已经由精确求解器验证的最小编辑范数平方 `a/b` 与平方预算 `c/d`。它是 HIA 原生迁移的一段可复核结果，不包含矩阵求解、模型修改、自动采用或 RSI 完成声明。

## 已完成的结果

实际 live HIA 已完成源数据保留、冻结 context、整程序 admission、直接共享 ELF 生成、实际 retained object/final ELF 的独立细化验证及有限工作负载执行。程序为一个函数、四个 `u64` 入参、一个 `u64` 返回值、5 个无环基本块、20 条操作。它不含循环、借用参数、外部导出清单或模型状态。

主要记录见 `HIA_EVIDENCE_SUMMARY.json`、`evidence/core_verification_response.json`、`evidence/native_verification_response.json` 和 `evidence/evaluation_receipt.json`。其中 Core admission、encoding check、实际 ELF lowering refinement 均为 `proved`，但三项声明的范围不同。

| 对象 | SHA-256 |
| --- | --- |
| 原始 Core JSON | `82f4aeb5fdd2e89af572245c98c8d006e762ee86bff4dfe74ffd189d9e29aedc` |
| 规范 Core | `a994f32c2c5f3920ab3d888bc1ccd865c52db71821c9256c8cb6415dc60a3e40` |
| 实际 ELF object | `1dff1df2e0a1891b42fc0a4f24e716e70321f1d2c262e543ca4760a6df5f30f1` |
| 实际 shared ELF | `f531eb2b78ac1ceb032657bf8a57f634851fe616ea8ae27c25d2470d84c91d2a` |
| 冻结的 compact 工作负载 | `25a608d568f136f577c19297c6e6568de9620532c114abde56699ce3e1807887` |

`evidence/program.so`、`evidence/candidate.o`、`evidence/canonical_core.json` 和五个 `evidence/queries/*.smt2` 均从 live HIA 的不可变 artifact 取回，实际字节与服务回执中的摘要逐一一致。原生文件仅作为这次实验的证据产物；本任务没有采用它或替换任何服务。

## 精确数学契约及无溢出论证

所有输入首先是 `u64`。结果按以下顺序解释，顺序属于契约：

| 返回值 | 含义 |
| --- | --- |
| `2` | `b == 0` 或 `d == 0`；优先于范围判断 |
| `3` | 分母非零，但 `a,b,c,d` 中任一项大于 `2^32−1`；超出本次因子配置 |
| `1` | 分母非零且全部因子在配置内，`a/b <= c/d` |
| `0` | 分母非零且全部因子在配置内，`a/b > c/d` |

进入乘法基本块以前，程序已经检查 `b,d > 0`，且四个因子均不超过 `M = 2^32−1`。因此两个乘积均满足

\[
0\le ad,cb\le M^2=2^{64}-2^{33}+1<2^{64}.
\]

该分支内的 `int.mul.wrap` 因而与普通非负整数乘法完全一致，没有实际回绕。因为分母为正，`a/b <= c/d` 与 `ad <= cb` 等价。其他分支不执行乘法，直接返回已定义状态。这个论证覆盖完整 `u64` 输入域的分类行为；它不是另外生成的 Lean 或硬件 ISA 形式化证明。

`3` 不等于预算超限，更不等于数学上不可行。例如精确可行编辑的最小范数平方 `1/4294967296` 小于预算 `1`，但其分母超出本配置，正确返回 `3`。该实例已在真实求解器到原生 ELF 的桥接中执行。

## 原生细化证明的范围

实际选中的 Agent profile 为 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`，独立消费者为 `hepta.hia_safe_core.validate_safe_core_artifact`。它读取本次保留的 Core、object 与最终 shared ELF，通过独立 Core/x86/ELF 模型检查实际字节。细化步骤不重新生成作为证明输入的 object 或 ELF。单独的 encoding check 则有同实现重生成的假设，不能替代独立细化。

| 保留的 SMT 义务 | 结果 |
| --- | --- |
| 调用者契约非空 | `sat` |
| 存在越界机器内存访问 | `unsat` |
| 存在 SysV 栈对齐或保存状态违规 | `unsat` |
| 存在不能到达模型终态的允许输入 | `unsat` |
| Core 与最终 ELF 的返回/abort/调用者字节存在分歧 | `unsat` |

本次验证记录 177 条解码指令、3 条 Core 终态路径、4 条机器终态路径、189 个符号机器步骤、最多 424 字节观测栈占用，验证总耗时约 6.12 秒。实际 shared ELF 为 13,728 字节、生成机器文本为 1,089 字节。完整数字、检查器及 Z3 4.15.4 的身份、限制和每条查询摘要保存在证据摘要中。

这些是独立模型内的全输入细化结果。它们依赖所标识的 Python 检查器、Z3、SysV 调用约定、可用栈以及实际加载器映射检查过的字节等假设；并未由证明内核确认完整 CPU ISA、Python 检查器可靠性或整个 HIA 语言的可靠性。现场编译前端仍是 hosted，直接代码生成不使用 LLVM、外部汇编器或隐式优化器，共享库链接使用 GNU ld 2.42。这里没有整个 worker 自举完成的结论。

## 512 个唯一输入的有限执行

工作负载由 `author_inputs.py` 冻结，参考值使用 Python 任意精度整数和 `fractions.Fraction`，不经过浮点数。保留了完整 `u64` 上界，包括大于 JavaScript 精确整数范围的十进制整数。

| 输入组 | 数量 |
| --- | ---: |
| `[0,3]^4` 全枚举 | 256 |
| 单个因子边界 | 20 |
| 零分母优先级 | 30 |
| 最大安全乘积附近 | 16 |
| 其他针对性边界 | 9 |
| 精确相等分数 | 32 |
| 完整 `u64` 配置外输入 | 24 |
| 固定种子的有效分数 | 125 |

baseline 和 candidate 是**同一个冻结 Core 和同一个 ELF**，各执行 512 次，合计 1,024 次原生调用。每次与冻结期望值相符，两个运行均有 0 个 mismatch；各运行的返回值计数为 `0:128, 1:202, 2:144, 3:38`。`evidence/native_workload_observations.json` 保留两个原始 native report 子对象以及其来源 measurement artifact 身份，逐项对应 `workload.compact.json` 的输入顺序。

评价的优化指标冻结为 `artifact_bytes`；baseline 与 candidate 均为 13,728 字节，结果正确记录为 `unchanged`、改进比例 0。原始调用时间包含 ctypes FFI 开销，两次运行的时间差没有被当作优化收益。外部模型/发现成本未完整计量，净优化收益没有被证明。有限执行支持这些具体样例的实现互操作性；它不是全输入细化证明的来源。

一次原始缩进 JSON 工作负载的保留请求被明确拒绝，因为 live UTF-8 artifact 契约上限为 65,536 字符。随后保留的 compact JSON 为 63,525 字节，512 个输入及完整整数值均保持不变。已保留这次拒绝的私有过程记录；没有把未知执行换 key 重跑。

## 与精确编辑求解器的接口

本包核对并调用的 `exact_edit.py` 摘要为 `40c350e6ad48f01de8a2ce3e9b65cbaea065c2ccebc91c82c39c25d3b3209cea`。其 `minimum_norm_squared` 使用 `str(Fraction)`；约束不可行时为 `None`。`fraction_protocol.py` 规定：

1. 调用者先验证精确求解结果和它对当前冻结线性系统的适用性。schema 标签不是证书。
2. 仅接受整数、有理数字符串或 `Fraction`，拒绝 `bool`、浮点数和负平方预算。
3. 使用 `Fraction` 精确约分，再拆出非负分子和正分母；不做浮点中转。
4. 以四个十进制字符串传递整数边界，防止 JSON/JavaScript 客户端丢失 `u64` 精度。
5. 任一整数超过 `u64` 时明确不派发；不截断、不回绕、不夹紧。
6. 可装入 `u64` 但超过本 `u32` 因子配置的输入可派发，返回 `3`，不扩大为不可行结论。

`check_solver_bridge.py` 使用真实精确求解器和上述同一 ELF，最终保存的一次运行包含 10 个场景，其中 7 次原生调用和 3 个明确不派发结果。等值预算、预算超限、零编辑、可精确约分的大字符串、因子配置外结果、超过 `u64`、约束不可行均有对应记录。另检查了 `bool`、浮点值和负值在调用前被拒绝。具体输入、求解器输出和原生返回值保存在 `evidence/solver_bridge_result.json`。

接口只返回 `comparison_scope=verified_exact_minimum_squared_norm_against_budget` 和对应的 `minimum_feasible`，从不据此设置 `candidate_passed` 或采用模型。最小范数解预算可行，并不表示量化后的候选也通过：对实际存储的旧/新权重还必须执行 `verify_stored_edit`，检查有效编辑的保护残差、目标残差和实际平方范数。最终存储编辑的范数可能大于数学最小值。HCSN 浮点执行、完整未来保护集合及任务收益同样不由该内核建立。

## 重现和发布

重新生成冻结输入：

```bash
python3 author_inputs.py
```

在支持本 ELF 的 Linux x86-64 环境中，显式指定已核对的精确求解器，可以重现桥接。脚本先核对 ELF 摘要，并使用有界 CPU/地址空间资源；不会安装或采用任何产物：

```bash
python3 check_solver_bridge.py --solver /path/to/protected_edit/exact_edit.py --output bridge_reproduction.json
```

live HIA 调用的精确 profile 身份、源/候选/context/证明/评价 artifact 引用见 `HIA_EVIDENCE_SUMMARY.json`。验证 Core 与 ELF 时应重新检查实际字节及适用配置，不能把序列化 JSON 回执当成执行授权。查询原文已保留，回放 Z3 查询也不能单独重新建立这些查询与任意替换 ELF 的绑定。

发布只使用 `PUBLICATION_MANIFEST.json` 中列出的文件；`private/` 中的主机路径、完整工具请求和全局 worker 成本历史不进入仓库。当前这一步关闭的是“一个有明确数值边界的 HIA 原生预算比较内核尚未落地并实际验证”的小阻塞项。完整矩阵最小范数求解器的 HIA 化、任意精度/更大整数配置、存储候选检查、七类细胞闭环和递归改进收益仍是各自独立的工作。
