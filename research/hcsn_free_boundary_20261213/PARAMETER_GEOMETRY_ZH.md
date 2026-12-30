# 双贴合核的尺度自由度、参数可辨识性与边界通信

本节针对固定 `x=log(V/B)` 的静态 `A=E/B, R=1-M/M_inf`，在同一可行局部分支上推导。固定 Dec12 提交的 [DERIVATION.md 第 3 节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/theory/DERIVATION.md) 已明确货币齐次性及其不可辨识性；第 5 节另有链路冗余 `(s,log(tau^2))->(s+a,log(tau^2)+2a)`。后者属于链路参数，不额外计作本节八个物理参数的第三个 gauge。本轮增量是时间无量纲化、六个形状不变量的严谨整理和当前 tensor 核验收，未宣称新的物理原理或满参数识别定理。

## 1. 从方程得到六个无量纲不变量

原 HX 债券记号是 `p=P/m, c=C/m`，单单位债券价格为 `d(V,tau)`；P 是金额，C 是金额/时间。定价 PDE、权益 ODE 见 [原论文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf) 式 (5)、(11)。总债双贴合是本仓库另加的合同，不能归给原论文。

定义

\[
v=V/P,\quad s=\tau/m,\quad b=B/P,\quad
\bar d=md/P,\quad \bar E=E/P,\quad \bar M=M/P,
\]

\[
\eta=(rm,\delta m,\ell m,\sigma\sqrt m,\pi,Cm/P)
=(\eta_r,\eta_\delta,\eta_\ell,\eta_\sigma,\pi,\eta_C),
\]

其中 `ell=liquidity`、`pi=tax`。令

\[
\bar{\mathcal L}=\tfrac12\eta_\sigma^2v^2\partial_{vv}
+(\eta_r-\eta_\delta)v\partial_v.
\]

直接代入原 PDE、ODE 得

\[
\partial_s\bar d=\bar{\mathcal L}\bar d-(\eta_r+\eta_\ell)\bar d+\eta_C,
\quad \bar d(v,0)=1,\quad \bar d(b,s)=\alpha b,
\]

\[
(\eta_r-\bar{\mathcal L})\bar E
=\eta_\delta v-(1-\pi)\eta_C+\bar d(v,1)-1,
\quad \bar E(b)=\bar E_v(b)=0.
\]

又有 `Mbar(v)=integral_0^1 dbar(v,s) ds`。双贴合 `M(B)=alpha B, M_V(B)=alpha` 化为 `Mbar(b)=alpha b, Mbar_v(b)=alpha`；停止侧为 `Ebar=0, Mbar=alpha v`。所有方程、接触与远端条件均只依赖 eta。因此，选定同一可行解分支后，`B=P*b(eta)`，且固定 x 时 `alpha,A,R` 仅依赖 eta 和 x。六个不变量描述可用的形状参数，但尚未证明仅从 A/R 就能分别识别这六个量。

## 2. 两个严格尺度方向与秩上界

对任意使参数仍可行的 `k>0`：

| 变换 | 物理参数变化 | 固定 x 的结果 |
|---|---|---|
| 货币尺度 | `C,P -> kC,kP`，同时 `V -> kV` | `B,E,M,M_inf -> k` 倍，alpha、A、R 不变 |
| 时间尺度 | `m -> km`，`r,delta,C,ell -> /k`，`sigma -> /sqrt(k)`，P、tax 不变 | B、alpha、E、M、A、R 不变 |

时间变换中的单单位债券价格是 `d_new(V,tau_new)=d_old(V,tau_new/k)/k`；积分期限同时乘 k，故总债 M 不变。漏掉这个债券单位的变化会给出错误的时间量纲。

参数顺序为 `[r,delta,tax,C,P,sigma,ell,m]`，对 `s=log(k)` 在零处求导，两个独立切向量为

\[
g_\$=(0,0,0,C,P,0,0,0),\quad
g_t=(-r,-\delta,0,-C,0,-\sigma/2,-\ell,m).
\]

任意固定 x 网格的归一化通道堆叠 `Phi(theta)` 满足 `D Phi*g_$=D Phi*g_t=0`。在 `P,m>0` 的盒内部这两个方向独立，故 **Jacobian 的秩严格至多为 6**。这并未证明满 6，更未证明全局或统计可辨识。若输出另含未归一化 B，则货币方向的 `(B,alpha,A,R)` 导数是 `(B,0,0,0)`，时间方向仍为零，故相应严格上界为 7。

## 3. 固定 V 和层间通信必须另看

保持 V 不变而只将 C、P 乘 `exp(s)`，有 `d log B/ds=1`、`dx/ds=-1`。于是对归一化通道 phi：

\[
D_\theta\phi\big|_V\,g_\$=-\phi_x,
\]

一般不是零；时间方向仍为零。尤其双贴合边界 `A_x(0)=0`、`R_x(0)=-alpha*B/M_inf`，故固定资产下货币方向的风险导数是正的 `alpha*B/M_inf`。这与固定 x 的 gauge 不矛盾：两个导数保持不变的观测量不同。

若发送端只共同缩放 V、C、P、B，接收端又只读 `log(V/B)`、A、R，则这一路尺度消息**完全不可见**。要保留它，可额外传 `log(B/B_ref)`（参考 B_ref 不共同缩放）、未归一化幅值，或采用只改变负载而不同比例改变资产的输入耦合。该条件不禁止 B 通信；它要求消息携带的信息不被接收端的尺度不变观测消掉。

时间 gauge 是本节静态算子的量纲重标度结论。若进一步声称整个神经动力学的轨迹等价，还必须同步处理时间轴、驱动、恢复常数与延迟；不能直接把固定墙钟下的轨迹说成相同。

## 4. 原盒内的实际验收

[parameter_geometry.py](parameter_geometry.py) 使用原 tensor kernel，CPU float64，未改变其参数盒或任何核心代码。取盒中心、41 个 `x∈[-.1,.3]`（显式含零），检查两种变换各四个 `log(k)=±.001,±.002`。每个输入仍通过原核全部守护；另以四个固定资产检查完整边界链式导数和共同缩放的不可见性。

[回执](parameter_geometry_receipt.json) 的 10 项检查全部通过：归一化 A/R 的有限缩放最大绝对差 `8.88e-16`；E/M 缩放最大 scaled 差 `1.29e-15`；两个归一化 AD 零方向残差 `5.60e-16`；时间方向的完整输出 AD 最大绝对残差 `1.78e-14`；固定资产货币链式差 `3.63e-16`。这里 scaled 为 `abs(error)/(1+abs(expected))`。在 x=0，实测固定资产货币方向的 `(A,R)` 导数为 `(0,.88576199663835)`。

对堆叠的 82×8 Jacobian，固定坐标为七个正参数的 log 坐标加原始 tax。采样奇异值为：

```text
7.95905e-1, 2.24770e-1, 1.03950e-2, 9.87969e-4,
6.20632e-5, 8.38258e-6, 8.82461e-16, 4.96351e-16
```

最大与第六个奇异值之比约 `9.49e4`，表明该坐标/网格下灵敏度尺度已很悬殊。不同阈值下的数值秩计数不能证明满 6；严格上界来自第 1–2 节的方程与两个独立 gauge，而非 SVD。该采样也不是带噪参数恢复或泛化实验。

## 5. 对训练接口的建议

若损失只观察固定 x 的 A/R，可考虑固定货币与时间标尺，例如盒内的 `P0=61.68,m0=1`，再训练六个 eta：`r=eta_r/m0,delta=eta_delta/m0,ell=eta_ell/m0,sigma=eta_sigma/sqrt(m0),C=eta_C*P0/m0,tax=pi`。这样可移除已知的两条冗余方向；未保证其余方向条件良好。回映后的八参数仍必须逐项通过原盒及充分不等式，不能把 eta 的独立矩形范围当作整个原可行域。

若损失使用绝对 B、固定资产或独立时间观测，先根据实际观测重新判断对称性，不能机械删掉这些参数。本轮没有替换现有八参数接口。复现：`python3 research/hcsn_free_boundary_20261213/parameter_geometry.py --output <新的回执路径>`，需已装 torch。文件与依赖身份见 `parameter_geometry_identity.json`。
