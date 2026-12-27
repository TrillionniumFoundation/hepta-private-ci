# 固定执行协议

## 1. 目标、参数和公平性

下界公式与严格分支使用原包 MF `2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479`，其 15 payload 与 MF 全部原字继承。新 package MF 只标记新 outer/provenance，不冒充旧 owner source，也不改终端实现身份。

固定 BEFORE：base `f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66`；actuator `815be7fe13d21077ffd1658176b7971f900292243057bd15c4555a1a2bc8ca39`；critic `c4f04109f86426398c5d97973a012570ff0ac81c17d8c0b90350f794825ce625`；kernel `6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666`。同一个 58 数组原 NPZ 在每臂独立恢复，旧 23 块和 kernel 全词固定。新参数共 16,255 词；Direct 活跃 16,120 词/8 块，3 个不消费的控制块不能冒充 Direct 容量或训练量。

Joint 使用原 `mm4_live_reverse`，包含全部末端 bars、原新参数路径、actor/value 双路径、物理反传和原 input/readout/head 链。旧参数 bars 保留但不更新；foundation encoder 不加载、不反传。`full_state` 已含偏好系数链，诊断系数 bars 不重复加。Direct 使用原 `direct_live`，独立 mask15/context 后验和完整四块 previous-output 反向链。

训练终端并非硬 codec 的导数。它在各自已明确 ordinary 分支上给出实数表达式梯度；实际 F64 运算、native C0 与完整 graph 不冒称已获全域 IEEE 梯度证明。新 terminal 的所有原 Fraction 返回、F64 bars、分支记录完整保存。

同一候选的 lower≤hard 条件来自固定长度无 EOS、合法可生成字母、原完整 N/D 与真实舍入上界、同 law/同 fee/同偏好/共同 C0 单调盒；wrapper 再逐终端核保存 lower 与真实原硬评分。下界 BEFORE→AFTER 提高本身不证明硬目标提高。新权重采用仍需硬目标、基线、未来未曝光协议的单独判断。

## 2. 固定矩阵

| 项目 | Joint | Direct |
|---|---:|---:|
| 原 public/input+base/kernel Recorder calls | 65 | 65 |
| 原 58-array checkpoint Recorder calls | 61 | 61 |
| BEFORE/AFTER 每个硬端点 Recorder calls | 1491 | 749 |
| 全硬端点 Recorder calls 合计 | 2982 | 1498 |
| lower provider calls（BEFORE/AFTER） | 18+18 | 2+2 |
| lower 内部数学 calls（每 provider 5） | 180 | 20 |
| 新 native LINEARIZE | 32 | 0 |
| 新 native VJP | 8 | 0 |
| 新完整硬 bundle / payload | 96 / 384 | 64 / 256 |
| 新 q_step 前向 | 512 | 0 |
| 一次完整活跃梯度与更新 | 11 块 | 8 块 |

两臂 Recorder 主链合计 4732 calls，不把额外 lower/native/retention 调用塞进该口径。Joint native 一完整新会话：HELLO1+LINEARIZE32+VJP8+QUIT1=42 命令/42 返回；正常无 stderr 路径 167 callbacks=worker_start2+numeric84+scalar64+reverse16+terminal1。stderr 实际侧账另记。

Joint LOWER-before 的 8 native LINEARIZE+8 VJP 和 AFTER 的 8 LINEARIZE，加两次硬端点各8，共32/8。一次 Joint reverse 另有 16 paid-physics reverse、24 actuator reverse、2 root readout/input/initial reverse；16 paid trace 各16 ticks。Direct 一次 reverse 是8 actuator reverse，无 native/physics。实际内部 complete returned ledger 保留，未将这些与 Recorder call 计数混用。

真实原 public decode 每臂8、总16。硬端点的原 codec decode 总1280，加 public 共1296；serializer 总640，compose 总160。新 target 原 payload/descriptor 读取0、新 target codec decode0；旧3导出每臂各读一次，共6个完整导出文件读取，原历史2descriptor+8payload+8decode记录不抹去。

## 3. 现金位置与偏好

原 `mm4_fees.py` 原字继承：PRICE=1/2000，Emit/Refine 保留原 F64 乘积对应 Fraction，setup/copy/extra、四modal单位与critic单位均不变。Joint Stop/paid、C0 的 current fee、外扣 dynamic root、action 后 critic、row/context 次序保持原程序。Direct 每行先扣该行 static15 再聚合，不把非相同费用移到 context CE 外。

离线全表枚举、梯度、保存/读回、CPU 和时长全部另记。路径规范费用不是本次完整离线计算的硬件账；本包未新增硬件 tariff 标定。

## 4. 新目标消费门

新 target cache 明确为新的消费器，不伪装旧 Direct 请求。固定旧 loader 逐字验证三导出及其原 science/reader/target identities，随后仅使用已经保存的目标 integer decoder returns；不调用原 private target 路径。

每次新 full/direct generation closure 带本 run identity 和 phase identity。ACK 只在完整 payload typed/字节读回之后发出。两个端点的生成身份必须不同，旧 Joint seal 不能复用。每臂首次历史 export 读取发生在 BEFORE seal 后；AFTER 使用同一内存目标。监督此前已经曝光，所以此顺序不称第一次全项目 target release。

Joint 定义必须先保存、再更新。Direct 的新独立进程只收到 Joint 定义与完整只读准入，仍从原 BEFORE NPZ 恢复，自己的 before payload128必须与Joint相应static128完全相同。JSON schema 明确恢复定义 tuple 和 graph manifest.parts tuple；不任意改变图内 list/tuple 类型。

## 5. 停止与失败

每臂仅一次；任何目标、分支、域、资源、word、native、readback或归档门失败均保存已完成原件，退出失败，不自动换方向/步长/标签/源/价格。Joint不通过则Direct不启动。AFTER硬收益为负不触发重跑；普通 execution pass 和 gain/adoption 分开。

根独占新科学 normal START。旧 lower 纯8只准入、不重跑。本包 source-only 准备成功也不是科学准入。此次全部两行是development，N7和未来holdout完全分离。
