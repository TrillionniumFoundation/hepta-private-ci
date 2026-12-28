# 从 Encoder 初值到 NDU 参数伴随：可训练的连续模型与输出组合控制

## 1. 这份推导连接什么

本稿把 encoder 给出的初始状态、受控制的 forward generation process，以及固定外部目标下的 backward NDU 接在一起，给出全参数方向导数和消去完整状态敏感度矩阵的伴随公式。训练仍需要真实模型的 Jacobian/VJP；BSDE 的噪声系数 Z 不能代替它们。

仓库基线是 docs/learning/NDU_FBSDE_SPEC.md，Git blob d7ecc62df03eb1cf9456787b5cc7d916c414b258，32126 B，SHA256 199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17。该规范区分 forward 与 utility 驱动，固定外部目标，要求参数更新使用有依据的导数或有限候选评价。本稿不修改规范。

下列连续结论针对明确的标量光滑 Brownian profile。当前工程更接近完整公共事件树与同源 cohort；二者须按各自信息结构接合，不能用连续终点分布覆盖实际 token、完成、reset 或离散动作事件。

## 2. 初值、固定参数与同一个公共问题

固定原始已公开输入 x，包括允许使用的文字、声音、图片、视频和历史。令

\[
 X_0^\theta=e_\theta(x),\qquad
 dX_t^\theta=b_\theta(t,X_t^\theta)\,dt+
                    \sigma_\theta(t,X_t^\theta)\,dW_t. \tag{1}
\]

X 是明确的增广状态：生成 latent、可公开更新的 belief、预算、时钟、pending outputs、持有偏好及其他保持 Markov 语义的字段。精确字段不能被有损 embedding 替代。eθ 只初始化模型状态，不因重编码就改变真实环境、目标或评价者。

bθ、σθ 已包含固定、可微的共同参数反馈控制，例如 aθ(t,X)。下面求这个同 θ 模型及策略的总导数；动作参数的影响通过反馈 Jacobian 进入 bθ、σθ、fθ，不能逐节点换成不同最优参数。

W 是固定概率空间和固定公共过滤上的 m 维标准 Brownian 驱动。原 forward/utility martingales 只有在已声明的联合表示、协方差坐标与过滤条件满足时才可写成此形式；不支持的噪声须保留额外项或换用已准入 profile。本稿不证明任意日志回归都提供了这种表示。

固定外部目标 J，以标量 BSDE 定义

\[
 U_t^\theta=g_J(X_T^\theta,\theta)
 +\int_t^T f(s,X_s^\theta,U_s^\theta,Z_s^\theta,\theta)\,ds
 -\int_t^T Z_s^\theta\,dW_s,\quad
 \mathcal J(\theta)=U_0^\theta. \tag{2}
\]

g_J 中显式 θ 只表示解释清楚的真实生成/解码复合关系；J、评价身份、成功标准不能成为被改写最大化的参数。平滑代理评价定义的是代理模型目标，其相对真实独立评价的误差须另外报告。

先固定一个原始输入，或对其初始公共 σ-域取条件期望。若训练目标再平均不同原始任务，须明确任务分布及其是否依赖 θ，不能遗漏这一层真实概率导数。

## 3. 可核对的光滑范围

取有限 T、θ 的开邻域。过滤满足通常条件，随机系数适应/渐进可测，随机积分的被积过程可预测；此外假定相对 F0 的 Brownian 可预测表示性质，即每个平方可积鞅均可写为 M_t=M_0+∫H_s dW_s。也可用已证明本稿 primal、tangent 与状态伴随所需鞅均具有此表示的较弱前提替代。仅 W 在扩大的公共过滤下仍是 Brownian 不足；额外正交或跳跃鞅须保留，不能套用未含该项的公式。再要求：

- 初值对 θ 二次连续可微，所需导数和四阶矩有统一界。
- b、σ 对状态和参数二次连续可微，一二阶导数有界。
- f 对状态、U、Z、θ 二次连续可微，一二阶导数有界；g_J 对状态和参数二次连续可微，其一二阶导数有界。
- 原点数据满足统一可积性，例如 E[(∫|b(t,0)|dt)^4+(∫||σ(t,0)||²dt)^2+(∫|f(t,0,0,0)|dt)^4+|g_J(0)|^4]<∞。
- 过滤、时间区间、坐标维度、可微公共反馈与状态拓扑固定。没有未表示的 θ 依赖停止边界、hard selection、clip、量化分支或信息划分变化。

这是一个强的充分范围，未声明仓库全部模型已满足。局部光滑域可使用事先声明、域内一致的光滑有界延拓，但须证明实际过程留在该域，不能把运行时截断当作该延拓。

记 \(\|Y\|_{S^p}^p=E\sup_{t\le T}|Y_t|^p\)，\(\|Z\|_{H^p}^p=E(\int_0^T|Z_t|^2dt)^{p/2}\)。令 ΔεX=(X^(θ+εv)−X^θ)/ε，并对 U、Z 同样定义差商。SDE/BSDE 差值估计给原始扰动的 S4/S4/H4 范数 O(|ε|)，故差商有统一四阶界。对 b、σ、f、g 作带积分余项的一阶展开；例如 Z 的二阶驱动余项满足 |rε|≤C|ε||ΔεZ|²，所以 E(∫|rε|dt)²≤Cε²E(∫|ΔεZ|²dt)²→0。这里使用 L²(Ω;L¹(dt)) 驱动误差，不把 H4 误作 E∫|Z|⁴dt 有界。其余项由 S4/H4 与有限 T 控制，稳定性估计给 X、U 差商在 S2、Z 差商在 H2 收敛至(3)–(4)。线性 tangent 自身具有 S4/H4 界；这不额外声称差商在四阶范数收敛。因此不能仅凭自动微分能执行就忽略交换极限与积分的条件。

本范围不自动包括一般平方增长 generator、完全耦合 FBSDE、向量 NDU 比较原则或 Brownian first-passage 的参数微分。这些范围需另建估计。

## 4. Encoder 初值导数进入 forward tangent

对固定参数方向 v，记 R_t=DθX_t[v]。以下偏导均在同 θ 的实际轨迹上求值；σ^k 是噪声的第 k 列。则

\[
 R_0=D_\theta e_\theta(x)[v],
\]
\[
 dR_t=(b_xR_t+b_\theta[v])\,dt+
       \sum_{k=1}^m(\sigma_x^kR_t+\sigma_\theta^k[v])\,dW_t^k. \tag{3}
\]

初值项是 encoder 进入全局 NDU 梯度的位置。强行取 R0=0 就删除了这条训练路径。θ 只在 encoder 中出现时，各显式 θ 项可为0，但通过 R 的影响仍在。

式(3)已按固定 base noise 对 forward law 作路径微分；同一分布变化不能再无条件加一份完整 likelihood-ratio 梯度。离散 kernel 可以另走严格分工的 score 路径，但须明确每个核由哪种方法处理。

## 5. Utility tangent 与标量伴随

记 A_t=DθU_t[v]，B_t=DθZ_t[v]，并定义

\[
 \alpha_t=f_u,\quad \beta_t=f_z,\quad
 c_t=f_xR_t+f_\theta[v],\quad
 \eta=g_xR_T+g_\theta[v].
\]

线性化(2)得到

\[
 dA_t=-(\alpha_tA_t+\beta_t\!\cdot B_t+c_t)\,dt+B_t\,dW_t,
 \qquad A_T=\eta. \tag{4}
\]

定义正的标量过程

\[
 d\Gamma_t=\Gamma_t\alpha_t\,dt+\Gamma_t\beta_t\,dW_t,\quad \Gamma_0=1, \tag{5}
\]
\[
 \Gamma_t=
 \exp\!\left\{\int_0^t(\alpha_s-\tfrac12|\beta_s|^2)\,ds+
                       \int_0^t\beta_s\,dW_s\right\}.
\]

有界 α、β 给出此处需要的矩界。Itô 乘积中 −Γβ·B 的漂移与协变差 +Γβ·B 抵消：

\[
 d(\Gamma A)=-\Gamma c\,dt+
                 (\Gamma B+\Gamma A\beta)\,dW.
\]

先局部化，再用矩界令停时趋于 T，随机积分条件均值为0，得到

\[
 D_\theta\mathcal J(\theta)[v]
 =\mathbb E\!\left[
 \Gamma_T(g_xR_T+g_\theta[v])+
 \int_0^T\Gamma_t(f_xR_t+f_\theta[v])\,dt
 \,\middle|\,\mathcal F_0\right]. \tag{6}
\]

这包含 terminal、forward、generator 和 encoder 的同 θ 导数。Z 的坐标是噪声驱动；参数方向 v、模型 Jacobian 和 R 都不能从一个 Z 数组自动取得。

Γ 是 utility 敏感度权重。由于有 α 漂移，它一般不是概率密度，EΓ也不必为1。独立风险、完成概率和失败率须按物理 law 计算，不能改用 Γ 加权频率。

## 6. 消去完整状态×参数 Jacobian 的状态伴随

逐参数保存(3)的完整矩阵代价较高。令 d 维 p_t、d×m 维 q_t 解

\[
 dp_t=-\left[
 b_x^\top p_t+\sum_k(\sigma_x^k)^\top q_t^k+
 \Gamma_t f_x^\top\right]dt+\sum_kq_t^k\,dW_t^k,
 \quad p_T=\Gamma_T g_x^\top. \tag{7}
\]

这是给定实际 primal 和 Γ 后的线性 BSDE；有界导数与上述矩界给出所需可积性。p、q 是新的状态伴随，不与 preference P 或原 utility noise Z 混名。

对 pᵀR 应用 Itô 公式，b_x、σ_x 项成对抵消，剩下

\[
 d(p^\top R)=
 \left[p^\top b_\theta[v]
       +\sum_k(q^k)^\top\sigma_\theta^k[v]
       -\Gamma f_xR\right]dt+dM_t.
\]

代回(6)得

\[
 D_\theta\mathcal J(\theta)[v]=
 p_0^\top D_\theta e_\theta(x)[v]
 +\mathbb E\!\left[
 \Gamma_T g_\theta[v]
 +\int_0^T
 \left\{p_t^\top b_\theta[v]
 +\sum_k(q_t^k)^\top\sigma_\theta^k[v]
 +\Gamma_t f_\theta[v]\right\}dt
 \,\middle|\,\mathcal F_0\right]. \tag{8}
\]

固定输入时初值项在期望之外；F0 非平凡时，它是同 F0 的可测条件量。

式(8)给每个实际参数组指定 VJP：encoder 接 p0，drift 接 p，diffusion 第 k 列接 q^k，generator 接 Γ，terminal 显式复合接 ΓT。所有贡献累加到同一个 θ 版本；共享参数不能逐组分别最大化。

这里节省的是显式保存 d×参数数目 forward tangent 矩阵的成本。p、q、U、Z 的数值求解、轨迹存储/重算与模型 VJP仍有真实成本；该公式不证明比 BP 更快，也不证明无需 Jacobian。

## 7. Riccati 服务原子的连续特例

既有精确服务原子为

\[
 F_E(m)=\frac{4Em}{4-(E-1)m},\quad E=e^u,\quad -4\le m\le0.
\]

固定、无额外公开披露、无新费用的原子中，持有偏好不变且

\[
 a=(4-P_L-P_R)/64,\qquad u=ad.
\]

直接对服务长度求导：

\[
 \frac{\partial}{\partial d}F_{e^{ad}}(m)
 =aF_{e^{ad}}(m)\left(1+\frac{F_{e^{ad}}(m)}4\right). \tag{9}
\]

因此其连续 generator 是

\[
 f_a(U)=aU(1+U/4),\qquad
 \partial_U f_a=a(1+U/2),\qquad \partial_Z f_a=0. \tag{10}
\]

逆时间服务长度(9)与正时间 BSDE 的 dU=−f_a(U)dt 符号一致，U=−4、0 是不动点。

固定终值 m 时，U_t=F_(exp(a(d−t)))(m)。式(5)在此段没有随机项，故(6)的 terminal 权重恰为

\[
 \Gamma_d=\partial_mF_E(m)=\frac{16E}{[4-(E-1)m]^2}. \tag{11}
\]

clock 灵敏度是

\[
 \partial_{\log E}F_E(m)
   =\frac{4Em(4+m)}{[4-(E-1)m]^2}. \tag{12}
\]

这正是已审 graph/cohort continuous pullback 的 A/B。u=0 时(12)=m(4+m)/4 可以非零；原生整数 duration 不会因此获得非零无穷小导数。

真实随机 Done 须在实际可观察的 Done/Still 边界分支。途中不断披露信号的过程不能仅凭终点 law 变成(9)的一整段；采用(1)–(2)就必须按其完整过滤求解。

## 8. Merton 类输出组合的控制方程

若增广 X 具有声明的 Markov 语义，控制 a 可按公共状态合法选择，且相应平滑价值函数 V 存在，控制方程形式为

\[
 V_t+\sup_{a\in\mathcal A(t,x)}
 \left\{
 b(t,x,a)^\top\nabla_xV+
 \tfrac12\operatorname{tr}(\sigma\sigma^\top(t,x,a)\nabla_x^2V)
 +f(t,x,a,V,\sigma^\top(t,x,a)\nabla_xV)
 \right\}=0,\quad V(T,x)=g_J(x). \tag{13}
\]

式(13)是此光滑 Markov profile 的验证接口；不能仅凭模型输出数组声称 V 是经典解。非光滑价值需相应动态规划和 viscosity 理论，离散/跳跃输出还需原事件核或跳跃项。

portfolio 的 a 可以是 text/audio/image/video 的并发启动、继续、暂停、预算分配、互相校验或停止。状态和终值保留联合质量、跨模态一致性与资源成本；四个 modality 不必独立，也不必用四个独立奖励加权替代原整体评价。

Merton 的共同动态约束下全局优化结构可以使用。股票价格、自融资财富、可无限分割持仓或逆协方差最优仓位公式，各有其动力学和可行集前件，不能直接套到 output。得到闭式分配的高斯/二次近似，也只能代表已经核实的那个局部子问题。

式(13)的逐状态选择要求控制类允许这样的合法拼接。若 actor 只能由一个共享 θ 实现，优化对象是同一参数类内的 supθ J(θ)，未必达到无约束反馈最优值。表示/模型误差与实际全局求解 gap应按已推送的 encoder_representation_regret_v2 分别计入。

## 9. 训练与推理接口

| 接口 | 所需对象 | 当前连接的状态 |
|---|---|---|
| 输入 encoder | eθ(x)，p0 到 encoder 参数的 VJP | 已有 forward contract；完整 learned encoder backward 待接通 |
| 生成动力学 | drift/diffusion 或完整联合事件 law，以及同 θ Jacobian/score | 同源事件及离散世界表已有原型；真实参数 law 路径仍缺 |
| 递归 NDU | 同过滤的值、clock 与 law credit | 图/随机 Done 与坐标反传已推进，源码和实际资格分开记录 |
| 实际模型块 | 固定基点、明确连续扩展、输入/权重/偏置 VJP | c609实现 projector/cell-head 仿射块；不是完整 encoder |
| 参数采用 | 全模型候选的实际前向、成本、风险、独立目标评价 | 单个导数或残差不提供部署改进结论 |

训练可用(8)或有限事件树的同 θ 总梯度产生候选，也可用 WSP 提出有限参数修改，由同一个全局 NDU 评价。两种方式都支付实际生成、训练、验证和迁移成本一次。局部 cotangent、代理损失下降或较短反向时间不等于真实任务净收益改善。

推理时固定已选择的参数版本，用当前公共状态更新 belief 和 continuation，动态选择合法输出组合。训练候选不应暗改正在执行的推理快照。HIA 可以承载明确语义的 forward、反向、数值核及同账户调度；数值正确性、统计来源和硬件效率都需要实际验证。

## 10. 文献与本稿状态

Duffie 与 Epstein，Stochastic Differential Utility，Econometrica 60(2):353–394，1992，研究连续递归效用及平滑 Markov 控制联系。作者原文：https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf 。这里引用研究脉络，不把 Hepta 工程映射归称为其结论。

Pardoux 与 Peng，Adapted solution of a backward stochastic differential equation，Systems & Control Letters 14(1):55–61，1990，https://doi.org/10.1016/0167-6911(90)90082-6 。本轮检索确认出版记录和摘要，没有据摘要宣称完整审计了其全部定理。

Pu 与 Zhang，Dynamic programming principle and associated Hamilton-Jacobi-Bellman equation for stochastic recursive control problem with non-Lipschitz aggregator，ESAIM: COCV 24(1):355–376，2018，官方入口 https://www.numdam.org/articles/10.1051/cocv/2017016/ 。更一般 aggregator 的动态规划有相应前件；本稿参数公式只使用上面列明的光滑范围。

本稿已完成 Root 与独立 peer 的全文审阅，§3 补明公共 Brownian 表示、差商收敛范数和终值的联合 C² 条件；式(3)–(13)保持原算式。附带解析参考已由 Root 单次实际执行：36 行、404 项记录检查通过，包含省略 encoder 初值、用原 Z 替状态 q、删除 Itô 协变差的错误变体。该参考以有理数核验所列解析特例；未执行数值 BSDE 求解、H、Rust/HIA、真实模型或训练，原585和201入口未重放。
