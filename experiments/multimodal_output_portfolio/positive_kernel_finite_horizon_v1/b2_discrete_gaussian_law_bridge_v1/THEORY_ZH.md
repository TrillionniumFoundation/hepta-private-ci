# B2 两原子实际 law 与 Gaussian 理论的显式衔接

## 0. 结论与范围

**当前 B2 两原子 C0，在固定 raw law 和整盒单调门下，有精确的同支持正核 inf–sup 表述；这个结论不需要更换 Gaussian law。** Gaussian 模型可以作为另一近似，但需要单独的 law、moment、时钟和风险形式误差，不能因为两边均使用 covariance / Z 就声称有限步相等。

本稿仅做冻结源码阅读与原创证明，没有候选导入、函数/数值案例执行、模型/native/Rust/H/Git 调用、target 读取或冻结源修改。没有新实际 epsilon、质量改善或 F64 全图舍入声明。源码编号及逐字身份见 `SOURCE_PINS.json`；数学是保存 raw words 的精确实数解释，与实际 machine returns 分列。

## 1. 实际算子和三个不同的 law

S01 `modal_native_adapter.py:96–150` 计算 F64 `q=1.0-p`、`xm=-sqrt(p/q), xp=sqrt(q/p)`，保存这六个 raw weight/increment/child words，调用 native 得到 mean、covariance、cross moment、Z 和 normalized weights。源码明确 **不强设 C=1**。然后计算

\[
S=\mathrm{mean}-A\tanh^2 Z,\qquad
(1+\rho_0)y+\kappa_0y^3=S,
\]

最后减 current fee。S04 `modal_finite_objective.py:79–125` 再减 dynamic-root fee，做五动作 ETA=4 的 action CE，最后减 critic fee。

`duration_micros=1000000` 明确标为 `h1_model_reference_not_QVI_or_wall`，不是已经校准的扩散小步长。S05 `modal_finite_table.py:28–71` 枚举 root 与八个 paid endpoints；没有提供定义在所有连续状态上的光滑 decoder/value 函数。scalar regression increments 也不是 400 维物理状态本身。

须保持三层分离：

| 层 | 固定含义 |
|---|---|
| B2 事件 law | 两个保留的正 raw-weight F64 words，分别按精确实数解释，再精确归一 |
| native 数值输出 | normalized-weight / C / Z 等实际 F64 返回；不能当作上项精确实数定义 |
| action CE law | 五个动作的固定 raw log-policy words；其质量偏移与事件 law 另计 |

S02 `native_c0_client.py:187–225` 保留 input words、mean、C、cross、Z 及返回绑定，允许未来逐项对照。本稿不重新读取实际数值。孩子词的实数解释也不自动等于原硬 Fraction gross 减 fee 的无限精度运算。

## 2. 原两原子 population 代数

固定同一行、动作、state、owner、系数和费用。令 raw weights 为正数 `w_-,w_+`，

\[
\bar q=w_-/(w_-+w_+),\quad\bar p=w_+/(w_-+w_+),\quad
P=\bar q\delta_{x_-}+\bar p\delta_{x_+},\quad d=x_+-x_->0.
\]

孩子为 `v_-,v_+`。直接展开得

\[
\mu_\chi=\bar qx_-+\bar px_+,\quad
c_\chi=\operatorname{Var}_P\chi=\bar p\bar qd^2>0,\quad
B=\operatorname{Cov}_P(v,\chi)=\bar p\bar q(v_+-v_-)d.
\]

因此

\[
Z_P=B/c_\chi=(v_+-v_-)/d,\qquad Q_P=\bar qv_-+\bar pv_+.
\tag{2.1}
\]

定义

\[
H_A(z)=-A\tanh^2z,\quad S_P=Q_P+H_A(Z_P),\quad
F_0(y)=(1+\rho_0)y+\kappa_0y^3,\quad T_P=F_0^{-1}(S_P)-c.
\tag{2.2}
\]

假定 `A>=0,rho_0>=0,kappa_0>=0`。则 `F_0'>=1+rho_0`，逆函数全局唯一且 Lipschitz 常数至多 `1/(1+rho_0)`。这里不拿旧 synthetic driver 的理想 `sqrt(pq)*(v_+-v_-)` 替换实际 d。

## 3. 保留原两原子算子的正核表示

### 3.1 精确恒等式

固定孩子盒 `I=[l,u]`，宽 `R=u-l>0`。在比较之前固定

\[
J=[-R/d,R/d],\quad L\ge\operatorname{Lip}(H_A|_J),\quad
L/d\le\min(\bar p,\bar q).
\tag{3.1}
\]

对于 `|beta|<=L`，同支持辅助概率核

\[
K_\beta=(\bar q-\beta/d)\delta_{x_-}+(\bar p+\beta/d)\delta_{x_+}
\tag{3.2}
\]

的权重非负、和为 1。对 `v in I^2`，

\[
\boxed{S_P(v)=\inf_{\alpha\in J}\sup_{|\beta|\le L}
\{K_\beta v+H_A(\alpha)-\beta\alpha\}.}
\tag{3.3}
\]

证明：`K_beta v=Q_P+beta Z_P`，且 `Z_P in J`。取 beta 上确界后是 `Q_P+inf_alpha[H_A(alpha)+L|Z_P-alpha|]`。Lipschitz 性给每项至少 `Q_P+H_A(Z_P)`，取 `alpha=Z_P` 等号成立。不交换 inf/sup，不需要 H 凸或凹。

K_beta 是原算子的辅助变分核，**不是实际采样概率变成 beta**；P、原两个端点及费用未改变，也没有新生成调用。J/L 必须在比较前固定；按每次孩子重新缩域后不能引用同域证明。

### 3.2 与现有 whole_box 的准确关系

`|H_A'(z)|=2A|tanh z|sech^2 z<=2AR/d`，所以可取 `L=2AR/d`。非负核门是

\[
\min(\bar p,\bar q)d^2-2AR\ge0.
\tag{3.4}
\]

S06 `modal_error_contract.whole_box:15–34` 用精确 Fraction raw 归一，要求该余量 **严格大于 0**，且正支持、`rho_min>0,kappa_min>=0,A_max>=0`。取统一 A_max 即得到同一表示的统一界。弱等号仅给非严格单调，不意味着严格偏导或唯一最优动作；cubic 唯一性来自 F 的导数，与博弈最优解是否唯一无关。

由非负归一核的 inf/sup，S 在同盒中单调、sup 范数 1-Lipschitz、共同孩子平移等变。因此

\[
|T_P(v)-T_P(\tilde v)|\le(1+\rho_0)^{-1}\|v-\tilde v\|_\infty.
\tag{3.5}
\]

相同后置费消去；不同后置费的绝对差系数为 1。门失败只表示该充分界未成立，不能反推实际不单调。旧 `ContinuationBox.check` 也不能代替 raw-law 门。特别是 **S04 捕获 whole_box 的 ValueError，保存 `passed:false/no_contraction_claim:true` 后仍继续 objective**。normal 成功不自动给共同域或 D 的资格。

全实数孩子域上另有精确条件：`sup |H_A'|=4A/(3sqrt(3))`，两个 score 偏导为 `qbar-H_A'/d`、`pbar+H_A'/d`；全域非负的充要条件是 `4A/(3sqrt(3))<=min(pbar,qbar)d`。这不是已核实际结果，也不替代后置费后的不变域检查。

### 3.3 从公开系数范围可独立得到什么

S03 `Coefficients.__post_init__` 明确核原系数范围；精确实数解释可保守采用 `rho_0>=1/20,kappa_0>=0,A<=1/4`。取更宽的纸面盒 `I_*=[-7/20,1]`，`R=27/20`。这些范围不是只从两行保存点推断。

对**理想实数 source-formula** 增量 `x_-=-sqrt(w_+/w_-),x_+=sqrt(w_-/w_+)`，且 `w_-,w_+ in [1/16,15/16]`，

\[
\min(\bar p,\bar q)d^2=(w_-+w_+)/\max(w_-,w_+)\ge16/15.
\]

所以 (3.4) 余量统一至少 `16/15-27/40=47/120>0`。这是全参数盒证明，不是两个点的检查。

实际增量是 F64 words，不能仅凭这个理想恒等式宣称实际机器图已证明。一个极宽容且可直接用原词有理数核对的充分桥为：

\[
x_-<0<x_+,\quad
64w_-x_-^2\ge49w_+,\quad64w_+x_+^2\ge49w_-.
\tag{3.6}
\]

它保证每个绝对增量至少对应理想值的 7/8，因而实际 `min(pbar,qbar)d^2>=49/60`，余量至少 `17/120>0`。仍需核原词权重区间及系数门；这里没有执行这个检查、调用 sqrt，或把未核的 (3.6) 标为已通过。也可以直接复用实际保存且成功的 whole_box 精确结果。严格地说，source 的 p guard 与 q 的浮点计算并不等于本稿已独立认证所有 word-level 谓词。

在正性已成立的实数模型内，S 对 `I_*^2` 的极值在两个常数角，故 `S in I_*`。由于 I_* 跨 0 且 rho/kappa 非负，`F_0^{-1}(I_*) subset I_*`。**pre-fee C0 由此有统一盒不变性。**

后置费用不能遗漏。对一般多层递归、所有孩子都可取 I_* 下界的情况，一个充分条件是 `0<=c<=7/20` 且

\[
(1+\rho_{min})(-7/20+c)+\kappa_{min}(-7/20+c)^3\le-7/20.
\tag{3.7}
\]

对负的括号，提高 rho/kappa 只让左边更小；这保证 `F_0^{-1}(-7/20)-c>=-7/20`。更保守的现成门是 `c<=1/60`，只用 rho_min=1/20、kappa_min=0。source 并未自动核这种完整多层后置费不变性，不能凭 pre-fee 结论略过它。

对**当前仅一层 paid endpoint 的 B2**，硬 gross 在 [0,1]，可用更强的可达值域，而不是假设孩子都能达到 -7/20。按 S07 原 fee 函数，令 `P0=1/2000`、e/r 为保存的 Emit/Refine F64 fee 精确值、`x_extra` 为保存 extra-root 词，V 为原 packet 的 visible_count，

\[
B_{copy}=1/1024+V/2^{24}+x_{extra}.
\]

terminal=`e+P0`、current=r、dynamic_root=`11P0+B_copy`、critic=P0。若

\[
e+r+13P0+B_{copy}\le7/20,
\tag{3.8}
\]

则两孩子至少为 `-(e+P0)`，正性与 F 收缩给 pre-fee C0 至少同一下界；再减全部三个后置费用后仍不小于 -7/20，上界不超过 1。Stop mask15 的含 critic 费用为 `e+11P0+B_copy`，也被 (3.8) 覆盖。规范化 action CE 保持该区间。实际 raw-log CE 还要为其 `-log W/4` 加独立裕量，机器 roundoff 也另列。

这给出一个源级**可检验的充分条件**，不依赖选中样本成绩。但 source 的一般 fee-admission 只逐项限在 [0,1]，不推出 (3.8)；本稿没有读取 V、原费用词或 raw-log mass 来填实际 PASS。故当前可闭合的是 pre-fee 统一不变性，以及后置费的明确准入条件；实际 word 桥、逐 row 可达费用门和 raw-log/F64 裕量仍需原件检查。对新的无限层/多步 profile 还须另核 (3.7) 或新的分层盒。

### 3.4 同 law 的 entropic 核仍改变风险模型

在原支持和原权重上可以定义 `E_tau,P(v)=-tau log(qbar exp(-v_-/tau)+pbar exp(-v_+/tau))`。它正、平移等变、1-Lipschitz，但一般不等于 S。令 Delta=v_+-v_-，精确 pre-root 差是

\[
S_P-E_{\tau,P}=\bar p\Delta+\tau\log(\bar q+\bar p e^{-\Delta/\tau})
-A\tanh^2(\Delta/d).
\tag{3.9}
\]

符号一般不定。令 `D=Q_P-E_tau,P`，则

\[
0\le D\le\Delta^2/(8\tau),\quad
|S_P-E_{\tau,P}|\le\max\{\Delta^2/(8\tau),A\min(\Delta^2/d^2,1)\}.
\tag{3.10}
\]

证明：中心化两点变量的 `g(t)=log E exp(t(V-EV))` 满足 g(0)=g'(0)=0，g'' 是倾斜方差，至多 Delta^2/4；积分两次。两个非负风险扣分之差再取各自上界的最大值。这里没有 Gaussian，也没有新的实际计算；若用它替换原核，仍须新风险 profile、冻结 tau 和真实调用。action-CE ETA=4 不自动指定这个 tau。

## 4. 两个孩子值没有定义 Gaussian continuation

换 law 前必须给同一个函数 `phi(chi)`，或共同物理状态函数 u，并绑定其在两个原端点的值。两个 hard outputs 没有这个信息。

即使在有界光滑类中也不能凭两个值重构：取两孩子均为 0，令 phi0=0；取关于 mu_chi 对称的非负光滑紧支撑 bump，支持避开两原子及其镜像，且不恒零，得到 phi1。P 下两者的 Q、B、Z、C0 全相同。对非退化 `G=N(mu_chi,c_chi)`，`E_G phi1>0`，而对称性令 `E_G[phi1(chi)(chi-mu_chi)]=0`，故 Gaussian direct score 不同。这是数学非识别性说明，不是新实验。

后面的界必须有明确全局幅值/光滑/Lipschitz 门。只在 finite observed box 上的界不能覆盖 Gaussian 非紧支持；否则须另加尾部积分、截断误差和截断 law 身份。两点 affine 插值是可选的新假设，不是 hard decoder 已被证明 affine；codec、token 选择和路径开关不能仅凭接口名称当作 C_b^k。

## 5. 保持 native 回归归一的 law-change 界

### 5.1 同一 raw scalar 坐标与同一 continuation

令 P 如第 2 节，`G=N(mu_chi,c_chi)`，两边使用同一 phi 和精确相同均值/方差。定义

\[
Q_M=E_M\phi(\chi),\quad
Z_M=\frac{E_M[(\phi(\chi)-\phi(\mu_\chi))(\chi-\mu_\chi)]}{c_\chi},
\quad M\in\{P,G\}.
\tag{5.1}
\]

两 law 均值完全相同，故所减常数的 moment 为零。在 P 上这恰为 (2.1)。若 phi 在共同完整支持上为 L_phi-Lipschitz，则它至多线性增长，二阶 moment 足以定义上式，并有

\[
|Q_P-Q_G|\le L_\phi W_1(P,G)\le L_\phi W_2(P,G),\qquad
|Z_P-Z_G|\le 2L_\phi W_2(P,G)/\sqrt{c_\chi}.
\tag{5.2}
\]

第二式：对任意耦合 (R,S)，中心化乘积差的绝对值至多
`L_phi (|R-mu_chi|+|S-mu_chi|)|R-S|`。两次 Cauchy–Schwarz 给其期望至多 `2 L_phi sqrt(c_chi) sqrt(E|R-S|^2)`；除以 c 并取耦合下确界。完整 Gaussian 支持的 Lipschitz 门不能换成仅两个点的割线斜率。

令 `L_A=4A/(3sqrt(3))`。在同风险、同 cubic、同 fee 下，

\[
\delta_{law}^{score}\le\Delta_Q+L_A\Delta_Z,\qquad
|T_P-T_G|\le(\Delta_Q+L_A\Delta_Z)/(1+\rho_0).
\tag{5.3}
\]

这里没有计算实际 W1/W2。如果仅有 `|phi|<=M0`，采用 `TV=sup_A |P(A)-G(A)|` 约定，则 `Delta_Q<=2M0 TV`；回归项需要加权 variation：

\[
\Delta_Z\le(M_0/c_\chi)\int|r-\mu_\chi|\,d|P-G|(r)
\le2M_0/\sqrt{c_\chi}.
\tag{5.4}
\]

有限原子 law 与非退化 Gaussian 相互奇异，TV=1，因此有界函数界通常不能说明小误差。无权 TV 不能直接替代 Z 的加权 moment 误差。

### 5.2 标准化坐标与实际 reference clock

数学上可定义 `xi=(chi-mu_chi)/sqrt(c_chi)`；其精确两点为 `-sqrt(pbar/qbar),+sqrt(qbar/pbar)`，均值 0、方差 1。这不改原 native 增量词，更不宣称其自身已经单位化。

若另给同一物理映射

\[
X_h=c_h+\sqrt h\Sigma\xi,\quad c_h=x+hb,\quad
\Sigma\in\mathbb R^{n\times1},\quad\phi(\chi)=u(X_h),
\]

Gaussian 稿的 moment 与 native 斜率的关系为

\[
Z_h^M=h^{-1/2}E_M[u(X_h)\xi],\qquad
Z_{native,M}=\sqrt{h/c_\chi}\,Z_h^M.
\tag{5.5}
\]

令 gamma=sqrt(h/c_chi)。若候选规范风险为 `h nu tanh^2(Z_h)`，`|Z_h|<=R_z`，则归一/幅度变化的额外 score 界可取

\[
\delta_{scale}\le |A-h\nu|+h\nu\frac4{3\sqrt3}|\gamma-1|R_z.
\tag{5.6}
\]

证明是拆成 `(A-hnu) tanh^2(gamma z)` 与 `hnu[tanh^2(gamma z)-tanh^2z]`。实际 c、reference h=1、Gaussian h、原 coefficients 各自绑定；不能为了消掉此项把 c 强设 1，或把物理 h 改名为 c。

两原子在任何空间的中心 covariance 秩至多 1。当前 scalar law 不能仅增加数组列数，就冒充 m>1 的全秩 `Cov(xi)=I_m`。下节的多维结论只用于另一个已明确同维的 law 对；B2 直接接入取 m=1。

## 6. 同维、同 moment 的通用条件界

设 `P_xi,G_xi` 在同一 R^m，精确满足 `E xi=0,E xi xi^T=I_m`，G 是标准 Gaussian。固定同一个 n/m/b/Sigma/h 和 continuation u。记 `s=||Sigma||op`、`M_j=sup||D^j u||op`、`K_j=E_P||xi||^j+E_G||xi||^j`。

连接 G01 时多维风险明确为径向 `H(z)=-nu*tanh^2(||z||)`，其 Lipschitz 常数可取 `4nu/(3sqrt(3))`；不是逐分量 tanh^2 之和。后者须另写风险/坐标与常数，不在这里偷换。Sigma 列数和坐标固定，covariance 相等也不意味着任意离散 stencil 在旋转后同 law。

### 6.1 Lipschitz 界

若 u 全局 M1-Lipschitz，则

\[
\Delta_Q\le M_1\sqrt h\,sW_1(P_\xi,G_\xi),\qquad
\Delta_{Z_h}\le2M_1s\sqrt m\,W_2(P_\xi,G_\xi).
\tag{6.1}
\]

第二式先减共同常数 u(c_h)，利用精确零均值；任意耦合 (xi,zeta) 下，相应 moment 差的被积范数除以 sqrt(h) 至多
`M1 s (||xi||+||zeta||)||xi-zeta||`。两边二阶范数均为 m，得该界。它本身不声称 Z 误差随 h 消失。

### 6.2 Taylor 与 moment 抵消

若 `u in C_b^3`，在 c_h 展开，Q 的常数、一阶、二阶期望项相消，

\[
\Delta_Q\le M_3s^3h^{3/2}K_3/6,\qquad
\Delta_{Z_h}\le M_2s^2\sqrt h\,K_3/2.
\tag{6.2}
\]

Z 只需 C_b^2：常数与线性项由零均值/相同二阶 moment 相消，第一阶 Taylor 余项乘 xi 后用三阶绝对 moment 控制。因此对于同一规范风险 `Q+hH(Z_h)`，H 为 L_H-Lipschitz，

\[
\delta_{law}^{score}\le h^{3/2}K_3(M_3s^3/6+L_HM_2s^2/2).
\tag{6.3}
\]

只有两个 law 的**整个三阶 moment 张量也相同**且 `u in C_b^4`，才能进一步写

\[
\Delta_Q\le M_4s^4h^2K_4/24,\qquad
\Delta_{Z_h}\le M_3s^3hK_4/6.
\tag{6.4}
\]

实际标准化两原子的三阶 moment 为 `(qbar-pbar)/sqrt(pbar*qbar)`，除非对称，一般不等于 Gaussian 的零。相同 covariance 不足以给 (6.4)。而 (6.3) 的 h 风险系数属于新的 h-scaled 模型；对原固定 A native 风险应使用 `Delta_Q+L_A sqrt(h/c_chi) Delta_Zh`，不能丢掉尺度。

如果精确均值或二阶 moment 也不同，Taylor 的先导差不能删除：Q 还含 `sqrt(h) Du(c) Sigma Delta E[xi]` 和 `h D^2u(c):(Sigma Delta E[xixi^T] Sigma^T)/2`；Z 还含 `u(c) Delta E[xi]/sqrt(h)` 及 `Delta E[xixi^T] Sigma^T Du(c)`。保存的 F64 normalization 返回不自动让这些项为零。

## 7. Shifted positive kernel 的 law-change 与离散 Stein 缺项

固定相同辅助域 Aset/Bset、H 和物理映射，定义

\[
K_M^\beta u=E_Mu(c_h+\sqrt h\Sigma\xi+h\Sigma\beta),\quad
\mathcal P_Mu=\inf_{\alpha\in Aset}\sup_{\beta\in Bset}
\{K_M^\beta u+h[H(\alpha)-\beta\cdot\alpha]\}.
\]

同表 inf/sup 对 sup 范数非扩张，所以

\[
|\mathcal P_Pu-\mathcal P_Gu|
\le\sup_{\beta\in Bset}|K_P^\beta u-K_G^\beta u|=:\Delta_{shift}.
\tag{7.1}
\]

可用 `2M0 TV`、`M1 sqrt(h)s W1`，或同一/二阶 moment 与全局 C_b^3 下的 `M3 s^3 h^(3/2) K3/6`。Taylor 中心只是改为 `c_h+hSigma beta`；全局导数界使它对 beta 一致。同 grid、同权重同温度的 softmin/max 也保留该误差；改 grid/温度必须另计。

**第 3 节的 exact auxiliary reweight kernel 与这里的物理 drift-shift kernel 不同。** 后者 Taylor 一阶项自然是 `Z_grad^P=Sigma^T E_P grad u(X_h)`，不一定等于离散 regression moment Z_h^P。若 Bset 是半径 L 球、H 为 L-Lipschitz、alpha 域覆盖比较的 Z（保守要求同时覆盖 Z_h^P/Z_grad^P），则

\[
|\mathcal P_Pu-[Q_P+hH(Z_h^P)]|
\le h^2s^2L^2M_2/2+hL\|Z_{grad}^P-Z_h^P\|.
\tag{7.2}
\]

证明：先对每个 shifted expectation 作 Taylor，误差统一不超过第一项；再将线性项 `beta.Z_grad` 换成 `beta.Z_h`，误差不超过第二项；最后对同域 inf/sup 应用非扩张与 Lipschitz cone 恒等式。Gaussian 的 Stein 恒等式使 defect 为零；两个原子不具备该 Gaussian 恒等式。

在 m=1、标准化两点 law、共同 affine 状态映射和 C_b^2 函数的额外假设下，反而有一个**离散弦恒等式**。令两状态点为 X_-/X_+，`Delta X=sqrt(h)Sigma/sqrt(pbar*qbar)`，则

\[
Z_h^P=\Sigma^T\int_0^1\nabla u(X_-+t\Delta X)\,dt.
\tag{7.3}
\]

这是沿弦的均匀平均梯度，而非端点 (qbar,pbar) 梯度平均。由 Hessian 界，

\[
\|Z_{grad}^P-Z_h^P\|\le M_2s^2\sqrt h/(2\sqrt{\bar p\bar q}).
\tag{7.4}
\]

证明：沿弦 `g(t)=Sigma^T grad u(X_-+tDeltaX)` 的 Lipschitz 常数至多 `s M2 ||DeltaX||`，积分 `qbar|g(t)-g(0)|+pbar|g(t)-g(1)|` 给该常数的一半。原 B2 两个 hard values 没有提供这个共同弦上函数。固定求积也有自己的 moment/gradient defect，不能继承 Gaussian 的零值或另一 law 的 (7.4)。

## 8. 与已封 Gaussian / entropic 稿连接的完整路线

### 8.1 选定一条路线逐段取界

- **D 路线**：原 discrete direct → 同 continuation 的 Gaussian direct → Gaussian entropic。第一段用第 5/6 节，第二段用 G01 的 direct–entropic 余项。
- **P 路线**：原 discrete direct → discrete shifted positive → Gaussian shifted positive → Gaussian entropic。第一段含 (7.2) 的离散 defect，第二段是 (7.1)，第三段采用 G02/G03 的预算。
- **原 law 路线**：仅用 (3.3) 作为原参考算子的精确证明，不引入 Gaussian/model 误差。

不能把不同路线的中间算子默默认同。G04 `score_budget` 是 Gaussian positive grid/soft 到 Gaussian entropic 的预算，含 positive–direct bridge；它没有核 P→G law 差或 native Z 归一。如果起点只是 Gaussian direct，应只取 direct–entropic 相应项，或明确另选含额外中间算子的保守路线。

### 8.2 仿射特例的精确关系

若明确规定 `phi(chi)=a+g_chi*(chi-mu_chi)`，同均值/方差的 P/G 上 Q 都为 a，回归 Z 都为 g_chi。因此 direct 的 law 差为零。Gaussian 指数积分给

\[
E_{\tau,G}\phi=a-c_\chi g_\chi^2/(2\tau),\quad
S_P-E_{\tau,G}=c_\chi g_\chi^2/(2\tau)-A\tanh^2g_\chi.
\tag{8.1}
\]

若另选 `tau=c_chi/(2A)` 且 A>0，则差为 `A(g_chi^2-tanh^2g_chi)`，在 0 与 `2A g_chi^4/3` 之间。仿射不属于 C_b^2，但所需 Gaussian 指数矩有限，因此这个特例合法；它不覆盖所有 decoder。

G01 的规范写法 `tau=1/(2nu)`、风险 `hnu*tanh^2(r)` 给出 `hnu(r^2-tanh^2r)`，还要先完成 r/clock 的对应。用两点线性插值嵌入 (8.1) 是明确假设，不是已证明实际 hard generator 有这个连续扩展。新的 tau 也不等于原 action-CE ETA 的改名。

### 8.3 cubic 和后置 fee 的变化

若候选改用 `F_1(y)=(1+h rho_1)y+h kappa_1y^3`，参考仍为实际 F_0，在候选根已证明 `|y_1|<=U` 的范围内，

\[
|F_0^{-1}(S_0)-F_1^{-1}(S_1)|
\le\frac{|S_0-S_1|+U|\rho_0-h\rho_1|+U^3|\kappa_0-h\kappa_1|}{1+\rho_0}.
\tag{8.2}
\]

证明：在 y1 处展开 F0-F1，再用 F0 逆 Lipschitz。系数相同时该项为零，否则 U 是另一个外部前提。root residual 仍进入 pre-root 分子，后置 fee 差另以系数 1 加入。不能把原 reference h=1 与 Gaussian h 同名传递而使用错误分母。

## 9. 进入 B2 action-CE 的层次

选择一条已证明的路线，把实际需要的 pre-root 项相加：

\[
\epsilon_a^{value}\le
\frac{\delta_{law}+\delta_{scale}+\delta_{model}+\delta_{integral}
+\delta_{game}+\delta_{coeff}+\delta_{root}}{1+\rho_{0,lower}}
+\delta_{postfee}+\delta_{machine,value}.
\tag{9.1}
\]

exact representation 不产生 law/model 项。machine 层未知不能填零；孩子 word 相对 exact gross/fee 的转换误差也另列。第 3.3 节费用不等式使用原 fee 对象的精确实数路径，转换为实际 float 后的误差必须从余量中扣除，不能悄悄当成完全相同。

冻结 `action_error` 的 inverse 形式是 `1/(1+h*rho_lower)`。保持 B2 时，显式传 reference_h=1 和原 rho 下界；Gaussian counterfactual h 单列。只有共同参考本来就是 h-scaled F 时才传那个 h/rho。已有 value epsilon 则直接给 C03 `Action.epsilon`，不再做一次 inverse。

随后固定**本次推断得到的同一 pi**，应用 C01–C03 的 action-CE 包络。规范化 ETA=4 CE 正权、sup 范数 1-Lipschitz，局部误差可用 max action epsilon 或其固定 posterior 的指数包络。相同 raw log 质量在同一局部 CE 两边的偏移相同，也不破坏此比较；若改归一或改质量，需另计 `-log W/4`。这个局部抵消不能穿过 nonlinear C0 变成全图共同平移。

Stop 没有 continuation law-change 或策略侧未来传播；含其他 continuation 的最优 comparator 仍有未来误差。新 Q 再算 softmax 是策略改变，其 policy gap、critic residual 和 allowed action 域另按 C01 处理，不能称为固定 pi 的 law 误差。完整 simplex oracle 也不等于实际 softmax、十六静态 mask 或共享神经网络的全局最优。

## 10. 可以闭合与尚未闭合的接口

本稿已给：同一 raw two-atom 算子的精确正核表示；公开系数理想域的统一正性；显式 raw-word 稳健充分门；pre-fee 统一盒不变性；完整 post-fee/可达域条件；Gaussian 更换的 Q/Z、Wasserstein、moment、shifted-kernel 和 normalization 误差；一次 inverse 后到 action-CE 的放置位置。

本稿未给实际 PASS 的项包括：原 word (3.6) / 原 whole_box 原件、逐 row V 与实际 fee/mass 裕量、共同 Gaussian continuation 身份及全局导数界、Wasserstein/尾部/Stein defect 的实际数值、原机器输出与本稿实数对象的全图误差。原 B2 normal 成功不能替代这些条件。

若仅保留原算子，第 3 节可作为不改来源的理论补充。若执行新的 entropic、shifted kernel、Gaussian、时钟缩放、维数/因子或不同策略，必须新 profile、source/binding、实际调用和输出验证。真实生成器和硬分数在 Gaussian 支持之外的缺失定义，不能靠一个符号上的 law-change 界制造。具体最小字段与接线表见 `INTERFACE_DESIGN_ZH.md`。
