# 保留逆变换符号的固定时间网格统一界

## 1. 对象与方法来源

本补充处理已冻结 R7r2 的三个 coarse 配置及其 fresh/mixed 两通道。D=8/25，mu=-1/5、0、1/5，delta=1/8，reset a=17/20，物理不应期 h=1/5，上出口 R=4，窗口 T=6/5。初态、正 hat 投影和上出口处理与 R7r2 完全相同。目标仍是理想空间 CTMC 与原 Brownian renewal 过程的累计事件均值误差，不是瞬时电流、参数导数或实际 F64 程序误差。

R7r2 科学源为 fbbbf511ddacd43750ce9a0f9e725f3c6130258a；完整解析变换、两阶频率 jet、区间原语、高频尾和一次上出口未来值的证明见 [R7r2 THEORY_ZH.md](../ctmc_uniform_bound_20261231_r7_r2/THEORY_ZH.md)。原六个 coarse 决定的绝对逆变换主界下端均超过 1/50。这只阻断该绝对值充分界，没有证明真实时域误差超过门。本补充在有限频段保留不同频率的符号和相位，继续使用同一个原误差门。

原 R7r2 唯一执行的完整大轨迹在 /tmp 重置后丢失，保存终值不能提供以下方法所需的逐格 jet。未来执行必须绑定完整、已持久保存且已逐字校验的新独立运行原件；不得把重新计算的文件写成找回原文件。本文件是纯数学合同，尚无新的时间网格资格结果。

## 2. 有号低频逆变换

沿 s=q+i omega，q=1/2，定义
\[
 Z(s)=\{B_\delta(s)-B(s)\}/s,\qquad
 B=N/(1-e^{-sh}L(s,a)).
\]
初态分子 N 保持原固定 fresh/mixed 约定。正锚点和原已证高频尾保证 Z 在该竖线上绝对可积。对半轴对象的差有
\[
 M_\delta^\infty(t)-M(t)
 =\frac{e^{qt}}{\pi}\operatorname{Re}
  \int_0^\infty e^{i\omega t}Z(q+i\omega)\,d\omega .
\]
固定 Omega=4096，记
\[
 A(t)=\frac{e^{qt}}{\pi}\operatorname{Re}
 \int_0^\Omega e^{i\omega t}Z(q+i\omega)\,d\omega.
\]
R7r2 已证每个通道的高频积分上界 U_tail，以及有限上出口的累计未来损失 E_R。因此
\[
 |M_\delta^R(t)-M(t)|\le |A(t)|
 +\frac{e^{qT}}{\pi}U_{\rm tail}+E_R,\qquad 0\le t\le T. \tag{1}
\]
这里只对有限频段保留符号；高频和上出口仍按独立有效上界计费。

## 3. 由已有频格 jet 得到有号中心值

取原完整 refinement tree 的所有终端频格，形成 [0,Omega] 的不重叠覆盖。第 k 格为 [c_k-v_k,c_k+v_k]。保存原件给出含真实值的复区间 z_k、w_k，分别包围 Z(q+ic_k)、Z_s(q+ic_k)，以及
\[
 H_k\ge\sup_{\omega\in[c_k-v_k,c_k+v_k]}|Z_{ss}(q+i\omega)|.
\]
这里频率导数是 i Z_s，不可漏掉 i。

解析 Taylor 积分余项给
\[
 Z(q+i(c_k+y))=z_k^*+iy\,w_k^*+\mathcal R_k(y),\qquad
 |\mathcal R_k(y)|\le H_k y^2/2,
\]
其中 z_k^*,w_k^* 是上述区间中的真实中心值。对 t>0，
\[
 P_k(t)=e^{ic_kt}
 \left[
  z_k^*\frac{2\sin(v_kt)}t
  +w_k^*\frac{2\{v_kt\cos(v_kt)-\sin(v_kt)\}}{t^2}
 \right]. \tag{2}
\]
第二项符号来自 i w_k^* 与
\(\int y e^{iyt}dy=-i\,d[2\sin(v_kt)/t]/dt\) 的乘积。于是
\[
 \left|\int_0^\Omega e^{i\omega t}Z(q+i\omega)d\omega
       -\sum_k P_k(t)\right|
 \le S,\qquad S=\sum_k H_k v_k^3/3. \tag{3}
\]
公式 (2) 的 sin、cos、除法、复数乘法和求和均须区间外包。频格中心区间本身的误差直接留在 P 的区间中，不得只取其浮点中点。S 只计 Taylor 余项，不能代替中心值舍入误差。

采用固定 N=128 个时间格，宽度 Delta=T/N=3/320，中心
\(t_j=(j+1/2)\Delta\)，j=0,...,127。最早中心为3/640>0，故实际中心公式无需除以零。t=0 通过下一节的时间 Lipschitz 界覆盖；其解析极限也为 P_k(0)=2v_k z_k^*。

设外向求值后的复区间和为 \(\mathcal P_j\)，则
\[
 |A(t_j)|\le
 \max\left|\frac{e^{qt_j}}{\pi}\operatorname{Re}\mathcal P_j\right|
 +\frac{e^{qt_j}}{\pi}S. \tag{4}
\]
所有 maximum 都指整个外向实区间的绝对值上端，不是名义点值。

## 4. 从中心覆盖整个连续时间格

有限频段允许直接对 t 微分。由 dominated convergence，
\[
 |A'(t)|\le\frac{e^{qT}}{\pi}
       \int_0^\Omega|q+i\omega|\,|Z(q+i\omega)|\,d\omega .
\]
对第 k 格，保存的原绝对积分上界 U_k 满足
\(\int_{c_k-v_k}^{c_k+v_k}|Z|d\omega\le U_k\)。因此一个可由保存数据取得的常数为
\[
 K=\frac{e^{qT}}{\pi}\sum_k
       \sqrt{q^2+(c_k+v_k)^2}\,U_k,\qquad
 |A'(t)|\le K. \tag{5}
\]
这里只求有限频段导数。既不对高频尾求导，也不假设完整事件密度在各不应期平移点具有未证明的高阶光滑性。

每个 t 属于某一闭时间格并与其中心相距至多 Delta/2。结合 (1)、(4)、(5)，得到
\[
 \boxed{
 \sup_{0\le t\le T}|M_\delta^R(t)-M(t)|
 \le \max_{0\le j<N}
 \left[
 \max\left|\frac{e^{qt_j}}{\pi}
          \operatorname{Re}\mathcal P_j\right|
 +\frac{e^{qt_j}}{\pi}S+\frac{\Delta K}{2}
 \right]
 +\frac{e^{qT}}{\pi}U_{\rm tail}+E_R . }\tag{6}
\]
闭格端点重叠不影响覆盖；整个从零开始的窗口都由同一公式包围。

此上界没有在不同频率之间提前取绝对值，故不受原 absolute-transform-majorant 下界直接阻断；但它仍可能因为 S、K 或相位区间过宽而失败。方法有效性不等于六个门必然通过。

## 5. 数据合同与单次新资格

后续源需在执行前固定如下合同：

1. 只接收完整、SHA 绑定的 R7r2 科学三源及其新独立耐久执行原件。逐个校验六个配置身份、原参数、通道、完整树与父子覆盖、所有所用 nodes.status=completed 和原始 jet/tail 字段；明确允许原配置的 bound_method_rejected 及顶层 acceptance=false。原历史归档缺口保持。
2. 本补充只新增三个 coarse 配置、两个通道、128 个中心，共768个通道中心的有号资格。每个配置共享中心相位；原 fine 结果作为原证据保留，不扩成新的求值数量。
3. q、Omega、48位原语精度、N=128、原门1/50在执行前固定。不依据这次输出修改它们并冒称同一实验通过。
4. 仅对保存 jet 做新相位/区间算术；没有新的 Gaussian 参考、随机轨道、金融求解、空间 CTMC 推进、transform jet 或 ODE。新的相位、乘加、中心资格、源准备和归档成本均真实计数与计时，不能因复用 jet 称零科学工作。
5. 原高频、上出口、绝对积分及二阶导数端点必须向正确方向解释。输入十进制是精确有限小数区间端点，不能先变成二进制 float。
6. 保存输入 SHA、逐配置 S/K/tail/escape、选用的终端格、全部768个中心区间与界、完整失败前缀、源/环境/资源/回收记录。计数在尝试前增加，异常后仍保留已完成输出。
7. 只有公式 (6) 的实际外向上界不超过原1/50时，该通道通过；六通道全通过才是本补充完整合同通过。上界未通过不自动证明真实误差超过门。

## 6. 范围

该补充与已证六角点的双模式 Brownian/CTMC 修复是两条不同路线。本补充仍是原固定锚点的理想纯空间 CTMC，不能覆盖被原反例排除的任意正初态。它不提供在线变边界、瞬时流量、参数梯度或端到端学习收益，也不把窗口外时间并入资格。
