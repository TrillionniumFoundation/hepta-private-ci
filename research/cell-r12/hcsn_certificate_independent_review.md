# HCSN 点证书与固定被动块证书：独立只读复核

## 1. 结论与恢复状态

已完成的独立审阅支持三项不同范围的结论：

1. 对冻结 v2 的两条路径，完整放宽 self-family 不存在任何正路径权重使一步诱导范数的统一因子不大于 1。这严格强于原 96 个 uniform fallback 的失败，但只排除这两个路径范数类。
2. 对固定且独立钳定的被动驱动 u=0，同一实数参考算子 A(0) 的 16 步 TV 范数至多为 1999/2000；有限提升可构造使该固定算子一步严格收缩的范数。因此第一项不能扩大成“没有任何收缩范数”或“模型不稳定”。
3. 对固定实数参考的全部允许驱动，K={s∈Δ28:m_active≥9/25,age1≤2/5} 是包含原初始化的凸不变域。其常数已在恢复后独立核验；这不是 K 上的收缩证书。

本记录恢复自工作区丢失前已实际完成的源读取和工具输出。首次审阅的完整结果 JSON 为 SHA-256 `47c85f23c282d1a493b5b3eb382e2946a163bbb5aa5a54a32825881b0bfd251b`；后续加入可达域检查时写入遇到 ENOSPC，部分 JSON 不作为证据。恢复后成功的新结果已另核摘要，见第 8 节，不能假称仍是此前的原字节。

已只读核对 contract.py、verify.py、PROTOCOL.md、backend.py、TABLES.json、新证书程序及结果；在原模型对象补取后，又完整阅读 model.py。独立存档复核从已存 A 区间重新构造显式 P/B、两份下界、整数证人、四次矩阵平方和全部列对重叠，没有 import 或执行证书程序、原 geometry、模型、LP 或训练。区间几何正确性仍依赖已审的原实现及数学前提，不是第二套独立几何实现或形式化验证。

## 2. 精确身份

历史 carrier：`5824e1a5f23f7d7e735dd3bec8f9b6db2514ee4b`。

| 对象 | 精确路径/版本 | Git blob / SHA-256 |
|---|---|---|
| 固定表 | carrier 的 qualification/decentralized_learning_20261206/hcsn_interval_gain/export-attempt-01/TABLES.json | blob 0993ee42752389f1f44ce81e382726c85e4392ec；SHA-256 536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79 |
| contract | carrier 的 qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/source_v2/contract.py | blob f4a1c48a3420d8e19fcfb2b5a5bfb32ca6e88637；SHA-256 35e6bb32f5eec299f1ded9000484b76931ab3cdf2681a88ca0873c5c6f8f8e9c |
| geometry/原验证器 | 同目录 verify.py | blob 194f2842efdfaa66d9a665e1e8768ddbf1945f20；SHA-256 909c24eb01c587e68fd8af0a754f49a8d53a6b9b45103488a876a5f717e10b4b |
| 声明域 | 同目录 PROTOCOL.md | blob 7fcacbcc200e468f4606eca9e68aa65ba3182ca4；SHA-256 25edd331d6194c51974eb17d8a609ebeb26144541df03c782030dac1f4dace82 |
| FP32 backend | 951e6f06b6b5a0595a3714df7767426f8e71c546 的 qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py | blob 46cf2c980f9017da7ea00bd606e6543fb7e4654f；SHA-256 fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696 |
| 原 model | 同一 upstream 的 qualification/hcsn_continuation_20261205/dynamic_network/model.py | blob 63dba78acc3178977c90627c2fd671896a35d0a5；SHA-256 e24dd3073101785d361a573b9d548a0c766089c867789483696e960e0ea4193a |
| 已审证书程序 | research/cell-r12/hcsn_certificate_followup.py | SHA-256 0dd179e996e2291bf5ba5da4ace8aed2ecb1325f41c1a361b87d35e81bac87db |
| 已审完整结果 | research/cell-r12/hcsn_certificate_followup.json 的可达域新增之前版本 | SHA-256 47c85f23c282d1a493b5b3eb382e2946a163bbb5aa5a54a32825881b0bfd251b |
| 存档 A 区间 | passive_A_enclosure 的紧凑 JSON 编码 | SHA-256 fd9e55521416a352726e3c5eb15f2026d6b7433b630cd0ce2dd0a459e0d614cc |

前五个历史对象均按实际字节核对 SHA-256。固定表 binary32 被独立解码：六个 seed 的 frozen/program16_11 recurrence 两两相同，六种完整 recurrence 不同；48 个 self 三元组及其 c=F w_self 也分别不同。没有把重复 parent family 当成独立 self 参数。

## 3. 原始状态转移与所有 48 个 self-family 的共同点

model.py 固定 DT=.025、DELAY=2、CELLS=8、INPUTS=5，默认 grid=26；其 HCSN initial/step 与 backend32 的对应分支一致。固定表为 26 active + 2 age，age0=26、age1=27。reset 的精确非零项为 r[2]=1/4、r[7]=1/2、r[12]=1/4；两个 age feature 三元组位值完全相同。

将 backend 的运算按声明的精确实数参考解释：

\[
A(u)=\begin{pmatrix}R(u)&r&0\\0&0&1\\f(u)^T&0&0\end{pmatrix},\quad
R(u)=(I-hQ(u))^{-1},\quad f(u)^T=h\,\mathrm{down}_0(u)R(u)_{0,:}.
\]

up[25]=0，唯一 active 逃逸是 index 0 的 down rate。Q 的列和给出 1ᵀ−1ᵀR=fᵀ。非负 rates 的 resolvent 非负且列次随机；加入 reset 与 age shift 后 A 非负且列随机。这是 TV 证明的数学前提；区间列和“包含 1”本身只是必要的一致性检查。

geometry 将 A′ 全部初始化为零，只写 active 输入列，因此两个 age 输入列严格为零；新程序还逐项检查两列区间端点都为零。原协议独立放宽为 u∈[-30,30]、s∈Δ28，参考 self Jacobian 为

\[
J(u,s)=A(u)+[1-(u/30)^2]\,[A'(u)s]c^T.
\]

于是对全部 48 个 c，J(0,e26)=A(0) 精确成立。这不是近似，也不依赖反馈大小；同一 passive 点属于各个被审的放宽 family。

## 4. P/B、转置和严格下界反证

π0=(0,…,27)，π1=(27,26,0,…,25)。P 的第 i 行求前 i+1 项的和；B 的第 j 列是 e_(πj)−e_(πj+1)。独立整数运算确认 PB=I27，BP 在 Z={z:1ᵀz=0} 上是恒等。

对 N_w(z)=Σ_i w_i|(Pz)_i|，令 T=PA(0)B，则

\[
\|T\|_{1,w}\le q\quad\Longleftrightarrow\quad |T|^Tw\le qw.
\]

转置方向正确：这是加权列和，不能把权重直接混作全回路加权最大范数的行和证书。

程序先对有符号 T 做区间投影，再取绝对值下界并向下量化为 10^-6，得到 0≤L≤|T|。L 是下界，不是证明稳定所需的上界 M。独立重算两份完整 L、证人和余量均与存档一致。

| 路径 | v 正支持数 | 正支持上的最小 (Lv)i/vi | 最小整数余量 100 L_num v−101·10^6 v |
|---|---:|---:|---:|
| 0 | 27 | 13860072333/13283000000 ≈1.04344443 | 44424233300 |
| 1 | 14 | 41377004983/34610200000 ≈1.19551476 | 0 |

第二份的 13 个零坐标不妨碍反证。对任意 w>0，非零 v≥0 保证 wᵀv>0；若存在 q≤1 满足条件，则

\[
q w^Tv\ge w^T|T|v\ge w^TLv\ge\tfrac{101}{100}w^Tv,
\]

矛盾。无需依赖浮点特征值、LP infeasible、有限权重上限、旧 q 网格或 uniform fallback。

## 5. 固定被动 16 步正证书与有限提升

独立重算从 A 区间的非负下端点开始，使用三重整数循环做四次矩阵平方，每次向下除以 S=2^192。非负乘法保序，所得矩阵逐项不大于真实 A(0)^16。这里没有计算 |PAB|^16。

全部 378 个不同列对的重叠与存档相同，最小 pair=(6,25)，下界为

\[
\frac{3572471146416983834051501129329916247606221057790680333}
{6277101735386680763835789423207666416102355444464034512896}
\approx0.0005691274886110975>1/2000.
\]

由列随机矩阵在 Z 上的 TV 系数公式，∥A(0)^16∥_(TV,Z)≤1999/2000。严格有理数检查确认 ρ=39999/40000 满足 ρ^16≥1999/2000。定义

\[
N_*(z)=\max_{0\le j<16}\rho^{-j}\mathrm{TV}(A(0)^jz).
\]

将指标平移一位，对第 16 项应用块界，就有 N_*(A(0)z)≤ρN_*(z)。又因 A(0) 在 TV 上非扩张，TV(z)≤N_*(z)≤ρ^-15 TV(z)，ρ^-15≈1.0003750750106262。

该等价范数仅针对固定被动 A(0)。A(0)^16 不是任何实际 self-feedback 轨迹 Jacobian 连乘的资格，也不覆盖任意 u_t 的切换乘积。

## 6. 可达域与实际 FP32 的界限

e26 属于原协议完整单纯形，使用完整 Z 的环境切空间符合其声明。但 model/backend 的 HCSN 初始化是 (reset,0,0)。在该实数参考、有限 drive 和正内部 rates 下，非零非负 active 质量经 R 后仍为正，随后加非负 reset·age0；由初始 active 质量为 1 归纳，任何有限步均不能到达纯 age 顶点。这一论证不是 FP32 下溢/舍入分析。

证书作者另加入一个更强的全 u 可达域下界。根恢复固定对象后，本审阅只对新常数做了首次成功的独立 Fraction 重算，没有重新执行 geometry 或矩阵证书：

- B(p)+B(-p)≤2+|p| 给出 Λ=2D/dx²+max|ref−force|/dx+30D/(dx·top)。
- active resolvent 保留至少 c=1/(1+hΛ) 的原 active 质量：由 m=Σv+h·down0·v0≤(1+hΛ)Σv，得到 Σv≥cm。
- 固定表给出 Λ=5216289215470202991128/196450444336297181551，约 26.552697465731388；c=982252207044787437568/1634288358978562811459，约 0.6010274757501787，严格不小于 3/5。
- 因而 q_escape≤(2/5)m，a1′≤2/5，且 m′≥(3/5)m+a0≥(3/5)(1−a1)≥9/25。
- 因此 K={s∈Δ28:m_active≥9/25,a1≤2/5} 为包含初态的凸不变域。该证明不能升级成 K 上的收缩证书；它只进一步排除把全 Δ 的 age 点反例当作原轨迹结论。

所有系数取 binary32 bits 的精确实数；连续 Bernoulli、连续 tanh 和精确线性求解并非实际 FP32 程序。backend 还包括 abs(z)<1e-3 的 Bernoulli 分支、中间舍入、Thomas 消元舍入和实际质量误差测量。本审阅没有完成逐操作误差包络、浮点守恒/非负性、实际 FP32 导数或长期误差预算。

两项证书不覆盖跨 Cell、异步、版本切换、reset/split 迁移、持续训练、真实任务收益或 RSI。第一项不是实际非线性不稳定；第二项不是 nonlinear self-family 获得共同收缩范数。

## 7. 独立执行与成本

工作区丢失前，独立存档复核实际退出 0，CPU 0.048603242 秒、wall 0.051671909 秒；仅包括摘要/JSON读取和整数重算，不包括来源获取、阅读和作者原证书运行。另做了直接 binary32 解码和 48 self 唯一性检查。新增 geometry、模型 forward、训练、episode、LP 均为 0。

恢复后的独立常数校验退出 0，CPU 0.002101787 秒、wall 0.007947142 秒，包含 Git 对象读取但不含子进程 CPU；它另核 TABLES 原 SHA 和 model.py 字节 SHA，没有重新计算 A、L、矩阵幂或模型输出。此前失败创建进程和未派发的尝试没有被记作成功校验。

原证书作者的运行成本必须由其完整结果和说明提供，不能把此次复核算成独立模型实验。恢复重生的完整 JSON 已按第 8 节核对新身份，不覆盖此前已观察记录。

## 8. 恢复后的最终源、产物和说明核查

已完整只读阅读恢复后的 [检查器](hcsn_certificate_followup.py)、[主说明](hcsn_certificate_followup.md) 和 [恢复回执](hcsn_certificate_recovery_receipt.json)，并读取完整 [结果 JSON](hcsn_certificate_followup.json) 验证摘要。对应身份为：

| 对象 | 本次核对的 SHA-256 |
|---|---|
| 恢复后的检查器 | 27316a6c1124d976cb1bce27286db03219a978bf18acd84ae2a5e97c5d343411 |
| 恢复后的完整结果 | 4061aa3af09a82d56cde0804f50fbf4e15fcb76083b39282bf78ef474a3d6450 |
| 本次阅读的主说明 | db4c71d4b6eb55a15ce30424266b1ba5d17cd963d5cfb6657d71d74ec7eb1193 |
| 新结果中的 A 区间 | fd9e55521416a352726e3c5eb15f2026d6b7433b630cd0ce2dd0a459e0d614cc，与此前一致 |

新程序的路径投影、证人检查、四次非负矩阵平方与 block/lift 算术保持原逻辑，增加了非负区间和列质量必要检查以及 `invariant_domain` 的精确常数计算。新 JSON 的 Λ、c 与第 6 节独立 Fraction 结果逐项相同。此次仅核新增逻辑、身份与数值字段；遵照恢复任务范围，没有再次计算已经审过的 A、L 或 16 步矩阵幂。

主说明的三项结论、实数/FP32 区分、历史 uniform 与新全部正权重排除的区别、失败写入与恢复新执行的区别均成立。其 K 上 104 个顶点的后续约化也正确：aggregate 多边形有四个所列顶点，每个的正 active 质量分配到 26 个坐标之一，共 104 个；J 对 s 仿射，因此固定 u 时诱导范数的最大值可在这些顶点检查。它仍是尚未执行的新资格方向，不能替代连续 u 覆盖。

恢复回执报告 exit 0、一次新 geometry、自身 CPU 0.453722542 秒、内部 wall 0.470602995 秒；这是作者的 recovery run，不是本审阅者重新执行模型或证书。ENOSPC 的 exit 1 继续单列为失败。格式回执在本次读取时仍为 pending，审阅不冒称已完成该格式步骤。

没有发现需要阻断上述三项限定数学结论发布的错误。未完成的真实 signed self-family、时变乘积、跨 Cell、FP32、迁移及任务收益目标保持开放。
