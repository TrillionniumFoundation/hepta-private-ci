# 两细胞 HCSN 单列准入器：原生执行与独立最终 ELF 模型验证

本包将一个**更窄且明确的两细胞单列接口**实现为 HIA，实际编译、执行，并用
已存在的独立 checker 验证精确保留的 Core、object 和最终 shared ELF。
32 个 operation、5 个无环 block、1 个函数、6 个 u64 参数均处于现有 profile
范围内。没有改动 Runtime Rust 分支，也没有修改或重新运行原 n≤4 的10439例
资格 corpus。原四维循环核仍没有该独立 machine refinement 资格。

本次运行者是当前 Linux x86-64 工作执行器，驱动直接调用现有 Python 编译与
独立验证 API，随后 ctypes 调用真实 ELF。没有通过已部署的 HIA MCP
context/evaluate/adopt 服务执行，也没有冒称 x230/Colab/Kaggle 回执。

## 1. 原协议与当前特化

数学规格来自 private-ci 固定提交
`d68bc6326f9a086de786db667bac02e4a5046e0a` 的
`tools/hcsn/feedback_contraction_20261229_r2/gate.py`。原通用 n≤4 HIA 组件与
其输入域在相邻 `hcsn_margin_native/PROTOCOL.md`；冻结 manifest SHA 为
`4ad7b3f2fb466389ead0e9f4f5bfe005456d228dcc7b87c64e9cda55237b0648`。

本入口固定 n=2。对待检查列 j，i=1-j，调用者传入

```text
hcsn_two_cell_column(own, other, influence, rho, lower, gamma) -> u64
own = omega[j], other = omega[i], influence = L[i,j] 的整数单位
```

矩阵的**行是接收方，列是被扰动坐标**。`rho/lower/gamma` 分别是该列恢复率、
hazard lower bound、共同要求的正余量。速率统一尺度 `S=32768`；物理量等于
整数单位/S。`own/other` 是精确正整数度量权重，并非被编辑的神经网络参数。

| 输入 | 运行时验证的范围 |
| --- | --- |
| own、other | 1..65535 |
| influence | 0..32768 |
| rho | 1..4294967295 |
| lower | 0..32768 |
| gamma | 1..4294967295 |

ABI 为 Linux x86-64 LP64 的 SysV AMD64 六个 unsigned 64-bit scalar 参数，
一个 unsigned 64-bit 返回值。无 borrowed buffer、foreign pointer 参数、
动态数组或循环。返回1为余量通过，0为余量不足，2为输入无效；调用者必须
使用 `status == 1`，不能把任何非零值当作通过。

本特化**不接收对角元素**，因此不能检查调用者遗漏了非零 `L[j,j]`。调用者
必须事先证明 hazard 不依赖自身 readiness bit，并确定对角恒为零。通用
n≤4 接口显式检查对角，而本特化只表示满足此条件的两细胞列。两列必须分别
传入 `(omega0,omega1,L10,rho0,ell0,g)` 与
`(omega1,omega0,L01,rho1,ell1,g)`，且用同一个固定模型域、权重向量和目标。

一般有理权重只能公共缩放后精确表示。rho/ell 下取整、L/要求gamma 上取整
才是保守转换；超出范围或正rho下取整为0均拒绝，不截断/饱和。浮点值、负数、
NaN和布尔值不是这个原生 unsigned ABI 的有意义数值输入。

## 2. 源级正确性与为何乘法可以 wrap

有效输入分支比较

\[
(\rho_u+\ell_u)\omega_j\geq
\omega_iL_{u,ij}+g_u\omega_j.
\]

除以正数 `S*omega_j`，恰为 HCSN 两细胞该列
`rho_j + ell_j - omega_i*L[i,j]/omega_j >= g > 0`。

先验证全部输入域，再进入算术分支。全有效域的准确界是：

- `rho_u+ell_u <= 4295000063`。
- `other*influence <= 2147450880`。
- `gamma*own <= 281470681677825`。
- 左端、右端均不超过 `281472829128705 < 2^49`。

因此三次 `int.mul.wrap` 在这个受 guard 约束的分支等于自然数乘法；两次
`int.add.checked` 不会触发溢出。使用 wrap opcode 是为了进入现有独立
checker 的闭合 operation 集合，不是容忍整数溢出。域外输入不经过这些
算术，直接返回2。任意 unsigned 六元组至多走三个 source block 后返回。

这一段是明确的**源级数学论证**，不是新增的 SMT totality 运行。下面的
独立 machine checker 核验 Core 到实际最终机器字节的 return/abort 关系；
它并不直接理解 HCSN 随机过程定理。源级数学规格、源总性论证、最终字节
refinement 和真实执行是不同层的证据。

## 3. 真实执行：29 与42如何计数

新二细胞 ELF 实际调用29次，全部与独立 `Fraction` 表达式一致：6次准入、
5次余量不足、18次非法输入。包含正阈值等号与两侧、最大值、权重比很大、
每个参数的非法边界和完整u64最大值。

其中21个测试元组可以无截断地编码到冻结通用 ABI。它们各用 j=0 和 j=1
两种列位置调用旧 n≤4 ELF，合计**42次通用 ELF 调用**，均与新入口一致。
另8个测试元组含超出通用packed字段的值，没有伪造其通用编码。这是实际
适配器对照，不能扩展为“通用循环核已全输入证明”。

因此这次是29次新核+42次已冻结核的定向对照，合计71次实际native调用；
不是29+42个互不相同的数学输入，也不是重跑旧10439或60250例。完整逐例
参数、预期值、实际返回、可适配的两个列位置均在 `qualification.json`。

## 4. 五项独立 SMT 义务与其含义

实际调用现有
`hepta.hia_safe_core.validate_safe_core_artifact(document, object_bytes, final_bytes)`。
该入口消费保留的原始 object 与最终 ELF，独立解码、检查连接与模型语义；
`producer_reemission_used=false`。不是以重新生成相同字节替代语义验证。

Profile 为
`hia.safe-core.unsigned-acyclic-single-borrow.supplied-elf.x86_64.v1`。
名称允许一个借用区间，但本次明确 `foreign_buffer_exports=[]`，没有传入
借用指针。实际结果 `status=smt_validated, ok=true, complete=true`。

| 独立义务 | 实际结果 | 解释 |
| --- | --- | --- |
| caller_contract_nonvacuous | SAT | 声明的调用者/栈约束存在可满足实例，不能靠空域通过 |
| machine_memory_access_bounds | UNSAT | 在模型和调用者约束下找不到越界机器内存访问 |
| sysv_stack_alignment_and_preservation | UNSAT | 找不到栈对齐或SysV保存状态违规 |
| all_inputs_reach_a_terminal_model_outcome | UNSAT | 找不到无终止模型结果的输入；terminal包括return或abort |
| core_to_final_image_return_abort_and_caller_bytes | UNSAT | 找不到Core与最终ELF的返回/abort/调用者字节结果分歧 |

这五项针对该精确Core、object、ELF和所有类型正确的六个u64输入，不依赖
有限29例来宣称全输入。每项原SMT query和其结果、query SHA、timeout与实际
求解时间保留在 `qualification/proof_queries/`。Validator记录耗时1.156秒；
驱动记录整个验证及落盘阶段1.294秒。两者均非模型推理加速或优化收益指标。

## 5. Checker、后端、solver与信任边界

| 对象 | 固定身份 |
| --- | --- |
| HIA direct backend implementation | `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98` |
| Independent checker `hia_safe_core.py` | `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78` |
| Independent x86 model `hia_safe_core_x64.py` | `dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9` |
| Solver | Z3 4.15.4; isolated package `z3-solver==4.15.4.0` |
| Z3 Python binding SHA | `47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61` |
| Z3 native library SHA | `56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3` |
| Linker | GNU ld 2.44, generated-object linking only |

完整checker源闭包与solver身份在machine receipt内。编译前端和checker是
hosted Python；无C/Rust/LLVM codegen或assembler fallback，没有宣称self-host。
最终ELF13728字节、machine text1406字节、函数frame464字节。

独立checker仍信任它自己的Python Core/x86/ELF模型、Core verifier、固定Z3、
调用者SysV协议、16KiB有效非wrapping栈、conforming loader/libc以及硬件。
没有完整硬件ISA的kernel-checked证明，没有Python checker健全性的机器
证明，也没有并发、信号、故障、侧信道、任意恶意caller或whole-language保证。
序列化receipt不授予执行或adopt权限。

此外，HCSN全域L/ell的来源、输入封闭域、状态和模型身份、零对角的物理意义、
hazard upper bounds、完整时序/Reset/Belief/Continuation Q/NDU以及任务收益
仍须调用者另证。本包不实现模型编辑、生产回滚或public native WSP路由。

## 6. Artifact与可复现输入

| 文件/对象 | SHA-256 |
| --- | --- |
| authored HIA source | `bb8dfa616a50cb8af4af03579d7e93109a7984d031a4d244572ae79f7a68fb30` |
| normalized Core subject | `d03d7c8f2ec805ca917c05b7992e1dc27e4d823997d63888f9f0bcf74344ac90` |
| actual retained object | `6156d4368527cb45a1e516a65613c820ee5ab1e5ce26f988ef44d8184664f792` |
| actual final ELF | `1c3e8175f8a560e4eafbeb22d8820124b4b1446c6b52f96dc055197db5f72ffb` |
| machine validation file | `79753f6df3344cdd5229ae7dddc7bacb2ebc73c132bb965c17e430bf50961ac8` |
| qualification file | `d7c862259367485a0a7340e5675076b91dc58ef03b22163c36d56603824a9088` |

文件字节和完整交付列表见 `manifest.json`。其中normalized Core subject
是checker的规范身份；pretty-printed core.json文件哈希另在manifest记录。
`proof_deps/`为隔离安装的依赖，不纳入交付包。复现时用相同pinned版本和
已有Hepta compiler checkout，保留相邻原generic artifact，再选择一个
**不存在的新输出目录**：

```sh
python -m pip install --no-deps --target /tmp/owned-hcsn-z3 z3-solver==4.15.4.0
python -B qualify.py --hepta /path/to/hepta-language \
  --proof-deps /tmp/owned-hcsn-z3 --output fresh_qualification --timeout-ms 15000
```

该命令是复现方法，本报告没有为扩大数量再次运行它。原结果保持冻结。
