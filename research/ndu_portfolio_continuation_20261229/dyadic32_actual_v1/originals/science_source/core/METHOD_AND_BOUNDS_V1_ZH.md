# 两个合法端点到 Python JointDirection 的有界表示桥

状态：SOURCE_ONLY。作者只读原件、写源码及核文件身份，没有导入本包、生成 fixture、量化端点、调用后端准入、参考、NDU 根、模型或原生程序。本文是实现依据，不是独立源码验收或实际通过记录。

## 1. 任务与固定范围

本包只处理同一声明状态、联合观测顺序下的两个合法有限端点。状态数 N 与联合观测数 Y 均在 1 至 4。每个端点有信念 b、联合核 K[x][j][y]、二次 critic 系数 C[y][i][j]；b 和每个 K[x] 的完整 j,y 行必须非负且精确和为 1，C 的每个系数在 [-4,0]。所有数值是规范的 Python Fraction，不接受 float、bool 或用归一化修补非法行。

输入声明参数步长 tau=2^(-r)，网格 Q=2^q，其中 q>=1、r>=0、q+r+3<=64。参数语义、两个 encoder/generator/emission/critic generation、联合观测语义摘要分别保留。创新标识和摘要只是绑定字段；代码不据它们证明端点来自真实物理生成器，更不据此授权执行。

返回对象的 backend 是原冻结 joint_mass_trainable_critic_v1.contract.JointDirection 的名义类型。原四文件依赖逐字复制。本包只构造该对象，不调用原 validate 或 directional_moments。它保留 execution_authority=DENY_ALL、full_host_cost=None、physical_calibration=None、upstream_error_evidence_verified=None。

受信调用假设为单线程、调用期间源对象不被外部绕过 frozen dataclass 修改。没有插件回调、文件输入、网络、owner 或执行租约。真正来源、任务一致性、物理误差、付费及事务权限仍须由外层独立验证。

## 2. 端点量化与割线的证明

对概率行 p=(p_i)，先取 a_i=floor(Q p_i)，再令 R=Q-sum(a_i)。因 p_i>=0 且总和为 1，R 是整数，0<=R<d，其中 d 是行长。按小数余数降序分配 R 个单位；相同余数保持原索引次序。代码使用最多 d(d-1)/2 次比较的稳定插入排序，而不按 Q 循环。

每个坐标满足 |a_i/Q-p_i|<1/Q，整行 L1 误差<d/Q。若 p_i=0，则其余数为 0；R>0 时正余数的个数严格大于 R，所以零项不能获分配。实现还逐项断言零支持没有扩大。正项可被舍去，并在 dropped_belief、dropped_kernel 中明确列出。这是各端点分别的支持结论，不禁止两个原端点之间本来存在的支持出生。

对 c∈[-4,0]，使用负幅值 half-up：c_hat=-floor(Q*(-c)+1/2)/Q。它仍在 [-4,0]，绝对误差<=1/(2Q)，恰半格时向更负的系数取整。

两个端点分别完成上述操作后，方向为 d_b=(b_hat_1-b_hat_0)/tau，d_K 和 d_C 同理。因此整个 t∈[0,tau] 的仿射路径是合法端点的凸组合；b、K 方向的行和严格为 0。代码逐字段读回 base+tau*direction=end，另核 b/K 基础质量与切向总和。

未约分概率方向分子最多 Q*2^r；critic 方向最多 4Q*2^r，其 bit_length 不超过 q+r+3。基点 critic 网格分子最多 4Q；Q、2^r 和所有归一化后的后端分子分母均不超过 64 位。故 q+r+3<=64 是此 Python Fraction 入口的充分位宽门；它不是有符号 i64 运算安全声明。

## 3. 宽输入与规范中间量

每个源 Fraction 的分子绝对值与正分母最多 B=524288 位。先检查 exact 类型、位宽和正分母，再计算 gcd 校验规范性；不会先对超帽对象调用 gcd。两个端点至多 264 个坐标，加一个 tau 共 265 个 Fraction。

宽误差以独立 Ratio 对象保留，不能混入 64 位 backend。所有内置宽整数算术在调用前核输入位宽；加减和乘法还检查保守结果位宽，再执行并记录完成。规范化只减少位宽。

固定中间量上界为 I=16*(B+64)+64=8389696 位。依据如下：

- 一行最多 16 个源概率。逐项精确求和，未约分分母不超过 16B 位；分子额外至多 5 位。该界也覆盖尚未通过和为 1 的坏行。
- 单坐标 grid/Q-source 的分子分母最多 B+64 位；至多 16 个绝对误差求和的乘积分母不超过 16*(B+64) 位，分子与最后 Q 交叉比较由额外 64 位覆盖。
- 余数排序只对两个至多 B 位分母做交叉乘法；critic 最大误差比较只交叉两个单坐标误差，不累乘全部 264 个分母。
- 后端只用 64 位 Fraction 与二进网格；其割线读回、行和及六个解析界远小于 I。

I 是本程序具体运算图的保守整数位宽界，不是任意有理数程序的通用界。内部越帽明确失败，不截断、不改用浮点。

## 4. 原语计数与期限

首个冻结版将 operation_limit 固定上限为 65536。早期尚未冻结的 32768 草案未包括完整双份 canonical 字节的编码、哈希和返回留存；本版在首次冻结前将其纳入。没有已执行实验或已冻结门限被修改。

每次 require、整数加/减/乘/移位/divmod/gcd/比较、后端 Fraction 构造、字节编码和哈希调用分别记逻辑尝试与完成。规范 Ratio 的一次 add/sub 为 7 个整数原语，mul 为 5 个，compare 为 3 个。完成后再核时钟。超过 operation_limit 的下一次尝试保留为未完成。

满 N=Y=4 的源码纸面上界可按五组复核：

| 组 | 保守原语上界 | 关键计数 |
|---|---:|---|
| 准入及 source canonical | 10000 | 两端各 1645，入口至多 37，源编码至多 5829，另一个 Q 移位 |
| 两端取整及实际误差 | 12000 | 概率行 d=4/16 的单行上界 128/782；两端概率 6512，critic 3074 |
| 后端与六解析界 | 6000 | 132 坐标各 20，b/K 行和 962，radius 与解析界另计 |
| evidence canonical | 20000 | 网格、坐标误差、12 汇总、dropped 索引、6 界、265 后端 Fraction |
| 固定余量 | 2000 | 元数据、最终快照及保守余量 |
| 合计 | 50000 | 严格小于 65536 |

这些是可复核的逻辑原语数，不是处理器指令数或最终收费。循环索引、容器、bit_length、内存分配以及 Fraction 内部 gcd 都有真实宿主成本；它们不因逻辑计数单列而免费。elapsed_ns 是实测观察字段，完整费用未知时保持 None。

每调用有效期限为 min(调用方 deadline_ns, 入口时间+5秒)。持久 expired 标志、每个 counted primitive 前后检查及最终返回前检查阻止到期后继续正常返回。5 秒是合作期限，不能中断已经进入的单次大整数 gcd/divmod；不保证所有合法 524288 位输入都在 5 秒内成功。未来外层仍须进程/资源监督。

错误仅携带 code 和当时 WorkSnapshot；不返回半个 backend、半份量化结果或部分策略。原始 Python 异常不被 broad catch 重命名。R15 仅覆盖预到期，R16 仅覆盖第二次准入前预算耗尽，不冒称晚期异常覆盖。

## 5. 完整原字节与容量

source 和 evidence 都使用固定有界二进制规范编码：整数为符号一字节、长度四字节及最短大端幅值；Ratio 是两个整数，字符串/bytes 用四字节长度。顺序、维度、原始 joint outcome 身份、generation 和 opaque 上游误差原字节均进入摘要。

不是只返回摘要。返回对象还含 source_wire 和 evidence_wire 的完整不可变 bytes 分块，可由未来外层逐块保留，不需要重跑量化器或重新生成数值。两个 WireIdentity 的 bytes/SHA 对应这些原字节串接。Work 与时间在结果中单独保留，不混入数值 identity。

每个 B 位整数最多 65536 幅值字节。source 至多 265 个 Ratio，加 1MiB opaque 上游证据和固定头，严格小于 36MiB。evidence 的 264 个坐标误差、最多 10 个 I 位行 L1 汇总、2 个单坐标 critic 最大误差、网格、后端和索引合计小于 57MiB，采用 64MiB 硬帽。Sink 在写入和哈希前核容量。

因此两串原字节硬帽之和为 100MiB。这不是 RSS 上界或磁盘 quota；源 Fraction、Ratio、临时大整数及分块对象还占内存。不能直接继承旧 2MiB 单文件或 32MiB 总交付 profile。未来资格/运输必须按固定 fixture 另行定门。8 个固定正例中只有 P07 两个 critic 含满位宽分母；其 source/evidence 各自均小于 512KiB，其余小规模有理 fixture 也受此界覆盖。未执行测量不写成实际大小。

## 6. 误差范围与物理前提

结果保留每个坐标的精确 signed error、每行 L1、critic 最大绝对误差和支持缩减索引。六个统一界分别为 N/Q、NY/Q、2N/(Q*tau)、2NY/(Q*tau)、1/(2Q)、1/(Q*tau)。它们只相对于本次所给端点及其割线，不把真实非线性参数导数等同于割线。

上游 uniformization 的转移/方向误差、真实曲率、固定生成元频率、合法参数路径、观察映射与收费必须独立建立。输入允许至多 1MiB opaque 上游证据并逐字绑定，但不解析或默认验证；upstream_error_evidence_verified 始终 None。完整物理条件核距离、自然校准、参数更新接受及总收费不由本模块证明。

原 dyadic 理论的价值误差可以容忍支持缩减；其梯度比较还要求共同正支持下界等明确前提。不能在 q_y 被舍去为零后继续使用含 1/q_star 的公式而不重新证明该条件。单独的理论 peer 已核纸面命题；它不等于新实现或实际端点已独立验收。

## 7. 原生边界与未完成项

本版目标是 Python JointDirection 的规范 Fraction 入口。ROOT 另读到当前 stochastic_finite_ndu_input.rs 的 count-law 总计数上限为 10^9，terminal/reward ticks 分母为 10^10：即使直接用 2^q 作为总计数，也只能取 q<=29，q=32 不可直接通过；b_hat*K_hat 的联合质量还可能有 Q^2 分母。

所以原生接线需要独立的联合质量计数量化、支持及误差分析，不能把本包输出重标签为 Rust count law。此处也没有声称当前 HIA 整数/缓冲 ABI 已实现有理后端、HCSN、平方根或 NDU。原冻结源、旧实际负结果与 UNKNOWN 全部保持。
