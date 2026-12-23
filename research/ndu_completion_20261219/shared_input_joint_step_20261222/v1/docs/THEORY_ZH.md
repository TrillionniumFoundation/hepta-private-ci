# 有界外部输入下的共享参数递归 NDU：聚合一步与多步改进

本稿和四个实现模块均为 SOURCE ONLY。已完成的 17 案例 / 193 检查 / 210 行结果只证明原有限图三个独立初值的一步资格；它不证明本稿的共享参数批次已执行，也不证明真实大模型训练或泛化。

## S0 原输入契约与最小扩展

原 fixed finite_ndu.py 的外部入口只有 solve(theta, initial_budget)。七参数依次为 encoder_phi、text_logit、image_logit、feedback_strength、alpha_raw、beta_raw、c_raw。原函数内部计算 x=tanh(theta[0])，所以 x 并不是由外部训练样本传入的特征。

joint_history_graph.build 同样只接受 theta、algebra、initial_budget；其 x、事件概率、状态反馈和终端组合严格对应原程序。原 reverse_adjoint 已包含概率归一化对噪声 z 的导数以及反馈状态链；它追踪的 adjoint 不等于物理事件概率。

本稿增加公开、固定、有界标量特征 \(\xi\in[-1,1]\)，定义
\[
A_\xi=\operatorname{diag}(\xi,1,1,1,1,1,1),\qquad
\eta_\xi=T_\xi(\theta)=A_\xi\theta,\qquad
x_\xi=\tanh(\theta_0\xi).
\]
这是一个具有可训练 encoder 权重 theta[0] 的最小单特征条件化。适配器只把 eta 交给原求解器和原图；原文件字节、事件分支、停止组合、费用、驱动和可行菜单均不修改。局部 eta 是同一共享 theta 的确定映射，不是为每个输入独立优化一组参数。

默认 \(\xi=1\) 直接返回原 theta 的各 binary64 值，包括有符号零，因此回到原入口。输入映射只改变第 0 坐标，其余六个坐标逐位相同，尤其不得改变 alpha_raw、beta_raw、c_raw。主批预算固定 3；预算 1 / 2 的接口兼容性只是后继附加回归维度，不能冒充多输入训练。

这是新声明的有限外部特征任务。三个标量不是 MNIST、UCI 或其它真实样本，不能据此声称实际感知模型已训练，也不能把既有模型输出记录作为这个新目标的验证集。

## S1 公开信息与目标

输入表事前固定为
\[
(\xi_1,\xi_2,\xi_3)=(-1,1/2,1),\quad w_j=1/3,\quad b_j=3.
\]
输入标识、xi 和预算在选择输出组合之前公开。一个可执行控制器可按该公开标识选择对应的完整历史策略；各输入的 ROOT / history 必须分开保存，不可把相同字符串的不同上下文错误合并。

令 \(V_{\theta,j}^{\pi_j}=\widetilde V_{A_j\theta,b_j}^{\pi_j}\)，其中 tilde 表示旧有限图的实数扩展，常数按原 binary64 精确值解释。令
\[
J^*(\theta)=\sum_jw_jV_{\theta,j}^*,\qquad
J^{\boldsymbol\pi}(\theta)=\sum_jw_jV_{\theta,j}^{\pi_j}.
\]
权重非负、与 theta / 运行结果独立且总和为 1。若权重不归一，后面的代数仍成立但目标是加权总量；本实现只允许固定均值口径。

这里允许的联合策略类是输入公开时的逐输入策略乘积类。若 j 隐藏，或者部署时要求一个无法区分 j 的共享动作，逐输入分别取 max 后求和一般不是可实现目标。本稿不越过这个信息约束。每个输入内仍使用旧非线性递归 event operator，不能先把输入或分支混合成平均状态再调用公共 driver。

## S2 共同邻域与域像

每次从当前共享 theta 构造共同凸盒
\[
D=\{\vartheta:\|\vartheta-\theta\|_\infty\le\rho\},\qquad \rho=1/64.
\]
输入 j 的映像属于局部盒
\[
A_jD\subseteq D_j=\{\eta:\|\eta-A_j\theta\|_\infty\le
\|A_j\|_\infty\rho\}.
\]
对本稿的对角矩阵，最大绝对对角元就是两个所需范数：
\(\|A_j\|_\infty=\|A_j\|_2=\max(1,|\xi_j|)=1\)。
所以原 DomainAlgebra 用半径 rho 的局部七维盒足以包含全部共享域像。

不能因为 \(\xi=1/2\) 就把整个 Hessian 界乘 1/4：其余六个局部坐标仍是共享 theta 的恒等映射，整个七维矩阵的谱范数仍为 1。只有第 0 坐标的梯度和坐标误差按 xi 或 abs(xi) 缩放。

一般固定仿射映射 \(A_j\theta+b_j\) 时，盒包含需要行绝对值和范数 \(\|A_j\|_\infty\)，曲率传播需要谱范数 \(\|A_j\|_2\)，二者不能混用。本实现仅实现上面的对角子类，未暗中支持任意矩阵或可训练输入变换。

旧图的整个局部盒必须继续满足隐式根唯一性、延续值单调性、子值域、概率和时长域、物理 best-candidate 排序以及完整策略合法性。DomainAlgebra 的错误原样传播，禁止 clipping、放宽包围或换半径救援。新旧点还逐历史核对原 Float 物理选择；这些点核对不能替代盒上的排序证明。

## S3 输入映射的浮点语义

实际 Float 调用前，适配器计算目标 Fraction(theta[0]) * xi，并要求实际存入的 local_phi 的精确 binary64 ratio 与它相等。否则在原 solver 前拒绝，不把 RN 后的另一个输入点悄悄解释为所声明的实数目标。

固定 xi 为 -1、1/2、1；初始 phi 取旧第一向量的 .35，每步实测共享位移不超过 rho，至多三个迭代。因此其 phi 范围远离上下溢。符号取反和二进制减半在这一区间均可精确表示；运行仍保留逐值相等检查，不以文字假设代替实际入口门。

新点使用同一个共享 stored binary64 向量，再分别映射到各输入。要求
\[
\operatorname{Fraction}(\eta_{j,\mathrm{new}}-\eta_{j,\mathrm{old}})
=A_j\,s,\qquad
s_i=\operatorname{Fraction}(\theta_{\mathrm{new},i})
-\operatorname{Fraction}(\theta_{\mathrm{old},i}),
\]
并逐坐标核实域像包含。这里左边的差是两个精确 ratio 的差，不是先做一次可能舍入的 Float 减法。

所有原 Float root / exp / tanh 近似通过固定策略值区间、梯度误差和策略 gap 界来承担；不会把机器位映射说成处处可微函数。主张的目标是原图实数扩展在真实 stored 参数上的值。

## S4 七梯度与曲率链

固定本次旧策略 \(\pi_{0j}\)。局部完整函数
\(f_j(\eta)=\widetilde V_{\eta,b_j}^{\pi_{0j}}\)
在 \(D_j\) 上为 C2，并有局部 Hessian 算子范数上界 \(L_j\)。原图已包括 encoder、物理状态反馈、共享参数 alias、隐式 event 混合项和固定终端 delivery 的全部链。

PointAlgebra 给出局部七梯度区间 \([l_{jk},u_{jk}]\)。把实际原 Float reverse 输出逐项转为精确 ratio \(\hat g_{jk}\)，设
\[
\epsilon_{jk}=\max(|\hat g_{jk}-l_{jk}|,\ |\hat g_{jk}-u_{jk}|).
\]
不使用有限差分来定义 epsilon。原 reverse 的实际近似误差由这些区间承担，不能只用求根残差代替完整梯度误差。

共享坐标的链式变换是
\[
\nabla_\theta(f_j\circ T_j)=A_j^\top\nabla_\eta f_j,\quad
\widehat g_j=A_j^\top\hat g_j,\quad
\widetilde\epsilon_{ji}=\sum_k |(A_j)_{ki}|\epsilon_{jk}.
\]
负 xi 的第 0 区间必须翻转上下端点。本实现显式取 min / max，其他六维不变。曲率满足
\[
\|\nabla_\theta^2(f_j\circ T_j)\|_2
=\|A_j^\top(\nabla_\eta^2 f_j)A_j\|_2
\le\|A_j\|_2^2L_j.
\]
若将来 T 本身依赖 theta 非线性，还需 \(\sum_k(\partial_k f_j)\nabla^2 T_{jk}\)；本稿没有遗漏后再把非线性 encoder 变换纳入这条仿射公式。当前 tanh 的非线性位于原 f_j 内，已经由原七维图求导。

## S5 固定权重聚合

令 \(F_0(\theta)=\sum_jw_j f_j(A_j\theta)\)。用精确 Fraction 加权，不引入未计入的浮点 reduction 误差：
\[
\widehat{\bar g}=\sum_jw_j\widehat g_j,\quad
\bar\epsilon_i=\sum_jw_j\widetilde\epsilon_{ji},\quad
\bar L=\sum_jw_j\|A_j\|_2^2L_j.
\]
由三角不等式，\(|\partial_iF_0-\widehat{\bar g}_i|\le\bar\epsilon_i\)，
且整个 D 上 \(\|\nabla^2F_0\|_2\le\bar L\)。

共享 theta 不引入不同输入目标之间的 Hessian 交叉项，因为目标是固定权重的和；每个目标内部的交叉项必须保留。若 w 依赖 theta 或结果，还会出现 w 的一阶、二阶项，本稿和代码均不支持那种目标。

## S6 单个共享步的严格下界

只启用前四个坐标，后三个偏好 raw 参数严格冻结。对实际 stored 位移 s，整段在 D 内时，Taylor 积分余项和坐标误差给出
\[
F_0(\theta+s)-F_0(\theta)\ge
\underbrace{\widehat{\bar g}\cdot s
-\sum_i\bar\epsilon_i|s_i|-\tfrac12\bar L\|s\|_2^2}_{\mathrm{LB}}.
\]
L 是同七维欧氏范数的界；盒约束用无穷范数只是为了保证整段包含，不能在两处悄悄更换范数常数。

令 active 梯度的 \(\mathcal A=\sum_i g_i^2\)，
\(\mathcal E=\sum_i\bar\epsilon_i|g_i|\)，
\(\mathcal G=\mathcal A-\mathcal E\)。
若 \(\mathcal A=0\) 或 \(\mathcal G\le0\)，直接保存 NULL；不改变 mask、特征、权重或偏好来取得正结果。
否则只取一次
\[
\lambda=\operatorname{dyadicfloor}\!\left(
\min\left\{\frac{\rho}{2\sum_i|g_i|},
\frac{\mathcal G}{\bar L\mathcal A}\right\}\right).
\]
当 \(\bar L=0\) 时只使用第一个正上界。实际新参数为每坐标精确有理和的一次 binary64 转换；随后重算真实 s。理论上的方向条件不自动保证 stored 提案或带策略 gap 的 margin 为正，必须使用实际 s 检查最终严格门。

输入映射的精确性、每输入的域像和后三参数 bitwise 不变也必须在新点重新检查。任何检查失败停止当前实验、保留已写原件，不回溯重选步长。

## S7 两个 gap 与实际新策略

旧逐输入固定策略由本次 Float solve 产生，可能不是实数最优。定义可核上界
\[
\delta_{0j}=\max(0,U^{*}_{0j}-L^{\pi_0}_{0j}),\qquad
\delta_{1j}=\max(0,U^{*}_{1j}-L^{\pi_1}_{1j}),\qquad
\bar\delta_k=\sum_jw_j\delta_{kj}.
\]
新策略 pi1 由新点实际 Float solve 给出；optimal_value 只做值包围，绝不返回 max 的梯度。

由逐输入合法性与非负权重，
\(J^*(\theta+s)\ge F_0(\theta+s)\)，
\(J^{\pi_1}(\theta+s)\ge J^*(\theta+s)-\bar\delta_1\)，
\(J^*(\theta)\le F_0(\theta)+\bar\delta_0\)。所以
\[
J^{\pi_1}(\theta+s)-J^*(\theta)
\ge m:=\mathrm{LB}-\bar\delta_0-\bar\delta_1.
\]
本实现主门是实际坐标变化且 m 严格大于零。等号、不确定、非正和 NULL 都保留，首个拒绝即停止，不继续寻找另一个 batch 或特征。

另有两条不同口径：
\[
J^*(\theta+s)-J^*(\theta)\ge\mathrm{LB}-\bar\delta_0,\quad
J^{\pi_1}(\theta+s)-F_0(\theta)\ge\mathrm{LB}-\bar\delta_1.
\]
后者只相对本步重新找到的 pi0。它不能在未证明 pi0 不劣于现持有策略时替代主门。代码和结果字段明确保留这一区别。

独立值差区间按输入分别求值后再加权。保留所有逐输入 gain，包括负值；正的批均值改进不保证每个输入都改善。函数还核主下界不大于独立差区间的上端；独立下端未严格为正不应被伪写为额外证明，原字段另列。

## S8 多步望远镜命题

设实际持有研究状态为 \((\theta_t,\boldsymbol\pi_t^{act})\)，目标和输入表始终固定。每步的新图重新验证合法共同域；不要求所有步共享一个永不改变的大盒。若本步最终接受并得到上式 \(m_t>0\)，则
\[
J^{\pi_{t+1}^{act}}(\theta_{t+1})
-J^{\pi_t^{act}}(\theta_t)
\ge J^{\pi_{t+1}^{act}}(\theta_{t+1})-J^*(\theta_t)
\ge m_t,
\]
因为当前实际策略合法，所以它的值不高于旧最优。沿同一被保留的参数与策略序列，
\[
J^{\pi_n^{act}}(\theta_n)-J^{\pi_0^{act}}(\theta_0)
\ge\sum_{t\in\mathrm{accepted}}m_t.
\]

拒绝时必须同时保留参数和原实际策略；若只保留参数却切换到更差策略，拒绝步不再是零增益。本步为求梯度而重新计算的 pi0 只是临时候选，未接受前不得取代现持有策略。本实现保留此前已接受点的逐输入 selected 区间与策略，核同 theta、同输入，并用于最终独立初末值差；缓存复用及重新验证都记费用。

如果只证明相对临时 pi0 的 LB−δbar1，还需加上
\(J^{\pi_0^{new}}(\theta_t)-J^{\pi_t^{act}}(\theta_t)\)；
该项没有非负保证时不可省略。扣除 δbar0 的主门正是避免这一漏洞。

望远镜还要求固定权重、固定输入集合、固定偏好、固定终端价值 / 费用定义及同一合法策略类。更换 minibatch、重定权重、改变 driver、接受后重新部署不同策略、丢弃失败输入或使用隐藏输入特权，均不能直接套用该式。若有目标漂移，必须额外显式界定漂移项。

正 margin 之和是有限已接受步骤的保证，不是全局最优、一般收敛率或永远存在可接受步的保证。保守域界、梯度误差、gap 和 Float 量化都可能使训练停止。对有上界的固定目标，只能进一步推出累计保证不能无限增长；这本身不证明收敛到全局最优。

## S9 实现、成本与实验边界

source_v1 四件核心约 470 行：external_inputs 定义输入和严格映射；batch_core 对每输入调用原求解 / 反向 / point / domain；batch_math 执行精确聚合与双 gap；run_batch 形成至多三次共享提案并保存持有策略。

一个完整尝试需要三个 old Float solve 和 reverse、三个 old point / domain，随后最多三个 new Float solve / point。每输入仍保留完整前后历史、物理概率、adjoint、终端组合、梯度区间、域界、固定见证和 optimal 值包围。没有把取得梯度、计算 L 或策略 gap 当作免费操作。

三次完整尝试最多 18 次 Float solve、9 次 reverse、18 个 point graph、9 个 domain graph、27 个 fixed point fold、18 个 optimal fold、9 个 domain fold。每种计数、原语 / interval 操作、输入变换、精确聚合、写出、wall / CPU 都按实际记录。最后 summary 写出由外层真实退出与完整窗口约束，内部时间快照明确在它之前。

原有限目标中的资源惩罚不自动包含训练器、区间验证或文件传输的墙钟费用。这些费用另列，不能擅自换算后加入原 lambda，也不能只拿逻辑动作成本宣称端到端节省。未来若需要净计算收益，必须预先定义同单位费用并在 margin 中扣除有效上界。

先执行源码审阅、冻结、runtime / publication 绑定和真实受管入口，才运行这个新批次。当前只有源码和手工证明，没有新 solver / reverse / interval 数值调用；没有新增云资源、模型 forward、RNG、FD、训练结果或接受数量可报告。

## S10 固定来源

原函数来源：[finite_ndu.py 与原始资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66f6d3b1f8a3b35c37bd25a89ba196a27d255790/research/ndu_completion_20261219/joint_tanh_parameter_step_20261222/v1/qualification/source)。finite_ndu SHA256 为 ffd10b2e3201f4377cf5b5244a902cb4cb77da24c7d18b5cb4bdc8c7f1951709；history graph 为 97c4af77b758410493eedfd316062e630941750a25523515a6632757eec22214；global bounds 为 8aeabba2065eaeee962fb42e8ea3d68aeb51f98e37daa3f2823d6c58208c0e9c。其他逐字依赖见 SOURCE_BINDINGS.json。

本稿没有重定义已完成 17 / 193 的结果范围。它提供新的明确输入适配、共享参数目标、实际位移下界和累计命题，仍是同一有限递归控制原型，尚未接入真实大模型数据训练。

## 默认输入的有限回归范围（V2）

默认 xi=1 的恒等映射由代码直接保留原七个 Float 位。资格另在首轮已必需的 default 求解 / 反向后，对照已保存旧第一 case 的 trace、policy、七梯度、反向叶与访问记录；每个 Float 使用 hex 比较。这只是同一初值 / budget3 的有限兼容检查，不重跑原 17/193，也不把默认面替代三个真实不同外部特征的共享目标。新增一次比较与一个原件，求解 / 反向预算不变。
