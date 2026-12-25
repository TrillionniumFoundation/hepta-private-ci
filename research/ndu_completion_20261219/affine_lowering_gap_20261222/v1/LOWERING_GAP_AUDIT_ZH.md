# Affine lowering_refinement：固定来源与最小缺口审计

## 1. 结论与范围

冻结 affine 已有源级整数/有限 binary64 证明和实际有限资格；本次要求的完整机器 lowering_refinement 仍未闭合。具体缺口在 Core profile、独立 x86 模型、flat-image 绑定、循环/调用组合、三缓冲区内存模型和真实准入收据六层。单改操作白名单、提高 64 操作上限或重发 encoding_check 都不足够。

本审固定 Hepta d3e2c90173cf733e42b299d0c4274df4b593a12f 与 hepta-runtime 4e0225bf4d426743ee800189d326e4d68fed0a59。不把 d3 的限制推广为整个当前项目没有 F64 或其他 proof profile。来源缩写、完整路径和 SHA 见 SOURCE_BINDINGS.json；下列行号针对这些固定版本。

只读源代码、推导并保存文字/清单；没有 import、AST、Native、SMT、模型、编译器、H 作业或 Git 写入。没有解码实际 affine image，机器字节表来自固定发射源码。未完成的其他代理机器审阅不记为通过。

## 2. 冻结程序与真实构建路径

入口 5,571 B / b21d92447ffea7ee92546c9b3c379ac021bf31373b239573a197710535d8bc13；f1–f14 后缀 24,393 B 原字节不变；组合源 29,964 B / cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f。没有为证明删去不可达函数。

ABI 是 f0(readbuf,mutbuf,mutbuf)→u32；每个缓冲区描述符为地址/长度。f0 要求输入长 120,888 B，输出至少 256 B，workspace 至少 288 B。原模型 119,864 B 与真实输入 1,024 B 的来源门不在本审重跑。

NativeBuild.compile 用 assemble_program 读 Core，再通过固定 B3 自举 image 和 compile_stage 产生 flat-x86-64。bootstrap 明确报告 development_fixed_point、matching_source_cold_qualified=false。B1/B2/B3 一致、来源绑定和真实执行均不是独立 Core→machine 证明。[R3:137–237; S4:193–223]

实际 flat wrapper 与 hia_native_byte_abi._reference_emit_wrapper 不是同一路径。生成器 wrapper 只保存六个 SysV words、建立私有参数/结果表并调用 f0，没有后者的 extent/null/nowrap/pairwise-alias guards。冻结 byte runner 创建分离的活跃 allocation；这须作为 flat 证明的 caller 前提，不能借另一个 wrapper 的代码声称 affine 已执行那些门。[S1:850–878; S3:44–98; H4:54–125]

## 3. 完整调用、操作与控制流

| 函数 | 组合源起始行 | blocks | 静态 ops | f0 可达 | 直接调用 |
|---|---:|---:|---:|---|---|
| f0 | 2 | 19 | 92 | 是 | f3,f1,f4,f13,f8 |
| f1 | 134 | 4 | 13 | 是 | — |
| f2 | 157 | 4 | 13 | 否 | — |
| f3 | 180 | 4 | 14 | 是 | — |
| f4 | 204 | 1 | 5 | 是 | — |
| f5 | 213 | 9 | 28 | 否 | — |
| f6 | 261 | 5 | 17 | 是 | — |
| f7 | 290 | 13 | 51 | 是 | f6 |
| f8 | 369 | 12 | 40 | 是 | f6,f7 |
| f9 | 435 | 1 | 3 | 否 | f8 |
| f10 | 442 | 4 | 6 | 是 | — |
| f11 | 458 | 13 | 70 | 是 | — |
| f12 | 556 | 17 | 46 | 是 | f10,f11 |
| f13 | 638 | 7 | 52 | 是 | f12 |
| f14 | 706 | 25 | 81 | 否 | f6,f7 |

全部 15 函数、138 blocks、531 静态 ops 保留；入口闭包为 11 函数、99 blocks、406 ops，静态 call 指令 30 处。调用图无递归，最多 4 个同时活跃 Core frame；wrapper 与机器保存区另计。f2/f5/f9/f14 不从 f0 可达，但仍在冻结模块中。清单是文本词法观察，不冒称已调用原 verifier。

可达类型是 u8/u32/u64/usize/bool/readbuf/mutbuf。25 类操作中，旧 Safe Core 白名单已有 19 类单操作语义：const；add/sub/mul.wrap；bit.and/or/xor；bool.and/or；wrap cast；compare.eq/ne/lt/ge/gt；select；buffer.len/load/store。另 6 类 call、int.shl.checked、int.shr.checked、borrow.read、loan.end、buffer.copy_range 不在该白名单。原 v2 只扩 u16/checked cast，并不补齐本闭包。[H1:39–50,141–194]

循环位于 f0 row/dot、f1/f3 八字节读写、f7 规格化、f10 bit length。f11/f12 的 70 ops / 17 blocks 分别超过旧 64 ops / 16 blocks；仅 f0 已同时超过两帽。

## 4. 与现有可证明范围逐项对应

| 层 | 固定源中的真实门 | affine 具体差异 |
|---|---|---|
| Core 域 | H1:145–157 单 primitive 函数、≤1 loan、≤6 ABI words | 15 声明函数、3 loans；6 ABI words 本身没有超限 |
| CFG/体量 | H1:167–193 ≤16 blocks/64 ops；DFS 拒绝循环 | f0 19/92；辅助函数与循环均存在 |
| 操作 | H1:42–45,173 | 缺上述 6 类；白名单存在不等于整程序证明 |
| Core 内存 | H1 的 _Theory 只有一个 loan 与一份 caller byte array | 需三个权限/分离 range 和 workspace 子借用 |
| x86 解码 | H2:35–157 限定编码及 ModRM 形式 | 自举模板有 D3、短 Jcc、部分 byte/narrow/stack-probe 寻址、CLD/REP |
| x86 路径 | H2:294–301 总 steps≤65536，PC 不可再次访问 | 正常循环和再次调用同一 helper 均重访 PC；不只递归被挡 |
| 图像绑定 | H3 固定 ET_REL + ET_DYN、符号与重定位闭包 | 本次是 flat image；不存在可直接套用的该格式 binder |
| service | H5:986–991 只接 shared ELF、foreign_buffer_exports=[]，再核单函数 profile | 三缓冲区 flat artifact 不在该服务证明域 |
| receipt | H6:66–159 精确 method/profile/limits/subject/query/result | 改标签、复用旧 proved、用 reemission 代证明均不成立 |

旧 65,536 步帽也不能直接用于完全展开：一个成功入口有 2×4096+32=8,224 次 f1，每次 8 个 buffer.load，共 65,792 个源 byte load。按所读逐 byte 发射模板，仅这一类机器读取就超过旧总步帽。这是源结构下界，不是机器计时或新 disassembly；不据此给新求解超时保证。

## 5. 自举模板揭示的具体解码缺件

| 固定源 | 本闭包涉及的发射形式 | 旧 H2 区别 |
|---|---|---|
| S1:693–711；S2:2293–2336 | 48 83 f9 40 72 02 0f 0b 48 d3 e0/e8 | 只接 C1 immediate shift；不接 D3/CL、72 short JB |
| S1:577–607 | index/len 比较、短 JB、UD2；0f b6 00 / 88 10 | byte load 要 REX.W + disp32；store 要 REX + disp32 |
| S1:621–652 | unsigned SETcc 到 AL，再 0f b6 c0 | SETcc 要 REX；MOVZX 仅已定 memory 形式 |
| S1:937–961 | u8 的 48 25 ff 00 00 00；u32 的 89 c0 | 缺 accumulator-immediate AND 与相应 32-bit move |
| S1:880–903 | 分页扣栈、48 8b 04 24 stack probe | 旧 ModRM 仅 mode 2/3，不接此 mode 0 SIB |
| S1:1397–1488 | range guards、fc f3 a4（CLD; REP MOVSB） | 没有 DF 或 REP 字节复制转移 |

“模板能发射”没有升级为“实际 image 已匹配”。后继必须独立绑定真实 image 的 instruction boundary、call target、return edge、frame offset、控制流和编码；不能相信 producer 的标签或重发射同一份 bytes 就省去语义核验。

## 6. 固定 d3 有无原生 F64/SIMD opcode

在本次选中的 primitive HIA Core→自举 flat 路径，没有可直接使用的原生 F64 add/mul 或 SIMD opcode。闭合 registry 的 WIDTHS 只有 signed/unsigned 8/16/32/64 与 isize/usize；SCALARS 只再加 bool/unit，TYPES 再加 byte/owner 资源。程序 verifier 复用这个封闭表；生成器 TYPES/WORDS 及 direct emitter 没有对应浮点/向量分支。[H10:16–35; H9:37; S1:29–37; H11]

这不等于 x86-64 硬件没有浮点/SIMD，也不评价 Hepta 其他一般语言、LLVM 或后续提交。4e 的 finite_binary64.hepta 正是用已存在的 u64/位操作表达有限 binary64，不是新增的硬件浮点 opcode。

| 从当前软件字算法到原生浮点后端 | 仍需明确完成的合同 |
|---|---|
| 类型、位与算术 | 显式 F64/bitcast 或严格 word ABI intrinsic；VM/Core 精确语义；finite 输入、signed zero、渐进下溢、overflow/NaN 规则 |
| 机器浮点环境 | RN-even、MXCSR 的舍入/FTZ/DAZ/exception mask 与状态保存恢复；不能假定进程环境自然匹配 |
| 运算次序 | 每个乘法先舍入、每个加法再舍入；不得隐式 FMA 或改变逐 k 左折叠 |
| 向量化 | lane 语义、掩码/尾部/地址界、对齐或 unaligned 规则；按输出行分 lane 才有机会保持原逐项累积顺序 |
| 机器证明/准入 | 新指令/寄存器/浮点状态的独立模型、真实 image 绑定及同一 lowering_refinement 消费门 |

原 software-word 路线可先补当前缺失的整数机器验证，不必等新 F64 后端；若另行新增 native F64，它是独立编译器/语义工作，不能靠替换 f8/f13 或改 proof 目标宣称当前冻结程序已证明。没有用单次约 3 ms 或有限资格推断吞吐/性能优势；Linear MAC、Core 运算、机器指令和控制成本仍是不同口径。

## 7. 4e Runtime 与保留的证明边界

固定 Runtime 已出现 scalar-call、selfhost scalar-shared/scalar-leaf、显式 hosted ARM object proof 等不同 selection。provider 的 1939–2118 行绑定 claims、subject、context、candidate、validator/profile、installation 与 selected method；complete-pipeline/typed workspace 分支明确只允许 core_admission。存在方法名不证明当前 d3 worker 已实现/选中它，更不证明它支持本 flat/three-buffer/loop 程序。[R1]

hia_contract.rs 的 JSON schema 自称不是 semantic verifier。本审未查询或切换 installed runtime，不拿其他 profile 的历史结果补本程序 original lowering_refinement。[R2]

可复用 exact-source/cold binding、NativeBuild/byte runner、Core 类型/效果/capability 检查、独立 x64 已有算术/flags/stack 模型、五类完整 proof obligation 与真实 receipt 绑定。不能用固定点、同实现重新发射、有限 28 cases、源级 RN-even、12+4 scalar 或 96-word transaction 替代本 image 的模拟关系。

LOCAL_MACHINE_LEMMAS_ZH.md 给出明确前提下的局部引理；MINIMAL_EXTENSION_ZH.md 给出实现顺序和最小改动面。当前 original lowering_refinement 与 production admission 保持未闭合，未知不升级。
