# 一般递归 NDU：受控 forward、encoder 初值、HJB 与完整训练变分

状态：固定原文定义下的条件证明与实施接口；没有新求解、模型、训练、采样或数值检查。
本页补上一般 g_z、受控 diffusion 和共享参数的完整链式项，不把既有 entropic worker 改名为一般 NDU solver。
最大化 scalar utility；Z 始终表示 BSDE innovation，指数 partition 若需提及一律记为 P_eta。

## 1. 原文范围与本页新增

直接来源固定于 NDU@f44cdee08c20f5883f1bd8588245f11301326dd5，精确原件见末表。
NF 的 NDU_def / eq:state / eq:utility 允许受控内部形成与递归 continuation，但该主定义的 driver 不含 z。
AoS 的 def:du / eq:value_formal 明确允许 f(t,x,y,z;theta)-lambda L，并列出 selection、comparison 与光滑域的额外条件。
OR root main 的主要技术则是 control-independent diffusion、g=f-lambda L-rho y；不能由它替一般受控 sigma 作证明。
下面把物理动作与 formation control 合记 a；这是明示的受控 Brownian 扩展，不声称原文每项实证或识别结果覆盖它。

已读的 canonical bridge [4] 已给一般 g_z 的线性 BSDE dual；bilevel [5] 已给有限节点 implicit Jacobian。
本页新增：受控 sigma 的 Hamiltonian/normalized adjoint 全项、encoder 与共享 feedback 的完整总导数、
一般非 entropic 的可解 portfolio 子问题，以及 STOP/reset 与实际神经训练接线的限制。
既有离散误差账本、正权 solver 与 encoder 信息充分性不重写；它们仍是实现验收的独立条件 [6–8]。

## 2. 同一目标、状态和连续模型

固定原始任务 law、可用 filtration、外部评分、成本单位、driver 语义、terminal/完成要求。
a_t 是轨迹内可观察信息决定的控制；omega 是离线存储的 encoder/forward/decoder/policy 参数。
可以训练实现参数；若把评价器自身加常数或改变偏好标尺，则是在改目标，不能算同目标质量改善。
受控内规则若可在轨迹中改变，必须把其持久值、改变速率、代价与权限作为状态/控制定义，不能暗当免费调权。

在有限 T 的 Brownian 表示域内，滤过满足：所用平方可积鞅除初始信息外均可表示为 W 的积分；增广 Brownian 滤过加独立初始信息是一个充分例。
若扩大的滤过含额外创新，BSDE 必须加入相应鞅项；本页 (1)–(12) 不覆盖该更大系统。
令 X 属于 R^d，W 为 m 维标准 Brownian motion，sigma_j 为第 j 列：
\[
 dX_t=b(t,X_t,a_t;\omega)dt+\sum_{j=1}^m\sigma_j(t,X_t,a_t;\omega)dW_t^j,\quad
 X_0=E_\omega(O_0),
\]
\[
 dY_t=-g(t,X_t,Y_t,Z_t,a_t;\omega)dt+Z_t^\top dW_t,\qquad
 Y_T=G(X_T;\omega),\qquad J(\omega,a)=E[Y_0]. \tag{1}
\]
原始 O_0 的分布固定；初始 context、预算、时钟、可用模态与 memory 等分量可与 encoder 拼接进 X_0。
终端 G 通过 decoder 的实际输出可依赖 omega；冻结的是评价规则，不是 decoder 输出值。
真实费用只能在 g、状态累计量或已声明的 terminal/事件算子中计一次，不能每条路径计入后又在根任意再减。

本节给定 a 时 forward 不依赖未知 Y,Z；不据此宣称任意 fully-coupled FBSDE 都在任意 horizon 唯一。
充分的 prescribed-policy 条件是 b,sigma 对 x 统一 Lipschitz/线性增长，X_0 平方可积；
g 对 (y,z) 全局统一 Lipschitz，g(t,X_t,0,0,a_t) 与 G(X_T) 有所需 L2 可积性，系数适应可测。
由 forward 与 scalar Lipschitz BSDE 的标准估计得到唯一 (X,Y,Z)∈S2×S2×H2。
连续 scalar comparison 不要求 g_y<=0；有界斜率经正指数乘子仍保序。向量效用不自动有此比较。
二次 entropic g_z 不有界，须使用原 monetary 的独立 bounded/quadratic 分支，不能套本页全局 Lipschitz 充分条件。

HJB 还需：X 对控制器是真正充分信息态；合法策略可拼接/按事件选择；sup 有适用可测 selector。
状态可压缩、diffusion 可退化，但 classical 光滑解不由上述 Lipschitz 条件自动保证。
若只得到 viscosity 解，唯一性须另有相应 domain/growth/boundary 的 comparison；不得照写点态 Hessian。
部分观察时真实 hidden state 的 HJB 是信息放松；实际控制须使用已证明充分的过滤状态。
固定 eta 的 (ordinary belief, risk mass) filter 不自动是任意 g_y/g_z 的过滤器。

## 3. 完整 Hamiltonian 与有条件 verification

冻结 omega，若 v∈C^{1,2}，记 p=D_xv、M=D_x^2v、z^a=sigma(t,x,a)^T p：
\[
 H(t,x,y,p,M,a)=b^a\cdot p+\tfrac12\sum_j\sigma_j^{aT}M\sigma_j^a
                  +g(t,x,y,\sigma^{aT}p,a),\quad
 v_t+\sup_{a\in A(t,x)}H(t,x,v,Dv,D^2v,a)=0,\quad v(T,x)=G(x). \tag{2}
\]
sigma 的作用不只在二阶生成元，还通过 z^a 进入非线性 driver。
在可微内点，保持 (t,x,y,p,M) 固定后
\[
 H_a=b_a^Tp+\sum_j\sigma_{j,a}^TM\sigma_j
                 +g_a+\sum_jg_{z_j}\sigma_{j,a}^Tp. \tag{3}
\]
漏掉最后一项或把 controlled sigma 当常数，通常改变最优控制；第8节给精确反例。

**Verification 命题。** 假定 (2) 确有上述光滑解，沿全部可比策略的 Ito 项、残差和下述乘积可积，
且有可行 selector 使 (2) 的 sup 逐点达到，则它实现完整反馈类的值；不依赖 parameter-SGD 成功。
证明沿任意 a 定义 ell_t=−[v_t+L^a v+g(t,X_t,v,z^a,a)]>=0。
令 D_t=v(t,X_t)-Y_t^a、U_t=z_t^a-Z_t^a；对同一 driver 取有界割线 A_t,B_t，使
\[
 dD_t=-[A_tD_t+B_t^\top U_t+\ell_t]dt+U_t^\top dW_t,\quad D_T=0.
\]
\[
 \Gamma_{t,s}=\exp\!\left\{\int_t^s(A_r-\tfrac12|B_r|^2)dr+
                              \int_t^sB_r^\top dW_r\right\}>0,\quad
 D_t=E_t\int_t^T\Gamma_{t,s}\ell_s ds. \tag{4}
\]
Ito 乘积抵消 B·U；局部化与可积性给期望式。selector 的 ell=0，故等号成立。
这还显示 policy loss 的敏感权重不是普通物理 occupancy；Gamma 一般不是概率密度。
对两个 ordered terminal/driver 的相同线性差方程，(4) 的正权给出 scalar comparison。
比较性与一致的 prescribed-policy 唯一性给时间段半群；再用策略拼接与选择得到 DPP。
同一递归 driver 即使不等于静态终值 CE，也可以时间一致；事后换 driver/单位/菜单不受该半群证明覆盖。

## 4. 固定策略参数分支的完整切线

本节再限局部可微域：b,sigma,g,G,E 与 feedback C1，相关一阶导数有统一界；
参数邻域固定同一状态坐标、驱动noise、信息解释与合法域，不能只因latent等维就复用旧critic。
标量函数的梯度取列向量；向量函数的下标偏导为 Jacobian，方向用点积或矩阵乘法。
差商余项满足可积支配，闭环 forward/BSDE 及下述乘积满足所用矩/真鞅条件。
在固定合法域内取 omega+epsilon h 和适应控制变化 delta a，点号表示 epsilon=0 的导数：
\[
 d\dot X=(b_x\dot X+b_a\dot a+b_\omega h)dt+
             \sum_j(\sigma_{j,x}\dot X+\sigma_{j,a}\dot a+\sigma_{j,\omega}h)dW^j,
 \qquad \dot X_0=D_\omega E_\omega(O_0)h,
\]
\[
 d\dot Y=-[g_x\cdot\dot X+g_y\dot Y+g_z^\top\dot Z+g_a\cdot\dot a+g_\omega\cdot h]dt+
                 \dot Z^\top dW,\quad
 \dot Y_T=G_x\cdot\dot X_T+G_\omega\cdot h. \tag{5}
\]
所有偏导在真实同版本轨迹评估，g_\omega 是保持 x,y,z,a 固定时的直接技术依赖。
C1 差商展开的余项趋于0；SDE 与 Lipschitz BSDE 差估计、Gronwall 给切线在对应 L2 空间的收敛。
该论证不覆盖 hard argmax、integer codec、量化边界或参数改变可行动作集合的点。

定义
\[
 d\Gamma_t=\Gamma_tg_y\,dt+\Gamma_tg_z^\top dW_t,\quad\Gamma_0=1.
\]
正指数表示和 Ito 乘积给
\[
 \dot J=E\!\left[\Gamma_T(G_x\cdot\dot X_T+G_\omega\cdot h)
       +\int_0^T\Gamma_t(g_x\cdot\dot X_t+g_a\cdot\dot a_t+g_\omega\cdot h)dt\right]. \tag{6}
\]
g_z 不在 (6) 的被积括号中显式出现，是因它已经进入 Gamma；不能因此令它为0。
若初始信息非平凡，先取条件版本再按固定 O_0 law 平均。

## 5. 受控 diffusion 的 adjoint：不能只补一个 g_y

先把 a 看作可变的外部适应控制；本段 x 偏导保持 a 固定。定义 weighted costate P∈R^d、Q_j∈R^d：
\[
 dP=-[b_x^TP+\sum_j\sigma_{j,x}^TQ_j+\Gamma g_x]dt+\sum_jQ_jdW^j,\quad
 P_T=\Gamma_TG_x. \tag{7}
\]
对 P·dot X 做 Ito，并代入 (6)，得到完整方向导数
\[
 \dot J=E\!\left[P_0\cdot\dot X_0+\Gamma_T(G_\omega\cdot h)+
  \int_0^T\{(\Gamma g_a+b_a^TP+\sum_j\sigma_{j,a}^TQ_j)\cdot\dot a
          +(\Gamma g_\omega+b_\omega^TP+\sum_j\sigma_{j,\omega}^TQ_j)\cdot h\}\,dt\right]. \tag{8}
\]
证明中的 x 项恰相消；sigma_a 项来自二次协变差 d[P,dot X]，不是可随意删去的噪声均值0项。

令 p=P/Gamma、q_j=Q_j/Gamma-p g_{z_j}。在相同可积/局部化条件下商法则给
\[
 dp=-[g_x+b_x^Tp+\sum_j\sigma_{j,x}^T(q_j+p g_{z_j})
                    +g_y p+\sum_jg_{z_j}q_j]dt+\sum_jq_jdW^j,\quad p_T=G_x. \tag{9}
\]
于是控制的一阶系数为
\[
 \Gamma\left[g_a+b_a^Tp+\sum_j\sigma_{j,a}^T(q_j+p g_{z_j})\right]. \tag{10}
\]
取 g_z=0 恰恢复原 NF 的 normalized_economic_adjoint；有 z 时仅给旧式加 g_z·dot Z 的名字不够。
在平滑、条件相容的 Markov 分支 p=Dv、q_j=D²v sigma_j 时，(10) 与 (3) 完全一致。
这里可用于规定 feedback 的复合系数；若直接用于最优控制，则还须有使该梯度识别成立的光滑 selector/最优性条件。

若控制集合对可行弦凸，局部极大必须对全部可行单侧 dot a 有 (8)<=0；
有足够局部适应扰动时，内点给括号为0，边界给相应法锥条件。
这是凸方向的一阶必要条件。非凸动作集合的 spike variation 在 controlled diffusion 下通常需要二阶项；
本页没有从 (10) 推出任意离散动作的全局最大值原理。
直接求离散动作的 (2) 仍须完整比较各动作及其 diffusion/driver，不拿连续导数代替比较。

## 6. 共享神经参数与 encoder 总导数

对真实可实现反馈 a_t=pi_omega(t,X_t)，先复合
bar b(t,x;omega)=b(t,x,pi_omega(t,x);omega)，bar sigma、bar g 同理。
policy 的输入必须是实际可观察状态；目标标签、未产生的 noise 或未来 decoder 结果不能提前进入 pi。
此时
\[
 \bar b_\omega=b_\omega+b_a\pi_\omega,\quad
 \bar\sigma_{j,\omega}=\sigma_{j,\omega}+\sigma_{j,a}\pi_\omega,\quad
 \bar g_\omega=g_\omega+\pi_\omega^Tg_a, \tag{11}
\]
同时 bar b_x=b_x+b_a pi_x、bar g_x=g_x+pi_x^T g_a 等；不能只在参数梯度里加 pi_omega，却在 costate 中遗漏 pi_x。
用 bar 系数重建 (5)(7)，则
\[
 D_\omega J\,h=E\!\left[P_0\cdot D_\omega E_\omega(O_0)h+\Gamma_T(G_\omega\cdot h)+
 \int_0^T(\bar b_\omega^TP+\sum_j\bar\sigma_{j,\omega}^TQ_j+\Gamma\bar g_\omega)\cdot h\,dt\right]. \tag{12}
\]
这是 encoder 初值、受控 forward、policy、终端 decoder 与显式运行费用共同变化的一条总导数。
同一参数用于多个层时，各处偏导在同一 h 方向相加；不能分别“优化”后假设它们能由不同参数实现。
训练 critic 对固定 g 的近似不等于改变真实 g；critic 拟合与真实目标参数不能在 (12) 中混淆。

若 X_0 是共同固定 noise 的可微重参数化，用完整 D_omega E；若用参数化 density，须另加其合法 score/支持项。
原始任务分布若也改变，J 的外层 law 导数另计。不能对 deterministic encoder 的 Dirac 初值把 dq 设0，
也不能将同一 law 变化同时作为完整 pathwise 项和额外 score 重复计入。
离散随机 policy/decoder、F32、T16 整数计数与无效 UTF-8 的真实目标可能不可微；
surrogate/backward 的导数只属于该 surrogate，须以原目标的独立下降门或误差界验收。

(12) 是有限共享参数的梯度；对它作 adjoint、反向自动微分或显式切线只是不同求导实现。
它不代表无需反向链式法则，不证明参数训练全局最优，也不减少已发生的 forward/solver 资源费用。
非平凡例：sigma=0 时 Z可以恒0但 P_0不为0，故只回归 Z 不足以恢复 encoder 初值的全部训练信号。
完整反馈类的逐态 HJB selector 一般不能同时由一个固定 omega 表示；共享类的梯度为跨状态贡献的总和。
该总和为0不推出每个状态的 Bellman residual为0，更不推出共享类包含完整反馈最优。

## 7. STOP、reset、时间与完成边界

状态至少保留实际已付资源、剩余预算/完成 reserve、可用模态、必要 clock/age 与持久配置。
纯内部 reset 不能让这些真实耗费清零；若循环次数无统一界，须另证 non-Zeno 与随机终止的可积性。
有界 budget 只在每次事件有统一正成本下自动给有限次数；“每次成本>0”本身不够。

STOP 若仍需 decoder/生成/写出，边界是实际 completion 评价 S(t,x)，不是未生成媒体的当前 proxy G。
S 必须按同一 driver、真实 joint law、费用与终端信息求得；hidden terminal 不能泄漏给 policy。
一般 g_y 不现金平移不变，不能默认“完成值减一次 fee”就是原递归效用；
需先规定现金成本如何进入 net driver/完成过程/状态。reserve 本身不是第二次收费。
一旦完成，吸收分支是所声明恒等 continuation，不对 Delta=0 除法或虚构一次 policy 调用。

若真实 STOP/reset 能表示为固定单调事件算子 S、M，continuation 区的候选 QVI 可写
\[
 \max\{\,S-v,\ Mv-v,\ v_t+\sup_a H^a[v]\,\}=0. \tag{13}
\]
这是附带真实边界与 no-free-loop/有限干预条件的形式，不是存在、比较或光滑性的无条件结论。
若随机观察/输出在事件瞬间形成跳跃，Brownian Z 单独不足；须用带跳跃 innovation 的 BSDE，
或把事件单独定义成与目标一致的单调宏步。当前只有 (reward,next state) 的经验表不能补造缺失 innovation。

对预先固定且不随参数变的 reset 时点，若 X^+=F(X^-,a;omega)、
Y^-=B(X^-,Y^+,a;omega) 且 F,B 为C1、B_y>=0，则接口切线必须保留
\[
 \dot X^+=F_x\dot X^-+F_a\dot a+F_\omega h,\quad
 \dot Y^-=B_x\dot X^-+B_y\dot Y^++B_a\dot a+B_\omega h. \tag{14}
\]
它与两侧区间的 (5) 拼接；不能只重置 forward 后保留旧 adjoint。
参数影响 hitting time、STOP time、动作 mask 或 reset 次数时，(14) 不涵盖时间/边界变化；
必须给相应停时/自由边界敏感度，或退回冻结候选的完整值比较。
反例：g=1、G=0、停止于确定时刻 tau(omega)=omega∈(0,T)，则 Y_0=omega。
固定停止时刻后所有空间/直接系数导数均为0，实际总导数却为1；漏了 d tau 项。

## 8. 一个一般 g_y/g_z 下可解的 Merton 型物理组合子问题

这是解析受限 law，既不是自然媒体已满足的模型，也不是随机挑一个动作的 action lottery。
a 是同时施加的物理配置，K非空紧凸。设
\[
 dX_t=\mu^\top a_tdt+a_t^\top S\,dW_t,\quad G(X_T)=X_T,\quad
 g(y,z,a)=-\beta y+\kappa^\top z-\tfrac12 a^\top C a,\quad C\succ0,\ \beta\ge0. \tag{15}
\]
mu、S、kappa、C为常量；有界可行a给所需可积性，driver对(y,z)全局Lipschitz。
定义 d=mu+S kappa、D=d^T C^{-1}d、A(t)=exp[-beta(T-t)]。
若 K 包含全部 a*(t)=A(t)C^{-1}d，则
\[
 v(t,x)=A(t)x+
 \begin{cases}
 \dfrac{D}{2\beta}\big(A(t)-A(t)^2\big),&\beta>0,\\
 \dfrac D2(T-t),&\beta=0,
 \end{cases}
 \qquad a^*(t)=A(t)C^{-1}d. \tag{16}
\]
证明代入 (2)：x 系数要求 A'=beta A、A(T)=1；
控制项为 A d·a−a^T C a/2，配方给唯一最大点，常数项解一阶终端 ODE 即 (16)。
定义真实概率 Q_kappa 的密度为 exp(kappa·W_T−|kappa|²T/2)。
沿每个可行a，(4)进一步给精确 gap
\[
 v(t,x)-Y_t^a=E_t^{Q_\kappa}
 \int_t^T e^{-\beta(s-t)}\tfrac12(a_s-a^*(s))^T C(a_s-a^*(s))ds. \tag{17}
\]
因此在本已声明控制类内是全局最优，并在 dt×dP 意义下唯一；未借 SGD 或局部驻点作结论。
a*不在K时，逐t解该严格凹二次规划，保留K的KKT条件，不能clip再归一化当通解。

取一维 mu=S=C=1、kappa=-2、beta=0、K=[-2,2]，则真实 a*=-1。
忽略 g_z 通过受控 sigma 的项会给 a=+1；两者值分别 x+T/2 与 x−3T/2，差2T。
这个解析反例证明受控 diffusion 的漏项足以反转控制方向，不是估计噪声或学习率选择。
若另选 entropic driver −eta|z|²/2，则属于原 monetary 的独立二次子类；
其 CARA/Gaussian 组合项含 eta S S^T，本页 (15) 的线性 z 偏移不能冒称那个风险方差惩罚。

## 9. 什么时候一阶条件足够，什么时候只是一条局部方向

若在共同噪声下 forward/初值对可行控制仿射，控制类凸，
G凹且g对(x,y,z,a)联合凹，同时全部比较/可积条件保持，则 J 对这些控制凹。
证明取两个控制的凸组合：state按线性混合，terminal的凹性给非负差；
g的凹性给混合(Y,Z)相对真混合控制的非负driver residual，再由正权比较得效用凹性。
故在这个域内，DJ(a*)[a-a*]<=0 对全部可行a既必要也充分；严格凹时有相应唯一性。
这是一组实质结构条件，不能从“cost convex”“网络可微”或“HJB已写出”推出。

紧参数集与连续J可以给共享类内最大值存在；不保证一般神经参数化中的凹性、唯一性或训练可达。
即使开放控制目标凹，非线性映射 omega↦(E,b,sigma,pi,G)也可使参数目标非凹。
例 g=0、sigma=0、E_omega=omega²、G(x)=x、omega∈[-1,1]：J=omega²在0驻点，却不是最大点。
多模态共同参数与真实可行域应作为同一个类；不能把逐节点自由控制的全局结论标成全参数全局结论。
双层训练也不能无条件删掉内层参数响应；已有 [5] 的精确内层/分支/约束前提继续适用。

## 10. 可实施的最小合同与真正未闭合项

下列项目是候选准入要求，不是本页已经测得的数值；没有另开一个常量算术实验。
| 项 | 必须冻结或核验 |
|---|---|
| 目标与状态 | g/G/成本尺度、root任务law、信息过滤、encoder与budget/clock/reset解释、真实可行控制类 |
| 联合 forward | b/sigma及其控制/共享参数依赖、共同innovation、真实输出/费用/STOP完成law；经验(r,S')不足以制造Z |
| 求值 | prescribed-policy唯一性域、comparison、实际solver身份与连续/离散/统计/数值误差 |
| 求导 | E_omega、bar系数、G_omega、g_y/g_z、全部sigma导数、reset/time边界；同路径VJP或切线的一致性依据 |
| 优化 | 固定共享参数、合法步、局部smoothness/梯度误差或新旧完整值界；实际梯度hash不是数值正确性证明 |
| 接收 | 原始输入/输出/失败和费用、候选前后身份、完整保留negative/hold，不能删失败改变law |

若真 J 在候选线段有 L-Lipschitz 梯度、完整估计误差<=e，且该线段合法，
则 J(omega+d)-J(omega)>=g_hat·d−e||d||−L||d||²/2；只有实际正下界才支持该步改善。
或按 [6] 分别给新旧 policy evaluation 的完整误差界后直接比较根值；无需先求全局最优。
一般递归 J 不自动等于总reward样本的CE，不能继续调用fixed-eta数值器并填一般driver已求解。
连续正Gamma也不保证Euler离散逐原子正权；已有[7]的scheme/一致性与误差边界必须逐项继承。

当前 typed V2 是有限离散codec、T16概率和固定eta树评价；其loss、forward费用与accepted字段保持原合同。
本页不改其源码，不把自然64 bank当Brownian创新观测，不把冻结foundation encoder的forward验收算作encoder训练。
完整一般 NDU 的新source仍需实际声明连续或混合law、driver及匹配solver；本页只使这些接口和缺项可核。
它允许严格讨论特定类内最优、局部改进与候选对改善，不能把adjoint/BSDE命名替代真实算法或无条件全局保证。

## 原件与实读范围

[1] NDU/AoS ECTA.tex，ab822978a203d4b8fb9124d2a8610b3084faf237：本次读371–529，尤其def:du、ass:regularity、eq:hamiltonian_def_general。
[2] NDU/NF ECTA.tex，b2a81d10ac2039d082c551361aca3b33cdc4995f：本次读596–791及1546–1585，尤其NDU_def、eq:ndu_dpp、normalized_economic_adjoint。
[3] NDU/main.tex，602c51c6a5dadd040935415f8f2afd1cf9638c7c：本次读249–310；控制独立sigma与affine-y目标范围不能省略。
[4] NDU_CANONICAL_BRIDGE_ZH.md，1d197431fdf8206e484fd130f4d109c3f46ed6a5，全文；source_scope fe65f52c1071fdf89311ca2a868bd3b66fe302db仅作导航并保留旧审范围。
[5] BILEVEL_ENCODER_CONTROL_ENVELOPE_ZH.md，cd48a8878f3603755e46a5f19b401fa73f62677a，全文；联合模型变化稿6925356adbc596d4a3f064b65b810f79d42e5338亦全文读。
[6] NDU_CLOSED_LOOP_ERROR_BUDGET_ZH.md，9959c32740f3e41e7429a15c7121851f8e65da6e，全文285行。
[7] MONOTONE_TILTED_NDU_SOLVER_ZH.md，3e72041e5071daa29d0b6c345c4cdb805d09255d，全文239行。
[8] ENCODER_INFORMATION_STATE_NDU_ZH.md，c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1；本页只继承其状态条件，不复称现实encoder已满足。
[9] NDU dynamic_monetary_compatibility.tex，0cd0f888d3886c46f77c5071801095364c6e4553，与compact_neural_feedback.tex，48e5947afd03719935b09ab1feeb2ce1a43bf7ed，均全文。
[10] MERTON_PHYSICAL_PORTFOLIO_NDU_ZH.md，bf5a6b0e6d7389d15662dbec03c76d02e0db9152，全文162行；本页(15)–(17)是另一个自导非entropic子类。

上述仓内文稿/源pin不表示外部发表或全仓证明正确性。本页(3)–(17)在明确假设下自导；
没有候选AST/import/求值/模型/训练/H或ref操作，没有改写任何历史负结果。
