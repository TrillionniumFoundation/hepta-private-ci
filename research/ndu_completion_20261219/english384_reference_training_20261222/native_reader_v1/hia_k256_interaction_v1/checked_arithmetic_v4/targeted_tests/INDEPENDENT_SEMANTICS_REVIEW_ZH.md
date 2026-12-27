# Checked arithmetic v4：独立语义审阅与针对测试

## 结论与范围

对固定提交 686741cac0978026f730580859f4ef3449ef4d5d 的 SOURCE_BUNDLE.json 进行了全文读取与 SHA256 核验。两件 Python 源码共 88,630 bytes；本次没有执行 Python、Z3、编译器、ELF 或任何 H 任务，也没有修改共享 MCP 部署。

在本次新增的闭集内，未发现确定的正常路径语义阻断。结论仅支持在隔离环境运行原要求的验证与所附针对测试；它不把静态审查变成已完成的 all-input artifact proof。原 core_admission、encoding_check、lowering_refinement 三类要求仍全部保留。测试文件也不重新授予任何部署权限。

输入身份：

| 对象 | bytes | SHA256 |
|---|---:|---|
| SOURCE_BUNDLE.json | 93663 | ba9f1b762cbb576137391766847badaaf8cce0d810937842247dbf6ca1f85da5 |
| hepta/hia_safe_core.py | 59132 | 8b8c62ea04e223233328dd1a6ec6b94664b45019916a55e40cbc44047231ead4 |
| hepta/hia_safe_core_x64.py | 29498 | 93a2ca200fbc90c2f4691d052daac155b09a34d538bc882bb0baedca6c4cd64c |

源包声明父提交 e8e4620c38ddad64a57a8fc54aed027fb85b82b7。此次最小读取窗口只有两件完整继任模块，未重新读取父版本或 184 行 patch。因此本文的隔离判断来自继任源码的显式 gate、默认参数与义务清单，不冒称重新独立完成了父版本逐行差分。Root 的原始父绑定和隔离环境安装审查仍与本文分开。

## 1. Core checked arithmetic

hia_safe_core.py 的 525–535 行给出两项独立源语义。

乘法先把两个已经按声明类型归一化的 64 位值零扩展为 128 位，再相乘。两个无符号 64 位输入的积严格小于 2^128，因此中间结果完整。与目标类型上界 2^w−1 比较得到 trap 条件，再从积的低 64 位归一化得到正常结果。此比较同时覆盖 u8、u16、u32、u64 与 usize，不能仅检查已截断低字。

右移使用原始、尚未施加 x86 掩码的 count：count≥w 时 trap。正常路径才继承逻辑右移结果。这与机器指令“先掩码计数”的语义刻意分开。源模型的 590–592 行在 trap 时先保存当时的 caller memory，再限制继续执行的路径。因此 trap 前已经发生的写入保留，trap 后写入不进入该 abort 结果。

这些论证以原 canonical Core verifier 的类型与 operand/result 一致性检查为前件。此次不重写 verifier。所附 reference 单元测试直接测试内部数学模型，不冒充一次 canonical admission。

## 2. MUL r64 的独立机器语义

Intel 的 MUL 说明规定无符号积写入 RDX:RAX，高半非零决定 CF/OF；ZF 未定义。此处只接纳 REX.W F7 /4 的寄存器形式。来源：[Intel MUL](https://intel.github.io/SDM/instruction/MUL.html)。

hia_safe_core_x64.py 的 193–198 行要求 64 位、寄存器模式、reviewed opcode group，并保持显式 checked_unsigned_arithmetic gate。非宽操作数、内存、其他 F7 group、额外未审前缀仍被拒绝。

402–412 行先保存 left=旧 RAX、right=旧显式源，之后才写 RAX 与 RDX，因此 MUL RAX 和 MUL RDX 都不会读到已覆盖目的值。REX.B 扩展的源寄存器也由原 ModRM 解码导入。

CF 等于高 64 位非零。ZF 使用每次执行步号对应的新布尔量；它既不保留旧 ZF，也不等于乘积是否为零。不同 MUL 指令得到不同量，branch fork 继承既有 flag，直到下一次写 flags。这个处理对架构未定义值作保守扩展，可能让依赖未定义 flag 的代码不能通过；不会据此证明某款 CPU 的特定 flag 行为。

OF、SF、AF、PF 没有在这个模型中新增定义。解码器的条件分支/SETcc 白名单仍只有条件码 2–7，现有 CMOVNE 只读 ZF；被允许的指令不能观察这些未建模标志。未将 unsigned MUL 与现有 signed IMUL 的 CF 判据混用。

## 3. SHR r64,CL 的别名、掩码和 flags

Intel 对 64 位移位指定低 6 位计数，0 计数保持 flags；非零计数时 CF 记录最后移出的位，ZF 根据结果。来源：[Intel SAL/SAR/SHL/SHR](https://intel.github.io/SDM/instruction/SAL-SAR-SHL-SHR.html)。

188–192 行仅在 v4 gate 中接纳 REX.W D3 /5 寄存器形式。SHL CL、SAR CL、窄形式、内存形式未被一并加入。

413–424 行同时捕获旧目的值和旧 RCX&63，再写目的。因此 SHR RCX,CL 也使用原来的 count。读取 RCX 的低 6 位与先取 CL 再掩低 6 位相同。计数 64、128、256 等映射为零，结果保持原值，CF/ZF 保持原值；不是按结果重新写 flags。

非零掩码计数 k∈[1,63] 时，CF=(old>>(k−1))&1，ZF=(result==0)。count=0 分支的内部 LShR 使用总定义的 bitvector 表达式，但被条件选择排除，最终 CF 仍是原 flag。由于 k≤63，64 位操作数下不存在“移位计数≥操作数宽度”的非零 CF 未定义情况。

Core checked shift 对 count≥w 的 trap 必须由实际机器路径检查实现，不能因为硬件掩码安全就省略。所附负对照专门固定 count=64、value=1：未经 guard 的机器返回 1，而 Core 必须 abort，预期求解结果为 SAT 反例。

## 4. 路径、异常和原义务

v4 通过 _profile_configuration、OPERATIONS_V4 与 Executor 的 checked_unsigned_arithmetic=profile_version==4 接合。默认 profile_version 仍为 1。v3 的 word-memory inventory 不因此获得 checked mul/shr；v4 也不自动获得 v3 的 word-memory/schema 范围。leaf/selfhost/call 专有 layout 的原 profile 限制仍在。

原五项 final-artifact 义务按原名称/公式检查：

1. caller contract 非空，期望 SAT；
2. 机器 memory access bounds，期望 UNSAT；
3. SysV stack alignment/preservation，期望 UNSAT；
4. Core 和 machine 全输入终止覆盖，期望 UNSAT；
5. return/abort/value/caller bytes 精化，期望 UNSAT。

报告只有全部期望结果完成才给 smt_validated/complete。solver UNKNOWN、总 deadline、未审指令、路径/字节预算耗尽都不转成通过。新指令并未抹去 CALL abort 的返回地址写入，也未放松 return 时的 callee-saved 寄存器和 RSP 检查。模型仍有明确的 ISA/ELF/loader/Z3/Python trust base，不升级成完整硬件或全语言证明。

## 5. 针对测试源码

CHECKED_ARITHMETIC_V4_TARGETED_TESTS.py 是独立、固定、无 native execution 的测试源码。它只解释显式 byte fixtures，不调用 HIA emitter/linker；使用原两个模块和固定 Z3 4.15.4。启动及结束都核两模块原字 SHA256。没有更换 solver、重置总 deadline、增加候选或自动重试。

测试内容：

- 新指令必须显式开启 v4 gate；拒绝窄、内存、错误 group、额外前缀、截断编码和未建模条件码；保留旧 NOT、默认 profile 与五义务清单。
- MUL 的 RAX/RDX/扩展寄存器别名；低字、高字、CF 的全输入恒等式。
- 零积和非零积后 ZF 都保留两种可能；连续两条 MUL 的未定义 ZF 可独立取四种组合。
- SHR 的 RAX/RCX/R9，RCX 自别名；任意 64 位 count 下结果和 CF/ZF；0、63、64、65、127、128、129、255、256、2^64−1 的具体掩码检查。
- 五种无符号类型的 Core 全字输入语义与边界值；narrow ABI 高位归一化。
- 先写 7、checked multiply、再写 9 的 caller-memory 例子：溢出 abort 必须只留下 7。
- 独立显式 guarded byte fixture 与 Core 的全路径比较；缺少 MUL/SHR guard 和错用 ZF guard 必须产生 SAT 反例。

固定上限为 40 个 solver queries、每个至多 2000 ms、整个测试至多 90 秒；单 SMT 文本≤512 KiB、全部≤2 MiB、最终 result≤3 MiB。代码先记录 query started 再求解，返回后保存实际结果、耗时、UNKNOWN 原因及 SAT model。错误会保留已经完成的检查/查询前缀。不能把静态计划数当实际数。

调用方式仅在 Root 已准备的隔离 parent checkout 中使用：

    python -B /absolute/path/CHECKED_ARITHMETIC_V4_TARGETED_TESTS.py \
        --result /absolute/new/path/CHECKED_ARITHMETIC_V4_TARGETED_RESULT.json

此处 python 必须是 Root 已核、具原 pinned Z3 的解释器；本文没有观察或指定一个新的宿主。result 必须是已有目录下的新绝对文件，完整写后回读。命令是交付接口，不是本 agent 已执行的记录。

## 6. 最终接受边界

本次 source-only review 与测试源码准备已经完成。实际测试结果仍待 Root 执行并读取。即使针对测试通过，仍须对真正的原 Core、object 和 final ELF 运行原三类 requiredclaims，并保持全部五项 all-input 义务及实际源/solver/loader绑定。原共享 MCP 部署不由本文修改。
