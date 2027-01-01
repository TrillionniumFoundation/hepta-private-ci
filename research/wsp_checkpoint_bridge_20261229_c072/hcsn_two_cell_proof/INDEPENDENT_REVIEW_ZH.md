# 两细胞 HIA 核的独立审查

本审查读取冻结 HIA 源、Python 驱动、实际 object/ELF、构建回执、29例结果、独立 checker 的模型声明及五份 SMT query/result。只核对现有证据，没有重新编译或扩大运行数。

## 数学规格

有效范围内，两个正整数权重以及全部 rate/influence 字段先通过校验，随后比较

\[
(\rho_u+\ell_u)\omega_j\ge\omega_iL_{u,ij}+g_u\omega_j.
\]

除以严格正的 `32768*omega_j` 即为两细胞该列的要求余量。全有效域的左右整数均至多 `281472829128705`，甚至小于 `2^48`；三个 wrap 乘法没有实际溢出，两个 checked 加法也不触发溢出。非法原始 u64 输入在进入这些算术之前返回2。这个源级结论依赖 HIA 已声明的 unsigned 运算语义。

该 ABI 省略对角项，不能检查调用者是否藏入非零对角；零对角是 caller 必须证明的数学前提。两列必须同域、同模型、同时间单位、同权重和阈值。返回码2不能通过 `bool(status)` 当作准入。

尤其不能将本组件直接授予最新有限记忆 PDMP：该模型允许自身连续记忆的 `L_ii>0`，其联合状态门还包含 `G(gamma)`、记忆衰减率和严格正的连续坐标度量。这里实现的是原 d68 ready 状态合同；没有完成两者之间的保守转换或真实模型接入。

## 执行与全输入模型验证的不同层次

新核实际29次调用为6次通过、5次余量不足、18次输入无效，全部与原有理参考一致。其中21个输入可无截断适配原通用 packed ABI，每个分别放在两列，产生42次原核调用；不是42个新增唯一输入。

实际 ELF SHA为 `1c3e8175f8a560e4eafbeb22d8820124b4b1446c6b52f96dc055197db5f72ffb`，object为 `6156d4368527cb45a1e516a65613c820ee5ab1e5ce26f988ef44d8184664f792`。本审查重新计算了这些字节以及源、驱动和 machine_validation 的 SHA，并核对五个 query 的摘要与回执一致。

独立检查器消费原 object 和最终 ELF，`producer_reemission_used=false`。Z3 4.15.4 的实际结果为：调用合同非空 SAT；内存界、SysV保存/对齐、全输入到达终止模型结果、Core与最终ELF返回/abort/调用者字节差异四项均 UNSAT。最终ELF重定位和文本身份由 image_binding 绑定。五项结果没有 unknown/timeout，也没有将有限29例替代全输入符号义务。

`all_inputs_reach_a_terminal_model_outcome` 的 terminal 包括返回或 abort；它不是独立的“全部输入正常返回”SMT结论。有效域无算术溢出和域外提前返回来自前述源级论证。源规格、Core模型精化和原生执行三个证据层保持区分。

该验证信任已有 Python Core/x86/ELF模型、Core verifier、指定Z3、合规SysV caller、有效栈以及 loader/libc。receipt明确 `machine_checked_isa_refinement_proved=false`、`python_checker_soundness_proved=false`；不是完整硬件ISA、整个HIA语言或并发系统的证明。调用没有外部buffer，不能从本例扩大外部指针生命期资格。

## 留存与结论

原19文件manifest的大小和摘要均匹配；源码、结果与SMT文件字节保持原样。生成的object和ELF随独立执行工件附件保留，仓库仅存源和可复核结果；`published_manifest.json`描述实际发布子集。

未发现阻断本窄组件发布的问题。它补上两细胞无环特化在声明模型内的精确最终机器字节验证，不替代原四细胞循环核证明、有限记忆PDMP、公共MCP、checkpoint编辑、事务恢复或NDU收益验证。
