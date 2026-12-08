# 状态反馈生成元、再生价值与自由边界：对现有 HCSN 推导的增量

## 0. 增量边界与来源

本说明是在读取以下现有工作后写成：

- `research/hcsn-rollover-continuation-20261207-37ba` 的 `qualification/hcsn_rollover_audit_20261206/theory/DERIVATION.md` 和 `reset_operator.py`：已经完成常系数漂移、仿射奖励、固定 reset 的 Lambert-W 自由边界、再生计数与隐函数梯度。
- `e94e2962` 的 `qualification/hcsn_boundary_mechanism_20261208/SOURCE_MODEL_MAPPING.md`：已经证明实际神经 generator 改变后，金融价格并不继续满足新的 generator 方程。
- 同目录 `KNOWN_SOURCE_COMPILER.md`：已经完成给定两个值场及其已知源项的有限 CTMC 反演。
- `boundary_transport/BOUNDARY_TRANSPORT.md`：已经完成冻结块之间边界平移的完整概率状态推送。

因此不把金融模型原文复现、常系数 reset 公式或冻结块边界推送当作新增成果。这里新增的是：**非线性状态反馈漂移下，同一实际生成元的价值、首达风险、重复事件计数与最优 reset 边界，以及该边界的非退化隐函数梯度和可执行直接参数编辑。**

金融原始模型核对来源为 He and Xiong (2012), *The Journal of Finance* 67(2), 391–430, DOI `10.1111/j.1540-6261.2012.01721.x`。作者版：<https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf>，式 (1), (5)–(12), (A7)。原文特定金融价值不作为以下新 generator 的解；以下内容为本次独立推导。

## 1. 一致的实际模型

在物理上声明的反射上端点 L 下，活动状态满足

\[
dY_t=\mu_\theta(Y_t)dt+\sqrt{2D}\,dW_t-d\Lambda_t^L,
\quad D>0.
\]

`Lambda^L` 是上端反射局部时。活动奖励为 `g(y)`，贴现率 `r>0`。任何一次干预支付固定成本 `K>0`；随后进入无奖励、确定时长 `d>0` 的 refractory 状态，结束后返回固定绝对位置 `a<L`。不另设永久停机动作。整个模型的状态包含活动位置或 refractory 年龄；后者年龄 u 的价值为 `exp(-r(d-u))U(a)`。

假设 `mu_theta` 连续可微，`g` 连续可微且 `g'>0`，并有

\[
\mu_\theta'(y)-r<0.
\]

这些是可核验的充分条件，并非对任意反馈网络都自动成立。本次数值实例为

\[
\mu_\theta(y)=\theta-\lambda y-\beta\tanh y,
\qquad g(y)=\kappa y-c,
\]

其中 `lambda,beta,kappa>0`。这是真正的状态依赖反馈漂移。外部 theta 在此问题内恒定；任意时间变化或全网历史依赖反馈尚不属于该定理。

实现实际接受 `lambda>=0,beta>=0,kappa>0`，配合 `r>0` 即保证全实数域 `mu'(y)-r=-lambda-beta sech²(y)-r<0`，并拒绝全部 NaN/Inf 参数。非负漏率使漂移全局 Lipschitz 且耗散，有限绝对 reset、正 refractory 时间和有界上端反射不产生状态爆炸。可行策略是在活动阶段选取非预见干预时刻、遵守固定 refractory 时间，并满足贴现绝对奖励可积；在所实现的线性增长耗散漂移与仿射奖励下可积性成立。正 delay 同时使贴现干预成本和有限时间事件数有界。BVP 数值容差只接受 `[1e-12,1e-3]`，默认 `2e-9`；求解不收敛或出现非有限值会报错，数值容差不替代定理假设。

## 2. 先解 Neumann 问题，再解价值匹配

对每个候选阈值 `b<a`，唯一地求解

\[
D U_b''+\mu_\theta U_b'-rU_b+g=0\quad(b<y<L),
\qquad U_b'(b)=U_b'(L)=0.
\tag{1}
\]

令 `s=exp(-rd)`，定义标量自由边界残差

\[
R(b;\theta,K)=U_b(b)+K-sU_b(a).
\tag{2}
\]

如果两个候选边界的残差异号，则求唯一根 `R=0`。延拓 `U(y)=U_b(b)` 至 `y<=b`。与吸收态的 `E(b)=0` 不同，边界价值可以非零；它由带 refractory 的继续运行价值决定。

### 命题：存在括区间时，根唯一且给出全局最优阈值策略

对 (1) 求导，记 `w=U_b'`，得

\[
D w''+\mu_\theta w'+(\mu_\theta'-r)w+g'=0,
\qquad w(b)=w(L)=0.
\]

若内部存在非正最小值，则左侧在该点严格为正，矛盾。因此强最大原理给出 `w>0` 于内部；Hopf 边界结论给出 `U_b''(b)>0`。所以在活动区 `U(y)>U(b)`，立即 reset 严格不如继续运行；在停止区，

\[
g(y)-rU(b)\le g(b)-rU(b)=-D U_b''(b)<0.
\]

由此候选解满足整个状态空间上的 QVI

\[
\max\{\mathcal L_\theta U-rU+g,
       -K+sU(a)-U\}=0.
\tag{3}
\]

上端 Neumann 条件使反射局部时项为零。光滑贴合使下端没有额外局部时项。将 discounted value 加累计奖励减干预成本应用 Itô 公式，得到任意 admissible policy 下的超鞅。候选 U 在 `(-infinity,L]` 有界，故折现终值趋零；达到 b 时 reset 的策略所有不等式取等。固定正 refractory 时间排除有限时间无限干预。因此该阈值策略达到所有可行干预策略中的最优值。

这证明了**给定实际非线性 generator 的全局干预最优性**；不表示该 generator 参数已经使语言、视觉或网络训练目标达到全局最优。

## 3. 两个通道及重复脉冲必须用同一生成元

用相同 `L_theta` 求折现首达因子

\[
(\mathcal L_\theta-r)h=0,\qquad h(b)=1,\quad h'(L)=0.
\tag{4}
\]

强最大原理给出 `0<h<=1`、内部 `h'<0`。可定义值通道 `C(y)=U(y)-U(b)` 与风险通道 `h(y)`。重复事件的折现计数为

\[
N_r(y)=\frac{h(y)}{1-s h(a)}.
\tag{5}
\]

因 `d>0`，分母严格为正。此式依然来自 strong-Markov renewal 结构，但 (4) 的 `h` 已是**非线性实际漂移**的解，不能再代入旧常系数指数。边界恒等式 `N_r(b)=1+sN_r(a)` 同时纳入首次事件和 refractory。

## 4. 严格正的边界导数与可执行梯度

记 `z(y)=partial_b U_b(y)`，这里 partial 在固定绝对状态 y 下取。对 (1) 求形状导数可得

\[
(\mathcal L_\theta-r)z=0,\quad z'(L)=0,
\quad z'(b)=-U_b''(b).
\]

与 (4) 比较得到

\[
z(y)=A_b h(y),\qquad
A_b=-\frac{U_b''(b)}{h'(b)}>0.
\]

因此

\[
R_b=A_b[1-s h(a)]>0. \tag{6}
\]

这给出括区间中的唯一性，也避免在 smooth fit 已令 `U'(b)=0` 的退化方程上盲目除以零。

对外部参数 theta，在固定 b 下求

\[
(\mathcal L_\theta-r)v
=- (\partial_\theta\mu)U_b'-\partial_\theta g,
\qquad v'(b)=v'(L)=0,
\]

则在其他参数固定时

\[
R_\theta=v(b)-sv(a),\qquad
b_\theta=-R_\theta/R_b,
\]

\[
\frac{dU(y)}{d\theta}=v(y)+A_bh(y)b_\theta,
\quad b_K=-1/R_b.
\tag{7}
\]

若参数还改变 r、D、a、d、K 或上端点，必须相应增加算子、边界条件及价值匹配的链式项。当前实现只声明并验证 (7) 的 theta、K 和固定 y 总价值导数。

## 5. 直接参数编辑的一个严格可解实例

若用户给出可行的目标边界 `b_star<a`，无需沿 K 做梯度下降：先在 `b_star` 解一次 (1)，再直接编程

\[
K_\mathrm{new}=sU_{b_*}(a)-U_{b_*}(b_*). \tag{8}
\]

若 `K_new>0` 且上述定理条件成立，单调性 (6) 确保该成本的最优边界就是 `b_star`。这是一种对具有明确语义的参数的直接编辑；全局任务如何产生正确 `b_star` 是另外的学习问题。该构造既不任意修改价格场，也不破坏共享 generator。

## 6. 本次实测

`nonlinear_reset.py` 用 SciPy BVP 解 (1)、(4) 与灵敏度方程；free-boundary forward 用独立括区间根求解。程序拒绝失去可行参数或括区间的输入。反射上端 `L=2.5` 是声明模型的一部分，不称作无穷域收敛。

实测参数为 `(theta,lambda,beta,D,r,kappa,c,K,d,a,L)=(.15,.35,.4,.12,.3,1,.6,.15,.2,.8,2.5)`：

- 最优边界 `b=0.3434374641646741`；边界价值 `0.029250928254119724`，非零。
- 价值匹配残差 `4.50e-13`；活动 PDE 最大残差 `1.48e-9`；风险 PDE 最大残差 `7.21e-10`。
- 停止区 continuation residual 最大 `-0.2653378143`；活动区 intervention gap 非负；值导数非负。
- 真实 renewal denominator `0.3072646827`；`R_b=0.7987138504`。
- `b_theta=0.11034317849`；与重新求整个自由边界问题的中心差分相差 `3.49e-10`。
- `b_K=-1.25201284483`；独立中心差分差 `3.43e-10`。
- 固定状态 `y=.35` 的总价值 theta 梯度为 `1.51994552188`，含移动边界项；与独立中心差分差 `2.43e-10`。
- 直接成本编辑目标边界 `.45` 的具体结果保存在 JSON；其核验重新求解原自由边界问题。

以上闭合了一个具有真实非线性状态反馈的再生价值/最优边界/隐梯度实例。未把未知的全网输入历程冻结后宣称为原时间依赖系统的精确解；该扩展需要把时间或控制器状态加入 Markov 状态，再解相应 HJB/QVI 或非平稳 renewal 问题。

复现：`python nonlinear_reset.py`。完整数值、参数、适用范围保存在 `nonlinear_reset_validation.json`。

独立复验可用 `python nonlinear_reset.py --output /absolute/path/recheck.json`，避免覆盖首次记录。实现另含八种违反有限性、正性、漂移充分条件或 reset/cap 几何的输入拒绝检查。
