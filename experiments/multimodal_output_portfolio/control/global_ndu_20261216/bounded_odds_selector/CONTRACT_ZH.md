# HIA 有界 odds 局部前缀选择器：候选与执行边界

## 1. 当前交付

固定 Hepta commit `dc7c2d68440cc030426054e19665b6f20a85290a`，tree `4d61e95c141b8bfe27dc668a64954e0be8e26a41`。
这是两份可送入真实 HIA frontend 的候选 source；本次没有运行 HIA parser、Core verifier、编译器、链接器或 native 函数。
R=20 与 R=21 各一份 assembly 和同结构 Core JSON。源码不是伪指令，操作与签名逐项对照该 commit 的 catalog 和 direct-native lowering。
本次仅做 JavaScript 源码构造、SSA/类型表检查和字节身份计算；这些不替代 HIA admission。

数学接口对应 BOUNDED_ODDS_BELLMAN_RELAXATION_ZH.md，blob `22d32dd71c6577bab5549bf122c6cc9559d7b5e9`。
它选择一次 decision 中互斥动作的概率混合，单条轨迹仍只执行一个动作；同时向多模态分配算力需要另外的 action 和 joint dynamics 合同。

## 2. 源依据和真正可用的后端

| 已读文件 | 固定 blob | 本任务使用的事实 |
|---|---|---|
| Hepta hepta/hia_agent_assembly.py | defb53d6ea71e4dd73a3bcfec2dc9cab89acdff3 | hia-asm.v1、显式 v6 schema、fn/block、typed SSA、select、ret 的文本语法 |
| Hepta hepta/hia_opcodes.py | 027e9e6b323e07a58f2f9d8af7897855295b6c09 | const、unsigned compare、wrap add/mul、bit/bool、select 的精确类型/effect |
| Hepta hepta/hia_program.py | 6656756e67180e75079c9fa3fbb2590010397d25 | Core JSON 结构、SSA、export 和全程序 admission |
| Hepta hepta/hia_core_api.py | 30fdedede6a707fad2f4d229d028986e79241f1b | 普通 native 与其他 backend 显式分离 |
| Hepta hepta/hia_program_native.py | 21d8e71df98315ed5a9e33170db78ba23dbb6eed | 实际 x86-64 lowering、六寄存器 SysV 参数、u64 返回、链接与字节回读 |
| Hepta hepta/hia_safe_core.py | b92fe01f84dc90a842565c69d34fe0b09440fdc9 | 独立 machine refinement 的 64-operation 限制 |
| Hepta pyproject.toml | ca913dcef0c60ef1b3d27447e25f732e4dcd517f | Python >=3.11，普通包无强制依赖；Z3 是另选依赖 |
| private-ci 旧 budget_partition_gate.core.json | 69956ca8e2aaa30c5acadc5a95624edf33f84bed | 已存在六 u64 入、一 u64 出的 native budget 接口 |
| private-ci 旧 CONTRACT_ZH.md | d3bb069cfe7d883146000ded26a662d0662a823a | 旧 18-op、10-block profile 与此次新源分别记账 |

本候选仅使用 `const, bit.and, bit.or, bool.and, bool.or, compare.eq/gt/le/lt/ne, int.add.wrap, int.mul.wrap, select`。
没有浮点、GPU、除法、shift、buffer、外部 call、递归或 loop。
`hia-asm.v1` 是当前真实 frontend；两份 JSON 明确 `hepta.hia.program.v6`，并不依赖最新 module compiler 的跨模块功能。

## 3. 六参数 ABI 与输入拒绝

```
uint64_t bounded_odds_r20(uint64_t q0, uint64_t q1, uint64_t q2,
                         uint64_t q3, uint64_t q4, uint64_t legal_mask);
uint64_t bounded_odds_r21(... same six words ...);
```

调用顺序固定 q0,q1,q2,q3,q4,legal_mask，分别占 SysV AMD64 的 RDI,RSI,RDX,RCX,R8,R9，结果用完整 RAX。
这里函数形参故意是 u64，输入值域才是 u16：若直接用 u16 ABI，原高位可能被归一化，无法实现本合同的严格超界拒绝。
五个 q 都必须在 [0,65535]，包括 inactive 项；legal_mask 必须在 [1,31]，bit i 表示原 action i 合法，K 为其 popcount。
Host/API 必须先拒绝负数、float、NaN、inf、bool 和大于 2^64-1 的整数，不得先 C cast、截断或取模。

对任何六个合法 u64 word，若任一 q>65535、mask=0 或 mask>31，则 native 返回 0。
源码以五 q 的 bitwise OR 超过65535判断任一超界；该等价性使用无符号整数。
所有中间指令总定义且为纯 wrap/compare/select，最后统一选择错误结果0；非法输入不被当作可部署概率。

## 4. 稳定排序和分式比较

1. 原 action 标签为 one-hot 1,2,4,8,16。inactive q 替换为65536，严格大于全部合法 q。
2. 使用10个固定邻接比较交换，即五项 insertion network。只在左 q>右 q 时交换，并同步交换标签。
3. 每轮把新项从右向左插入已有有序前缀；数学归纳给全序。等 q 从不互相跨越，因此按原 action id 稳定。
4. 排名超过 K 的 q 再置0。S为全部合法 q 之和，S_k为最小 k 项的和。
5. 初始最佳为 k=0 的 uniform：N=S,D=K,high_mask=0。
6. 对 k=1,...,5 依次构造 N_k=S+(R-1)S_k、D_k=K+(R-1)k。
7. 仅 k<=K 且 N_k*D_best<N_best*D_k 才替换。严格小于保留最小 k 的 tie-break。
8. k=K 与 k=0 的 uniform 重复仍保留检查，不会因相等更新。

k>K 的中间分式仅作无副作用算术，绝不成为返回值；其 numerator 同样不超过 R*S，denominator 仍不超过5R。
inactive sentinel 从未进入实际 S 或 S_k，原 action 标签不会因排序丢失。
high_mask 是赋权 R 的合法原 action 子集；其余合法 action 赋权1，非法 action 概率0。
本函数不进行随机采样，也不执行任何被选择的 refinement 或 STOP。

## 5. 返回编码、精确值和无溢出范围

成功返回：
```
packed = numerator*4096 + denominator*32 + high_mask
high_mask   = packed & 31
denominator = (packed >> 5) & 127
numerator   = packed >> 12
```

右移仅是宿主解码约定；HIA 源内没有 shift。
K>=1 确保 denominator>=1，所以成功返回严格大于0，和错误 sentinel 不混淆。
k=popcount(high_mask)，必须满足 high_mask 是 legal_mask 子集、D=K+(R-1)k、N=S+(R-1)sum(q_i in high_mask)。
N/D 是未约分的精确局部最小值；输出 p_i=R/D 或1/D描述概率，不是一个确定 action id。

| 固定 R | N 最大值 | D 最大值 | cross product 最大值 |
|---|---:|---:|---:|
| 20 | 6553500 | 100 | 655350000 |
| 21 | 6881175 | 105 | 722523375 |

全部 cross product <2^30，packed <2^35。32*D+high_mask<=3391<4096，字段互不重叠。
合法输入上所有 wrap 加/乘均等于无界非负整数算术，故没有取模误差。
全相等 q 或 K=1 时 canonical 最优是 k=0、high_mask=0。

## 6. R20 和 R21 的数学用途

20<exp(3)<21。对同一个精确 q，T_21(q)<=T_exp(3)(q)<=T_20(q)。
R20 不能当原 bounded-logit shared85 类的局部乐观 partition 下界；R21 可给更外放的局部下界。
即使 R21 局部选择精确，也未得到完整状态的 q，更未证明该逐状态选择可由同一85参数表达。
没有从本 selector 得到全 NDU Bellman、真实模型质量、encoder 充分性或整体最优策略。

若真实 q 有公共正尺度 Delta 的向外整数界 [l_i,u_i]，可分别输入 l 和 u 得到相应单调局部界。
producer 必须证明同一 root、效用、可行 action、费用和未来覆盖；本函数不会自行置 bounds_valid=true。
共享数值尺度、合法 mask 与费用绑定都是外部条件；若在线算 q/排序有成本，真实部署仍须计费。

## 7. 实际资源与独立证明边界

每份源码：一个函数、一个 block、170 operations、六个 u64 参数、一个 u64 结果、effects()。
普通 hosted direct-native 后端的已读 source 允许这些 opcode；按其默认 slot allocator 推算函数 frame1520B，entry wrapper64B，实际 build receipt 仍须回读确认。
它不是 native scalar-leaf64op profile，也不是 self-hosted/GPU 执行。
源自身无循环、分配、I/O；native backend 仍会生成其固定 trap stub，不能把 effects() 误称整个 ELF 没有 runtime import。

独立 `hia_safe_core` 的 single-function 与 scalar-calls profile 都限制总 source operations<=64。
本源170超过该限制；不得提交旧40case proof当新证明、提高limit或声称 lower_refinement已通过。
普通 Core admission、实际 native oracle 一致性和 all-input机器证明必须分别记录。
目前只有源码层的算法证明和静态类型/SSA检查，连 HIA admission 也尚未执行。

## 8. 待审执行适配方案，本文件不启动它

普通 Linux x86-64 LP64、Python>=3.11、精确 dc7c source checkout 是可选执行入口；Mac3.9.6不能直接编译/加载此 Linux backend。
首先核完整 Hepta source identity 和实际 helper-selection，不能把 source commit 当现有 installed worker 已更新。
由真实 `assemble_program` 分别解析 .hepta，并与对应 JSON 经 `verify_program` 的 canonical bytes 比较。
再调用已读 `emit_program_machine` 和 `compile_program_machine(kind="shared",linker="ld",timeout_seconds=remaining,parent_death_guard=True)`，保留 object/final ELF、implementation hash、linker hash、build receipt和日志。
两个 R variant 分别产物隔离；只加载当次生成并核过身份的 immutable ELF，六参数和返回都显式 uint64。

未来一次有限工程门建议：单 CPU、AS256MiB、CPU20/21s、全阶段60s、独立共享2s进程组清理、输出8MiB；具体工作负载/runner须先冻结，不能以本文数额冒称已运行资源收据。
引用 root 独立 Fraction oracle，覆盖全部31个mask、重复/逆序 q、0/65535端点、uniform ties与u64拒绝边界；总调用上限必须在其预声明 cohort 中写明。
不跑 actor/训练/模型，不重新做旧 native budget gate，不 adopt slot、不安装新共享 worker。
所有通过/失败、Core/ELF身份、实际调用数和资源都另留原件；静态候选文件不充当执行证据。
