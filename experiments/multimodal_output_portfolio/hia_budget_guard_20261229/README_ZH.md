# HIA 原生四输出预算检查器

本阶段为输出组合的整数服务预算提供一个实际执行过的 HIA 控制边界。参考研究的 NDU 求解、HCSN 浮点核与神经训练仍由各自已冻结的科学阶段实现；这里的程序只检查四项非负整数开销并返回剩余预算。

## 契约及源程序

入口 remaining(B, text, audio, image, video) 的五个参数和返回值都是 u32。用数学整数记 S=text+audio+image+video：

- S≤B 时返回 B−S。
- S>B 时终止为 trap；原生 ABI 观察为不返回的 abort。
- B 最大为 2^32−1。没有负输入、浮点预算或隐式单位换算。

原始程序依次执行 checked add 三次与 checked subtract 一次。若 S≤B，则全部前缀和≤S≤B≤u32 最大值，因此不会溢出，最终减法也合法。若 S>B，则某个加法溢出，或总和仍能表示而最后减法下溢；两种情况均按契约拒绝。这个高层证明覆盖全部 u32 输入，不能单独代替后端精化和原生执行证据。

整数 allocator 的 early 计数和揭示目标后的 late 新增计数可以分别使用该入口。转换到服务量子、物理耗时、能耗或显存的映射必须由调用者明确规定。这个检查器没有把逻辑服务份额伪装成实测计算成本。

## 实际实现与验证链

固定安装 catalog e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9。通过正式 HIA 工具导入 assembly→canonical Core，使用 hia-direct 发射共享 ELF，无 LLVM codegen、无外部 assembler，使用单独标识的 linker。

原生 ELF SHA-256 为 e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d，大小 13720 字节。两次 context 的最终原生字节相同。第二次执行前，全部四项要求都通过：

| 项目 | 方法及范围 |
|---|---|
| core_admission | 固定 Core 的整程序准入检查 |
| behavior_equivalence | 同一原始程序与自身的 canonical Core identity |
| encoding_check | 对实际 ELF 与 retained object 重新生成核对；同实现检查 |
| lowering_refinement | 独立 Core/x86/ELF 模型与 Z3 的 unsigned scalar acyclic profile 检查 |

独立精化检查针对当前单函数、无借用或外部导出参数的限定 profile，在显式 SysV 调用者、有效栈、loader 和 abort 绑定假设下，验证全输入的 return/abort、模型内存界、保存寄存器和终止性质。完整假设和未证明事项保留在 NATIVE_VERIFICATION_V2.json；这不是整个 HIA 语言、真实硬件全部行为或任意 native caller 的安全证明。

## 实际工作负载及资源修正

冻结工作负载共 283 例：B∈{0,1,2} 与每项开销∈{0,1,2} 的全笛卡尔积 243 例，加上 B∈{4,8,12,24,2^32−1} 的 40 个边界例。包含零预算、精确花完、单项过量、总和过量和 u32 加法溢出。

第一次 context 的 native 时间上限为 120 秒。baseline 的 51 个正常返回与 232 个预期 trap 均执行完毕且吻合；仅隔离 trap 子进程就实际使用约 66.75 秒。对同一 ELF 的第二次比较重复，在完成 51 个正常返回和 33 个预期 trap 后触及时限；原回执明确为 budget_exceeded、planned_workload_complete=false，全部原失败引用保留。

按这些实测成本，第二次 context 把 native 上限改为 360 秒，总上限仍为 900 秒、内存 256 MiB，只允许一个候选。保留同一 283 例、同一 expected、同一 Core/ELF 与全部四项证明要求，重新取得绑定新 context 的验证回执后执行。第二次正式回执：

- outcome=unchanged。
- planned_workload_complete=true。
- report_complete=true。
- termination_confirmed=true。
- adopted=false。

这里 baseline/candidate 是同一原始程序，只用于完整原生功能资格；unchanged 不是优化收益。没有速度提升、净收益或生产 slot 接入声明。原始 workload、目标、成本策略、全部 context 与结果回执均随本目录保存；详细测量和完整服务成本账本通过回执中的真实 artifact URI/SHA 保留。外部模型与发现成本未全部计量，因此没有净收益证明。

## 保留的未证明改写

另一个候选改成连续四次 checked subtraction。当前验证器接受其 Core，但给原程序到该候选的 behavior_equivalence 返回 unknown，原因是 CFG、接口、顺序 effects 或资源操作的结构不一致。该结果不是一个成功的语义证明，也不是一个已找到的反例。

本阶段完整保留候选源码、unknown 回执和理由。实际发射、独立精化及执行均使用原始加法版本，没有删除 proof gate，也没有把原始程序的 identity 证明冒充两种算法的等价证明。

## 对全模态 NDU 系统的作用

HIA 可以先承接预算、所有权、状态寿命、调用契约和经过验证的计算核。当前结果给了四输出整数预算边界的实际源→Core→机器码→执行路径。连续 HCSN 浮点核、encoder/decoder、全局 NDU 训练与多模态性能仍须各自接线和验证；本目录不改变这些阶段的研究范围。
