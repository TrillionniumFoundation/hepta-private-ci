# 联合矩 NDU 与连续时间控制：有限状态收敛及策略损失

状态：SOURCE ONLY，等待独立数学审阅。本稿给出特定联合矩 NDU profile 的连续时间解释，以及固定有限状态、固定生成元下的完整值和策略收敛证明。没有运行模型、原生核、采样或训练。H36 的原始实验及其全部门保持不变。

## 1. 本稿解决的问题

输出过程可建模为受控生产过程，状态包含任务、必要记忆和偏好、各模态进度、实际输出及剩余资源。控制改变合法生成、停止或等待行为。Merton 型联系在于对共同状态和资源作动态最优化；金融财富的自融资方程、资产收益分布和特定效用下的比例公式不能直接替代这个控制问题。

主线 NDU_FBSDE_SPEC.md 允许一般已声明的 forward preference 和 backward generator。本稿只处理下列固定参数 profile，并不把它等同于所有神经效用生成元。参数和时间均采用冻结的无量纲坐标；风险中的常数 1 对应固定方差率尺度，改变物理单位时必须同步变换 profile。

令 Delta>0、rho>lambda>=0、beta>=0、M>0，beta M<=1，并记
\[
 H_\Delta(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\quad
 g_\Delta=H_\Delta^{-1},\quad
 \kappa=\rho-\lambda,\quad C_\Delta=(1+\kappa\Delta)^{-1}.
\]
对后继继续值 Y 定义
\[
 T_\Delta^a Y=
 g_\Delta\!\left[
  \mathbb E_aY-\beta\Delta
    \left(\sqrt{1+\operatorname{Var}_a(Y)/\Delta}-1\right)
  +\Delta r^a\right].
\]
使用完整条件联合分布及相同可行域。rate、终端目标和评价标准外部固定。以下主要定理针对确定性 Markov 反馈；动作随机混合若要加入，须另明示风险的嵌套位置。

## 2. 生成元如何给出完整创新能量

先给出一个局部一致性引理。设受控 Markov 转移族 P_Delta^a 对测试函数 phi(t,x) 和 phi(t,x)^2 满足局部一致、对动作均匀的生成元展开：
\[
 P_\Delta^a\phi(t+\Delta,\cdot)(x)
 =\phi+\Delta(\partial_t+\mathcal L^a)\phi+o(\Delta),
\]
\[
 P_\Delta^a[\phi(t+\Delta,\cdot)^2](x)
 =\phi^2+\Delta(2\phi\partial_t\phi+\mathcal L^a\phi^2)+o(\Delta).
\]
将第一式平方并相减，得到
\[
 \frac{\operatorname{Var}_a(\phi(t+\Delta,X'))}{\Delta}
 \longrightarrow
 \Gamma^a\phi:=\mathcal L^a(\phi^2)-2\phi\mathcal L^a\phi\ge0.
\]
非负性由左侧方差及极限成立。这一步保留了整个联合状态，而不是各模态边际方差的任意相加。

由于 H_Delta' >=1+kappa Delta，且 H_Delta(phi)=phi+Delta(rho phi+lambda log cosh phi)，代入上式并使用逆映射的 Lipschitz 界可得
\[
 \frac{T_\Delta^a[\phi(t+\Delta,\cdot)]-\phi(t,x)}{\Delta}
 \longrightarrow
 \partial_t\phi+\mathcal L^a\phi+r^a-\rho\phi-\lambda\log\cosh\phi
 -\beta\left(\sqrt{1+\Gamma^a\phi}-1\right).
\]
证明中先由输入与 H_Delta(phi) 相差 O(Delta) 得 T_Delta^a phi-phi=O(Delta)，再将非线性漂移在 phi 处展开；没有把 g_Delta 当作恒等映射。

若控制集合有限，或余项对控制均匀，可对动作取最大值，得到相应 HJB 一致性。局部一致性本身不是一般连续状态方程的收敛定理。边界、比较原理、状态/空间近似及真实转移族仍分别需要证明。

例如，光滑扩散部分给出
\[
 \Gamma^a\phi=(\nabla\phi)^\top\sigma^a(\sigma^a)^\top\nabla\phi.
\]
有限活跃跳跃部分另加
\[
 \int[\phi(x+\xi^a(x,z))-\phi(x)]^2\,\nu^a(dz).
\]
共同冲击会同时改变多个模态，必须使用完整 sigma 或完整联合跳跃。与主线 Z Sigma=B 的约定相同，坐标变换不能省略协方差度量。

## 3. 固定有限状态连续模型

令状态集合为 {1,...,N}，每个状态 i 的合法动作集合 A_i 有限且非空。所有硬约束已进入状态与 A_i。固定时间齐次跳跃率
\[
 q_{ij}^a\ge0\quad(j\ne i),\qquad q_{ii}^a=-\sum_{j\ne i}q_{ij}^a,
 \qquad \bar q=\max_{i,a}\sum_{j\ne i}q_{ij}^a<\infty.
\]
rate 满足 -R<=r_i^a<=0，终端 G 属于 [-M,0]^N，并要求
\[
 R\le\rho M-\lambda\log\cosh M.
\]
状态可以是已有 HCSN/资源/语义系统的一个声明抽象，但本定理不证明该抽象正确，也不识别真实 q。

对 y 属于 [-M,0]^N，记
\[
 s_i^a(y)=\sum_{j\ne i}q_{ij}^a(y_j-y_i),\qquad
 \Gamma_i^a(y)=\sum_{j\ne i}q_{ij}^a(y_j-y_i)^2,
\]
\[
 F_i^a(y)=s_i^a(y)+r_i^a-\rho y_i-\lambda\log\cosh y_i
 -\beta\left(\sqrt{1+\Gamma_i^a(y)}-1\right),\qquad
 F_i(y)=\max_{a\in A_i}F_i^a(y).
\]
连续值方程为
\[
 \partial_t v_i(t)+F_i(v(t))=0,\qquad v_i(T)=G_i.
\]
给定可测的确定性 Markov 反馈 pi(t,i)，其递归值由同式把 F_i 换成 F_i^{pi(t,i)} 定义。这明确了当前证明的策略类别和价值语义。

### 命题 1：全时域解、共同不变域和精确最优反馈

该方程在任意有限 T 上有唯一解，保持 [-M,0]^N；它是上述全部可测 Markov 反馈的逐状态最优值，存在取得它的可测反馈。

证明如下。

1. 每个 F_i^a 在盒上局部 Lipschitz，有限 max 也如此。一个共同的无穷范数 Lipschitz 常数是
\[
 L=2\bar q(1+\beta M)+\rho+\lambda.
\]
因为 |s_i^a(y)-s_i^a(z)|<=2 qbar ||y-z||，|Gamma_i^a(y)-Gamma_i^a(z)|<=4 M qbar ||y-z||，sqrt(1+x) 在 x>=0 上的导数至多 1/2。

2. 采用反向时间 w(s)=v(T-s)，则 w'=F(w)。在上边界 y_i=0，有 s_i^a<=0、r_i^a<=0、风险扣减非负，故 F_i<=0。在下边界 y_i=-M，令 d_j=y_j+M 属于 [0,M]。此时 Gamma_i^a<=M s_i^a，且
\[
 \beta(\sqrt{1+\Gamma_i^a}-1)
 \le \tfrac12\beta\Gamma_i^a
 \le\tfrac12\beta M s_i^a\le\tfrac12s_i^a.
\]
所以 F_i^a>=-R+rho M-lambda log cosh M>=0。向量场在盒各面向内，解保持有界，局部唯一解延伸到任意有限时域。对可测反馈，有限个一致 Lipschitz 向量场给出同样的 Caratheodory 解和不变域。

3. 对 j!=i，
\[
 \frac{\partial F_i^a}{\partial y_j}
 =q_{ij}^a\left[1-\frac{\beta(y_j-y_i)}
                         {\sqrt{1+\Gamma_i^a(y)}}\right]\ge0.
\]
因此各向量场对其余坐标单调，max 后也保持这个性质。对任意反馈，有 F_i^{pi}(y)<=F_i(y)。相同终端条件下作反向时间比较，正部最大差的上 Dini 导数至多 L 倍该差；Gronwall 给出 J^pi<=v。

4. 在每个 (t,i) 选择 F_i^a(v(t)) 的最大动作，平局按预先固定的动作序取第一个。有限个连续函数产生可测选择 pi_*。沿 v 有 F_i^{pi_*}(v)=F_i(v)，由反馈方程的唯一性 J^{pi_*}=v。故最优值取得。这里没有声明任意神经参数空间的最优权重已取得。

## 4. 可实现的单步链与精确方差式

固定 Delta_0>0，满足 Delta_0 qbar<=1；qbar=0 时可选任意有限 Delta_0。对 0<Delta<=Delta_0，构造
\[
 P_\Delta^a(i,j)=\Delta q_{ij}^a\ (j\ne i),\qquad
 P_\Delta^a(i,i)=1-\Delta\sum_{j\ne i}q_{ij}^a.
\]
这是合法转移行。它是对同一固定生成元的一族近似，不是把任意确定性每槽动作重新命名为 I+Delta Q。

固定后继表 y，直接计算得到精确恒等式
\[
 \mathbb E_i^a y_{X'}=y_i+\Delta s_i^a(y),\qquad
 \frac{\operatorname{Var}_i^a(y_{X'})}{\Delta}
 =\Gamma_i^a(y)-\Delta[s_i^a(y)]^2\ge0.
\]
后一项的负修正不能遗漏。它同时说明仅以 Gamma 替换当前有限步长的实际方差会改变离散问题。

定义 T_Delta,i(y)=max_a T_Delta,i^a(y)，并以 V_H^Delta=G、
V_k^Delta=T_Delta(V_(k+1)^Delta) 后向求解，T=H Delta。

### 命题 2：域不变性、单调性和收缩

每个 T_Delta^a 及其有限 max 把盒映入盒，并有
\[
 \|T_\Delta y-T_\Delta z\|_\infty
 \le C_\Delta\|y-z\|_\infty.
\]
固定任意合法动作表也有相同界。

证明：矩聚合 Phi_p(y)=E_p y-beta Delta(sqrt(1+Var_p(y)/Delta)-1) 的梯度是
\[
 \partial_{y_j}\Phi_p=p_j\left[1-\frac{\beta(y_j-E_p y)}
                                      {\sqrt{1+\operatorname{Var}_p(y)/\Delta}}\right]\ge0,
 \qquad\sum_j\partial_{y_j}\Phi_p=1.
\]
线段始终在盒内，故 Phi 单调且 1-Lipschitz。常数后继 -M 和 0 的方差为零；rate 与 R 条件使两端分别满足 g_Delta(-M-Delta R)>=-M、g_Delta(0)=0。最后应用 g_Delta 的 C_Delta-Lipschitz 性和 max 不扩张性。

## 5. 显式的一阶全时域误差

以下给出可计算但未优化的常数：
\[
 B=\bar q M+R+(\rho+\lambda)M+
       \beta\left(\sqrt{1+\bar q M^2}-1\right),
 \qquad A=\tfrac12\beta\bar q^2M^2,
\]
\[
 K_1=A+(\rho+\lambda)(B+\Delta_0 A),\qquad
 K=K_1+\tfrac12LB.
\]
所有合法动作满足 |F_i^a(y)|<=B。

由精确方差式及 sqrt 导数界，
\[
 \left|\beta\Delta
 \big[\sqrt{1+\Gamma_i^a-\Delta(s_i^a)^2}
      -\sqrt{1+\Gamma_i^a}\big]\right|\le A\Delta^2.
\]
令 w=T_Delta,i^a(y)。将其定义与 H_Delta(y_i) 相减，得
\[
 H_\Delta(w)-H_\Delta(y_i)=\Delta F_i^a(y)+e,\qquad
 |e|\le A\Delta^2.
\]
逆映射界给 |w-y_i|<=Delta(B+Delta_0 A)。而 d(u)=rho u+lambda log cosh u 的 Lipschitz 常数至多 rho+lambda，因此
\[
 |T_{\Delta,i}^a(y)-y_i-\Delta F_i^a(y)|\le K_1\Delta^2.
\]
同样的式子对有限 max 和任何固定动作表成立。

连续解在一个区间内的速度至多 B，F 的 Lipschitz 常数为 L。用右端点积分近似反向方程，误差至多 LB Delta^2/2，所以
\[
 \|v(t_k)-T_\Delta(v(t_{k+1}))\|_\infty\le K\Delta^2.
\]
结合命题 2，从终端误差零后向归纳：
\[
 \|V_k^\Delta-v(t_k)\|_\infty
 \le K\Delta^2\frac{1-C_\Delta^{H-k}}{1-C_\Delta}
 \le \frac{K\Delta(1+\kappa\Delta)}{\kappa}.
\]
这给出整个固定有限状态问题的 O(Delta) 收敛率，而不只是一阶形式展开。常数 B、L、K_1、K 对状态数有限且生成元/参数固定的该问题有效；没有声称随网络规模或 qbar 增大仍均匀有界。

## 6. 已选完整策略的连续时间损失

令 pi_Delta 在每个网格区间上使用离散求解产生的状态反馈表；区间内每次状态改变后，仍按同一时段的表对当前状态选择动作。它是逐区间固定的 Markov 反馈，不是在区间中无视新状态而永久保持最初动作的另一控制规则。

对任意这类反馈，区间内对应的 F^pi 具有同一个 B、L。逐区间积分和离散固定策略备份重复第 5 节，得连续反馈值与其离散完整值之间相同的误差上界 E_Delta。

若离散完整策略在初态满足
\[
 0\le V_0^\Delta-J_0^{\Delta,\pi_\Delta}\le\gamma,
\]
则
\[
 0\le v_0-J_0^{\pi_\Delta}
 \le\min\{M,\gamma+2E_\Delta\},\qquad
 E_\Delta=K\Delta^2\frac{1-C_\Delta^H}{1-C_\Delta}.
\]
精确离散最优表取 gamma=0；数值实现必须用完整策略误差界，局部动作 gap 不可直接替代。该结论允许 pi_Delta 随 Delta 改变，因为 B、L、K 对全部合法表一致。只有初态 gamma 时，仅作初态策略损失声明。

这一项可与先前已经独立证明且满足共同问题条件的状态抽象误差、联合 law 标定误差相加；各误差的域、可行性、概率事件和成本必须一致。不同 setup 工作费用仍另算，不因时间收敛而消失。

## 7. 细化时间时的样本需求

继续值矩标定给出 L_mom(M)=M+5 beta M^2/8。若固定完整支持与阶段依赖条件成立，每个预声明条目 n 个样本，统计策略项的一项充分上界为
\[
 2L_{\rm mom}(M)\sum_{k=1}^H C_\Delta^k
 \min\left\{1,\sqrt{\frac{\log(8J/\alpha)}{2n}}\right\}.
\]
在 T=H Delta 固定时，
\[
 \Delta\sum_{k=1}^H C_\Delta^k
 =\frac{1-C_\Delta^H}{\kappa}
 \longrightarrow\frac{1-e^{-\kappa T}}{\kappa}.
\]
因此，若使用同一个全域范围 M 的这个充分界，要使该统计上界随 Delta->0 消失，足够要求
\[
 \frac{n\Delta^2}{\log(8J/\alpha)}\longrightarrow\infty.
\]
这不是样本复杂度下界，也不排除利用更窄条件范围、方差信息或额外结构获得更好界。它说明把步长减小却保持同样的小样本与同样的未标定误差，不能自动得到统计意义上的连续时间解。这里未采样，也未估计自然任务的 J、n 或 q。

## 8. Reset、初值和当前实现的对应边界

有限速率、联合跳跃形式的 reset 可作为 q 的转移，包括输出提交、资源更新及重新初始化。但确定性阈值 first-passage 的强制 reset 通常需要边界条件；局部生成元展开在边界附近不自动均匀。可选择的瞬时干预还需要相应干预算子、费用和防止无限瞬时循环的条件。不能把 HCSN expected-count readout 直接当成已观测的真实跳跃过程。

encoder 可给出初态或继续提供观测更新。将全部条件信息压进一个初值，仍须满足已审的在线可计算性与状态抽象条件。给定初值并不会同时识别 q、偏好、真实终端质量或外层参数的全局最优解。

当前 H36 实验每个服务动作确定地推进阶段；其固定 Delta=1 并不是本稿要求的、保持 q 固定的 I+Delta Q 时间细化族。因此本稿不把已跑 H36 的误差门改称连续时间误差门。后续可单独冻结有限状态速率模型与时间网格，分别检验此处的概率、方差、收缩和完整策略损失。

主线按运行冻结 selected parameters，训练或编辑作用于候选副本。本稿保持这一语义。联合学习 encoder、HCSN、decoder、联合 law 及固定外部目标的估计器，仍需实际梯度、真实数据、独立质量和完整执行成本；有限控制方程的最优反馈不是这些非凸参数的全局最优证明。

## 9. 独立审阅和文献

审阅应逐项检查：两阶生成元展开的时间项抵消、精确有限步长方差负修正、盒不变域两端方向、非对角单调性、可测最优反馈、K_1 和 K 的常数、逐区间反馈的固定策略误差，以及统计界的 Delta 缩放。原始实际结果和新理论不相互替代。

- Merton, R. C. (1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory 3, 373–413. DOI: https://doi.org/10.1016/0022-0531(71)90038-X 。原文：https://www.sfu.ca/~kkasa/Merton_71.pdf 。此处仅引用动态控制框架来源。
- Barles, G. and Souganidis, P. E. (1991), Convergence of Approximation Schemes for Fully Nonlinear Second Order Equations, Asymptotic Analysis 4, 271–283. DOI: https://doi.org/10.3233/ASY-1991-4305 。原文：https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf 。一般连续状态的收敛另需其相应条件；本稿有限状态 ODE 误差在上文直接证明。
- 项目 NDU_FBSDE_SPEC.md 固定读取于 c39d5c4022d39977373ea16ccf35cc6c37a7f375，Git blob be04f02fbc5e509ef0076bce890f1584e7bd6d5d。一般 generator、条件信息和参数采用边界按其原定义保留。
- 已发布 ndu_kernel_error_v1 及经独审的 continuation_moment_calibration 源稿提供单调性、分布误差与矩标定的具体前提。这里未声明新的经验校准或 foundation-model 质量结果。
