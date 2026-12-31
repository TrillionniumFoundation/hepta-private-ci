# 固定 Q4 的有限候选包围与严格改善记录

状态：源码及纸面证明；本包未执行。本文把已冻结 v2 纸面方案实现为一条新的保存算术路径。它既不重算旧 forward，也不改写旧失败或 HOLD。原文逐字保存在 `PAPER_V2.original.md`；本节补明实际 Stop 费及精确字段连接。

## 1. 同一个目标、同一个策略、同一组原件

令 J(theta) 为原固定 Q4 own 策略在两请求上的外部均值。外部 mu 恒为 `(1/2,1/2)`。theta 属于 `[-1,1]^3`。该策略的 root 选 A，A/e0 选 B，A/e3 选 Reset，该 Reset 的 child 选 B，其余位置 Stop。整个 564 节点 choices 表对 13 个 theta 原字相同；不是逐候选重新求 argmax。

沿用 P=1/2000、h=1/4、beta=1/2、gamma=4/5：

\[
V_s^{\rm Stop}=g_s-P,\qquad
V_s^{\rm Flow}=-P+\gamma G_{h,\beta}^{+}(p_s,(V_{s_i}-r_iP)_i),\qquad
V_s^{\rm Reset}=V_{R(s)}-P.
\]

Flow 的随机 post fee 在风险算子内部；预付 P 在 gamma 外；Reset 不额外乘 gamma。Reset 回同 theta 的 origin 并携带原约定的 raw，固定 history 下 total primitive JVP 只计入一次。这里不重新实现这些公式，而是从父独立保存核已经验证的 own 根值和导数读回结果。

依据完整保留的 positivity 与 d09 原文，现金预算 b 下 own 值在 `[-1-bP,0]`。Stop 合法时 b>=1，故 `g-P>=-1-P>=-1-bP`。Reset 的 child 至少少一个 P 的预算；Flow 的 child 扣除预付及对应 post fee 后给出净 child 下界 `-1-(b-1)P`。由 G+ 的单调、现金平移和 gamma<=1 得同层有限归纳。整个主 profile 中净 child 振幅至多 `1+7P=2007/2000`，故 signed 最优密度满足

\[
q_i/p_i=1-\beta(v_i-m)/\sqrt{1+\operatorname{Var}/h}
\ge 1-\tfrac12\tfrac{2007}{2000}=\tfrac{1993}{4000}>0.
\]

在这个明确固定的参数盒内 G+ 等于合法全支持闭式。所有有限 history 的 primitive 是给定的光滑有理参数化，分母和平方根域有正下界；固定策略不引入 max 切换。因此每条注册线段上的 J 为 C^3。该论证不扩张到真实 hard codec、离散策略切换、未资格的截断阈值或全图 optimal 值。

## 2. 读取哪些数值，而不是假设哪些数值

基点 theta0=0。注册集合为

\[
\Theta=\{0\}\cup\{\sigma a e_i:i=1,2,3,\;a\in\{1/64,1/128\},\;\sigma\in\{-1,1\}\}.
\]

对每个 theta，Q4 保存完整 own 根值区间；Q128 对三个方向分别保存该点的四个 jet 系数区间。三个方向的第零系数都指向同一个 J(theta)。先取四份有效值包围的交集作为 `[L_theta,U_theta]`。若交集为空，拒绝本次消费。

Q128 的 jet 约定是 `derivative/factorial`：第 0 项为 J，第 1 项为偏导，第 2 项为二阶导除以 2，第 3 项为三阶导除以 6。每个 `(i,a)` 还保存整个 `[-a,a]` 上的四个区间系数。其输入 bounds、方向、epsilon、原件 SHA 与全部 symbolic ledger 均由父 reader 和 root actual 准入；本消费者不只读取一个自报的摘要。

记段上三阶正规化系数绝对上界为

\[
B_{i,a}=\max(|\underline j_3|,|\overline j_3|)\ge
\sup_{|t|\le a}|\partial_i^3 J(te_i)|/6.
\]

本文所有区间端点都是从完整 JSON 的约分十进制字符串恢复的 exact Fraction。新程序没有 sqrt/isqrt，也没有把浮点差当误差证明。

## 3. 中心差分只能在保留截断项后收紧导数

对 f(t)=J(te_i)，Taylor 在两侧各取二阶展开，三阶余项各不超过 `a^3 B`。相减再除 `2a`，得

\[
\left|\frac{f(a)-f(-a)}{2a}-f'(0)\right|\le a^2B_{i,a}.
\]

端点不精确时，先以区间相减得到

\[
I_{\rm CD}=([L_{+},U_{+}]-[L_{-},U_{-}])/(2a),\qquad
I_{\rm FD}=I_{\rm CD}+[-a^2B,a^2B].
\]

这样保留了端点包围误差除以 `2a` 的影响。不能先取端点 midpoint 再只加 Taylor 项。必须用整段 `[-a,a]` 的 B；只有正半段的证书不足以证明中心差分界。

消费者先用父原方向 0 的两个 value 区间逐字段重建原 `finite_difference_bounds`，包括原 direct、交集、theorem 字符串。随后允许用本次交叉收紧的同一值区间得到更窄的 `I_FD`。基点第 i 导数最终取以下有效区间交集：Q128 基点方向 i 的 j1、Q4 moment JVP、Q4 reverse q/psi、两个步长各自的 I_FD。交集为空则整体拒绝。

这是两个有效误差证书的合并，不把“两个浮点导数相近”当作准确性依据，也不把仅有交集这一必要条件单独当独立证明。

## 4. 每个候选的三份有号增益包围

固定 i、a>0、sigma∈{-1,1}，令 f_sigma(t)=J(sigma t e_i)，t∈[0,a]，并令 Delta=f_sigma(a)-f_sigma(0)。sigma 已进入一阶方向导数；二阶正规化系数不变。

### 4.1 已保存的候选与基点值

直接有

\[
I_V=[L_{\sigma a}-U_0,\ U_{\sigma a}-L_0]\ni\Delta.
\]

### 4.2 整段一阶导数

若原段偏导包围为 `[d_seg^-,d_seg^+]`，则 sigma 倍后的区间包围 f_sigma'。由微积分基本定理，

\[
I_D=a\,\sigma[d_{\rm seg}^-,d_{\rm seg}^+]\ni\Delta.
\]

当 sigma 为负时，区间乘法必须交换端点。代码在 `E.scale` 中明确处理。

### 4.3 基点二阶 Taylor 与整段三阶余项

令 `[d^-,d^+]` 为已经包含 sigma 的基点方向导数区间，`[c^-,c^+]` 为基点 `J_ii/2` 区间，则

\[
I_T=a[d^-,d^+]+a^2[c^-,c^+]+[-a^3B,a^3B]\ni\Delta.
\]

因此 `I=I_V∩I_D∩I_T` 仍包围同一个真实增益。每份区间先有独立有效性，再取交集；空交意味着来源或证书不相容，不能作为普通 HOLD 丢弃。

另有可选的充分条件展示。若

\[
d^->0,\qquad a\max(0,-c^-)+a^2B\le d^-/2,
\]

则 `inf I_T >= a d^-/2 > 0`。程序保存条件布尔值及该有理下界，并核 `inf I>=a d^-/2`。条件失败不代表候选必差；仍使用完整 I 判定。它不会放宽主接受门。

## 5. 完整有限候选的选择和 gap

全部 12 个候选都完成上述计算。定义 `ell_c=inf I_c`、`u_c=sup I_c`。只有 `ell_c>0` 为严格改善资格。若无此候选，保留基点并记录 HOLD；否则选 ell 最大者，同值按冻结原注册顺序。

因为每个 Delta_c∈I_c，选中时严格有 `J(theta_after)-J(theta0)>=ell_selected>0`。定义基点增益恰为 0，则同一 13 点集合内的最优值与所选点之间满足

\[
0\le \max_{\theta\in\Theta}J(\theta)-J(\theta_{after})
\le \max(0,\max_c u_c)-\ell_{selected},
\]

HOLD 时 `ell_selected=0`。这个右端是有限已注册集合的上界；它不证明整个参数盒的最优性，也不保证 max-lower 所选点正是真值最大的注册点。

`theta_after` 只是本次保存候选选择记录。新参数未应用，未新建 forward，未改变父保存值。进入下一轮必须有新的基点、真实前向／独立包围与相应有效段证书，不能把本次围绕零点的线段无限平移复用。多个坐标分别有利也不能推出它们同时变化后仍有利。

## 6. 数值与来源的独立性范围

Q4 的 own/正反向路径和 Q128 d09 三阶 jet 路径已经分别完成父实际及独立保存核，本包明确依赖两份固定 SHA 的 root admission。这里的新算术只含四则运算、有理次序、绝对值与区间相交；不调用两父的任何数学程序。

新消费者不是 Q128 symbolic ledger 的第二遍独立重演，也不是 Q4 完整图的第三个值求解器。它保存自己消费的所有 82 份完整父原件，通过实际 manifest/receipt/process/reader/root 连接其资格，并在关闭期逐份检查当前字节与文件身份未变。外层实际资格还需要本次进程的外部退出码、完整工具原返回及完整 stdout/stderr。

所有新数学实际、进程实际、参数应用字段保持 null/false。这里只给可证伪的源实现和固定验收合同。
