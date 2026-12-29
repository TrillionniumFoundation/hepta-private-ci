# 固定主仓 moment-NDU 的连续尺度、共同值域与固定控制 BSDE

## 0. 结论、对象和本次工作边界

本报告固定主仓提交 `061c067e410add429f9757a20eb596a606d8d28f`，逐字读完随包保存的九份 Rust 源。实际算子入口是 `moment_ndu.rs::evaluate`；参数 V2 门是 `moment_ndu_range_v2.rs::new_monotone_range_v2`。完整来源及逐文件身份在 `SOURCE_REVIEW_ZH.md` 和 `ORIGINAL_SOURCES.json`。这里证明实数数学对象，不把点求解器的 binary64 返回当成精确实数。

在下述明确条件下，可以证明：一步算子在共同盒上单调、不变且收缩；给定扩散尺度族，对 C³ 测试函数有统一 O(√h) 的归一化局部一致性；固定可容许控制下，对应标量 Brownian BSDE 有唯一平方可积解，并保留共同值域。这些证明不依赖新的模型、native、codec 或科学执行。本报告没有执行 Rust、区间求根、随机仿真或任何项目 helper。

本算子与本线 paid-cubic J 的 `a y+κ y³` / `A tanh²`、raw entropic CE 和实际硬输出费用不是同一对象。这里没有把它们识别成同一个目标。普通 Agentd 的研究桥仍调用 fixed-eta `JointEntropicActionTable`，并未因本证明而接入 moment-NDU。

## 1. 从真实源固定精确实数定义

令 h>0，ρ>λ≥0，β≥0；M>0，R≥0。有限概率律 p_i≥0、Σ_i p_i=1 固定于当前状态/动作。源中的 p_i 是整数 count_i / Σ count_j；零计数项仍需满足源的值域门。给定 v_i∈[-M,0] 和奖励率 r∈[-R,0]，定义

\[
m=\sum_i p_i v_i,\qquad s=\sum_i p_i(v_i-m)^2,\qquad
G_h(v)=m-\frac{\beta s}{\sqrt{1+s/h}+1}.
\]

一步值 u=T_h(v,r) 是唯一实根

\[
H_h(u):=(1+h\rho)u+h\lambda\log\cosh u=G_h(v)+hr. \tag{1}
\]

稳定写法的精确实数恒等式是

\[
\frac{\beta s}{\sqrt{1+s/h}+1}
=\beta h\bigl(\sqrt{1+s/h}-1\bigr). \tag{2}
\]

证明只需将右侧乘以有理化因子；s=0 时两边也都为零。式(2)不宣称两种浮点运算顺序逐字相等；原 Rust 点求解器保留左侧写法。

全实轴上

\[
H_h'(u)=1+h\rho+h\lambda\tanh u\in[1+h(\rho-\lambda),\ 1+h(\rho+\lambda)]. \tag{3}
\]

因此 H_h 严格递增，且两端极限分别为 ±∞，任意有限右端都有唯一实根。设 κ=ρ−λ>0，q_h=(1+hκ)^{-1}<1。

## 2. 共同盒上的单调性和精确容量条件

**定理1。** 若 βM≤1，则固定概率律下 G_h 对每个 child 值单调非减，并在 [-M,0]^n 上对无穷范数为 1-Lipschitz。

因为 ∂m/∂v_i=p_i、∂s/∂v_i=2p_i(v_i−m)，有

\[
\frac{\partial G_h}{\partial v_i}
=p_i\left[1-\frac{\beta(v_i-m)}{\sqrt{1+s/h}}\right]\ge0. \tag{4}
\]

这里 v_i−m≤M、分母≥1；v_i−m<0 时括号更大。又

\[
\sum_i\partial_iG_h=1,
\]

因为 Σ p_i(v_i−m)=0。对盒内两点之间的线段积分，梯度的 l¹ 范数始终等于1，因此得到所述 Lipschitz 界。此证明固定 p_i；若 p_i 也依赖待比较的 v，不能删除额外链式项。

**定理2。** 在定理1条件下，共同盒不变的精确通用容量条件为

\[
C_M:=\rho M-\lambda\log\cosh M\ge R. \tag{5}
\]

常数向量给出 G_h(−M,…,−M)=−M、G_h(0,…,0)=0。由单调性，−M≤G_h(v)≤0，所以

\[
-M-hR\le G_h(v)+hr\le0.
\]

而 H_h(−M)=−M−hC_M、H_h(0)=0。式(5)使右端在这两个函数值之间，唯一根属于[-M,0]。对于整个盒和所有 r∈[-R,0]，式(5)也必要：取所有 v_i=−M、r=−R；若 C_M<R，则右端小于 H_h(−M)，根严格低于−M。这里的“通用”只针对已声明 moment 算子、固定概率律和该完整盒。

**定理3。** 在相同固定 r、p 和参数下

\[
|T_h(v,r)-T_h(w,r)|\le q_h\|v-w\|_\infty. \tag{6}
\]

由式(3)的反函数 Lipschitz 界和定理1直接得到。若奖励也变，右端另加 q_h h|r−r'|。有限状态、每状态非空有限动作、固定转移律、同一共同盒下，对动作取最大值仍保持式(6)；因此该冻结有限 Bellman map 有唯一不动点。通过确定性逐状态贪心选择，可取得该有限模型的最优平稳策略。这依赖可逐状态选择的矩形策略类，不是共享神经参数的全局优化定理。

条件 βM≤1 不是装饰。例如 h=1、M=1、β=2、p=(1/4,3/4)、v=(0,−1)，第一偏导为 (1−6/√19)/4<0。这是纸面精确关系 36>19，并未运行新的算子。

## 3. V1、V2 与机器适用域的区别

真实 V1 constructor 要求

\[
(\rho-\lambda)M-R-\frac{\beta M^2}{8h}>0.
\]

这是保守原门。固定 β>0、M>0 时，它不能支持任意 h↓0；不能从 V1 的已准入有限案例直接宣称一个连续尺度族。

V2 不改原备份算子，而利用单调性先消去那项多余的最坏方差罚。它用 exact dyadic βM≤1，并用下面可计算下界检验容量：

\[
C_M=(\rho-\lambda)M+\lambda\{M-\log\cosh M\},
\quad M-\log\cosh M\ge
\begin{cases}M-M^2/2,&0<M\le1,\\1/2,&M\ge1.\end{cases} \tag{7}
\]

前半由 tanh x≤x 积分得到；函数 M−log cosh M 的导数 1−tanh M 为正，且在 M=1 时至少1/2，因此后半成立。源码把减法、非负乘法、加法、分母和倒数向外舍入；V2 使用严格 `capacity_lower > reward_bound`，比式(5)的非严格边界更保守。

两个 constructor 仍显式要求 1e−8≤h≤1e6、1e−8≤M≤1e6 等有限域；V2 还要求向外算得的收缩上界严格小于1。源的独立标量 enclosure 另限 M≤4。下面 h→0 的定理是式(1)的实数尺度扩展，不是当前有限机器门已允许 h 任意趋零的运行声明。

`value_f64` 点值仍报告 `numerical_error_bound=None`。独立 enclosure 以原输入词为精确实数，另依赖普通 IEEE binary64、渐进下溢及 squareRoot/nextUp/nextDown 契约。统计、encoder、模型和时间离散误差均在其范围之外。

## 4. 统一局部一致性的精确条件

令状态 x∈R^d，噪声 ξ∈R^q。对每个(t,x,a,h)，声明有限条件律满足

\[
\mathbb E[\xi]=0,\qquad \mathbb E[\xi\xi^\top]=I_q,\qquad |\xi|\le K, \tag{8}
\]

且 K 与(t,x,a,h)无关。取冻结于(t,x,a)的 Euler 后继

\[
X_h=x+h b^a(t,x)+\sqrt h\,\Sigma^a(t,x)\xi,
\quad |b^a|\le B,\quad \|\Sigma^a\|_F\le S. \tag{9}
\]

奖励率有统一 |r^a|≤R。参数 ρ、λ、β 在本定理中固定。测试函数 φ(t,x) 在所有相关一步邻域为 C³，联合一、二、三阶导数的算子范数上界分别为 K₁,K₂,K₃。所有界对控制 a 统一。若要把备份同时解释为已准入盒内操作，还要求这些测试值处于[-M,0]；纯代数一致性可用式(1)的全实轴唯一根扩展。

本条件是新尺度族的数学前提。当前 Rust count-law 数据结构没有 ξ、b、Σ 字段，也没有检查式(8)；普通有限转移表不会自动满足式(9)。`conditional_moments.rs` 对声明分层做中心总体矩估计，同样不证明条件识别或正确 Brownian 尺度。

### 4.1 均值余项

以下取 0<h≤1，记 C=1+B+SK。联合时间/空间增量长度至多 C√h。令

\[
\mathcal L^a\phi=b^a\cdot\nabla\phi+\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}\nabla^2\phi).
\]

联合三阶 Taylor 展开和式(8)给出

\[
m_h=\mathbb E[\phi(t+h,X_h)]
=\phi+h(\phi_t+\mathcal L^a\phi)+e_m,
\quad |e_m|\le C_m h^{3/2}, \tag{10}
\]

其中可取显式统一常数

\[
C_m=\tfrac12 K_2(1+B)^2+\tfrac16 K_3 C^3.
\]

第一项覆盖纯时间、时间/漂移和漂移平方的 h² 项；噪声一阶项与时间/噪声交项期望为零。h²≤h^{3/2} 已用于统一界。

### 4.2 完整方差余项

记 z=Σ^{a\top}∇φ，L=√h z·ξ，D=φ(t+h,X_h)−φ−L。二阶 Taylor 界给出

\[
|L|\le C_L\sqrt h,\quad |D|\le C_D h,
\quad C_L=SKK_1,\quad C_D=K_1(1+B)+\tfrac12K_2C^2.
\]

由 EL=0、EL²=h|z|²，

\[
s_h=h|z|^2+2\mathbb E[LD]+\operatorname{Var}(D),
\quad |s_h-h|z|^2|\le C_v h^{3/2},
\quad C_v=2C_LC_D+C_D^2. \tag{11}
\]

这是完整条件方差，不是任意选定 shock 基的投影能量。式(11)在当前尺度和光滑测试函数下才将完整方差的一阶极限识别为 |Σᵀ∇φ|²。

### 4.3 风险项与隐式根

函数 Q(x)=√(1+x)−1 在 x≥0 上导数不超过1/2。因此

\[
\left|\beta Q(s_h/h)-\beta Q(|z|^2)\right|
\le\tfrac12\beta C_v\sqrt h. \tag{12}
\]

令 C_e=C_m+βC_v/2，并定义

\[
A^a=\phi_t+\mathcal L^a\phi+r^a-\rho\phi
-\lambda\log\cosh\phi-\beta(\sqrt{1+|z|^2}-1).
\]

则原隐式方程严格写成

\[
H_h(u_h)-H_h(\phi)=h A^a+e_h,\qquad |e_h|\le C_e h^{3/2}. \tag{13}
\]

若 |φ|≤M，可取

\[
A_0=K_1(1+B)+\tfrac12K_2S^2+R+(\rho+\lambda)M+\beta SK_1
\]

作为 |A^a| 的统一上界；用了 log cosh φ≤|φ| 和 √(1+|z|²)−1≤|z|。由式(3)、(13)，|u_h−φ|≤h(A₀+C_e)。再把 H_h 的两非线性项移回，得到

\[
\left|\frac{u_h-\phi}{h}-A^a\right|
\le C_e\sqrt h+(\rho+\lambda)h(A_0+C_e). \tag{14}
\]

这给出要求的统一 O(√h) 归一化局部一致性。未经归一化的一步值误差为 O(h^{3/2})。

## 5. 受控形式与结论不能越过的边界

对非空控制集取 `sup`；所有常数须对该集合统一。由 |sup f−sup g|≤sup|f−g|，式(14)给出

\[
\frac{\mathcal T_h\phi-\phi}{h}
=\phi_t+\sup_a\left\{\mathcal L^a\phi+r^a-\rho\phi
-\lambda\log\cosh\phi
-\beta\bigl(\sqrt{1+|\Sigma^{a\top}\nabla\phi|^2}-1\bigr)\right\}
+O(\sqrt h). \tag{15}
\]

因此候选 HJB 的符号确为

\[
V_t+\sup_a\left\{\mathcal L^aV+r^a-\rho V-\lambda\log\cosh V
-\beta\bigl(\sqrt{1+|\Sigma^{a\top}\nabla V|^2}-1\bigr)\right\}=0. \tag{16}
\]

式(15)没有证明式(16)的解存在、粘性比较、策略可测选择或整体数值收敛；更没有识别学习所得转移为真实规律。若需要这些结论，必须另列状态/边界条件、控制可行域与矩形性、SDE 适定性、时间/空间近似以及数值误差。固定有限模型的区间策略改进已有主仓实现，本报告不把它重新包装成新发现。

特别地：若 Eξ≠0 且其误差不随 h 消失，一阶均值偏差通常为 √h，归一化后可按 h^{-1/2} 发散；若 Eξξᵀ=Q≠I，生成元与风险项均应使用 Q；若存在非局部跳跃，式(9)不成立，不能删掉对应非局部项。奖励在源中是率，乘 h 恰一次，不能把已计一步成本再当率重复乘或重复扣。

## 6. 固定控制的连续时间 BSDE

固定一个可容许控制及其概率模型。取有限 T，带通常完备条件的 Brownian 过滤概率空间，并明确假定相对于该过滤的平方可积鞅表示性质。令 r_t 为渐进可测、取值[-R,0]的过程；终端变量 η 为 F_T 可测且 η∈[-M,0]。若使用状态 X^a，先独立假定其受控 SDE 已适定；此处不靠 BSDE 定理补出状态模型。

定义

\[
f(t,y,z)=r_t-\rho y-\lambda\log\cosh y
-\beta(\sqrt{1+|z|^2}-1),
\]

\[
Y_t=\eta+\int_t^T f(s,Y_s,Z_s)\,ds-\int_t^T Z_s\,dW_s. \tag{17}
\]

全域有

\[
|f(t,y,z)-f(t,y',z')|\le L_y|y-y'|+L_z|z-z'|,
\quad L_y=\rho+\lambda,\ L_z=\beta, \tag{18}
\]

因为 |tanh y|≤1、|z|/√(1+|z|²)≤1。并且

\[
(y-y')\{f(t,y,z)-f(t,y',z)\}\le-(\rho-\lambda)|y-y'|^2. \tag{19}
\]

这是固定 z 的耗散性，不是已经证明的控制间最优性。

## 7. 加权 Picard 存在唯一性：完整估计

取 α>max(4L_y,8L_z²)，在渐进可测对(y,z)的 Hilbert 空间中用二次泛函

\[
N_\alpha(y,z)=\mathbb E\int_0^T e^{\alpha t}
\left(\tfrac\alpha2|y_t|^2+|z_t|^2\right)dt.
\]

给定(y,z)，置 g_t=f(t,y_t,z_t)。它平方可积，因为 f(t,0,0)=r_t 有界。定义

\[
M_t=\mathbb E\left[\eta+\int_0^T g_sds\mid\mathcal F_t\right],
\quad M_t=M_0+\int_0^t Z_s\,dW_s,\quad
Y_t=M_t-\int_0^t g_sds.
\]

鞅表示给出唯一 Z，此构造定义 Picard map Φ(y,z)=(Y,Z)。标准 L² 鞅最大不等式与 Cauchy–Schwarz 还给出 Y∈S²、Z∈H²；有限 T 的指数权不改变这些空间的可积性。

比较两个输入和输出，以 δ 标记差。输出终端差为零。Itô 公式、局部化及取期望给出

\[
\mathbb E|\delta Y_0|^2+
\mathbb E\int_0^T e^{\alpha t}(\alpha|\delta Y|^2+|\delta Z|^2)dt
=2\mathbb E\int_0^T e^{\alpha t}\delta Y\,\delta g\,dt.
\]

逐项 Young 不等式为

\[
2L_y|\delta Y||\delta y|\le L_y|\delta Y|^2+L_y|\delta y|^2,
\quad
2L_z|\delta Y||\delta z|\le2L_z^2|\delta Y|^2+\tfrac12|\delta z|^2.
\]

α≥4L_y、α≥8L_z² 蕴含 α−L_y−2L_z²≥α/2 且 L_y≤α/4。因此

\[
N_\alpha(\Phi(y,z)-\Phi(y',z'))
\le\tfrac12 N_\alpha((y,z)-(y',z')). \tag{20}
\]

完整空间上的 Banach 定理给出唯一不动点；上述 S²/H² 正则性使其成为式(17)的唯一解。需注意：1/2 是二次积分泛函的收缩因子，Hilbert 范数本身的因子为 1/√2，不是1/2。本段是证明，没有进行数值 Picard 迭代。

## 8. 比较、值域和终端稳定性

标量 BSDE 的比较可在此直接核。若两个终端有序，且对应 driver 有序，令 δY=Y¹−Y²。在 δY>0 上，δf≤L_yδY+L_z|δZ|。对 e^{at}(δY⁺)² 使用广义 Itô 公式，取 a>2L_y+2L_z²，并用

\[
2\delta Y^+\delta f\le(2L_y+2L_z^2)(\delta Y^+)^2
+\tfrac12\mathbf1_{\{\delta Y>0\}}|\delta Z|^2,
\]

终端正部为零迫使所有非负项为零，故 Y¹≤Y²。这也适用于具有正确 driver 不等式的常数上下解。

因为 f(t,0,0)=r_t≤0，常数0是上解；式(5)给出 f(t,−M,0)=r_t+C_M≥0，常数−M是下解。终端在盒内，所以

\[
-M\le Y_t\le0\quad\text{a.s. 对所有 }t\in[0,T]. \tag{21}
\]

BSDE 的有限时域存在唯一性本身只需 Lipschitz 条件；βM≤1是离散完整盒的单调门，不是比较证明偷偷引入的必要条件。

同一固定 driver、仅终端变化时，线性化系数 a_t∈[−L_y,−κ]、|b_t|≤β。由于 b 有界，其指数鞅满足 Novikov 条件。令新测度下 W^Q=W−∫b_sds 为 Brownian，则

\[
\delta Y_t=\mathbb E_t^Q\left[e^{\int_t^T a_sds}\delta\eta\right],
\quad
|\delta Y_t|\le e^{-\kappa(T-t)}\|\delta\eta\|_\infty. \tag{22}
\]

它是同一模型和固定控制下的终端稳定性。改变控制造成的转移、奖励、状态分布差异不能不计。

## 9. 与 PDE 的有限识别及仍需完成的工作

若固定 Markov 控制的状态 SDE 已适定，且存在足够正则、满足相应终端/边界条件的 V，则 Itô 公式给出 Y_t=V(t,X_t)、Z_t=Σᵀ∇V(t,X_t)，并将其 PDE 与式(17)联系；BSDE 唯一性识别该固定控制的值。反向推出全域 C^{1,2} 解，需要另有正则性定理，不能由本报告的 L² 解自动得到。

把固定控制提升到全部策略的 HJB/最优策略，还需真实充分状态、对动作的可测性与可容许性、策略拼接/矩形性、动态规划、比较与可测选择等条件。主仓当前 `research_joint_portfolio.rs` 只显式接 fixed-eta entropic action table，且 authority 为 DENY_ALL。它的 owner/ack 接线、以及本线 paid-cubic 的真实输出资格，均不能当成本 moment 算子的自动部署。

本次新增的是上述源对应证明和边界审阅；没有运行新样本、求根、方差估计、native、codec、HIA 或控制实验。没有把现成54案例/66动作替换报告的历史成功算成本轮新测试，也没有把目录清单当全仓语义审计。
