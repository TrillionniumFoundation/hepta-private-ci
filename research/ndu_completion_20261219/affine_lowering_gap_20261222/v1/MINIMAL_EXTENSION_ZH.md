# 原 lowering_refinement 的最小可实施扩展

## 1. 目标不变

目标仍是冻结的 29,964 B affine Core 与其真实自举 flat image 的全输入 return/abort/caller-bytes refinement、内存界、SysV 保存和模型终止。只在原声明的活跃分离 caller allocation、顺序执行和可信机器模型前提内证明，不把任务换成单一模型输入或更小算术程序。

保持 original lowering_refinement claim、所有已有 source/实际资格和 Final Native V3。旧 Safe Core v1/v2 的域与 receipt 保持原样；新增能力必须用明确的新、窄 profile 消费。本文只有实现接口/证明任务设计，没有可调用的新 checker、通过收据、安装或派发请求。

## 2. 最小修改面与完成判据

| 顺序 | 在已有实现中的具体扩展点 | 必须证明/保留 |
|---|---|---|
| A | H1 profile dispatch；从原 canonical Core 选 f0 闭包，但保留全部模块身份 | 15 声明/11 可达/99 blocks/406 ops、原 25 类操作、精确 f0 ABI；不可达四函数仍绑定原 bytes；不允许更改输入域 |
| B | H2 decode/transfer：只新增固定发射模板实际需要的编码 | D3/CL、short unsigned Jcc、无位移 byte 访问、MOVZX/SETcc/窄归一化、stack-probe、CLD/REP；其他未知编码仍拒绝；未定义 flags 保守 |
| C | 原独立 image binding 的显式 flat 变体 | exact flat SHA/长度/入口 0、代码区与全部相对控制流、无未经声明 imports/relocations；同一实际 compiler/build receipt；不伪造不存在的 ET_REL/ET_DYN 原件 |
| D | H1 reference 与 H2 machine 的同一多 range 模型 | input/output/workspace 权限、地址无回绕、与 stack 分离；borrow.read/loan.end 的 root/parent/生命周期；copy_range 全 byte 效果 |
| E | 既有 reference/machine 遍历增加受验证的 helper summary 和循环 cutpoint | SSA simultaneous assignment、call/return/frame、局部模拟、秩下降；不能通过清空 visited 或相信 producer summary 来接受 |
| F | H5/H6 与 R1 的新 profile 分支及 consumer 同步 | 同 context/Core/native/build/ABI/完整 queries/limits/checker/solver；不完整/超时/未知不成为 proved；原 adoption claim 不删 |

这些是同一 proof 实现的明确扩展面，继续使用现有 NativeBuild、byte runner 与 Root 的唯一派发机制；不增加通用 owner 或第二套候选执行服务。

## 3. 最小第一块：同一真实 image 中的整数 helper

先完成 B 的 checked-shift/基础实际编码，再对真实 image 中 f4、f6、f11 的绑定函数体建立局部模拟。它们无循环、无 caller buffer 效果：f4 为 finite 位检查，f6 为 shift-right-jam，f11 为两字右移 RN-even 所用的整数运算。f11 有 70 静态 ops，所以旧 64-op profile 不能直接复用。

这一步消费原模块内的函数体与 image offsets，不重编一个不同小程序来替代原 native subject。可以产生真实的局部证明记录；完整 affine claim 在 D/E/F 未完成前仍然 unsupported/unknown，绝不能因 leaf 成功改成 proved。

局部检查须含非法 shift count 的 abort 分支、count=0 保 flags、低半 IMUL 的 signed-CF/任意-ZF；不会用 finite 测试集代替所有允许位向量。LOCAL_MACHINE_LEMMAS_ZH.md 给出这些实例的精确前提与归纳基础。

## 4. 调用与循环的最薄组合路线

按依赖顺序组合 f10（bitlen 秩）、f12（pack 与 f10/f11）、f13（四部分积）、f7（normalize 与 f6）、f8（align 与 f6/f7）；f1/f3 则另核八字节读写，再接 f0。

每个 helper contract 至少固定：Core/body 与 image 起止/控制流；参数和结果 words；允许内存 footprint；正常/abort 结果与先前 memory；callee-saved/stack effect；termination rank 或有限无环段。实际 call-site 必须建立 callee 前提，不能只看函数名相同。

对 f0 在 bRow/bDot、f1/f3 的 byte-loop、f7 的 normalize-loop、f10 的 bitlen-loop 放有限 cutpoints。每个 cutpoint 与实际 machine PC/register/stack/memory 关系都由独立 checker 检查；invariant 候选可以来自已有手证明，但不是受信任的 PASS 输入。

有限 frame 边界应从固定 canonical SSA 与机器 prologue/调用图计算并核验：4 个活跃 Core frame 加 wrapper/return slots/参数结果区。未计算出的总字节不能写成仍满足旧 16 KiB。机器 stack probe 的访问亦必须算入活跃 stack 合同。

每段若出现未声明 call target、间接跳转、可达的新编码、越界 return、summary 不满足、未终止循环或超出 proof 工作额度，保留具体 unsupported/refuted/unknown 与已有 query；不能继续使用其他 fallback 当成功。

## 5. 三缓冲区与发布阶段

新 proof 的 caller domain 明确为原 runner 的三份活跃分离 allocation 与它传入的六个描述符；允许各长度在原 runner cap 内，内容任意。长度错误由 f0 正常返回；非 finite 输入/中间值亦由 f0 正常返回。不能只约束到本次 seed 的 120,888 B 实际字节。

input range 必须 readonly；output/workspace mutable。不同 root 地址范围的分离是实质前提；byte 数值相同或 root 名不同不自动证明机器地址分离。f0 的 offsets/128×32 索引由既有条件证明约束，但其与实际寄存器/内存地址的对应关系仍在新 checker 中建立。

bPublish 的 read reborrow、固定 256 B copy、loan.end、workspace done flag 依序保留。正常拒绝前 output 不变；正常成功写完 256 B 并返回 256。信号/机器故障时不能据此作硬件事务原子性承诺，也不能删除实际 prefix 观察。

## 6. image 与真实准入是单独必须闭合的一层

现有 H3 独立 binder 消费 final shared ELF + object，约束两函数、abort PLT/GOT、具体重定位与权限。flat artifact 没有这些字段，不能把 manifest 的 source/image SHA 填到 object_sha 或把 flat 字节称 ELF。

最小 flat 变体应以原 NativeBuild 留存的 exact source/image/compiler/build bytes 为输入，独立 decode 后建立完整可达 CFG、静态 call targets、所有未执行代码的封闭性及 entry-offset-0 wrapper 关系。生成器提供的 offset 表只作候选索引，不能直接当可信语义。

若采用“全部 text 解码”，就必须接纳或明确拒绝不可达 f2/f5/f9/f14 的实际编码；若只解码入口可达闭包，就必须证明没有路径跳到未解码区域，并禁止把未解码 bytes 当任意可调用函数。两种路线都保留完整原 image SHA，不删原代码。

H5 的 _independent_native_refinement、_native_refinement_binding/_build_inputs/_check_native_refinement_evidence，与 H6 的 _safe_core_method 目前都固定 shared scalar 形态。新分支必须共同绑定真实 flat subject 和新增 checker scope，旧分支不能被放宽成接受任意 image。

R1 还绑定 selected method、worker/backend/catalog/helpers 与 context。只有实际新版本经 Root 审阅、正常发布和明确 selection 后，才能产生新 scope receipt；此源审没有权力替现装配置写这些字段。

## 7. 验证工作与实际计算费用

原正常成功源路径的 f1 byte loads 已为 65,792，旧机器遍历总 steps≤65,536 因而不能直接全展开；scalar path cap、Core path cap、solver deadline 也不由有限执行的耗时保证。新 profile 需要冻结实际解析 bytes、cutpoint 数、每 obligation 工作与 timeout；超限结论保留 unknown。

这里没有预填能成功的 solver 时间或机器 steps，也没有沿用原 60 s service proof budget 作保证。新逻辑可以通过有限组合减小表达式，但减小效果必须由实际独立验证工作记录证实。

Native 运行的 4,096 mul、4,096 accumulate-add、32 bias-add 与 registered Linear MAC=4,096 是原计算口径；它们不等于软件指令条数、SMT 成本、进程启动成本或未来 SIMD 指令数。原资格时间与本次零执行源审分开。

## 8. 原生 F64 路线的定位

当前最小 lowering 工作不需要新增 F64 opcode：保留软件 binary64 即可逐步扩独立整数模型。原生 F64/SIMD 可以另行实现，但必须新增封闭类型/操作语义、严格 RN-even/MXCSR/次正规与异常状态、机器 transfer model、对应 source→image 与 receipt。它不自动消除三 buffer/call/loop/flat 证明缺口。

保持逐 k 的乘后舍入、加后舍入、bias 最后加；任意 FMA/reassociation 都是语义变更，不能当保持原算法的普通 lowering。若 SIMD 仅把独立输出行映射到 lanes，仍须证明每 lane 的次序、尾部和地址效果。本文不提出性能倍率或从单次运行推断性能。

## 9. 可交给下一实现者的明确出口

第一交付应是原模块真实 machine bytes 的独立编码/CFG binder 与上述 leaf/cutpoint 证明扩展源码，保持 overall lowering_refinement 未通过。后续只有五类完整 obligation、调用/循环/内存合同及真实 receipt consumer 全部闭合，才存在可报告的该 profile 全输入模型 refinement。

本交付没有执行新 Native/SMT，没有变更 required_claims 或生产 adoption，没有新 owner，也没有把手写 lemma、原数值资格或 runtime schema 验证填成机器证明。
