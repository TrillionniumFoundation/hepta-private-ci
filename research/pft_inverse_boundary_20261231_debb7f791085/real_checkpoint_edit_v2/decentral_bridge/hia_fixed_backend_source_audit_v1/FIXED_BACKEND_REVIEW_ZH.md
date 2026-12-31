# 固定 HIA 后端的乘法与 SSA 栈访问审查

状态：仅源码审查。0 次新 HIA 验证、编译、native、Gram、模型或 forward。固定编译器为 Hepta `4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05`，未换到后续 main。六份原始文件均核 Git blob、字节数和 SHA-256；只对所述接口作语义审读，不声称完整编译器证明。

## 1. 结论

固定 Core 没有可直接使用的乘积高半部、128 位整数或带进位算术接口。底层 x86-64 编码器能产生双宽乘法，但当前 unsigned checked-mul 只将高半部用于溢出拒绝，成功时保存低半部。函数多返回值不改变乘法原语的单结果合同。

存在未用于原实际实验的合法优化入口：machine-plan v5 的显式标量寄存器分配和栈槽压缩。当前三函数均不能使用额外的 r8/r9 叶函数寄存器；可用常规集合为 rbx、r12、r13、r14、r15。这个入口值得先构造源码级计划和成本账，尚不足以断言能补上完整路径性能差距。本次未生成、验证或运行该计划。

## 2. 乘法和多结果的实际接口

`hia_opcodes.py` 第 16–22、151–161、243–253 行将整数宽度限制在 8/16/32/64 位，add/sub/mul 均为两个同类型操作数、一个同类型结果。没有 mulhi、wide-multiply、add-carry 或 u128。检查器强制结果数量和类型。

`hia_program_native.py` 第 342–359 行对 unsigned checked-mul 发出 MUL，检查 RDX 非零则 trap，成功路径仅保存 RAX。wrap-mul 只保留低 64 位。一般 53×53 位乘积可能需要 106 位，不能用单个成功的 checked u64 或单个 wrap 结果替代。

`hia_machine_x64.py` 第 327–339 行虽有 MUL/双宽 IMUL 编码帮助函数，它们没有暴露为双结果 Core 算术。第 286–304 行也没有 ADC/SBB 编码入口。不能把低层机器能力当作当前 Core/plan 的合法选择。

`hia_program.py` 第 746–770 行允许 call 与被调用函数的多个返回值匹配；native 第 427–438 行通过结果数组返回它们。这不提供读取隐式 RDX 的新原语。公开高半部需独立修改和验证编译器，不属于本次现成接口。

源码：
- [opcode 合同](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_opcodes.py#L151-L161)
- [乘法 lowering](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_program_native.py#L335-L359)
- [x64 编码](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_machine_x64.py#L286-L339)

## 3. “31 个操作”并非 31 次乘法

qskip 未改原 multiply block。31 个 Core 操作中，12 个用于读取分量：两个常量、四个 checked 地址乘法、两个 checked 地址加法、四个带边界检查的 word load。其余 19 个包括四个实际分量乘法、三个 checked 加法、五个常量、两个移位、一个 AND、一个 wrap-add、两个比较和一个 select。

32+21 位分解的四个实际分量乘法有明确 u64 界；同块还承担地址/内存检查、carry 和高字上界。不能仅凭少一次分量乘法推断全路径耗时。三乘法模算术改写可另行研究，但会增加加减操作和证明义务，固定后端不会自动融合；本次未实现它。

## 4. 默认 spill 路径与 v5 的真实限制

native 第 218–251 行默认为每个 SSA 定义保留槽；第 266–280 行的 load/store 在未映射时访问 rbp 相对地址。新值刚产生后，后续操作也通过这些函数再取操作数。原实际 build 记录 `machine_plan_sha256=null`、`implicit_profitability_optimizer_used=false`；主入口/helper/finalizer frame 分别为 4800/2208/2336 B。这些是原 raw-F64 的实际值，qskip 未编译，不能沿用为其 frame。

`hia_machine_plan.py` 第 21–39、68–137、140–192 行规定：

- 常规寄存器仅 rbx/r12/r13/r14/r15。仅整数和 bool SSA 值可映射；双字 buffer/readbuf/mutbuf 不可映射。
- 每块闭合生存期；同条操作的输入和输出相互干涉。同一寄存器上相邻区间须严格不重叠，不能假定指令先读后写而放宽。
- r8/r9 仅对精确 leaf opcode 白名单开放。它含 byte load/store，却不含 word-memory。当前 helper、finalizer、main 都含 word-memory，main 还含 call，故三者均不满足该额外资格。
- v5 只删除已通过标量生存期门的槽。资源、未分配值、edge/call/result/temporary 和 callee-save 区域保留。
- 第 245–283 行独立计算 frame witness；native 第 891–896 行核实发 frame 相等。plan 须绑定官方验证器的 canonical Core SHA，不能误用含末尾换行的源文件 SHA。

每使用一个新的 callee-saved 寄存器，该函数每次返回调用有一次保存、一次恢复，必须计入净成本。映射应覆盖多个不干涉的热值，不能只累加少掉的 SSA 栈访问。native load/store 在映射后成为寄存器 MOV；不会自动去除 MOV 或 checked 分支。

native 第 319–333 行仍经独立 staging 搬运所有跨块源/目标参数；第 427–438 行仍有调用参数/结果数组；第 454–470 行的 word-buffer pointer/extent 和边界门保留。v5 不能删除这些资源访问，也不是自动寄存器分配/盈利性搜索。

合法计划还可选短立即数、标量 CMOV、布局和对齐。这些不提供高乘积或 carry 原语。

源码：
- [SSA 槽与映射路径](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_program_native.py#L218-L333)
- [寄存器及闭块生存期](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_machine_plan.py#L20-L137)
- [v5 frame witness](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_machine_plan.py#L245-L283)

## 5. 这还没有闭合性能差距

原四轮完整路径中位数的 native/最佳 Python 为 1.5121113669 和 1.4464407487。既有样本均值下，若其余成本完全不变，要追平 Python 均值，FFI 窗口分别须减少约 61.80% 和 48.21%。这是描述性反事实，不是新测量、因果归因或优化收益预测。

qskip 仅预测 helper 动态源操作减少约 15.12%，还增加静态代码量，不能证明上述缺口闭合。FFI 窗口包括 ctypes、wrapper、准入、Core 和 finalizer，不应全称 ABI 成本。register-plan 只改变其中一部分。

下一项有源码依据的工作是同一 qskip Core 的 v5 五寄存器显式映射：独立列闭块区间/干涉门、保留辅助区证明，以及含 callee 保存/恢复的净栈访问账。固定计划及资格协议审阅后才进入新实验。后续资格须纳入 qskip 新低字保持/进位案例、同轮两强 Python 基线和完整首次成本；不能借用旧资格标签。本报告没有实施或派发这一步。

- [原 raw-F64 负结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/86bc5043cd22515b948acf56a21f9746a5d9fddc/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_raw_f64_bank4_v1)
- [qskip 源和独立 peer](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cb8e8ac065eb6910b5e0842c802f45ecce1d0475/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_qskip_bank4_source_v1)

## 6. 身份与证据范围

本轮从官方固定 Git 提交取源，未重新读取远端 55 文件编译器目录，未重算历史 build 的聚合 implementation hash。聚合身份包含多源、选择器和 ABI 资源，不能用单文件 SHA 替代。

原实验冻结并检查其编译器清单和环境；历史 build 明确 plan=null。本次结合历史记录和官方固定源码解释可用接口，不把解释当新运行资格或全后端 refinement。未修改编译器、Core、已执行结果或旧 UNKNOWN 请求。
