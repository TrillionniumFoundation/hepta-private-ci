# 有界 HCSN 的连续风险、能量与次优差包络

## 1. 验证目标与输入语义

本稿只处理 active 初态 \(x>0\)、常数 \(D,\lambda>0\)、\(|u|\le U\)、\(0<T\le h\) 的单 cell 首次命中族：
\[
 dX_t=(u_t-\beta)dt+\sqrt{2D}\,dW_t,\quad
 \tau_0=\inf\{t:X_t=0\},\quad r=\lambda/(4D).
\]
命中后保留 reset/age/count 的物理语义；此时域内不再命中，能量在命中时停止。风险事件是首次命中，原目标 \(J=cq+E\)，固定 dual 目标 \(C_\delta=kq+E,\ k=c+\delta\ge0\)。本面板 \(c,\delta\ge0\)。

输入是 refined_feedback.py blob `56b2747c3b909c4ca5e4f85a8aedd46c6de89f32` 的一次 225×260、固定 \(\delta=1.2\) 导出。FIELDS.npz 的 SHA256 为 `93617b6480b38ca27c03e20ca89bea24d40817e72c49a27379dcb9a445b3ff60`。这不是 \(\varepsilon=.35\) 的 Newton 候选，也不能验证此前同风险的约 \(3.22\times10^{-5}\) 费用差。

离散动作表尚未定义连续时间执行器。本次明确固定：剩余时间位于某 stage 时使用该 stage 动作；内部空间节点间线性插值，左右边缘延用最近内部动作；\(x>L\) 时动作为 0，重入内部后仍按原规则；命中后停止。节点动作在 \([-U,U]\)，整个反馈因此有界。确定时间边界的单点取值不影响费用或风险。该连续 law 与离散链及其 adjoint 明确区分。

所有 float 都按精确 binary64 有理数解释。冻结解析参考对十进制 \(\beta=1/5,x=3/5\) 给出
\(q_{\min}\approx0.274374773159010981284256416160\)；
对 Python float 0.2、0.6，即
\[
 \beta=3602879701896397/18014398509481984,\quad
 x=5404319552844595/9007199254740992,
\]
给出 \(0.274374773159010998469358198859\)。差约 \(1.71851017826991685\times10^{-17}\) 来自输入语义，不是公式冲突。两次实际调用记录为 INPUT_SEMANTICS.json，Git blob `edaf85570810a742d13dcd093e42b1edb2bda447`。普通高精度值不作为下文严格算术包络的边界来源。

## 2. 原吸收角点与正剩余时间停止

选 \(s_0>0\)，在 \([s_0,T]\times[0,L]\) 重构 \(\widehat V,\widehat q,\widehat E\)。原反馈在 \(s<s_0\) 完全保留；只在验证时使用所有有界控制共同满足的短窗包络：
\[
 F_{\beta-U}(s_0,y)\le q^\pi(s_0,y)\le F_{\beta+U}(s_0,y),\quad
 0\le E^\pi(s_0,y)\le rU^2s_0,
\]
\[
 kF_{\beta-U}(s_0,y)\le C^\pi_\delta(s_0,y)
 \le kF_{\beta+U}(s_0,y)+rU^2s_0. \tag{1}
\]
最优 fixed-dual 继续值也满足该下界。没有平滑掉 \(s=0,x=0\) 的不相容角点，没有替换 terminal policy；短窗费用以迹差进入包络。

代码用解析 CDF 包络。对于朝边界漂移 \(d\)，路径比较和 reflection 给出
\[
 F_d(s,y)\le\exp[-(y-d_+s)_+^2/(4Ds)].
\]
这里用了 \(2\Phi(-z)\le e^{-z^2/2}\)。首达密度比
\(f_d(t,y)=e^{dy/(2D)-d^2t/(4D)}f_0(t,y)\)
又给出
\[
 F_d(s,y)\ge e^{dy/(2D)-d^2s/(4D)}
             \operatorname{erfc}(y/\sqrt{4Ds}).
\]
令 \(z=y/\sqrt{4Ds}\)，采用
\[
 \operatorname{erfc}(z)\ge
 \max\left(0,\ 1-\frac{2z}{\sqrt\pi},\
 \frac{2z e^{-z^2}}{(2z^2+1)\sqrt\pi}\right).
\]
前一下界来自 \(e^{-w^2}\le1\)，后一下界来自尾积分分部积分。远状态可能只得到下界 0，含义是没有分辨正的定量下界；严格正的上界仍保留，不能把它写成零风险。

## 3. 完整接口连续性与真实 law 的误差恒等式

每个节点共享完整 \((f,f_s,f_x,f_{sx})\) jets，以 tensor cubic Hermite 构造单元多项式。jets 来自数值差分也可以：每个写出的 float 随后是精确有理系数，定义一份具体近似场，不是假定真实解导数已知。

共享完整 jets 保证整条接口的函数及一阶空间导数连续。仅共享节点值/节点斜率不足；mixed jet 不一致可使节点间 \(f_x\) 跳跃。程序逐接口比较完整边界多项式系数。各片二阶导有界，广义 Itô 的空间局部时间系数 \([f_x]/2=0\)；时间接口迹相等，也没有遗漏的时间跳变。\(s_0\) 与原继续值的迹差则另计。反馈时间保持或 clipping 的跳变不产生这里的额外局部时间项，因为 Itô 作用于近似场，反馈仅进入有界漂移。

记
\[
 R_V=\widehat V_s-L^0\widehat V-H_U(\widehat V_x),\
 R_q=\widehat q_s-L^\pi\widehat q,\
 R_E=\widehat E_s-L^\pi\widehat E-r\pi^2,
\]
\[
 A_\pi=\pi\widehat V_x+r\pi^2-H_U(\widehat V_x)\ge0,\quad
 L^u=(-\beta+u)\partial_x+D\partial_{xx}.
\]
在真实停止时刻 \(\theta=\tau_0\wedge\tau_L\wedge(T-s_0)\) 应用 Itô：
\[
 q^\pi-\widehat q=\mathbb E^\pi[\text{继续风险迹差}]
                    -\mathbb E^\pi\int_0^\theta R_qdt,
\]
\[
 E^\pi-\widehat E=\mathbb E^\pi[\text{继续能量迹差}]
                    -\mathbb E^\pi\int_0^\theta R_Edt,
\]
\[
 C^\pi_\delta-\widehat V=\mathbb E^\pi[\text{继续费用迹差}]
  -\mathbb E^\pi\int_0^\theta R_Vdt
  +\mathbb E^\pi\int_0^\theta A_\pi dt. \tag{2}
\]
停止域是有限正余时紧域，分片导数有界，相关残差矩有限。

## 4. Bernstein 包络覆盖整个单元

归一化单元坐标为 \((a,b)\in[0,1]^2\)。幂基多项式
\(P=\sum c_{ij}a^ib^j\) 的 tensor Bernstein 系数为
\[
 B_{mn}=\sum_{i\le m,j\le n}c_{ij}
 \frac{\binom mi}{\binom{d_a}i}
 \frac{\binom nj}{\binom{d_b}j}.
\]
Bernstein 基非负且总和为 1，所以所有点满足
\(\min B_{mn}\le P(a,b)\le\max B_{mn}\)。
转换及 de Casteljau 二分均使用 Fraction 精确算术。这里的覆盖不是抽样极值。

令 \(p=\widehat V_x\)。在 \(p\le-2rU,\ |p|\le2rU,\ p\ge2rU\) 三个区域，\(H_U(p)\) 分别为
\(Up+rU^2,\ -p^2/(4r),\ -Up+rU^2\)，因此 \(R_V\) 是各分支的多项式。梯度 Bernstein hull 用来排除不可能分支；无法分离的单元同时包住所有可能分支，或继续二分。不能仅凭角点动作判断整个单元是否饱和。

真实反馈来自原动作表，不强行替换成重构值的贪心反馈。每个粗单元取覆盖其全部原节点/时间 stage 的动作范围 \([\ell,u]\subset[-U,U]\)。\(R_q\) 对动作仿射，故两端值包住所有动作；\(R_E\) 对动作是凹二次式，两端给下界，上界还须检查顶点 \(-\widehat E_x/(2r)\)。顶点可能进入动作区间时，加入多项式
\(\widehat E_s-L^0\widehat E+\widehat E_x^2/(4r)\) 的上界。
\(A_\pi\) 对动作凸，两端给上界，下界可以用 0。这样时间保持及空间插值误差进入实际政策残差/advantage，而非被假定消失。

## 5. 任意有界控制共同适用的运输界

在被动基准律下 \(dX=-\beta dt+\sqrt{2D}dW\)，停止后也可继续承载 Brownian 空间。控制密度
\[
 Z_t=\mathcal E\left(\int_0^t u_s/\sqrt{2D}\,dW_s\right)
\]
在有限时域有界控制下为严格正真鞅。对任意 \(p>1\)，
\[
 \mathbb E_0 Z_t^p\le
 \exp\{p(p-1)U^2t/(4D)\}. \tag{3}
\]
这是把 \(Z_t^p\) 分成 \(pu/\sqrt{2D}\) 的指数鞅与有界二次变差因子。对任意弱适应控制，也可从其自身 Brownian 空间作反向有界 Girsanov 变换，得到相同被动参考；因此不是只对已导出反馈有效的占用估计。

被动半直线 killed 核为
\[
 K_0(t;x,y)=\frac{e^{-(y-x+\beta t)^2/(4Dt)}}{\sqrt{4\pi Dt}}
                 (1-e^{-xy/(Dt)}),\qquad y>0.
\]
额外停止于 \(L\) 只减少相应非负积分。令 \(q=p/(p-1)\)，Hölder 得到固定真实时间 \(t\) 的界
\[
 \mathbb E^u[|e(X_t)|;\tau_0>t]
 \le e^{(p-1)U^2t/(4D)}
       \left(\int_0^\infty K_0(t;x,y)|e(y)|^qdy\right)^{1/q}. \tag{4}
\]

对一个真实时间 slab \(I=[a,b]\)，先把空间单元合并。设第 \(j\) 单元上的非负误差上界为 \(r_j\)，被动占用质量上界为
\[
 M_j\ge\int_a^b\int_{\text{cell }j}K_0(t;x,y)\,dy\,dt.
\]
在乘积测度 \(dt\,d\mathbb P_0\) 上应用 Hölder：
\[
 \mathbb E^u\int_a^b |R(t,X_t)|\,\mathbf1_{\{t<\theta\}}dt
 \le e^{(p-1)U^2b/(4D)}
 (b-a)^{1/p}\left(\sum_jM_jr_j^q\right)^{1/q}. \tag{5}
\]
再与 \((b-a)\max_jr_j\) 取较小值。本实现使用 \(p=2,4,8\) 并取较小的有效界；没有逐空间单元 Hölder 后相加。初始迹差用 (4) 同样合并空间质量。该估计对所有 admissible 控制统一成立，所以可以用于最优值下界。每个 slab 的区域覆盖、未覆盖区域的零延拓/额外误差都必须明确。

## 6. 被动质量及非多项式项全部向外包住

不把普通 mpmath 求积当作严格运输积分。对矩形
\([a,b]\times[y_0,y_1]\)，先取
\[
 m=\min\{|y-x+\beta t|:(t,y)\text{ 在该矩形}\}.
\]
它可由线性表达式的有理区间精确求得。Gaussian 因子上界只需最大化
\[
 t^{-1/2}e^{-m^2/(4Dt)}.
\]
若 \(m>0\)，最大点是 \(m^2/(2D)\) 在 \([a,b]\) 的投影；若 \(m=0,a>0\)，最大点是 \(a\)。另用
\[
 1-e^{-xy/(Dt)}\le\min(1,xy_1/(Da))\quad(a>0).
\]
当矩形含 \(t=0\) 的密度奇点，直接用该矩形占用质量不超过 \(b-a\)。其他情况用面积乘密度上界，再与 \(b-a\) 取 min。固定时间质量类似，并与 1 取 min。所有这些是解析上界，允许保守，但不丢弃正尾部。

非多项式算术如下：

- 正指数先二分参数到 \([0,1]\)。Taylor 部分和给下界，首个遗漏项 \(t_{n+1}\) 的尾部由
  \(t_{n+1}/(1-a/(n+2))\) 包住。每次舍入、恢复平方均向外；负指数取正区间倒数。
- 很大正衰减指数 \(z\) 使用严格正的代数上尾
  \(e^{-z}\le(1+z/64)^{-64}\)，不把正尾部设成 0。
- 平方根和 Hölder 所需分数幂，通过放大后的整数 \(n\) 次根上下界计算，不依赖浮点 pow。
- \(\pi=16\arctan(1/5)-4\arctan(1/239)\) 用交错有理级数及首个遗漏项包住。
- 所有后续运算使用 Fraction；取 min 的候选分别都是有效上界，取 max 的候选分别都是有效下界。

输入 float 只是近似场和参数的精确二进制有理定义；以上包络不依赖“浮点结果看起来足够接近”。有限辅助自核可以发现实现错误，但不替代上述全单元及运输界的数学依据。

## 7. 风险、能量和费用的可用结论

记 \(B_f^\pm\) 为正/负初始迹差经 (4) 的界，\(\mathcal T(R^\pm)\) 为各 slab 的 (5) 之和，\(b_f\) 为吸收边界及零上界的重构迹误差。真实过程首次出上界的概率至多
\[
 p_L\le F_{U-\beta}(T,L-x);
\]
出上界后再命中 0 的条件风险至多
\(r_L\le F_{\beta+U}(T,L)\)。
代码以第 2 节的向外解析 CDF 上界评价二者。因此实际反馈在 \(L\) 外取 0、重入后恢复控制也满足
\[
 \text{风险尾部}\le p_Lr_L,\qquad
 \text{能量尾部}\le rU^2T\,p_L. \tag{6}
\]
没有把人工上界视为真实吸收，也没有漏掉可能重入后的能量。

以风险为例，连续区间为
\[
 q^\pi\in[
 \widehat q-B_q^--\mathcal T(R_q^+)-b_q,\ 
 \widehat q+B_q^++\mathcal T(R_q^-)+b_q+p_Lr_L],
\]
再与已知物理范围 \([0,1]\) 相交。能量同理，尾部换为 (6) 的能量项，并与 \([0,rU^2T]\) 相交。原目标区间为
\([c q_{\rm lo}+E_{\rm lo},\,c q_{\rm hi}+E_{\rm hi}]\)；这里本面板 \(c\ge0\)。

由于 (2) 中任意控制的 advantage 非负，而且上界外继续费用非负，连续半直线最优惩罚值有统一下界
\[
 V_\delta^*\ge
 \widehat V-B_V^--\mathcal T(R_V^+)-b_V=:L_\delta.
\]
可再与 0 以及全时域解析风险下界乘 \(k\) 取 max。指定反馈的惩罚费用上界可以取以下两式较小者：
\[
 kq_{\rm hi}+E_{\rm hi},
\]
\[
 \widehat V+B_V^++\mathcal T(R_V^-)+\mathcal T(A_\pi)+b_V
             +k p_Lr_L+rU^2T p_L=:U_\delta^\pi.
\]
于是
\[
 0\le C_\delta^\pi-V_\delta^*\le U_\delta^\pi-L_\delta. \tag{7}
\]

要连接真实机会约束，先要求严格有理比较 \(q_{\rm hi}\le\varepsilon\)。仅在这个门通过时，该反馈才在本模型下得到连续可行性验证。弱对偶始终给出
\[
 J_\varepsilon^*\ge\max(0,V_\delta^*-\delta\varepsilon)
 \ge\max(0,L_\delta-\delta\varepsilon).
\]
因此可行反馈的原目标次优差满足
\[
 J^\pi-J_\varepsilon^*
 \le J_{\rm hi}^\pi-\max(0,L_\delta-\delta\varepsilon). \tag{8}
\]
这里没有假设强对偶，没有再次拟合条件状态 dual，也没有把特定反馈评价自动升级成机会约束最优解。

## 8. 可执行范围、证据及尚未闭合的部分

三层证据必须分开：

1. exact_cell_bounds.py 的全单元有理 Bernstein 界与完整接口比较；
2. rigorous_weight_bounds.py 的向外非多项式、killed 质量及 Girsanov/Hölder 运输界；
3. 针对一个精确输入文件、明确连续反馈、完整时空覆盖的组合运行。

辅助功能自核实际完成 1958 个检查，全部通过，耗时约 0.441 秒；含隐藏内部饱和、非均匀 Hermite、mixed-jet 缺陷、向外算术、核矩形及短窗界。原 SOURCE/RESULT 分别为 Git blobs `e2b0f6ea4b151ba996865de34275d7a8223b12cb`、`537def47f88aee1a363e9495a5a396e1568a6dd5`。这些有限功能检查不是全域证明或应用收益实验。

组合 V1 实际完成 374 个单元、17 个 slab 的计算，进度回执为约 40.703 秒；最终 JSON 写出因 Python 默认 4300 位整数转十进制限制失败。随后 executor 重置丢失了未归档的本地 cell/slab 原件。没有原始最终区间可供恢复；失败文件只保留明确标记的 observed-summary，Git blob `40b78ae51ae8ceaea7a7808cf605638407e612d3`。

后继 V2 保持全部数学参数、粗网格、界、原输入及 CPU 预算，仅为可信生成有理数提高本进程序列化预算，并支持显式数据目录。驱动与协议 blobs 分别为 `f2eb927c429fd36c857393d50fcb2062c4f46ba8`、`f26285b08dd31015e032e18d01c21e644828f756`。其真实结果必须以独立 CI 回执及原件为准，不冒充 V1 恢复件。

即使完成组合算术，风险门也可能仍不通过。应分别报告初始角点迹差、空间/时间重构残差、实际动作区间宽度、advantage、边界与远场项。粗包络过宽时，结论是 error_bound_inconclusive，不能把小网格拟合余量当连续可行性。后继收缩应针对实际主误差项，并保留前一协议和失败。

本稿没有证明多 cell、多次 reset、部分观测、一般耦合 FBSDE 的同类包络，也没有证明匹配风险的微小费用增益、神经表示或训练收益。物理模型、执行反馈和每份证据的范围均保持显式。
