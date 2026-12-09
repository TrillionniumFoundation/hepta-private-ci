# 递归 NDU 改善与完整输出风险约束的联合顺序接纳

本稿把已经提出的一组冻结参数更新，变为可以被接受或保留旧模型的统计决定。它不产生候选更新、不证明非凸全局最优、不自动投递神经任务。所有实际计数仍为0个神经路径、0次optimizer更新。

## 1. 全局目标必须先定清楚

固定一个公共输入律 ν，固定完整 joint target law `Q_x`、native joint kernel k、资源/转移/停止语义、偏好 profile。每个模型 θ 在输入 x 下的人口递归 inverse utility 为 `W_θ(x)`。本 gate 的全局目标明确是

\[
\mathcal W(\theta)=E_{X\sim\nu}W_\theta(X),\qquad
\mathcal U(\theta)=1/\mathcal W(\theta).
\]

它可以写成输入揭示前的一个 identity harmonic 层，即 `income=0,beta=1`，揭示 X 后接原递归过程。它不是 `E_X[1/W_θ(X)]`；改善前者不能未经证明改称改善后者。ν 也可以退化为单个固定输入。

完整输出风险是

\[
\mathcal R(\theta)=E_{X\sim\nu}\operatorname{MMD}_k^2(P_{\theta,x},Q_x).
\]

这是 conditional joint-output risk 的 ν 平均，不是把不同输入的输出先混合后再比较的 marginal-output risk。所有输入、目标、kernel、NDU和risk objective以及RR profile的身份都写入同一family与每个proposal。

对 incumbent θ₀ 和 candidate θ₁，目标是同时认证

\[
\mathcal W(\theta_1)-\mathcal W(\theta_0)<-\tau,
\qquad \mathcal R(\theta_1)<\rho,
\]

其中 τ≥0、ρ>0在qualification之前冻结。τ 是 inverse utility 的改善要求；倒数关系给出相应 global utility 改善，但不是每个 x 都改善的声明。

## 2. 一个独立 block 内实际需要什么

候选及其提出历史先冻结。之后才抽一个新 `X_i~ν`，对旧、新模型各生成4个独立完整 L4 positive-RR roots。条件于同一公共输入，每个模型自己的4个root相互独立；两个模型对应root之间允许共同随机数耦合，只要各自边际正确。不同block使用新独立输入和创新。

每个root都保留完整实际输出、完整状态、注册shape、shape内全部创新与原native核向外值区间。固定child-0链的首个完整路径具有原生成计划的路径law，因此新模型4个roots的4个首叶可用于原四粒子proper risk。它们不需要额外神经路径。不能从同root的4个共享前缀叶子替代这4个独立路径。

本实现的current profile为三次shared后STOP、`c=1/16,beta=1,g∈[1/2,1],L=4`。其每个root值 T 满足

\[
8/19\le T\le16/19,\quad
E[T\mid x]=J^4_\theta(x),\quad
0\le W_\theta(x)-J^4_\theta(x)\le B,
\]

\[
B=14889869210549701/345873152871063405088200.
\]

block值差为

\[
D_i=\frac14\sum_{r=1}^4T_{i,r}^{new}-\frac14\sum_{r=1}^4T_{i,r}^{old}
\in[-8/19,8/19].
\]

设 `d=E[D_i]`。利用两个cap误差的单侧性，

\[
\Delta\mathcal W=d+b_{new}-b_{old}\le d+B_{new},\qquad 0\le b_j\le B_j.
\]

所以只需拒绝保守null

\[
H_N:\ E[D_i]+B_{new}+\tau\ge0.
\]

只给candidate端加B足够；不是把两个B盲目相加，也不能省掉B把capped目标改善冒充人口改善。本版旧新同profile，`B_new=B`。未来不同profile需重新给样本范围和bias绑定。

## 3. 四粒子绝对风险中 QQ 不能消失

对新模型4条条件独立完整路径 `Y_1,…,Y_4`，令

\[
q(y)=E_{T\sim Q_x}k(y,T),\qquad q_Q(x)=E_{T,T'\sim Q_x}k(T,T').
\]

使用全目标律，而非guard附带的少数target draw：

\[
\widehat R_i=\frac16\sum_{a<b}k(Y_a,Y_b)
-\frac12\sum_{a=1}^{4}q(Y_a)+q_Q(x).
\]

条件独立给出 `E[hatR_i|x]=MMD²(P_new,x,Q_x)`，因此 `E hatR_i=mathcal R(new)`。QQ只在比较同目标的两模型risk差时抵消；这里是绝对cap，必须保留。

### 3.1 完整 Hilbert 展开及严格样本范围

注册native核满足PSD、`0≤k≤1`、`k(y,y)=1`。令 feature map 为 φ，`barφ=(1/n)Σφ(Y_a)`、`dbar=(1/n)Σ||φ(Y_a)||²`、`μ_Q=E_Qφ(T)`。一般n的非对角PP项为

\[
U_{PP}=\frac{n\|\bar\phi\|^2-\bar d}{n-1}.
\]

加上PQ和QQ后，

\[
\widehat R_n
=\|\bar\phi-\mu_Q\|^2
-\frac{\bar d-\|\bar\phi\|^2}{n-1}.
\]

非负off-diagonal kernel给出

\[
\|\bar\phi\|^2=\frac{\bar d}{n}+\frac2{n^2}\sum_{a<b}k(Y_a,Y_b)
\ge\bar d/n.
\]

又因 `dbar≤1`，所以

\[
\frac{\bar d-\|\bar\phi\|^2}{n-1}\le\frac{\bar d}{n}\le\frac1n,
\qquad \widehat R_n\ge-1/n.
\]

上界无需Hilbert几何：`U_PP≤1`、`PQ≥0`，故 `hatR_n≤1+q_Q(x)`。n=4得到

\[
-1/4\le\widehat R_i\le1+q_Q(x)\le2.
\]

总体MMD²非负，不代表其无偏U-statistic逐样本非负。

下界可达到：四个互相正交的unit atoms，四个students各出现一次，Q为它们的均匀分布。PP=0，PQ=1/4，QQ=1/4，故 `hatR=-1/4`。上界2也可达到：Q集中在atom0，四个students均为与其正交的atom1，PP=1、PQ=0、QQ=1。省略QQ会把2写成1，甚至在ρ=3/2时把不合格模型判为合格。随附组件逐Fraction验证这些例子。

如果只知道 `0≤k≤1` 而没有PSD与对角契约，可使用较弱范围 `[q_Q-2,q_Q+1]`；不得未经证明用−1/4。当前实现依赖冻结的native PSD核身份，区间算术本身不会证明一个任意callback是PSD。

### 3.2 向外数值计算

所有kernel调用返回包含真实native核的有理区间。PP正系数、PQ负系数、QQ正系数按正确方向传播。QQ是完整有限Q的双重积分，包括对角。最后可与解析样本包络相交。未来若缓存QQ，必须绑定public input、完整Q及kernel身份。

设注册的统一界 `barq≥sup_x q_Q(x)`，默认可取1。下注上界必须用在当前block抽样前就成立的barq；不能看到当前X后把自己的bet按`q_Q(X)`随意改变，并沿用global mean null。

## 4. 两个非负顺序检验过程

定义两类增量

\[
Z_{N,i}=D_i+B+\tau,\quad u_N=8/19+B+\tau;
\qquad Z_{R,i}=\widehat R_i-\rho,\quad u_R=1+\bar q-\rho>0.
\]

它们分别有确定上界u，且各自null下条件均值非负。固定候选后，fresh IID blocks保证

\[
E[Z_{j,i}\mid\mathcal F_{i-1}]\ge0\quad\text{在}H_j\text{下}.
\]

更一般只需要这项条件均值性质；v1使用可检查且明确的fresh IID调用合同。固定或基于过去可预测的 `0≤λ_{j,i}≤1/u_j` 给出

\[
M_{j,n}=\prod_{i=1}^n(1-\lambda_{j,i}Z_{j,i}).
\]

每个factor非负，且null下条件期望≤1，所以M是从1出发的非负超鞅。Ville不等式给出

\[
P_{H_j}(\sup_nM_{j,n}\ge1/\alpha_j)\le\alpha_j.
\]

因此可在每个完成block后查看，不再给每个look分alpha。一个检验先越界后可停止其资本；等待另一个检验，不必把已越界资本继续乘到可能回落。

v1固定13个bet fraction `1,1/2,…,1/4096`，各权重1/13，两个null分别除以自己的u。正加权平均仍是从1出发的非负超鞅。允许其他预注册有限正权mixture；不允许观察数据后挑资本最大的一个当作合法mixture。有限bet表与有限工作预算不保证每个真实好candidate最终都能通过。

### 4.1 有向舍入不产生假接纳

实际只知道 `Z_i≤Z_i^upper`。λ≥0使 `1-λZ_i^upper≤1-λZ_i`；解析上界确保前者也非负。若当前资本下界为C/S，更新整数

\[
C' = \left\lfloor C(1-\lambda Z_i^{upper})\right\rfloor,
\quad S=2^{64}.
\]

归纳可得存储资本逐路径不超过理想检验资本。mixture用确切有理权重求和；越界的下界必然意味着理想过程越界。因此区间误差与向下舍入只会降低power，不会增加false acceptance。向上舍入资本不具备此保证。

## 5. 同时通过、未来候选支出与保留旧模型

第j个候选预算为δ_j，拆成 `α_N,j+α_R,j=δ_j`，均为正。若任一科学条件不成立，则至少一个对应null为真。联合接纳要求两者都曾在本冻结候选上越界，因此

\[
P(\text{错误接纳候选j}\mid\text{提出前全部历史})
\le\alpha_{N,j}+\alpha_{R,j}=\delta_j.
\]

这是保守的组合方式，不要求同block中的两个统计量独立；risk可以使用该block新RR树的指定首叶。之所以仍要独立root，是为了各统计量自己的无偏合同。

固定最多K个候选时 `δ_j=δ/K`；无限序列时可用 `δ_j=δ/[j(j+1)]`。只要候选在其fresh evaluation之前冻结，即使proposer使用过去所有允许历史，条件概率界加总仍给出

\[
P(\text{任意一个不满足两条件的候选被接纳})\le\sum_j\delta_j\le\delta.
\]

候选slot一次性占用，失败、预算耗尽、资本归零都不退款。family同时绑定输入律、Q、kernel、两个objective及RR profile；不能在同一family悄悄换目标继续消费已有结论。host还需维护持久账本与跨进程序列化，文件哈希不是这些事实的密码学证明。

只有NDU越界、只有risk越界、资源不足或任何callback失败，都保留incumbent，不叫“候选已被证明坏”。本gate返回immutable模型选择而不改参数。最终应用还必须原子核对current incumbent与全部科学身份；若其间已有其他更新或目标变化，此决定stale，不能应用。

若想保证整个保留序列始终满足risk cap，初始incumbent也必须已有合法可行性证书。否则“不更新”只是保留一个风险仍未知甚至不合格的旧模型，不能改称始终安全。

## 6. 真实确定性baseline与随机祖先的区别

若一个注册baseline确实总输出同一合法完整Y₀，则其条件人口risk为

\[
R_{\delta_{Y_0}}(x)=k(Y_0,Y_0)-2\sum_tq_tk(Y_0,T_t)+\sum_{t,t'}q_tq_{t'}k(T_t,T_{t'}).
\]

已知完整有限原子输出law也可直接双重积分。`deterministic_baseline_risk` 和 `known_finite_law_risk` 返回这些真正人口风险的向外区间，可以与ρ比较并跨已知有限输入律积分。必须知道的是原生成law本身，不是把一次有限输出样本的经验频率当作未知神经law。

组件中的identity kernel、正交atom是解析资格例，不声称真实native Gaussian核能在有限媒体上精确取零。真实调用使用已封 `parent_native_kernel` 接口读完整交付媒体，并保留其数值区间。

## 7. 严格的失败与信息边界

source、全部模型状态含actor、population、target、kernel、NDU/risk objective和cap profile在freeze中绑定。独立的generation-contract hash还绑定encoder/core/decoder/emission源码、数值执行profile、actor信息与支持、STOP/预算和失败语义；参数相同但程序改变不是同一生成law。新OS entropy仅在FREEZE写入之后生成。对应旧新roots可CRN耦合，四个root streams仍互相独立；辅助shape与模型创新使用分开的stream。哈希/address唯一不能证明随机源数学IID，假设必须保留。

FIT/qualification可以评价训练过程中提出的候选。当前scope是已声明有限输入人口；新噪声不会自动成为未知配置holdout或自然输入泛化证书。DEV/正式TEST不能拿来挑更新。完整target只在真实输出交付后用于评价，不作为generation/shape/行动信息。

循环15个mask不是global IID sampler。组件给出明确反例：前7个mask风险0、后8个风险2，均匀人口risk=16/15≥ρ=1；按顺序先读7个好mask，最大bet资本升到128，在α=.01的阈值100先越界，错误接受的概率为1。正确做法是每block从冻结ν新抽X，或重新定义一个完整分层加权block并证明它的条件均值界。

数值核失败必须严格abort、保留prefix和实际失败记录，不换seed、不丢弃后继续只保留成功树。本gate假设人口law全域total且payoff有界；中止一个失败实现并不能给未定义的原law补出数学意义。要消除这一假设，需另注册数值失败吸收输出/最差payoff profile，不能在结果后偷偷添加。

外部测量guard或IO中止与生成law本身未定义应区分。若原生成law和潜在full-Q统计在数学上已定义，程序只是在某个测量事件中止，则“中止前发出错误证书”仍是该理想检验过程越界事件的子集，原无条件alpha界继续成立；不能把它改写成“条件于全部执行成功的错误率仍≤alpha”。生成核本身对正概率创新无输出则是另一问题，仍需要total-law前提或另一个明确目标。

## 8. 可执行证据及成本含义

当前纯组件包括256个完整四粒子世界；−1/4与2端点；QQ遗漏反例；有理核区间包络；NDU bounded-null和实际四粒子风险null的有限停止树全枚举；每条路径的向下资本支配；非法身份、TEST选择、重用alpha slot与stale模型拒绝；预算不足保留旧模型；循环mask反例。

每实际block需要8个RR roots，硬上界1000个完整输出与1240次core，最少8个输出/24次core。RR解析期望约9.49998输出/26.88559core，但实际成本和失败分母必须由真实adapter记录；4个首叶只是风险统计输入，不是全树实际媒体数量。

表格中的constant-path样本数只回答“如果每次观察都恰好有同一有利margin，多久越界”。例如δ=.05、32候选、两测试等分alpha，每测试α=1/1280；margin .01时单最大bet的NDU门为305块，risk门（ρ=.1,barq=1）为1363块。13bet mixture分别为414、1850块。存在方差时不保证这些成本，甚至可能在预算内完全不通过。不能把16次梯度重复包装成这种有限样本联合证书。

## 文献

超鞅/Ville方法与bounded-mean betting为既有统计理论；本稿的特定NDU bias移位、完整native QQ风险范围和身份/成本合同在上文自包含推导：

- Howard, Ramdas, McAuliffe, Sekhon, *Time-uniform Chernoff bounds via nonnegative supermartingales*, Probability Surveys 17 (2020), DOI 10.1214/18-PS321；作者稿：<https://arxiv.org/abs/1808.03204>。
- Waudby-Smith and Ramdas, *Estimating means of bounded random variables by betting*, JRSS Series B, DOI 10.1093/jrsssb/qkad009；作者稿：<https://arxiv.org/abs/2010.09686>。

这里的单侧hypothesis tests不是一般confidence interval，也不证明算法能找到满足所有条件的候选。
