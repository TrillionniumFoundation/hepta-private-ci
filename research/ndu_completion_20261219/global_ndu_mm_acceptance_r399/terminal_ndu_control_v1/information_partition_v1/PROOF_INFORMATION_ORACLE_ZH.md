# 信息集约束枚举 oracle 与 contact 接合证明

状态：SOURCE_ONLY。这里证明新声明问题/接口；没有执行新oracle、资格、contact或模型。
既有 J 对完整策略law混合的纯化使用 OUTPUT_PORTFOLIO_SEMANTICS_V2_ZH.md 命题1，不重复主张为新定理。

## 1. 有限对象

T是原admit已接纳的展开树；每个Branch h有有限非空唯一动作标签集合A(h)。
信息映射I把Branch分成有限类。新准入要求同类动作标签集合完全相等，记A(I)。
不同节点动作数组的顺序不重要；标签到各节点原索引的双向对应由唯一名字确定。

每条root到节点路径记录过去的(I,a)序列。
新准入拒绝一条路径上重复出现同一I，并要求同类节点的过去序列相同。
这是所声明单控制者信息结构的perfect recall条件；真实观察语义仍是生产者的前件，而非此检查的推论。

定义
\[
\Pi_I=\prod_{I} A(I).
\]
每个d给每个信息集选一个动作，所有成员使用该标签。
未到达的信息集也有动作；重复诱导同一law的计划不删除或给新权重。

完整策略数P=∏_I|A(I)|。
代码先完整算P并与显式cap比较；只有P可接纳才构造可用oracle。
无Branch的终端树对应空积1和一个空计划。

## 2. 标签映射与枚举的完备性

任一合法的纯信息策略都给每个I指定一个共同动作，唯一对应枚举中的一份标签元组。
反之每份枚举元组在所有成员节点都能找到唯一原action索引，因为标签集合已相等且原admit禁止重复名字。
因此枚举既不漏合法纯策略，也不引入同组节点选择不同标签的非法计划。

排序只确定枚举顺序和平局处理，不改变策略集合。
7节点隐藏用例刻意反转第二决策节点的action数组：
同一标签a对应两个不同索引；若误用索引一致性，反而会在隐藏状态上作出不合法的不同动作。
新候选按标签映射，固定资格把全部assignment、choices和原子逐项比较。

原机会边全部正、精确归一，树有限且向前。
选定完整choices后，原induced_law的质量传播正好得到该策略的全部终端概率；不存在被模型遗漏的循环或半动作。
复用其精确mass=1、μ、q、v=q−μ²计算，不另造第二个收益核。

## 3. 三矩 oracle 的精确性

moment("mean_min")逐策略取μ的最小值；
moment("mean_max")逐策略取μ的最大值；
moment("second_max")逐策略取q=E[Y²]的最大值。

完整枚举后比较的是同一个Π_I；平局任选一个计划不影响极值。
每个已返回查询因此分别等于
\[
\mu_-=\min_{\pi\in\Pi_I}E Y^\pi,\quad
\mu_+=\max_{\pi\in\Pi_I}E Y^\pi,\quad
q_+=\max_{\pi\in\Pi_I}E (Y^\pi)^2.
\]

预算或算术拒绝时没有返回该精确oracle值。
已完成前缀中的best不能冒充完整最大值，更不能用部分最小值拼完整contact域。
代码在全部P份策略返回后才附returned_result；后继失败保留先前完整查询和当前原始前缀。

## 4. 中心 oracle 的精确性

固定η和λ，λ>0，使用原terminal_utility
\[
u(y)=y-\frac{\beta}{2\lambda}(y-\eta)^2
\]
并加相同常数
\[
c_\lambda=\beta\delta\{1-(\lambda+\lambda^{-1})/2\}.
\]
每份完整law给G=E[u(Y)]+cλ；枚举取最大，故
\[
M_I(\eta,\lambda)=\max_{\pi\in\Pi_I}G(\pi;\eta,\lambda).
\]

实现复用原terminal_utility，不调用逐节点bellman。
因为同一I的选择可耦合互斥的子树，普通逐节点max不能作为这个oracle。
新返回只有完整根目标、共同assignment、choices和law；没有制造独立子树的node_values数组。

此中心域沿用有界实现：η在共同[L,U]内，λ∈[1,64]。
这足以覆盖使用相同支持/接触域的contact中心，不宣称任意辅助域都已接纳。

## 5. 完整随机信息策略的范围

对每个信息集给行为概率p_I(a)。因为同一I沿任何终端路径最多出现一次，
可预选完整计划d并赋概率w_d=∏_I p_I(d(I))。
一条终端路径上未访问的信息集求和为1；访问的信息集留下沿路的p_I(a)。
因此行为策略的终端law等于这些合法纯策略law的混合。

带相关私有种子的随机策略，仍须满足固定种子后产生Π_I中的一个合法计划；真实可见信息、参数/预算和机会核必须相同。
perfect recall核查保证声明历史没有遗忘自己的信息集/动作；它不验证物理随机源或未声明内部记忆。

在该条件下，引用既有纯化命题得
\[
\sup_{\Pi_{I,\mathrm{rand}}}J=\max_{\Pi_I}J.
\]
平均预算跨策略约束、共享NN参数不能实现完整枚举计划、额外隐藏信息或种子相关未来噪声，均不由本接口解决。

## 6. Contact 三矩域可直接使用这些值

令Iμ=[μ_-,μ_+]，a=min_{m∈Iμ}m²，m_c是支持中点在Iμ上的截取。
同一Π_I上的每份law满足
\[
v\le\min\{(U-L)^2/4,\ (m_c-L)(U-m_c),\ q_+-a\}.
\]
证明仍分别来自共同支持、逐点(Y−L)(U−Y)≥0和q−μ²。
这三项不要求不同矩极值由同一策略取得。
若准入了第5节随机策略，三个线性极值在law混合后不变，上式同样成立。

所以旧contact_domain所需的三份{name: {"value": Fraction}}可由三个新moment返回值提供。
不可把旧 fully-observed 的更宽Π_tree矩与新Π_I中心混作“同一Π”的最优性证明；即使某些较宽界偶然安全，也须另写清范围。

## 7. 每格上界与枚举 incumbent

对任一同类策略，既有接触恒等式为
\[
J(\pi)-G(\pi;\eta_c,\lambda_c)
=\frac{\beta}{2\lambda_c}\{(\mu_\pi-\eta_c)^2+
\delta(s_\pi-\lambda_c)^2\},\quad
s_\pi=\sqrt{1+v_\pi/\delta}.
\]
若接触点在半宽h,k的cell内，
\[
J(\pi)\le M_I(\eta_c,\lambda_c)
+\frac{\beta}{2\lambda_c}(h^2+\delta k^2).
\]
因此新M_I可替换精确中心oracle，数学cell上界与完整cover论证不变。
返回的完整信息集计划是合法incumbent；原objective_band可在同一个Arithmetic上求其J区间。

这里仍只有conditional cell upper；枚举选中计划的接触点可以在别格。
父cover必须保留到两个孩子都完成。新oracle工作失败不能被视为没有更好策略或作为退休父的依据。

实际旧evaluate_cell硬编码调用bellman，本包没有修改或猴子补丁它。
将来新增contact消费者应调用新moment/center，接完整law和M，同时沿用原恒等式/根区间/cover事务；不能伪造一个旧bellman的node_values返回形状。
同一次新contact必须复用同一个InformationOracle及其Arithmetic/工作预算，不允许为每个中心重置上限。

## 8. 有界性及实际边界

P最多256，oracle调用最多16，总策略求值最多1024；原树至多32节点、原Fraction256bit和受检算术250000门保持。
每次完整查询的策略工作量先预检，之后仍受算术硬门控制；最坏增长仍是信息集数量的指数，绝非大POMDP的高效通用算法。

新资格仅有必要的隐藏/可辨认对照、动作/记忆/重复访问/策略数拒绝，以及完成前缀后的总工作拒绝。
它不执行旧七案例，不调用旧solver、Bellman或任何平方根。
源码预期的26份策略、26份独立矩和8份独立G比较都尚未执行。

对于真实producer，必须另外提供观测等价关系、动作完备性/可行性、条件机会核、同单位完整净终值及费用来源。
本代码只验证这些声明之间的结构与有限枚举关系；全部physical_*与action_completeness接纳标记保持False。
