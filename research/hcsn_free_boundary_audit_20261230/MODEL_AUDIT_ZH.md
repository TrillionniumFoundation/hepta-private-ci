# HCSN 原始模型与参数梯度：独立来源审计

日期：2026-12-30。主线固定 `6d341283fb8c4eda5b147f77b4c8fb09c7e305ef`；另读 resolvent 与 integration 分支，读取后取得的头分别为 `88302c8958ae0e12526097e0062ae1b02782a387`、`7b724cd03c2ee783297ee8ede8ec1a0e5fafc430`。以下是已读模块专项审阅，不能当成全仓逐行审计。

## 1. 原论文对象及可行映射

He、Xiong，*Rollover Risk and Credit Risk*, *Journal of Finance* 67(2), 391–430 (2012)。[DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)；[作者正式版](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。核对第394–401页及附录A。

原模型采用风险中性GBM、固定期限的连续债务滚动、外生流动性成本。股权承担滚动损益，其停止边界满足零值与零斜率。解析式包含首达概率及贴现首达量。原文没有独立panic-put神经力、神经reset或重复发放机制；协调挤兑也不是该文采用的机制。

可以把继续价值、首达风险与明确恢复机制组合为神经模块。但正值股权不会自动成为恢复力，风险值不会自动产生恐慌相变；极性与状态方程需要定义。当前仓库已提供不同的renewal、真实首达及CTMC实现，应保持各自对象身份。

固定参数下的金融边界 `b` 为常数；只传它不能携带样本信息。应传 `x=log(V/b)`、归一化股权、风险或通量，或者让参数由输入生成并保留边界导数。

## 2. 重要导数与语义条件

### 自由边界求导

不应从 `E(b,theta)=0` 写出 `db/dtheta=-E_theta/E_V`，因为smooth pasting使分母为零。可以对独立smooth-fit残差 `g(b,theta)=partial_x E_b(0;theta)=0` 求导，在 `g_b != 0` 时得到 `D_theta b=-g_b^{-1}g_theta`。`g_b`包含边界变化对债价和股权函数本身的影响。已有Green表达式将原模型的残差化为关于b的线性方程。

固定资产V而改变参数时，还必须计入 `D_theta x=-D_theta b/b`。固定x与固定V是两种不同的导数实验，不能互相替代。

### Call与首达风险不是相同的粘贴条件

股权在停止区延拓为零后为C1，继续区首项为二次项。对 `dX=nu dt+sigma dW`、首达0的时间tau，永久贴现首达量为

\[
H_q(x)=e^{-\kappa_qx},\qquad
\kappa_q=(\nu+\sqrt{\nu^2+2q\sigma^2})/\sigma^2.
\]

q>0时 `H_q(0)=1` 而 `H_q'(0)=-kappa_q != 0`。将风险通道在停止区延拓为1通常不是C1。双通道可提供不同局部梯度，但不能仅凭去掉0/1输出宣称跨界全域光滑。

### 再生与时间变化

重置到 `x_r>0` 且固定不应期d后，折现期望事件数是

\[
N_q(x)=H_q(x)/(1-e^{-qd}H_q(x_r)).
\]

nu<0时长期平均率为 `1/(d+x_r/(-nu))`；nu=0周期均值无穷；nu>0存在逃逸。主线 `first_passage_reset_20261229_r2` 已实现这些区分，不计本轮新增。

确定光滑 `b(t)` 使安全距离漂移增加 `-b'(t)/b(t)`；随机边界还改变噪声和协变差。每段重算固定边界函数是另一种合法网络定义，不等于一般动边界首达解。若把Call/风险的导数加入实际漂移，也改变了生成元，原金融函数可作参考特征，但不会自动成为新反馈系统的精确价值。

## 3. 已有实现与未重复计算的贡献

| 对象 | 已有能力 | 实际范围 |
|---|---|---|
| R11 `kernel.py`, blob `509a4811d9f6ac9b96ef8933e82bd8ad6045f040` | 9参数+状态完整值/Jacobian；近零商式积分；边界ODE展开 | public API流动性下限仍为1e-4 |
| `rollover_oracle_20261228/oracle.py`, blob `57d2b9ce486437df830176aa0819ee83ebf43121` | 首达积分独立边界，含零流动性 | 后验求积误差估计 |
| `cashflow_oracle.py`, blob `8d12b030a96466454f8dd8302e45a0f3f5785f96` | 低正利率现金流稳定表达 | 声明的有限profile，不含精确q=0 |
| `integrated_operator_20261229_r2/model.py`, blob `91637a2891732695fad9aef0a2187a16f4976c4f` | 固定BASE HX→反向极性renewal→theta记忆→读出 | 训练距离/末层，未训练金融参数 |
| resolvent分支 `resolvent.py`, blob `b14e54401a93f9ee69a6a9c9d6cb261ff3d2f5b6` | 等价股权式、完整9参数导数、零流动性API | 非局部表示替换，复用既有边界与局部核 |
| integration `renewal_boundary/operator.py`, blob `480129b3a15383bfd48e56b969e5882f5d321388` | 首达/不应期Torch图及b,V链式法则 | b是传入量，未连金融自由边界根 |
| integration `closed_loop/features.py`, blob `01e35bfe3a3e036703ab9ce2119246a258335bb0` | 固定BASE两处距离的读出 | 没有可训练金融参数 |
| integration `joint_flow/model.py`, blob `1c03bb05bda59c7cec6229c1850e21b8c96c963a` | 9个联合CTMC状态、8个耦合权重 | joint9不是9个金融参数；读出固定、H=0 |

同时对照两份主线数学稿 `hcsn_rollover_review_20261228/MATHEMATICS_ZH.md` 与 `hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md`。全局停止充分域、切换输入收缩、正记忆增益及小增益反馈已有条件性证明，不能重新计作本轮发现。

integration的联合Girsanov参数场稿证明固定可预测特征泛函下的收益曲率界，明确没有完整联合目标梯度的解析求值器，也没有直接从知识生成新骨干权重的结果。比较API对integration只列出300文件，已触及上限；上述结论只覆盖已读源码。

## 4. 本轮独立数值核验

`hx_independent.py` 从Eq12编写80位参考，另以首达积分计算边界，核对现有三条实现。2个参数组、每组9个流动性值：0、1e-16、1e-12、1e-10、1e-8、1e-6、1e-4、.01、.1。结果在 `hx_independent_results.json`。

| 对照 | 最大误差 |
|---|---:|
| 新独立Green积分对80位边界 | 2.1316282072803006e-14 |
| 既有oracle对80位边界 | 1.4210854715202004e-14 |
| 既有cashflow oracle对80位边界 | 1.4210854715202004e-14 |
| 既有FullHX内部边界对80位边界 | 7.105427357601002e-14 |
| 既有FullHX边界9参数Jacobian尺度误差 | 9.164465448629655e-14 |

尺度定义为 `abs(actual-reference)/max(1,abs(reference))`。18例通过预定1e-8门槛。内部FullHX调用未扩大public API范围。执行环境是本地CPU数值复核，没有网络训练或Colab性能含义。

首次高精度导数参考在精确零流动性处也受到可去分式再相消影响；失败保留于 `hx_independent_reference_v1_failed.json`。增加100个guard bits后，与200个guard bits及步长1e-20/1e-25的高精度对称差分一致，才得到上述结果。这是本轮参考脚本的修正，不是仓库旧核缺陷。

裸binary64商式在零/极小流动性下不稳定，但旧R11已经处理。因此本轮没有把近零商式报告为新修复。有效新增方向是原9参数→内生b→固定资产下安全距离→多层/多步真实损失的反传接线，并分别核验每条导数路径。

## 5. 新增命题：固定资产下的金融时间规范不变性

**命题。** 令s>0，并同时变换

\[
(r,\delta,\sigma,\ell,m,C,P,\alpha,\pi)
\mapsto (sr,s\delta,\sqrt{s}\sigma,s\ell,m/s,sC,P,\alpha,\pi).
\]

假设变换前后都位于所声明参数域与同一合法停止分支。固定资产V，金融边界b、股权E、有限期限首达概率F及贴现首达量G不变。以原文“单位债券”归一化的价格d则乘s。特别地，归一化Call `E/(E+b)` 不变。这比共同C/P尺度不变性更强地说明：即使V固定，完整9参数仍存在一个精确不可辨识方向。

**严格变量变换证明。** 原资产生成元为

\[
\mathcal L=(r-\delta)V\partial_V+\tfrac12\sigma^2V^2\partial_{VV}.
\]

变换后 `L_s=sL`、`q_s=sq`。通过Brownian时间缩放，可将新过程耦合为 `V_t^(s)=V_(st)`。因此对同一固定边界，首达时间满足 `tau_b^(s)=tau_b/s`，而债券期限是 `m_s=m/s`。事件 `tau_b^(s)<=m_s` 与原事件相同，且 `q_s tau_b^(s)=q tau_b`；F、G均不变。

原每单位本金 `p=P/m` 和票息 `c=C/m` 在变换后分别为 `p_s=sp`、`c_s=s²c`。定义

\[
d_s(V,\tau_s;b)=s\,d(V,s\tau_s;b).
\]

其期限导数、生成元项、贴现项都乘s²，因此满足新债价方程。到期支付为sp，违约支付为 `s alpha b/m=alpha b/m_s`，与新合同一致。由相应线性边值问题的唯一性，所定义d_s就是新债价，尤其 `d_s(V,m_s;b)=s d(V,m;b)`。

股权运行收益

\[
g_b(V)=\delta V-(1-\pi)C+d(V,m;b)-p
\]

随变换整体乘s。令停止时间在两过程间以 `tau_s=tau/s` 对应，变量代换u=st给出

\[
E_V\int_0^{\tau_s}e^{-sr t}\,s g_b(V_{st})\,dt
=E_V\int_0^\tau e^{-ru}g_b(V_u)\,du.
\]

对每个候选定价边界b，把停止时间先取为该阈值的首达时刻，上式保持候选股权价值及其smooth-fit残差。故满足所声明停止准入条件的自洽边界解集合不变；存在唯一边界，或采用等变的可微分支选择时，所选边界不变。债价对候选b的依赖必须同时保留，第6.2节完整说明这一自洽范围。证明既不依赖数值拟合，也不把有限差分当数学依据。

**精确Jacobian恒等式。** 在s=1微分，定义

\[
\mathscr D=r\partial_r+\delta\partial_\delta+
\tfrac12\sigma\partial_\sigma+\ell\partial_\ell
-m\partial_m+C\partial_C.
\]

固定V，并采用上述等变的可微选择分支时，`D b=D E=D F=D G=0`，`D d=d`。对应9参数方向是

\[
v_{\rm time}=(r,\delta,\sigma/2,0,0,\ell,-m,C,0).
\]

若神经系统仅通过上述不变金融特征读取这些参数，且独立的神经dt与其他权重保持固定，则整个递推和损失沿此方向不变。若实现额外把r等数值当作神经恢复率使用，则已改变模型合同，不能继续引用这个网络层结论。

**对参数场逆设计的作用。** 仅用这些输出不能唯一识别9个金融参数。应固定一个时间标尺，例如固定m，或纳入有外部物理时间单位的额外观测。正则项可以选一个代表，但不会凭空增加可辨识信息。若观测合同本来已固定物理期限，则只有遵守该合同的参数变化可被允许。

该命题已交由新parameter_flow资格脚本验证有限变换和逐层损失方向导数。它与既有 `BOUNDARY_IDENTIFIABILITY.zh.md` 中固定相对坐标的C/P共同缩放不同；后者固定V时通常不成立。

## 6. 时间规范命题的单位与均衡范围复核

本节补足第5节的单位约定，并严格限定其中关于停止策略与边界选择的陈述；没有改动已冻结的 `parameter_flow_20261230/model.py`。

### 6.1 固定发行期限、剩余期限与债券计量单位

原文第395–396页（§I.B–C，公式2–4）规定每次新发债券的固定原始期限为m，存量债券的剩余期限在 `[0,m]` 均匀分布。因此平均剩余期限是m/2；不能把模型参数m直接叫作平均剩余期限。原文用m个归一化单位计量债务，单位本金为P/m、单位票息为C/m，每dt到期dt个这样的单位。[作者正式版](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

为避免把该记账约定误解成不变的物理债券张数，显式写出剩余期限密度。期限落在 `[tau,tau+d tau]` 的债务，本金和票息率分别为

\[
\frac{P}{m}\,d\tau,\qquad \frac{C}{m}\,d\tau.
\]

取新时钟坐标 `t_s=t/s`、`tau_s=tau/s`，则 `m_s=m/s`、`d tau_s=d tau/s`。总本金仍为P，总票息率变为C_s=sC。于是

\[
p_s=\frac{P}{m_s}=sp,\qquad
c_s=\frac{C_s}{m_s}=s^2c.
\]

这里的两个s来自不同位置：一个来自“单位时间”的变化，另一个来自作者“每一个剩余期限单位对应一个债券计量单位”的归一化变化。相应债券组的本金是 `p_s d tau_s=p d tau`，相应债券组的票息率是 `c_s d tau_s=s c d tau`，正好是同一组债务在新时钟下的本金和票息率。并不是保持同一债券面额不变而将其票息无故乘s²。

同理，d是作者一个归一化债务单位的价格，并不是整本债务的价格。定义债务组合总市值

\[
D(V;b)=\int_0^m d(V,\tau;b)\,d\tau.
\]

由第5节已证的 `d_s(V,tau_s;b)=s d(V,s tau_s;b)`，有

\[
D_s(V;b)
=\int_0^{m/s}s\,d(V,s\tau_s;b)\,d\tau_s
=D(V;b).
\]

每一个新时钟dt_s期间的到期本金为 `p_s dt_s=p dt`，新发行收入为 `d_s(V,m_s;b)dt_s=d(V,m;b)dt`，总票息为 `C_s dt_s=C dt`。这也直接验证了滚动现金流的量纲与积分变换一致。若另选固定物理债券面额的计量方式，则应把发行密度乘s，单张债券价格无需乘s；两种记账方式给出相同的总现金流。流动性原变量可取 `xi_s=s xi`、无量纲比例成本k不变，从而 `ell_s=s ell`。

### 6.2 自洽边界解集合与停止策略的适用范围

股权现金流 `g_b` 通过新债价格依赖候选边界b。关于每个停止策略收益及其上确界的推广，需要先固定候选定价规则及对应admissible stopping domain。自洽金融边界同时要求债价和股东策略一致。以下论证使用原文的平稳阈值类，直接证明这一自洽边界集合的等变性。

对每个固定候选b>0，令 `d_b^theta` 是以b为违约边界的债价解，令

\[
\tau_b=\inf\{t\ge0:V_t\le b\},\qquad
E_b^\theta(V)=\mathbb E_V^\theta\!\left[
\int_0^{\tau_b}e^{-rt}g_b^\theta(V_t)\,dt\right].
\]

在所声明正r、正delta及有限增长条件下，上式绝对可积；线性增长项由 `E[e^{-rt}V_t]=V e^{-delta t}` 控制。它定义的是该候选阈值的股权价值，尚未假定b是最优边界。时间缩放对每个候选b同时给出

\[
d_b^{\theta_s}(V,\tau_s)=s d_b^\theta(V,s\tau_s),\quad
g_b^{\theta_s}(V)=s g_b^\theta(V),\quad
E_b^{\theta_s}(V)=E_b^\theta(V).
\]

令边界残差为 `R_theta(b)=partial_V E_b^theta(b+)`。在存在单侧导数的候选域，直接有

\[
R_{\theta_s}(b)=R_\theta(b).
\]

因此零值、smooth fit、继续区非负性及对应的增长/横截条件同时保持。若用平稳停止验证条件筛选解，运行现金流和 `(L-r)E+g` 共同乘正数s，所需符号不变；既有充分条件 `P-alpha b>=0` 保持不变，而 `C-(r+ell)alpha b>=0` 的左边乘s。设 `B(theta)` 为满足上述自洽方程与已声明 admissibility 条件的边界集合，则

\[
\mathcal B(\theta_s)=\mathcal B(\theta).
\]

这是不需要唯一性假定的准确结论。若该集合只有一个元素，或显式采用对这个时间变换等变的分支选择规则，才能写所选 `b*(theta_s)=b*(theta)`。可微Jacobian零方向则是这一可微选择分支上的结论。若希望使用一般停止时间的表述，需先固定b的价格函数、规定其继续/停止域延拓，再用 `F_t^s=F_{st}` 对应滤过，使 `tau -> tau/s` 成为 admissible stopping times 的双射；由此保持的是该固定价格规则下的最佳反应价值，最后还必须另外施加价格规则与最优边界的一致性。

该命题要求同时变换所有列出的金融时间参数。固定外部物理期限、不可缩放的交易时点或额外策略约束可能破坏上述对应。数值参数box也并非自动在缩放下不变；实际资格检查只适用于变换前后都落在原准入域的s。有限精度的128eps安全裕量是实现门槛，不应混同于实数模型中精确等变的经济条件。

## 7. 新renewal层的区间不变性与单步解析解

下面证明针对新 `parameter_flow_20261230/model.py` 的实际方程，不把它当作原金融过程自动导出的神经方程。固定一个步长内的金融通道

\[
(c,p,h)\in[0,1]^3,\quad
\rho=\tfrac12,\quad \kappa=\tfrac34,\quad
\alpha_c=\tfrac3{16},\quad\alpha_p=\tfrac9{16},\quad\beta=\tfrac14,
\]

并令 `A=alpha_c(1-c)+alpha_p p`。代码的状态 `(z,a)` 与每步从零开始的期望事件计数n满足

\[
\dot a=\rho-(\rho+h)a,\qquad
\dot z=-\kappa z+\kappa(A+\beta h a),\qquad
\dot n=ha.
\]

### 7.1 正向不变域

在a=0边界，`a'=rho>0`；在a=1边界，`a'=-h<=0`。所以从 `[0,1]` 出发的a保持在该区间。由于 `alpha_c+alpha_p+beta=1`，在这个区间有

\[
0\le A+\beta ha\le\alpha_c+\alpha_p+\beta=1.
\]

因而z=0时 `z'>=0`，z=1时 `z'<=0`，矩形 `[0,1]^2` 正向不变。更直接地，z的变常数表达式是非负权重的组合：

\[
z(t)=e^{-\kappa t}z_0+
\kappa\int_0^t e^{-\kappa(t-u)}(A+\beta h a(u))\,du,
\]

两个权重分别为 `e^{-kappa t}` 与 `1-e^{-kappa t}`，因此 `0<=z(t)<=1`。系数有界且关于状态全局Lipschitz，解唯一且全局存在。相同的边界符号与比较论证也适用于任意有界可测、取值在 `[0,1]^3` 的外生通道；若通道作为连续状态反馈给出，还需要相应解存在/唯一性假设。当前代码采用每步开始时求通道、步内冻结，故有限步复合直接继承上述不变域。

计数n属于不同的空间：

\[
0\le n(t)=\int_0^t h a(u)\,du\le h t\le t.
\]

所以n是非负有限的期望事件数，可以大于1；它不是第三个必须属于 `[0,1]` 的状态，也不是已经采样的离散脉冲。代码读出n/dt为每个神经时间单位的平均期望事件率。

### 7.2 实数意义下的精确冻结步解

记 `lambda=rho+h>0`、`a_star=rho/lambda`。对初值 `(z_0,a_0,n_0=0)`，逐式积分得到

\[
a(t)=a_*+(a_0-a_*)e^{-\lambda t},
\]

\[
z(t)=e^{-\kappa t}z_0+
(1-e^{-\kappa t})(A+\beta h a_*)+
\kappa\beta h(a_0-a_*)I(t),
\]

\[
I(t)=\begin{cases}
\displaystyle\frac{e^{-\lambda t}-e^{-\kappa t}}{\kappa-\lambda},&\lambda\ne\kappa,\\[6pt]
t e^{-\kappa t},&\lambda=\kappa,
\end{cases}
\qquad
n(t)=h\left[a_*t+(a_0-a_*)\frac{1-e^{-\lambda t}}{\lambda}\right].
\]

`lambda=kappa` 即h=1/4，是合法内部参数，不是模型奇点；上面的积分极限给出连续、解析的延拓。用增广向量 `y=(z,a,n,1)^T`，这些方程等价于

\[
\dot y=My,\qquad
M=\begin{pmatrix}
-\kappa&\kappa\beta h&0&\kappa A\\
0&-\lambda&0&\rho\\
0&h&0&0\\
0&0&0&0
\end{pmatrix}.
\]

线性常系数ODE解的唯一性给出 `y(t)=exp(tM)y(0)`，恰与代码4×4矩阵指数更新一致。矩阵指数及其Fréchet导数在h=1/4处均有定义，无须通过有损相减的商式计算。这是实数意义下的精确冻结系数流；浮点 `expm` 与 `expm_frechet` 仍是数值求值，不能因此宣称每个浮点结果都是经过区间认证的精确数。

神经dt独立于金融到期时间m。每步重新计算金融特征后再冻结，是这里被证明的网络定义；本节没有给出任意连续运动金融边界 `b(t)` 的首达解析解，也没有证明该神经网络具备与真实神经元、传统SNN或Transformer比较的性能优势。
