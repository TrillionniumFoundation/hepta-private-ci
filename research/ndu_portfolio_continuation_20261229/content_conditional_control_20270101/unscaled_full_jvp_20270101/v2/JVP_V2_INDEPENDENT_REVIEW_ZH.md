# 原 unscaled NDU JVP v2 独立数学与冻结源审阅

## 结论与身份

未发现阻断一次预声明有限资格的数学或静态实现问题。前述结论先用于执行前源审；本文末节另记录其后取得的实际回执和独立只读复核，两种证据分开陈述。审阅过程中没有导入候选模块，没有执行资格入口、模型、HIA、owner、native 或任何新的标量求根。

唯一审阅对象为 SOURCE_FREEZE SHA256 `c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831`：6 件、45,615 字节，4 个 Python 模块共 824 行且每件少于 500 行。完整读过 directed_decimal.py、exact_law.py、unscaled_jvp_v2.py、qualify_v2.py、BASIS_PINS.json 和 V2_PROTOCOL_ZH.md。还完整静读了旧严格反例包围的 rigorous_bounds.py，核对其 ln2 正项级数尾界、整数平方根包围和隐式导数界；未执行该脚本。

独立身份记录为同目录 JVP_V2_STATIC_IDENTITIES.json，SHA256 `18dd5a47cb026efc9e7d68f3e276bec3af049010918888ff12ef30c0b171f7f7`。该记录核验了六件源、四件 AST、两份封存参考，以及未执行旧 03df ZIP 的 CRC、七件原件和旧 freeze。新旧冻结的代码差异仅为 BaseException 计时清理及 unfinished_root_attempts 报告字段；数学、阈值和试验菜单未变。

## 精确有限律与一阶链

按合同，Python int/float 先成为有限 binary64 输入字；此后 Fraction.from_float 精确保留字值。令 W=Σw>0，p_i=w_i/W，dp_i=(dw_i W-w_i dW)/W²。精确恒等式 Σp=1、Σdp=0、v=Σp_i y_i²-μ²≥0，dμ=Σ(dp_i y_i+p_i dy_i)，dv=Σ(dp_i y_i²+2p_i y_i dy_i)-2μdμ，足以避免把极小概率先舍为零而遗失大原子二阶矩。Euler 分支还须先精确计算 p_e=hq_e、dp_e=dh q_e+h dq_e、p_0=1-Σp_e、dp_0=-Σdp_e，以及 y_e=V_dest-fee_e、dy_e=dV_dest-dfee_e；目前已读源码遵守此顺序，parallel 与 same-state mark 没有合并。

## 稳定隐式方程与根包围

u≤0，m=1+h(ρ-λ)≥1，A=hλ≥0，L(u)=ln((1+exp(2u))/2)。H(u)=mu+A L(u)，D(u)=m+A L'(u)，L'(u)=2exp(2u)/(1+exp(2u))∈[0,1]。这与原 H=(1+hρ)u+hλ logcosh(u) 完全相同，但不先相减巨大系数项。

由于 u≤L(u)≤0，有 (m+A)u≤H(u)≤mu。对 r=μ-βv/(sqrt(1+v)+1)-hc≤0，唯一根满足 r/m≤u*≤r/(m+A)。源码先保留这一全局包围。对于候选 binary64 值 û，独立向外计算残差区间 R⊃H(û)-r；epsilon=upper(maxabs(R)/m) 给出 |û-u*|≤epsilon。将 [û-epsilon,û+epsilon] 与全局根区间求交，仍包含真根。用于提出候选的舍入点值二分即使不能保持真括区，也只影响能否找到可接受候选，不能替代独立验收。

## 完整方向导数与可检查误差

dm=(ρ-λ)dh+h(dρ-dλ)，dA=λdh+h dλ，d(hc)=c dh+h dc。
s=sqrt(1+v)，risk=v/(s+1)。稳定分子为
N(u)=dμ-β dv/(2s)-risk dβ-d(hc)-u dm-L(u)dA。
真 JVP 为 N(u*)/D(u*)。在已证明的根区间 U 上，向外计算 N(U)/D(U)，并证明 D(U) 下界严格为正；返回浮点 ẑ 到该区间两端的最大距离即是其真实导数误差上界。这个直接区间方案避免用很大的 A 全局 Lipschitz 常数把可验证反例一律拒绝。比较门用精确有理阈值的向下端点，所以不因阈值向上舍入放宽验收。

## Decimal 假设与保守拒绝

基本四则运算显式使用 FLOOR/CEILING Context。Decimal sqrt、exp、ln 的近值舍入契约来自 Python 3.12 官方文档与 mpdecimal 官方算术文档；对非特殊端点，再通过对应精度 Context 的 next_minus/next_plus 外扩，不能把 ROUND_FLOOR 传给超越函数就当作已经定向舍入。所有符号变化和绝对值必须避开隐式环境精度；源码采用 copy_negate/copy_abs。

当 u≤-2048 时，exp(2u)≤2^-4096，L 位于 [-ln2,-ln2+2^-4096]；这一解析尾界保留了非零上界。靠近零时用 0≤logcosh(u)≤u²/2 与直接表达区间相交，所需精度不足仍拒绝。固定 96 位精度及固定迭代预算只保证“通过验收的输入子域”；不得声称所有 finite binary64 输入都会成功。无法表示的输出、区间不够紧或预算耗尽须拒绝并保留此前工作。

## 使用边界

这是所声明代数节点的方向导数接口，不验证方向在非负率/费用、Euler 容量等边界上的可行性，也不因为 β 非负就证明均值方差算子单调。它不自动求解离散 argmax 的导数，不提供模型参数到 V/q/fee 的上游链，更不等于 Cell→全局最优训练已接通。普通近值残差与既有 v1 的有限中央差分记录均不能升级为全域数值证明。

官方依据：
- https://docs.python.org/3.12/library/decimal.html
- https://www.bytereef.org/mpdecimal/doc/libmpdec/arithmetic.html

## 多时期与固定目标边界

每个节点的区间只针对该调用收到的精确 F64 输入字。若多时期驱动逐层传递返回的 F64 value/JVP，后续节点不会自动包含此前节点的近似误差；末层区间不能直接冒充整条理想实数递推的端到端区间。旧 Decimal80 全路径与中央差分可继续作为有限诊断，但严谨的组合误差仍需逐层传播或接受区间输入的额外接口。profile 的方向用于验证完整一阶链，不授权改变固定价格、风险偏好或原实验目标。

## 冻结资格和工作口径

协议预声明调用 v2 的五个旧基点（多时期展开共十个节点）、三个 v1 反例与两个数值拒绝案例，共十五次求根尝试，期望十三次通过误差门、两次保守数值拒绝；另九个接口非法输入必须在零求根尝试时拒绝。这些是预声明要求，不是本审阅声称的实际结果。旧一百八十根记录保留，尤其其中一百七十个 Decimal 参考逆根不重新执行；五个基点使用封存 forward/四十个中心差分作比较，三个反例使用独立有理包围。

每个根最多三百八十四次点残差提议、二十五次 H guard 和二十五次 JVP guard。超越函数计数已移到每个实际端点调用尝试前，0/1 恒等分支不计函数调用。此次复核发现的超时计时缺口已修正：_entry 对 BaseException 也累计 call_seconds 后原样上抛；不能将未完成根伪报为数值拒绝，实际报告另列 attempts−accepted−rejected。60 秒闹钟用于资格计算主体；源/参考读回及结果保存的外围工作和整个进程墙钟不能用 root_seconds 替代。输出 create-only，前后核源和参考 hash，无自动重试。

旧 v1 的有限样例通过记录不撤销，也不能覆盖其已观察到的数值错误。v2 是否在声明案例上实际满足所有门，需要独立读回新结果；即使全部满足，也仍是有限标量算子资格，不是模型质量、全局控制最优、Torch/native 接线或全时期误差资格。

## 实际资格与独立只读复核

实际结果 RESULT.json 为 234,308 字节，SHA256 `b0df885406bcf9cc776b3d53283a1c4e3e42a32061d175833e8cc2d34f0f2bfa`。资格器报告 Python 3.12.16、elapsed_seconds=0.16016308400139678；这是其声明计时范围，不是模型训练或整个进程的墙钟。实际十五次尝试中十三次通过、两次数值拒绝；九次非法接口输入均为零求根；unfinished_root_attempts=0，fatal=null。前后六件源与两份参考身份一致。

独立 readback_v2.py 没有导入候选模块，只对已保存的数字和身份作精确 Fraction 比较：逐一检查十三个节点的根/JVP 区间、报告误差上界与向下容差的关系；将三个反例输出与独立有理包围比较；核两次数值拒绝无返回值、无成功 guard，九个零根拒绝、逐例工作总和和 node-only 声明。该只读复核通过，未重算任何中央差分、H 残差或标量逆根。

| 旧失败案例 | v2 value / JVP | 独立严格参考的两者误差上界 |
| --- | --- | --- |
| rho=lambda=2^50，相消 | −1048575.9738898545 / +1048575.9738898545 | 均小于 4.206×10^-10 |
| rho=lambda=2^53，相消 | −1073741823.7911189 / +1073741823.7911189 | 均小于 2.758×10^-8 |
| 权重 2^1000 与 2^-1000，大原子二阶矩 | −0.20710678118654752 / −0.20710678118654752 | 均小于 7.175×10^-18 |

最后一例的 F64 概率诊断仍把第二个概率显示为零，但 exact variance 与独立参考精确一致，该诊断未用于计算。两个预声明拒绝的实际原因均为 proposal_stalled_without_certificate：一个真根超出 F64，另一个真 JVP=0 但固定精度区间不能分辨大项相消；没有把后者强制写成零梯度。

真实工作记录：642 次 point residual/提议迭代，55 次 H guard、15 次 JVP guard，38 个精确矩原子、412 次输入 word 转换；proposal exp/log 为 480/495 次，interval exp/log/sqrt 端点调用为 108/138/24 次，尾包围 16 次。root_seconds=0.10993486398365349，call_seconds=0.11543759200139903。新参考逆解、模型、Torch、native、HIA 和 owner 调用全部为零。

独立实际读回记录 JVP_V2_ACTUAL_READBACK.json 的 SHA256 为 `cae0c2f12d59117d3a0dcff4494e9c66b80f7fa86695085c266830e8ca5064c8`。这里闭合了所列有限案例的节点数值验收及三种旧错误机制的回归；仍未宣称完整浮点域必成功、整条多时期值/JVP 区间、模型质量或控制最优性。
