# R14：三角残差传播与联合系数误差的读出界

日期：2026-12-31。本文是现有 R14 七个分量的系数向量（次数 0 到 6）实现所用的解析误差界。它不报告新的 ODE、参数场、目标查询或资格通过。中心漂移、反向坐标、L1 范数与场误差的定义沿用本目录 THEORY_ZH.md 在提交 920da50630e8b350457511cee387d0b8b3c7cec2 中的版本。

## 1. 面板条件与两组误差

在一个长度为 \(w\) 的面板上，以 \(t\in[0,w]\) 表示离面板起点的距离。精确中心参数的缩放系数向量为 \(R(t),W(t)\in\mathbb R^7\)，其保存的多项式近似为 \(\widetilde R(t),\widetilde W(t)\)。所有向量范数均为 L1；这里没有声称完整 14 维非线性系统是收缩映射。

线性部分的传播算子满足
\[
 \|\Phi(t,s)\|_1\le e^{-\lambda(t-s)},\qquad \lambda>0.
\]
完整多项式残差（包括所有至 64 次的非零项）的 L1 上界分别是 \(\epsilon_R,\epsilon_W\ge0\)，面板初始误差是 \(E_0,F_0\ge0\)。残差上界必须包括实际保存系数和舍入的影响；本节不会把截断残差当成完整残差。

设 \(B_R\) 是精确 R 向量的面板范数上界。现有理论允许采用全局 \(B_R=1/\beta_s\)。先取
\[
 E_{\max}=\max\{E_0,\epsilon_R/\lambda\},\qquad
 B_{\widetilde R}=B_R+E_{\max},\qquad
 K=2(B_R+B_{\widetilde R}).
\]
也可用经过独立区间计算的更小 \(B_{\widetilde R}\)，但不得使用未经资格确认的点值。截断卷积代数满足
\[
 \|R*R-\widetilde R*\widetilde R\|_1
 \le(\|R\|_1+\|\widetilde R\|_1)\|R-\widetilde R\|_1,
\]
因此 W 的非线性误差源不超过 \(K E(t)\)。该选择没有循环依赖：先只用线性 R 方程计算 \(E_{\max}\)，再确定 K。

## 2. 四个非负核及闭式传播

定义
\[
\begin{aligned}
 e(t)&=e^{-\lambda t},\\
 \phi(t)&=(1-e(t))/\lambda
       =\int_0^t e^{-\lambda u}\,du,\\
 \psi(t)&=[1-(1+\lambda t)e(t)]/\lambda^2
       =\int_0^t u e^{-\lambda u}\,du,\\
 \chi(t)&=[t-\phi(t)]/\lambda
       =\int_0^t(t-u)e^{-\lambda u}\,du,\\
 \zeta(t)&=[t-2\phi(t)+t e(t)]/\lambda^2
       =\int_0^t(t-u)u e^{-\lambda u}\,du .
\end{aligned}
\]
四个核的非负性来自积分表示；在 t=0 的值全部为 0。

变常数公式直接给出
\[
 E(t)\le E_0e(t)+\epsilon_R\phi(t),
\tag{1}
\]
\[
 F(t)\le F_0e(t)+\epsilon_W\phi(t)
          +K\{E_0t e(t)+\epsilon_R\psi(t)\}.
\tag{2}
\]
证明式 (2) 时，只需把式 (1) 代入
\[
 F(t)\le F_0e(t)+
  \int_0^t e^{-\lambda(t-s)}[\epsilon_W+K E(s)]\,ds.
\]
其中初值项的卷积是 \(t e(t)\)，残差项的卷积是
\[
 \int_0^t e^{-\lambda(t-s)}\phi(s)\,ds
    =[\phi(t)-t e(t)]/\lambda=\psi(t).
\]
这保留了 R 误差在面板内部的衰减和生成过程；使用面板最大值代替整个 E(s) 仍可得到较松的有效界，但不能把较松界失败改写为模型失败。

整个面板读出的联合误差满足
\[
 \int_0^w E(t)\,dt\le E_0\phi(w)+\epsilon_R\chi(w),
\tag{3}
\]
\[
 \int_0^w F(t)\,dt\le F_0\phi(w)+\epsilon_W\chi(w)
                 +K\{E_0\psi(w)+\epsilon_R\zeta(w)\}.
\tag{4}
\]
式 (3)、(4) 同时给出读出误差和面板末状态误差的不同用途；末状态误差不能直接当作全段积分误差。

## 3. 读出仅覆盖面板的一部分

R14 的物理矩读出位于反向坐标 \([L-a,L]\)。若它与当前面板的交集为 \([\alpha,\beta]\subseteq[0,w]\)，无需为读出额外求解或改变已登记的步数。定义
\[
\begin{aligned}
 S_0&=\phi(\beta)-\phi(\alpha)=\int_\alpha^\beta e^{-\lambda t}dt,\\
 S_1&=\chi(\beta)-\chi(\alpha)=\int_\alpha^\beta \phi(t)dt,\\
 S_2&=\psi(\beta)-\psi(\alpha)=\int_\alpha^\beta t e^{-\lambda t}dt,\\
 S_3&=\zeta(\beta)-\zeta(\alpha)=\int_\alpha^\beta \psi(t)dt .
\end{aligned}
\]
于是式 (3)、(4) 替换为
\[
 \int_\alpha^\beta E\le E_0S_0+\epsilon_RS_1,\qquad
 \int_\alpha^\beta F\le F_0S_0+\epsilon_WS_1
                      +K(E_0S_2+\epsilon_RS_3).
\tag{5}
\]
所有 S 均非负。应以完整向外区间运算求差，或使用下一节的有符号级数。不能将两个各自的上界相减并称其仍是上界。若实现选择切分面板而非直接积分交集，必须重新冻结真实步数和操作量，不能继续报告旧的 349 步。

## 4. 以有理级数避免小 t 的消减误差

闭式表达中的消减不影响数学正确性，但实现不应依赖普通浮点相减产生可靠包围。对于本协议逐面板验证的 \(0\le\lambda w<1\)，可使用
\[
\begin{aligned}
 \phi(t)&=\sum_{n\ge0}\frac{(-\lambda)^n t^{n+1}}{n!(n+1)},\\
 \psi(t)&=\sum_{n\ge0}\frac{(-\lambda)^n t^{n+2}}{n!(n+2)},\\
 \chi(t)&=\sum_{n\ge0}\frac{(-\lambda)^n t^{n+2}}{n!(n+1)(n+2)},\\
 \zeta(t)&=\sum_{n\ge0}\frac{(-\lambda)^n t^{n+3}}{n!(n+2)(n+3)} .
\end{aligned}
\tag{6}
\]
这些式子由 \(e^{-\lambda u}\) 的 Taylor 展开乘非负积分权重后逐项积分得到。偶数 N 的部分和给上界，奇数 N 的部分和给下界；相邻的 N=48 与 N=49 部分和给出一个可完全用有理运算核验的区间。所有中间 Q192 舍入仍须向外。若只保留一项余项界，应使用下一项的完整绝对值，不能省掉积分分母或把指数误差重复当成系数误差。

对 \(S_0,S_1,S_2,S_3\)，直接把式 (6) 中的 \(t^k\) 换成 \(\beta^k-\alpha^k\)，仍具有相同的上下包围方向。这也可从对非负区域上的 Taylor 上下界积分得出。下界可与 0 相交；上界不得向下裁剪。t=0 和空交集应精确返回 0。

各常漂移控制案例必须用该案例自己的中心漂移和 \(\lambda\) 验证 \(\lambda w<1\)，不能沿用金融场中心值；金融场的全部 157 个面板也逐个检查。不满足本条时应报告当前实现不满足准入，不能默用此固定级数协议。

## 5. 联合 L1 系数误差在查询时只计一次

设保存的名义七系数读出为 \(\widetilde m_k\)，并已通过式 (5) 等传播得到
\[
 \sum_{k=0}^{6}|m_k-\widetilde m_k|\le\eta_m .
\]
对 \(|z|\le1\)，有
\[
 \left|\sum_{k=0}^{6}(m_k-\widetilde m_k)z^k\right|
 \le \eta_m\max_{0\le k\le6}|z|^k=\eta_m .
\tag{7}
\]
v 的读出同理。输出应保存名义系数向量及其联合 L1 半径；若把同一个七维总误差分配给每个系数后再相加，会额外放大至七倍。式 (7) 是一种误差表示方式，没有丢弃任何系数的误差。

这一联合半径只适用于它实际覆盖的来源，例如中心参数下的数值积分和 readout 舍入。理想场与保存多项式场的逐系数误差仍按已有理论分别以 \(\sum_k\delta_k|z|^k\) 加入；六次参数 Taylor 展开的有号七次余项仍另行加入。实际 F64/F32 编码后的 c 决定查询 z；不能改用未编码候选值。求 C=v/m²、物理 rate、Fano 时继续用完整正矩区间，不得以显示小数代替。

## 6. 接口与审计义务

每个面板记录 \(\lambda,w,E_0,F_0,\epsilon_R,\epsilon_W,K\)、所选非负核的向外区间、末状态误差和读出交集误差。面板连接处将实际名义端点跳变的 L1 范数分别加入下一个 E0/F0；读出系数的舍入、累积误差按真实操作加入联合半径。R/W 的中心系数场、有限参数半径的扰动界、查询时的编码误差分开记录。

本文只是实现可以复用的解析推导。R14 仍须实际完成紧凑场提取与独立验证、四次系数求解、42 个常漂移系数检查、15 个双参数目标的 30 个实际编码字段、既定 rate/Fano 门，以及完整运行与原始数据留存。这里没有将这些待执行项记为通过。
