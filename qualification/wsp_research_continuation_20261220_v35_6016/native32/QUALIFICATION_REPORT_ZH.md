# 原生有限块 Dual-Coordinate Proposer：32 例实际功能资格

## 结论与边界

固定请求 `wsp601614-dual-coordinate-block-functional-20261220-v1` 已唯一执行并正常退出，**32/32 项功能验收通过**。这次执行验证给定线性域上的 F64 舍入坐标步骤、受限分块状态接口和数值拒绝语义。它没有求解实际 2271 行研究问题，没有构造新的神经网络候选，也没有执行模型、Actor、argmax、DP、训练、owner 或 MCP。可行性、最优性、NDU 质量与生产准入仍为 false。

唯一运行在 2026-12-20 22:15:36 UTC 完成。科学进程 exit 0，原始事件、32 份 wire/expected/native output、完整 ELF 与监督器成本全部保留。没有自动重试，也没有重复旧功能门。

## 通过的功能

| 项目 | 实际结果 |
| --- | --- |
| 完成固定块 | 10 项 |
| 零行结构矛盾 | 1 项，返回 10，保存已提交前缀 |
| 数值中间量拒绝 | 3 项，返回 11，未提交出错行 |
| 写入前参数拒绝 | 18 项，返回 1–6，输出哨兵原字不变 |
| 总调用 / 独立 reference | 32 / 32 |
| 逻辑行尝试 / 提交 | 527 / 523 |
| 完整 u64 返回 | 全部高 32 位为 0，低 32 位与预期 Core 返回一致 |
| 只读输入 / 输出边界 | 64 个只读映射检查与全部 canary 通过 |
| 调用者数值环境 | 每次 MXCSR 恢复通过；不将其表述为全 fenv 结构逐字保证 |

前四项是实际输出串联的两轮、四步链。每次后继 fixture 都在前驱全部核验后，使用实际原生输出中的 x 与完整 lambda；三条依赖还绑定前驱输出 SHA。没有用 reference 的状态替换原生状态。该合成约束故意不相容，因此它验证状态连续性，不提供可行性证书。

p11 覆盖 d=147、M=36364、n=512：输入 899856 B、输出 359184 B，原借用缓冲区上限仍是每段 1 MiB。它实际提交 512 行，没有扩大 ABI 上限。

p06 的调用初态 MXCSR 为 0xffe5，目标返回后仍为 0xffe5，清理恢复到原 0x1fa0。它覆盖非默认舍入、FTZ/DAZ 与 subnormal 条件的一个固定功能用例；普适算术结论仍依赖已经审阅的逐原语保存、安装与恢复逻辑。

## 拒绝与行级事务

| 用例 | Core 返回 | 尝试 / 提交 | 保存事实 |
| --- | --- | --- | --- |
| p08：先提交一行，再遇零行矛盾 | 10 | 2 / 1 | 失败全局行 1，前缀保留 |
| p09：先提交一行，再点积累加溢出 | 11 | 2 / 1 | failure stage 2，前缀保留 |
| p10：lambda 更新溢出 | 11 | 1 / 0 | failure stage 5，旧 x/lambda 保留 |
| p14：暂存 x 更新溢出 | 11 | 1 / 0 | failure stage 7，scratch 不冒充已提交候选 |

18 项写入前拒绝覆盖 metadata、精确长度、schedule、binding bit、初态约定、非有限状态、负 lambda、负零初态 lambda、无 unit 的矩阵行、非有限右端以及短输入/输出。校验按源码字序进行：每个 v/x 对先检查有限性，再检查初态原字；每个 lambda 也先检查有限性，再检查初态 +0。较早的初态不匹配可以先返回 6，不声称跨全数组先收集所有非有限错误。

## 冻结的算术表达式

对有限、归一化且含一个精确 ±1 系数的非零行，q 是逐项舍入的平方和，已证明 1≤q≤d。q 的 normal 二进制规格化和原 53 轮正确舍入倒数，给出计算所得 q 的 RN64(1/q)。本实现固定计算 `RN(r * RN(1/q))`，不能替换成 `RN(r/q)` 后宣称属于同一 profile。

`t=max(-lambda_i, ratio)`，lambda 更新后需有限且非负；所有新 x 分量先在 scratch 中形成并检查有限性，全部成功才提交该行。数值舍入会使 x 与精确关系 `v-A^T lambda` 产生漂移。因此这次通过不意味着 dual 单调，也不证明最后状态最优或可行。任何后续弱对偶/间隙证书都必须使用原 exact A、b、目标与最终非负 lambda 另行建立。

整数 reference 实际执行 228477 次 IEEE 乘、229001 次 IEEE 加和 524 次正确倒数；共 457478 次加乘。这些计数是源码入口次数，不是硬件指令追踪。所有固定计数与冻结上限相等，没有额外 F32 widening 或模型 head 入口。

## 构建与来源

原 52 文件 compiler 闭包保持逐字不变：implementation SHA-256 `1bce6bd84adb214e8b26a4a0ca0cb842f9c174eaff04faf0b016634162bd4275`。本次只执行 1 次 assembly、1 个 top-level emit 加 retained compile 内部 1 个 emit、1 次 compile wrapper、1 次 linker identity 查询与 1 次 shared link；目标 ELF 只装载 1 次。

实际 ELF 为 75352 B，SHA-256 `47f4415cf7a44cf34f2a255f756f1c805c3f281c76178e453983f5ff9d950f28`。完整 public exports 是 `b49_reciprocal_one_two_rne` 与 `hia_dual_coordinate_block_v1`；外部只调用后者 32 次，未把 helper 当作额外实验。

协议为 23533 B / `8a3b24fcdb75ab767733194e83c9d4c3966d72f87fe8330c583942f5d382d2c1`，原请求为 1510 B / `d5e0f998930a657b234a569137ada8c1d13b7828146f74b91b5e4d4a0754138c`。完整准备 98 个 pins、19309865 B 已在执行前核验，终态后 immutable inputs 再核通过。预先准备包 415719 B / `2102afd02ec9b18942c6751450431219dcdbda4931ef2495e9b7ef748838573d` 已在运行前存入 Library；原 SOURCE-ONLY 提交为 `60148dd50e47be1c015d10c3cd0ca38b8b912d68`。

## 实际成本与可观察性

| 指标 | 实际值 |
| --- | --- |
| wait4 子进程累计 CPU | 10.036093 s |
| worker self + 已回收 children CPU | 10.002794 s |
| worker 自身 CPU | 9.899154 s |
| 已回收 children CPU | 0.103640 s |
| 子进程组墙钟 | 10.399564499 s |
| launcher 总墙钟 | 10.671804260 s |
| launcher 自身 CPU | 0.586172 s |
| wait4 maxrss | 58036 KiB |
| 采样 RSS 合计峰值 | 59297792 B |

原封套 CPU 30 s、group wall 45 s、outer 55 s、child address space 512 MiB、单项输出 2 MiB、总输出 8 MiB 均保留。wait4 与 worker 累计 CPU 均低于 30 s。跨 session linker 的 PID/start_ticks 与 PPID 闭包受到采样监督；RSS 数字不是 cgroup 聚合峰值，CPU 采样不是内核聚合配额。launcher 自身资源单独列出，未用其 CPU 替代科学进程成本。

每次 fixture/reference、编译、ELF 装载、目标调用前后都有持久 intent/return。当前是完整正常终态；在异常情形中，只有最后 intent 的调用可能已发生，必须只读对账，不能换 key 重试。未观测到的短命后代不能仅由 worker 组消失推断已确认结束。

## 对 WSP 的实际推进

已闭合的是一个可复用的原生分块 proposer 功能门：d=49/147、有限 M/n/K、完整 lambda、实际前驱状态、受控算术与拒绝前缀。仍需在新的明确问题合同下接合问题构造、exact 证书、owner 授权和模型质量验证。header 中的摘要与 expected-header 比较不独立证明整个问题、owner 或历史链的真实性，调用方必须完成这些绑定。

本次没有改变 B49 固定候选在完整 2288 状态上 5 修复 / 86 回退的质量拒绝，也没有重算任何原问题；既有负结果继续有效。

