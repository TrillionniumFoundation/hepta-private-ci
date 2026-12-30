# 从 encoder/cell 状态到有限跳跃 NDU：精确合并与近似误差 V2

状态：SOURCE_ONLY 自包含推导，接续有限状态跳跃 NDU V2。本文没有识别实际 HCSN 的转移率，也没有运行模型、拟合、求根或 ODE。目标是给出“压缩状态何时足够、压缩误差如何影响值和有限网格策略”的可核条件。

## 1. 统一定义

细状态集合I有限，分区为非空B_1,...,B_C，映射φ(i)=c当且仅当i∈B_c。令(Pv)_i=v_{φ(i)}。每个同类细状态共享同一有限非空动作标签集合A_c；这要求标签、真实可行性和执行语义匹配，不只是名称相同。

细模型给q^a_{ij}≥0(j≠i)、q^a_{ii}=0、r_i^a∈[-R,0]。粗模型给\bar q^a_{cd}≥0(d≠c)、\bar q^a_{cc}=0、\bar r_c^a∈[-R,0]。共同参数满足
\[
M>0,\quad\beta\ge0,\quad \rho>\lambda\ge0,\quad
\kappa=\rho-\lambda,\quad \beta M\le1,\quad
R\le \rho M-\lambda\log\cosh M.
\]
两模型均无额外未建模随机跳费；若有跳费，必须重建净跳幅的均值与平方项，不能只把费用均值加入r。

对细模型定义
\[
b_i^a(u)=\sum_jq^a_{ij}(u_j-u_i),\qquad
\Gamma_i^a(u)=\sum_jq^a_{ij}(u_j-u_i)^2,
\]
\[
H_i^a(u)=b_i^a(u)+r_i^a
-\beta[\sqrt{1+\Gamma_i^a(u)}-1]
-\rho u_i-\lambda\log\cosh u_i,\qquad
H_i(u)=\max_{a\in A_{\phi(i)}}H_i^a(u).
\]
粗算子\bar H以相同公式定义。值盒分别为K=[-M,0]^I、\bar K=[-M,0]^C。本文所有终值明确要求g∈K、\bar g∈\bar K；近似终值也须分别位于各自闭盒内，不能将盒外终值纳入以下收缩与策略误差结论。有限状态V2给出盒不变、唯一ODE流及sup范数e^{-\kappa t}收缩；下文另展示所用收缩推理。

定义跨类聚合率
\[
Q^a_{id}=\sum_{j\in B_d}q^a_{ij},\qquad d\ne\phi(i).
\]
类内跳跃对Pv的b与Γ均为零，但它们若带费用、消耗预算或改变未来可行动作，这些作用必须已经进入细模型和分区条件，不能因为数值跳幅为零就删除真实执行成本。

## 2. 精确闭合的必要充分条件

**命题1（逐动作闭合）。** 对每个c、i∈B_c和a∈A_c，以下两项等价：

1. 对所有v∈\bar K，有H_i^a(Pv)=\bar H_c^a(v)。
2. r_i^a=\bar r_c^a，且对所有d≠c，有Q^a_{id}=\bar q^a_{cd}。

充分性：对Pv按目标类求和，
\[
b_i^a(Pv)=\sum_{d\ne c}Q^a_{id}(v_d-v_c),\quad
\Gamma_i^a(Pv)=\sum_{d\ne c}Q^a_{id}(v_d-v_c)^2.
\]
两式、r及共同局部项完全相同，故算子相同。

必要性：先取常量v=z1，z∈(-M,0)。b=Γ=0，共同局部项抵消，得到r_i^a=\bar r_c^a。再对任意d≠c取v=z1+t e_d，t在0附近双侧足够小；c坐标不动。漂移对t的导数是Q^a_{id}，而Γ=O(t²)，故sqrt(1+Γ)-1对t在0的导数为0。粗模型同理，逐动作恒等式求导给Q^a_{id}=\bar q^a_{cd}。

此必要性针对逐动作闭合，不声称它是取最大后的控制算子恒等的必要条件；被支配的冗余动作可能使后者掩盖逐动作差异。

当条件成立，逐类最大得到
\[
H(Pv)=P\bar H(v).
\]
若细终值g=P\bar g，则由ODE唯一性，
\[
u(t)=P\bar u(t),\qquad
u'=H(u),\ \bar u'=\bar H(\bar u),\ u(0)=g. \tag{1}
\]
这是模型内的精确值闭合。它不由encoder维数、cell编号或同一摘要自动成立。

## 3. 同一有限时间网格上的精确动态规划

令Q为两模型所有总离开率的共同上界；δ>0且δ≤1，Q>0时还要求δQ≤1。细概率核取p_{ij}=δq_{ij}(j≠i)、p_{ii}=1-δΣ_{j≠i}q_{ij}，粗核同构。它们是Euler核，不是有限时间精确CTMC转移矩阵。

定义
\[
h_\delta(w)=w+\delta(\rho w+\lambda\log\cosh w),\quad
T_\delta^a(v)_i=h_\delta^{-1}\!\left(
 \mathbb E_i^a[v]-\beta\delta
 [\sqrt{1+\operatorname{Var}_i^a(v)/\delta}-1]+\delta r_i^a\right),
\quad T_\delta v=\max_a T_\delta^a v.
\]
共同闭盒和βM≤1给每个动作及最大算子的单调性与
\[
\alpha=(1+\kappa\delta)^{-1}
\]
sup范数收缩。

精确聚合率条件使细核送到每个目标类的总概率恰为粗核概率；因此对Pv的均值、方差、运行项和隐式逆完全一致：
\[
T_\delta(Pv)=P\bar T_\delta(v). \tag{2}
\]
注意类内跳跃概率与留在原细状态的概率相加，得到粗类的自环概率；不能只删类内项而不调整自环。

由归纳，N步细/粗值满足V_N=P\bar V_N。每个剩余层n、每个粗状态c选择一个实际达到粗最大值的动作a_{n,c}，并提升为细状态策略a_{n,φ(i)}。逐层备份即达到细模型最优值。动作集合有限，固定字典序可解并列。此策略取得结论是已定义有限网格递归目标的结果，不替代一般部分观测或连续物理HCSN的策略取得证明。

## 4. 聚合率误差对连续值的影响

假设对全部c、i∈B_c和a∈A_c，存在事先有效的一致界
\[
|r_i^a-\bar r_c^a|\le\varepsilon_r,\qquad
\sum_{d\ne c}|Q^a_{id}-\bar q^a_{cd}|\le\varepsilon_q.
\]
两模型分别满足第一节域条件。对任意v∈\bar K，
\[
|b_i^a(Pv)-\bar b_c^a(v)|\le M\varepsilon_q,\qquad
|\Gamma_i^a(Pv)-\bar\Gamma_c^a(v)|\le M^2\varepsilon_q.
\]
因x↦sqrt(1+x)在[0,∞)上的导数不超过1/2，
\[
\|H(Pv)-P\bar H(v)\|_\infty\le
\varepsilon_H:=\varepsilon_r+(M+\beta M^2/2)\varepsilon_q. \tag{3}
\]
有限最大值的差不超过逐动作差的最大值，因此没有动作数量因子。

设\varepsilon_g=\|g-P\bar g\|∞。则细/粗ODE值满足
\[
\|u(t)-P\bar u(t)\|_\infty
\le e^{-\kappa t}\varepsilon_g+
\frac{\varepsilon_H}{\kappa}(1-e^{-\kappa t}). \tag{4}
\]

证明：每个固定动作分支的非对角偏导为
\[
q_{ij}^a\left[1-
\frac{\beta(u_j-u_i)}{\sqrt{1+\Gamma_i^a(u)}}\right]\ge0
\]
（βM≤1）；其Jacobian行和为-\rho-\lambda tanh u_i≤-\kappa。沿两个盒内状态的线段积分。在正最大误差坐标选细算子的最大动作，在负最大误差坐标反向选比较算子的最大动作，利用非对角非负和行和界，得到上Dini导数
\[
D^+\|u-P\bar u\|_\infty
\le-\kappa\|u-P\bar u\|_\infty+\varepsilon_H.
\]
误差为零的时刻用同一上导数界。积分这个标量不等式即得(4)。只需线段位于盒内，不把盒外单调性偷偷用于证明。

(4)是已给生成元模型之间的稳定性结论。实际HCSN若尚未具有已识别有限q，不能从少量轨迹一致、相同输出或相同cell标签声称\varepsilon_q=0。

## 5. 有限网格上的误差与实际策略取得

仍用共同δ及离开率上界Q。对于提升后的v，令b、Γ为细模型量，\bar b、\barΓ为粗模型量。真实Euler概率给出恒等式
\[
\operatorname{Var}/\delta=\Gamma-\delta b^2.
\]
又有|b|,|\bar b|≤QM，因此
\[
|\operatorname{Var}/\delta-\overline{\operatorname{Var}}/\delta|
\le M^2\varepsilon_q(1+2Q\delta).
\]
从均值差δ(b-\bar b)、运行项差及逆映射的α收缩，得到
\[
\|T_\delta(Pv)-P\bar T_\delta(v)\|_\infty
\le\alpha\delta\,\varepsilon_{H,\delta},\qquad
\varepsilon_{H,\delta}=
\varepsilon_r+\left[M+\frac{\beta M^2}{2}(1+2Q\delta)\right]\varepsilon_q. \tag{5}
\]
相同界对任一匹配的固定动作也成立。

**命题2（有限网格值与策略误差）。** 令V_N=T_\delta^Ng、\bar V_N=\bar T_\delta^N\bar g，定义
\[
E_N=\alpha^N\varepsilon_g+
\frac{\varepsilon_{H,\delta}}{\kappa}(1-\alpha^N).
\]
则
\[
\|V_N-P\bar V_N\|_\infty\le E_N. \tag{6}
\]
取第三节的粗模型最优时间/状态策略并提升到细模型，记其真实细模型值为W_N，则
\[
\|W_N-P\bar V_N\|_\infty\le E_N,\qquad
0\le (V_N)_i-(W_N)_i\le2E_N\quad(i\in I). \tag{7}
\]

证明：由(5)与细T_\delta的α收缩，e_{n+1}≤αe_n+αδ\varepsilon_{H,\delta}。几何求和及αδ/(1-α)=1/κ给(6)。对提升策略，在每个n使用粗实际最大动作a_{n,c}；粗该动作的备份恰为\bar V_n，固定动作同样有α收缩与(5)，故W_n满足同一误差递推。细模型完整DP通过单调性支配任何该可行策略，所以V_N≥W_N。两侧与P\bar V_N的距离各≤E_N，三角不等式给(7)。

策略在有限层和有限状态集合中明确取得，使用共同合法动作标签。此处没有给任意中间信息结构或连续动作空间的策略取得结论；(7)按每个细初始状态逐坐标成立，也不能直接充当未知初始belief下的最优部分观测策略证明。

当εr=εq=εg=0时，(6)–(7)回到精确值与策略等价。δ→0时(5)的常数趋向(3)，α^N在固定Nδ=t下趋向e^{−κt}。原有限状态V2的离散化误差可以另按三角不等式合并；数值舍入与求解残差还需要单独有效界，不能从本稿公式或Decimal位数自动获得。

## 6. 对 encoder、hepta cell 和HCSN的实现要求

候选状态必须从完整受控状态定义，而非只从初始输入类别定义。若后续动力学还依赖持久context、HCSN内部量、进度、预算、未确认输出、模型/价格版本，则这些变量须进入细状态和相应粗表示。模型更新后若q、r、动作或分区改变，必须重新验证，不能沿用旧身份下的结论。

“七类分化细胞”是系统的模块分类；这里的分区类是受控动力学等价类。两者数量没有自动等式。不同类型、同一类型的不同预算状态，都可能因动作集合或聚合率不同而不能合并。

实施所需证据分为：匹配的动作合同；各类终值界；跨类率与运行项的有效一致界；部署域的资源及失败状态；真实数值误差。仅用训练误差、平均跳数或经验聚类紧密度不能替代全域εq/εr。若只能在有限受测子域证明，必须明确该子域，不将未观察状态误差设为0。

原有限状态资格108例验证固定给定生成元的实现，不提供真实HCSN率标定。当前conditioned CellLaw经验样本、encoder E+C存储与所有owner事务也各自解决不同问题；本稿给出它们接成共同受控模型时必须满足的数学条件。

## 7. 依据与当前交付状态

数学依据为既有有限状态跳跃NDU V2，17769B，SHA256 c7e4a7ba7e073af1f0f460e1cf3eafcf9d24cbb051e4a8e89928181193c0416e。本稿所有合并、误差和策略公式均在文内推导，不借用编码器或金融模型名称代替证明。

没有新数据、新模型训练、数值资格或生产代码；本文的精确/近似模型条件尚需实际识别和验证。真实HCSN充分状态、一般四模态语义任务、独立条件标定及完整成本最优性继续分别留在对应工作项中。
