# 有限联合质量敏感性：精确有理数前置模块 V1

状态：SOURCE_ONLY_DRAFT_REVIEW_REQUIRED。所有 Python 文件均仅作为文本编写；未导入候选、未做 AST、未构造 fixture、未计算有理数结果、未执行根、自动微分、模型或科学任务。

## 1. 固定范围与最小 API

本版本只处理一个已声明动作的有限联合条件模型。隐藏状态数 N 和联合观察数 Y 均在 1..4；固定值域 M=4。K[x][x'][y] 是一个联合核，不把各模态似然相乘。输入的 C_y 在本次方向上固定，不接收调用者给出的 critic 梯度，也不支持 C 的显式参数方向。

公开函数是 directional_moments(spec, *, deadline_ns, operation_limit=4096)。spec 必须是同模块的 JointDirection，所有容器必须为固定形状 tuple，全部数值必须是精确 Fraction；每个输入分子绝对值和正分母均最多 64 bits。bool/int/float 不能代替 Fraction。检查位宽在 gcd 之前。观察 ID 只是独立的有限符号身份，不证明物理信息语义或校准。

输出为完整不可变 SensitivityResult，包括各分支 m、dm、q、dq、正支持 posterior、由 C 实际算出的梯度与伴随、零支持方向 posterior，以及总体一阶矩/二阶矩/方差和它们的单侧方向导数。正常结果固定 DENY_ALL，physical_calibration 与 full_host_cost 均为 null。没有 NDU 逆函数、风险平方根、概率估计器、更新优化器或实际 owner 接线。

## 2. 局部可行性不是仅检查和为零

输入还包括正有理半径 0<tau<=1。准入检查：

- b>=0、sum b=1；K 每一旧状态行非负且对 (x',y) 求和为 1。
- sum db=0；dK 每行对 (x',y) 求和为 0。
- b+tau db 和 K+tau dK 的每个坐标都在 [0,1]。
- 每个 C_y[i][j] 在 [-4,0]。

对 0<=t<=tau，b(t)=b+t db 和 K(t)=K+t dK 是起点、终点的凸组合，所以整个右侧仿射路径都合法，而不只是其切向和。由此导出的模型
m_y(t)=b(t)K_y(t) 是二次多项式；其一阶系数是
dm_y(x')=sum_x[db(x)K(x,x',y)+b(x)dK(x,x',y)]。
实现计算这个真实乘积方向，没有遗漏归一化参数化之后的 tangent，也不声称能验证上游参数化本身。

特别地，若 m_y(0)=0，则局部非负性推出 dm_y 的各分量非负。实现对此再次检查；对零质量分支不能允许任意带负方向后验。

## 3. 固定二次 critic 的闭盒及正质量公式

v_y(p)=p^T C_y p。因为 p_i p_j>=0 且 sum_ij p_i p_j=1，所有 C 系数在 [-4,0] 就保证整个 simplex 上 v 在 [-4,0]，不只保证当前点。C 不必对称：
g_i=sum_j(C_ij+C_ji)p_j。
代码由固定 C 直接构造这个 g，绝不信任调用者的梯度标签。

q>0 时 p=m/q。候选使用已审 Mass-adjoint V2 的
psi1=g+(v-p·g)1，
psi2=2vg+(v^2-2v p·g)1。
分支原矩为 qv、qv^2，方向为 psi1·dm、psi2·dm。二次齐次性还给 p·g=2v，但源码保留完整表达式并只计算一次 p·g，便于审阅非对称 C。

所有分支先完成再求和：
mu=sum qv，s2=sum qv^2，variance=s2-mu^2；
dmu=sum d(qv)，ds2=sum d(qv^2)，dvariance=ds2-2mu dmu。
实现检查总体 sum q=1、sum dq=0、variance>=0 及 mu 的盒域。只有得到整份结果后才返回；失败不返回半份敏感性表。

## 4. 零支持的三个不同事实

q=0 时，普通后验、普通 critic 值和普通质量梯度均标 null。

- 若 Q=sum dm>0，方向后验是 dm/Q；候选真实计算 v(dm/Q)，返回第一矩方向 Qv、第二矩方向 Qv^2，并明确标为 FIRST_ORDER_SUPPORT_BIRTH。
- 若 Q=0，非负 dm 必为零。统一 |v|<=4 给两矩的一阶方向均为零，标为 ZERO_FIRST_ORDER_MASS。
- 后一标签不表示该分支在附近永远不出现。b(t)K(t) 可以在 t^2 阶产生新质量；本版 P06 保留这个现象，而不把它记成“无支持变化”。

由于 C 固定，v 是 simplex 上的多项式并具统一连续性，本模块满足 Mass-adjoint V2 修正后的零支持条件。它没有支持任意共同变化 C(t)，因此不能借此绕过原 moving-bump 反例。真实观察落在物理模型零支持处的 SUPPORT_MISMATCH 仍属于外部执行合同，当前函数没有“继续执行”权限。

## 5. 独立参考不是再次计算伴随

qualification_reference/polynomial_reference.py 不导入候选。它先独立卷积 (b+t db)(K+t dK)，得到每个 m_y 的 0、1、2 阶多项式系数，再展开
A_y(t)=m_y(t)^T C_y m_y(t)，保留 0..4 阶系数。

正支持下直接使用商式
P1=A/q，P2=A^2/q^3，
dP1=(A' q-A q')/q^2，
dP2=(2A A' q-3A^2 q')/q^4。
这些表达式不构造 normalized critic、g、psi1 或 psi2。

零支持而 Q=q'(0)>0 时，A0=A1=0；令 A2 为 t^2 系数，直接取 dP1=A2/Q、dP2=A2^2/Q^3。q0=q1=0 时，合法多项式满足 A0..A3=0，所以两矩的一阶方向为零。参考仍保留 q2，能确认 P06 确实是二阶新生。

未来资格先完成并封存全部 26 次候选调用的输入、原结果/原异常和计量，之后才导入参考并对 8 个正例逐项作 exact Fraction equality。没有 Decimal 容差、有限差分步长或浮点“接近即通过”。参考只服务冻结正例，不是第二套通用输入准入器。

## 6. 操作计数与截止边界

计数单位是源码明确记录的 primitive attempt，不是 CPU 指令、MAC、FLOP、原 native W 或实际费用。每次 require、输入 Fraction 校验、比较、加/减/乘/除以及 finish 各记一次；dot 的 shape require 及内部逐项乘加均计入。构造容器、索引、bit_length/gcd 的实际宿主成本没有换算成这个标量，仍由未来外层计时覆盖，完整费用当前未知。

最大合法形状 N=Y=4 且四分支均正质量时，逐行纸面计数为：

| 段 | attempts 上界 |
| --- | ---: |
| 所有形状、标识符、201 个有理输入、归一与端点检查 | 1170 |
| 每个正质量分支 | 278 |
| 四分支后的质量/切向检查、六个总体值及最终门 | 39 |
| 合计 | 2321 |

零支持分支的工作不超过正支持分支。默认上限 4096；拒绝触发的最后一次 attempt 已先增加，因此 WORK_LIMIT 的 attempts 可以等于 cap+1。completed_branches 仅统计完整结果已经加入内部列表的分支。固定 R17 用 P08 和 cap=1500，应在第二分支的质量构造中于 attempt=1501 拒绝，completed_branches=1；没有返回任何部分结果。该预期目前仅来自纸面计数，必须由未来一次资格实证，不能提前记通过。

每次 attempt 检查持久 expired 标记和 monotonic 截止；每次调用的 effective deadline 不晚于开始后 5 秒，并在最终 snapshot 后再检查。没有 broad exception 吞外部 TimeoutError。整数/gcd primitive 内不声称可抢占，实际进程的强制时限及输出写入后的最终 elapsed 门仍必须由独立运输层提供。R18 仅预先到期，不能被宣称覆盖正在运算时的晚到 timeout。

参考自有计数和时限，不复用候选 Work。N=Y=4 全正支持时，其卷积/多项式/商式的有理加减乘除上界为 2569；参考比较与宿主检查不混入候选单位。参考硬上限 8192，未来最多 8 次。不能用两个不同计数口径作速度或公平预算结论。

## 7. 位宽上界与有限算术

设 D 为 b、db、K、dK 全部输入分母的乘积。最多 136 项、每项 64 bits，所以 D<2^8704。设 E 为全部 C 系数分母的乘积，最多 64 项，所以 E<2^4096。这些量仅用于纸面上界，核心不计算巨大的共同分母。

所有 m、dm 坐标可写成整数除以 D^2。正质量 q 的整数分子 Q<=D^2；零支持第一阶 Q 的绝对值不超过 2^70 D^2，因为各输入方向绝对值小于 2^64、N<=4。给每个活跃分支取相应正整数 Q_y，其他分支取 1，则每个 Q_y 最多 17478 bits。令 P=product_y Q_y，最多 69912 bits。

正质量或方向后验的各分母均整除 Q_y。各固定 C 的分母整除 E，因此 v 的分母整除 E Q_y^2，g 的分母整除 E Q_y，psi1 整除 E Q_y^2，psi2 整除 E^2 Q_y^4。逐项部分和也满足相应共同分母界。

总体量的分母分别整除：
mu: E D^2 P；
s2: E^2 D^2 P^3；
dmu: E D^2 P^2；
ds2: E^2 D^2 P^4；
variance: E^2 D^4 P^3；
dvariance: E^2 D^4 P^4。

最大分母位宽不超过 8192+34816+279648=322656。|g|<=8、|psi1|<=20、|psi2|<=144，且 |dm_j|<2^67，推出总体导数及所有这些部分和的绝对值小于 2^80；再留一位，生产结果及中间的已约分有理数不超过 322737 bits。端点准入另含 tau 的最多 64-bit 分母，远小于这个上界。

固定 MAX_RESULT_BITS=524288 因而保守覆盖该输入域的正常算术；任何超界仍显式失败，不截断。原始 Fraction 加法交叉乘积至多 2*MAX_RESULT_BITS+1 bits，乘除及比较交叉乘积至多 2*MAX_RESULT_BITS bits。前置位宽门在大整数运算之前，后置门检查精确约分结果。该证明依赖标准 Fraction 的精确整数语义，不是一次实测时间保证。

独立参考保留的最高多项式系数分母整除 E D^4；其幅度可比一阶返回值大，但用输入方向的 64-bit 界仍小于 2^270，故也远低于 524288-bit 门。商式返回值按上述相同数学对象的分母界控制。

本 API 返回 Python 对象，没有声称任意合法大分母结果都能装入某平台单文件帽。未来 8 个固定正例为 dyadic 输入，通用分母可取 D=2^63、E=4，以同一证明可得每个返回有理数少于 4096 bits；这才是其小型资格交付格式的预声明依据。全域序列化上限、物理 retained、owner 原子提交不属于本模块已经闭合的能力。

## 8. 范围与依据

当前仅有声明的有限联合模型。重复 sensor 的两个观察符号保留其真实声明的共同两原子分布；将它改成四个独立原子会改变风险，不能当同一模型。模块本身不具有验证物理相关性、自然样本、encoder 状态充分性或 learned critic 的能力。

新旧模型的真实生成律、历史/抽象可识别性、完整失败/计算费用及选择有效事件仍按原理论分别要求。这个 exact 前置模块不授予重用旧校准数据、停止实际 owner 或变更执行计划的权限，也不把理论导数等同于已接通的 HCSN/全神经训练。

直接依据：
- BELIEF_MASS_ADJOINT_V2_ZH.md，blob 624fa616044dac18d7280c60a4d2cf120c29118f，SHA256 4f03a232342ab1ef2b997151b4673f8dceb82dd4f93fffb3317487477be703e6。
- 该稿独立 delta peer，blob fc667e6206d3e3e113677d7b62c21f7da29439b5，SHA256 e0ca461db17b70697ed61d393bedfff92cb709eb99fe97a0b410a588d736f8f4。
- 原 V1 独立失败 peer，blob fcc369178793ad2c057f25eb39e695b286ec3fa3，SHA256 956c6ff5215a9302e1afb3d0e1c7103e109c47d5ad8e8cd65e4af3035f5a0035，保留 moving-bump 条件缺口。
- LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md，blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e，SHA256 1190436ffdcf26e257107f4c28de362539901bd3e0691b0eed89c132307421fe；只用于物理 P 与预测 Q/校准范围边界。

本版本尚待 ROOT 完整源码审阅。没有 AST/import 通过声明，没有实际资格报告，没有 provider 或 Git ref 操作。
