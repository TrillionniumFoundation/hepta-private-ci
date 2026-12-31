# Hybrid 候选：严格低频核与二阶 jet 的实施合同

状态：纯数学和实施设计，**没有执行新的 hybrid 数值资格**。本文件承接 [HYBRID_ERROR_FACTOR_ZH.md](HYBRID_ERROR_FACTOR_ZH.md) 及其根代理独审。它不改变 R5/R7 的原模型、原门和实际结果，也不把已完成的 v3 CTMC 复现当作 hybrid 的实验证据。

## 1. 要解决的具体问题与固定面板

边界内使用精确 Brownian 两端首达，内部使用 CTMC；保留模式、确定不应期和上出口。共同边界因子使差变换高频衰减由固定 \(\ell>0\) 控制，而不是由可能趋零的初始位置控制。下一步的难点是把这个解析合同落实为**完整低频区间包围、显式尾和上出口未来计数费用之和**，并守住原误差门。仅比较几个时间点不够。

所有常量仍取精确有理数：

| 项目 | 固定值 |
|---|---|
| 扩散系数 \(D=\sigma^2/2\) | \(8/25\)，即 \(\sigma=4/5\) |
| 漂移 | \(-1/5,0,1/5\) |
| 内外模式接口 | \(\ell=1/8,\ \beta=1/4\) |
| 真正放电/reset | 只在到达 0 时发生；reset 距离 \(\xi_r=17/20\) |
| 确定不应期 | \(h=1/5\) |
| 上出口 | \(R=4\)，在两个有限比较对象中均为失败吸收，不回注 |
| 时间域 | 全部 \(t\in[0,6/5]\) |
| coarse/fine | \(\delta=1/8,1/16\)，原门分别 \(1/50,1/100\) |
| 复积分线及高频截断 | \(s=q+i\omega,\ q=1/2,\ \Omega=4096\) |
| 外部 Brownian 上出口费用的倾斜参数 | \(q_*=8\) |
| 计算精度 | 48 位 Decimal，所有科学区间外向舍入 |

两个固定初态律仍是：

1. fresh：内部模式，物理位置 \(9/20\)。
2. mixed：质量 \(1/2\) 在内部模式 \(\beta\)，质量 \(1/4\) 在内部模式 \(5/4\)，质量 \(1/4\) 在剩余不应期 \(1/10\) 的状态；该质量回归后在 \(\xi_r\) 启动。

内部的初态和 reset 只按原正 hat 投影一次/每事件一次；Brownian 对照始终取真实物理位置，不做 hat。四个需要的内部位置为 \(\beta,9/20,\xi_r,5/4\)。网格都与 \(\ell,\beta,R\) 对齐。不存在时间步反复投影。

边界模式 \(x\in(0,\beta]\) 的解析式仍保留；本次十二门只评价上述两个固定初态律。已有六角点证明不能代替这次全时间资格，也不自动推出全 \(x\)、全初始年龄分布或受迫网络结论。

## 2. 内部首达核的稳定表示

令
\[
r_\pm=D/\delta^2\pm\mu/(2\delta),\quad
A=s+r_++r_-,\quad W=\sqrt{A^2-4r_+r_-},
\]
平方根取原 R6 已证明的解析主支，定义
\[
\rho(s)=\frac{2r_-}{A+W},\qquad
\eta(s)=\frac{r_+}{r_-}\rho(s)^2.
\]
设 \(L=R-\ell,\ N=L/\delta\)；coarse 的 \(N=31\)，fine 的 \(N=62\)。内部格点下出口变换为
\[
I_\delta(s,\ell+i\delta)
=\rho(s)^i\frac{1-\eta(s)^{N-i}}{1-\eta(s)^N},
\quad 1\le i<N. \tag{1}
\]
端点必须精确返回 \(I_\delta(s,\ell)=1\)、\(I_\delta(s,R)=0\)，不在端点使用会产生可避免消去的商式。

证明：差分方程
\(r_+I_{i+1}+r_-I_{i-1}-(r_++r_-+s)I_i=0\)
的两个根为 \(\rho\) 与 \(r_-/(r_+\rho)\)。代入 \(I_0=1,I_N=0\) 得 (1)。因此上出口单列为失败；不能把总离开率或全部吸收出口当作下出口回注。

对真实内部位置 \(x\)，以有理权重在相邻两格点应用 (1)。该正组合已经包括初态/reset 的空间投影误差；不能又把 Brownian 对照投影到同一两点来抵消它。

Brownian 内部核写成无增长指数的形式。令
\[
\kappa(s)=\frac{\sqrt{\mu^2+4Ds}}{2D},\quad y=x-\ell,
\]
则
\[
I_B(s,x)=
e^{-(\mu/(2D)+\kappa)y}
\frac{1-e^{-2\kappa(L-y)}}{1-e^{-2\kappa L}}. \tag{2}
\]
同样精确处理 \(y=0,L\)。该公式是到达 \(\ell\) 且尚未到达 \(R\) 的折现首达核。

由于 \(q>0\)，
\[
0<\rho(q)<\min(1,r_-/r_+),\quad
|\rho(q+i\omega)|\le\rho(q),\quad
|\eta(q+i\omega)|\le\eta(q)<1.
\]
前一模界来自非负、可缺陷的首达测度的 Laplace 变换；它不是在复矩形上断言逐点非负。因此 (1) 分母的严格模下界为
\[
1-\eta(q)^N>0. \tag{3}
\]
令 \(k_q=\sqrt{\mu^2+4Dq}/(2D)>0\)，(2) 分母模下界为
\(1-e^{-2k_qL}>0\)。

利用 \(\beta=2\ell\)，两端 Brownian 的共同核可进一步写为
\[
a_0(s)=K_0(s,\ell)=
\frac{e^{-\mu\ell/(2D)}e^{-\kappa\ell}}
     {1+e^{-2\kappa\ell}},\qquad
b_0(s)=K_\beta(s,\ell)=e^{\mu\ell/D}a_0(s). \tag{4}
\]
这里 \(a_0\) 是边界核，**不是** reset 距离。其分母模下界
\(1-e^{-2k_q\ell}>0\)。全式避免直接计算大型 sinh/cosh，但外向区间依赖膨胀仍可能导致预算失败，不能预先承诺一定通过。

## 3. 使用真实正轴值的两级分母下界

对 \(j\in\{\delta,B\}\)，定义
\[
d_j(s)=1-b_0(s)I_j(s,\beta),\quad
U_j^{\rm in}(s,x)=\frac{I_j(s,x)a_0(s)}{d_j(s)}.
\]
在正轴计算并保存实际区间
\[
d_j^{q}=1-b_0(q)I_j(q,\beta)>0,\qquad
B_j(q)=U_j^{\rm in}(q,\xi_r).
\]
这是每个固定配置的一次正轴上下文计算，所有请求与底层算术计费，不是免费先验。

正首达测度给出
\[
|d_j(q+i\omega)|\ge d_j^q,\qquad
|1-e^{-sh}B_j(s)|\ge
D_j^q:=1-e^{-qh}B_j(q)>0. \tag{5}
\]
这些下界通常比只用 \(1-e^{-qh}\) 强，但其实际数值和改善幅度必须由新资格记录。原始粗界仍可用来证明准入：
\(d_j^q\ge1-b_0(q)>0\)，\(D_j^q\ge1-e^{-qh}>0\)。

实现必须用上述实区间的**下端**作为模下界，并验证严格为正。正轴概率值和物理模式给出的 [0,1] 交集可以使用，但必须记录交集来源；不得对复数核或任意截断级数作概率裁切。

若复矩形的直接倒数因包含零而拒绝，可以采用有证明下界的倒数：
先算 \(H=(\Re z)^2+(\Im z)^2\)，再与 \([L^2,\infty)\) 相交，\(L>0\) 为同一解析分母的已证模下界，最后返回
\(\bar z/(H\cap[L^2,\infty))\)。
空交集是错误/拒绝，不能修改下界继续。这个操作只外包真实解析像，不声称整个原复矩形都避开零。

## 4. 同一解析前向的二阶 jet

jet 定义为 \((f,f_s,f_{ss})\)，不除阶乘；不是神经网络参数梯度接口。基本规则为
\[
(fg)_{ss}=f_{ss}g+2f_sg_s+fg_{ss},
\]
\[
(d^{-1})_s=-d_s(d^{-1})^2,\quad
(d^{-1})_{ss}=2d_s^2(d^{-1})^3-d_{ss}(d^{-1})^2,
\]
\[
(e^f)_s=e^ff_s,\quad (e^f)_{ss}=e^f(f_s^2+f_{ss}).
\]
整数幂使用正整数幂法则/平方乘法，0 次幂精确为 1。每次实际底层运算均计数；同一次 jet 内可复用相同的 \(\rho,\eta,\kappa\) 和幂，但不得把重算计为缓存命中。

根的导数使用
\[
\rho_s=-\rho/W,\qquad
\rho_{ss}=\rho(W^{-2}+AW^{-3}), \tag{6}
\]
\[
\kappa_s=(\mu^2+4Ds)^{-1/2},\qquad
\kappa_{ss}=-2D(\mu^2+4Ds)^{-3/2}. \tag{7}
\]
实现先取一次有证明下界的逆，再相乘形成逆的幂。不能先形成宽复矩形 \(W^2,W^3\) 再求逆；原 R7 已真实发生过这种依赖膨胀导致的实现拒绝。

所需模下界也有简单证明。令 \(A_q=q+r_++r_-\)、\(c=4r_+r_-\)，则
\[
|W(q+i\omega)|^4
=(A_q^2-c)^2+2(A_q^2+c)\omega^2+\omega^4
\ge W(q)^4>0.
\]
因此 \(|W(s)|\ge W(q)>0\)。对于 \(V=\sqrt{\mu^2+4Ds}\)，同样有
\(|V|\ge\sqrt{\mu^2+4Dq}>0\)。

固定延迟必须保持完整相位：
\[
e^{-su}\mapsto(e^{-su},-u e^{-su},u^2e^{-su}),
\]
其中更新使用 \(u=h\)，初始 refractory 质量使用其剩余时间 \(u=1/10\)。不能只保留模 \(e^{-qu}\) 替代实际低频前向；它只可用于模上界。

整个 \(U_j,A_j,B_j,\Psi_j,Z\) 都由同一套 jet 运算生成；解析分母的正轴下界只是外包辅助量，不当作前向中的替代分母。频率导数为 \(Z_\omega=iZ_s\)、\(Z_{\omega\omega}=-Z_{ss}\)。二阶范数可沿用，但一阶相位的 \(i\) 不能漏掉。

## 5. 保留共同因子，收紧高频费用

令 \(\Delta I_x=I_\delta(s,x)-I_B(s,x)\)。使用已证明的恒等式直接构造差：
\[
\Delta U^{\rm in}_x
=a_0\left[
\frac{\Delta I_x}{d_\delta}
+\frac{I_B(s,x)b_0\Delta I_\beta}{d_\delta d_B}
\right], \tag{8}
\]
\[
\Delta U^{\rm bd}_x=
K_\beta(s,x)a_0
\frac{\Delta I_\beta}{d_\delta d_B}. \tag{9}
\]
不要先分别估计两条完整 \(U\) 的模，再相加；这会丢掉共同边界因子。低频的 \(\Delta I_x\) 本身仍用完整区间差，不替换为正轴差。

在正轴定义
\[
E_x=I_\delta(q,x)+I_B(q,x).
\]
非负首达测度保证 \(|\Delta I_x(s)|\le E_x\)。**不能**用
\(|I_\delta(q,x)-I_B(q,x)|\) 作为整条复竖线上差的模界。

由 (8)–(9) 得
\[
|\Delta U_x(s)|\le |a_0(s)|\,C_x,
\]
其中
\[
C_x^{\rm in}=
\frac{E_x}{d_\delta^q}
+\frac{I_B(q,x)b_0(q)E_\beta}{d_\delta^q d_B^q}, \tag{10}
\]
\[
C_x^{\rm bd}=
\frac{K_\beta(q,x)E_\beta}{d_\delta^q d_B^q}. \tag{11}
\]
后者可以用 \(K_\beta(q,x)\le1\) 得到与 \(x\downarrow0\) 无关的界，但本次低频资格不因此扩展为全部边界初态。

记 \(C_r=C_{\xi_r}^{\rm in}\)，固定初态的差系数为
\[
C_A^{\rm fresh}=C_{9/20}^{\rm in},\qquad
C_A^{\rm mixed}=\tfrac12C_\beta^{\rm in}
+\tfrac14C_{5/4}^{\rm in}
+\tfrac14e^{-q/10}C_r. \tag{12}
\]
\(A_B(q)\) 则按同一个固定初态律直接构造 Brownian 有限上出口的正轴初次核。设 \(r(s)=e^{-sh}\)，累计事件测度变换满足
\[
\Psi_j=\frac{A_j}{1-rB_j},\qquad
\Delta\Psi=
\frac{\Delta A}{1-rB_\delta}
+\frac{rA_B\Delta B}{(1-rB_\delta)(1-rB_B)}. \tag{13}
\]
于是
\[
|\Delta\Psi(s)|\le |a_0(s)| C_\Psi,\qquad
C_\Psi=
\frac{C_A}{D_\delta^q}
+\frac{e^{-qh}A_B(q)C_r}{D_\delta^qD_B^q}. \tag{14}
\]
这一步才是使用实际 \(B_j(q)\) 收紧 renewal 分母的正确位置。所有系数都由同一次正轴上下文向上包围，并保存 \(d_j^q,D_j^q,E_x,C_x,C_A,A_B(q),C_\Psi\) 的来源。

令 \(Z(s)=\Delta\Psi(s)/s\)，\(z_\Omega=\ell\sqrt{\Omega/(2D)}\)。原高频证明给出
\[
|a_0(q+i\omega)|\le C_\Omega
e^{-\ell\sqrt{\omega/(2D)}},\quad
C_\Omega=
\frac{e^{-\mu\ell/(2D)}}{1-e^{-2k_\Omega\ell}},
\]
其中 \(k_\Omega=\max(k_q,\sqrt{\Omega/(2D)})\)。因此新的显式尾为
\[
\int_\Omega^\infty |Z(q+i\omega)|\,d\omega
\le 2 C_\Omega C_\Psi E_1(z_\Omega)
\le \frac{2C_\Omega C_\Psi e^{-z_\Omega}}{z_\Omega}. \tag{15}
\]
本固定面板恰有 \(\sqrt{\Omega/(2D)}=80\)、\(k_q^2\le425/256<80^2\)，所以 \(z_\Omega=10\)、\(C_\Omega=e^{-25\mu/128}/(1-e^{-20})\)。这是精确常量化简，不是新增数值实验。不得在没有实际 \(C_\Psi\) 外包之前声称尾项已达到某个门。

## 6. 低频积分与上出口未来事件费用

初始频率分割保持
\[
0,\tfrac14,\tfrac12,1,2,4,\ldots,4096.
\]
每格计算中心和整个格的完整 \(Z,Z_s,Z_{ss}\)，记录复矩形，而不只记录点值。在中心 \(c\)、半宽 \(v\) 上，若
\(n_0^\pm\) 包围 \(|Z(c)|\)，\(n_1^+\) 上界 \(|Z_s(c)|\)，\(M_2\) 上界全格 \(|Z_{ss}|\)，则
\[
L=\max(0,2v n_0^- -v^2n_1^+-M_2v^3/3),
\]
\[
U=2v\sqrt{(n_0^+)^2+v^2(n_1^+)^2/3}+M_2v^3/3. \tag{16}
\]
前式由三角不等式，后式由仿射项平方积分、Cauchy–Schwarz 和 Taylor 余项积分得到；都要外向舍入。二分后可把父格区间与子格和作交集，空交集必须拒绝。

(16) 与 (15) 比较的是 **同上出口** \(H_\delta^R\) 与 \(B^R\)。目标仍是原无上出口 Brownian \(B^\infty\)，故还要加第一次 Brownian 上逃逸后余下的事件数：
\[
0\le M_{B^\infty}(t)-M_{B^R}(t)
=\mathbb E[1_{\{\tau_R\le t\}}
 M_{B^\infty}(R,t-\tau_R)]
\le M_{B^\infty}(R,T_{\max}). \tag{17}
\]
它不是单纯上逃逸概率。因初始/reset 距离为正、\(h=1/5\)，在 \(T_{\max}=6/5\) 内最多六次事件。用
\[
L_*(x)=
\exp\!\left[-\frac{\mu+\sqrt{\mu^2+4Dq_*}}{2D}x\right],\quad q_*=8
\]
得到可执行上界
\[
E_R^B=
e^{q_*T_{\max}}L_*(R)
\sum_{k=0}^{5}
\left(e^{-q_*h}L_*(\xi_r)\right)^k. \tag{18}
\]
这采用 Brownian 的未来事件值，不能误用 R7 的 CTMC 上出口费用。上界与网格无关，同一 \(\mu\) 的两个网格可以共享已计费的值。

最终对每个固定初态律的充分界为
\[
\sup_{0\le t\le T_{\max}}
|M_{H_\delta^R}(t)-M_{B^\infty}(t)|
\le
\frac{e^{qT_{\max}}}{\pi}
\left(\sum_{\rm root}U_{\rm root}
+\mathcal T_{\rm high}\right)+E_R^B. \tag{19}
\]
变换差绝对可积、固定正初态/剩余不应期下累计值连续，支持整段时间反演；\(t=0\) 由连续性和无初始事件包含。若对应绝对积分的下界已经使该充分界方法无法达到原门，只能记录 method obstruction，不能当作真实误差下界。

## 7. 最小源码与完整输出

拟用新的 tools/hcsn/hybrid_uniform_bound_20261231_r9；原 R7/R8 源和结果不动。arithmetic.py 逐字复用 fbb 的标准库外向原语（SHA256 a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149），新的有证明下界倒数放入新模块。model.py 实现 (1)–(15) 和 (18)，qualify.py 固定六配置/两初态，不读取 v3 节点作为 hybrid 的新证据。

建议接口 HybridTransform(engine,mu,delta,record)、evaluate(left,right) 返回完整两通道 \(Z,Z_s,Z_{ss}\)、tails() 返回高频和上出口费用。分母下界必须来自相同配置；只接受列明的精确有理数、\(s=q+i\omega,0\le\omega\le4096\)。非法类型、非有限值、布尔、域外配置、不正下界、矛盾区间或空交集均拒绝，不自动裁切、提精度或改参数。

节点保留 id/parent/left/right/children/status；中心 \(Z,Z_s\)、全格 \(Z_{ss}\) 的复矩形及范数/M2；local/aggregate 积分；所有正轴中间量、尾分账及每次细分的两通道状态。完整树是后续输入，compact 仅导航。根格全频覆盖必须可独立复核。

## 8. 首版预算与唯一执行

| 项目 | 上限 |
|---|---:|
| 配置/正轴上下文 | 6 |
| 每配置原根格 | 15 |
| 每配置节点 | 1,363 |
| panel / split / 完整jet / tail | 8,192 / 4,051 / 16,384 / 6 |
| real / complex operation | 40,000,000 / 8,000,000 |
| transcendental / trig term | 400,000 / 20,000,000 |
| constant conversion | 2,000,000 |
| setup / pi_term / coefficient | 1 / 80 / 66 |
| 科学墙钟 / 包装含归档 | 180 / 240 秒 |

新增正轴核请求另限60次：每配置 \(a_0,b_0\) 及两模型各四位置；上出口 Laplace 核另限12次：每配置 \(L_*(R),L_*(\xi_r)\)。底层运算同时计入表内；首版每配置独立计算/保存，不隐含未计费跨配置缓存。

每格中心/全格各一次完整 jet；两通道共享同一频格核。沿用原细分优先级：尚未判定通道的最大积分宽度，同宽按左端和 id；严格中点二分。原 q/Ω/精度/门/初态/reset/h 均不改变。

- (19) 严格上端不超过原门才 qualified。
- 逆变换因子下端乘已证绝对积分下端超过原门，只标 fixed_majorant_obstruction。
- 节点/操作/时间耗尽则保留 unresolved 或明确 budget failure。
- 原十二门全部 qualified 才整体 acceptance=true。

每次实际转换、正轴核、分母交集和全格 jet 请求先挂 started，完成/失败分别记录；缓存命中分开。OS 强杀只保证已经落盘部分，不能称未保存RAM数组完整。不得补跑或改门后替换第一次面板。

父子实际同一CPU；child AS硬限1GiB，父用原已审动态B并读回；B+1GiB只对应这两进程，外部provider/监督另计。包装保留父亡联动、owned-child回收、源输入前后身份与完整原件。先正式Colab/Kaggle准入；不使用URL、压缩源或拆件绕过provider合同。任何UNKNOWN只恢复原请求。

当前0 hybrid科学请求/进程/结果，尚无实现资格。先发布静态源、身份与包装，独审后才唯一执行；不做未记录小探测、参数扫描或旧Gaussian参考重算。

## 9. 范围

这是经典首达、强Markov、正更新及区间反演在当前HCSN合同中的组合，不认领上述经典对象为新发明。即使本面板通过，也不自动得到任意金融反馈/移动边界闭式、任意初态年龄律的低维闭合、F64/HIA全时间实现界、神经参数梯度或网络训练优势。

边界Brownian等待需要模式和剩余等待/年龄信息，不能改叫一个指数等待。六角点证明、固定初态全时间资格、在线多层训练是不同范围。本文只冻结第二项的实施设计；真实费用、门和失败原因等待新原件。
