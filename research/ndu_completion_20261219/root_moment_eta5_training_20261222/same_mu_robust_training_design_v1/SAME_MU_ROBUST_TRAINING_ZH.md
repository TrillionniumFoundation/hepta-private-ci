# 同一 μ 的改进、最坏 root moment 与有限预算训练

## 0. 本稿要解决什么

已闭合的外部三点不是“只被额外硬门拒绝”：它们的净回报 moment 在固定 ε 集合的每个顶点均严格增加，因而同一 μ 下的 NDU 均下降。下一方法应直接优化正确的 root moment，并把逐分布的相对改进与物理预算作为独立条件。本文给出精确内层、可训练的随机梯度接口及一个最小后继设计；不改变已冻 selected-fit、旧 mean/full-root 对照、外部 k 或任何历史判定。

本文是理论与算法设计。仅执行附带 13 个小型有理数 JS 手算核对；没有新 H、host、模型、AD、训练、exp/log、LP、候选选择或 Git ref 操作。新训练尚未实现或运行，结果字段保持 null。

## 1. 已发表反例及其精确范围

固定 ref fbb43d4cf7652bc8682e949d70b1022b5704fea7 的 [ROOT_EXACT_VERTEX_REPLAY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fbb43d4cf7652bc8682e949d70b1022b5704fea7/research/ndu_completion_20261219/usps_external_fixed_pairs_20261222/moment_decomposition_actual_v1/ROOT_EXACT_VERTEX_REPLAY.json)，6573 B，SHA256 5ff14942fd64d5aecbb3c4a14efe405aadf8cb896ee8faefc12ecf525a32c840，保存 Root 对原 1536 顶点区间的完整 BigInt 重放。本次完整读取该记录，并核三个最小 moment 增量下端严格为正；没有再次展开其原始 1536 行。

| 固定候选 | law 项的 512 顶点 | reward 项的 512 顶点 | 总 ΔM 的 512 顶点 |
|---|---|---|---|
| 7103 / k4 | 全正 | 全正 | 全正 |
| 8207 / k6 | 全正 | 全正 | 全正 |
| 9301 / k4 | 全负 | 全正 | 全正 |

对各自同一 baseline、模型 epoch、512 外部 context 和物理法则，令 ΔM_i 为顶点增量。已有下端 L_i>0 给任意凸组合 ΔM(μ)≥min_i L_i>0；M0,M1>0 时，−log(M1/M0)/5<0。9301 的 law 项有利但 reward 项压过它；对称分解不是唯一因果识别。不能由该结果说所有 NDU 训练方法无效，也不能把已分析的外部集合继续称为未看过的验证集。

下面的内层公式适用于任意固定有限集合；把训练1078项、原约束512项、外部512项混为同一 μ 会改变问题。

## 2. 固定对象与精确内层

在固定 context 集 C={1,…,n} 上，u_i=1/n，ε=1/512，v_i=(1−ε)u+εe_i，Wε=conv{v_i}。固定 η=5、原 FEE=5×10^-6：
\[
 m_i(\theta)=\sum_{\ell=1}^{320}p_\theta(\ell|i)e^{-5r_{\theta i\ell}},
 \quad r_{\theta i\ell}=g_{\theta i\ell}-\mathrm{FEE}\,c_\ell,\quad
 M_\mu(\theta)=\mu^\top m(\theta),\quad J_\mu=-\tfrac15\log M_\mu.
\tag{1}
\]
这里先指同一有限光滑训练图。实际 q+、F64 前向和认证区间是另一个明确评价层；本稿不将其导数偷换成训练 p 的导数。

先按物理 p 和 context μ 汇总 moment，最后才取 log；平均每context CE 是另一目标。对固定 μ，min M 与 max J 的最优点相同，但梯度相差 −1/(5M)，不声称 Adam 轨迹相同。随机 mean(moment) 的梯度可无偏；随机 log(mean(moment)) 的比值梯度一般不是全根 log 梯度的无偏估计。

对任意有限实向量 z，
\[
 h_\epsilon(z):=\max_{\mu\in W_\epsilon}\mu^\top z
 =(1-\epsilon)\bar z+\epsilon\max_i z_i,\qquad
 \ell_\epsilon(z)=(1-\epsilon)\bar z+\epsilon\min_i z_i.
\tag{2}
\]
证明：μ=(1−ε)u+εν；ν·z 是坐标凸组合，其最大/最小在相应单点达到。所有 argmax 顶点及它们的凸组合都是最大化者。给定完整 z，计算只需一次均值和极值扫描；取得当前完整 z 的模型费用没有因此消失。

若仅有逐行区间 [L_i,U_i]，hε(L)≤hε(z)≤hε(U)。只有 L_i≥max_{j≠i}U_j 等充分比较成立时才能认证该 i 为最大坐标。对含噪样本取最大不等于求得当前精确内层。

## 3. 两种目标不相同

定义基线 b 固定：
\[
 F(\theta)=h_\epsilon(m(\theta)),\qquad
 G(\theta;b)=h_\epsilon(m(\theta)-m(b)).
\tag{3}
\]
min F 等价于 max minμ Jμ，因为 −log 是严格递减函数。G≤0 则等价于每个同一 μ 的 moment 都不增加；G<0 等价于所有同一 μ 的 NDU 都严格改善。二者不能互换。
\[
 \ell_\epsilon(m(\theta)-m(b))
 \le F(\theta)-F(b)\le G(\theta;b).
\tag{4}
\]
右式由任意 μ 的 Mθ(μ)≤Mb(μ)+G 后取最大得到；左式同理。尤其 F 下降不推出 G≤0。

正 moment 的两点反例：m_b=(1,1/2)，m_new=(7/8,5/8)。两者均值都是3/4；ε=1/512 时 F_new−F_b=−1/4096，但 G=+1/4096。最坏绝对值改善，同时偏向第二 context 的同一 μ 变坏。零更新则 G=0，不能算严格改善。

精确的最坏同 μ CE 增益是另一数值：
\[
 \inf_{\mu\in W_\epsilon}(J_\mu(\theta)-J_\mu(b))
 =-\tfrac15\log\max_i\frac{v_i^\top m(\theta)}{v_i^\top m(b)}.
\tag{5}
\]
要求每个基线分母严格正。若 μ=Σν_iv_i，所对应比值是顶点比值的凸组合，权重为 ν_iM_b(v_i)/M_b(μ)，故最大仍在顶点。最大 ΔM 和最大比值可以落在不同顶点，不能混接。式(5)不是 inf J_new−inf J_base。

若 G≤−τ<0、M_b(μ)≤U_b、M_new(μ)>0，则同 μ 增益统一≥τ/(5U_b)，由 −log(1−a)≥a 得到。该下界需要真实区间保证，不能把随机估计的负 G 当作它的前提。

## 4. 不改变原 uniform-root 主目标的约束形式

建议的后继主问题保留训练池 P 的 uniform-root：
\[
 \min_\theta \ \bar m_P(\theta)
 \quad\text{s.t.}\quad
 v_i^\top[m_C(\theta)-m_C(b)]\le0,\ 
 v_i^\top[d^j_C(\theta)]\le0\quad(\forall i,j).
\tag{6}
\]
P 是原1078项；C 是已有固定训练约束512项，必须按真实 ID 映射并证明 C⊂P，不能仅按数组位置猜。外部512项不进入该后继训练。d^j 可分别是负 quality 的增量、pixel loss 增量和实际 MAC 增量；绝对物理预算也可写 v_i·c≤B，明确区别于相对基线约束。训练内部把 MAC 除以固定18000仅作单位缩放；真实门仍用原物理量。

式(6)与直接 min F 是两个明确命名的实验。当前建议优先式(6)，因为它保留既定 uniform-root 目标。零更新对弱相对门可行，但不满足严格最终 root 改善；可行正改进是否存在未知。若新设严格 τ>0，baseline 起点本身不再可行，不可暗称有 Slater 点。

对于预算或改善门，必须先约定是逐路径、期望还是 Wε-稳健期望。不能用 FEE 成本惩罚代替硬约束，也不能把按 exp(−5r) 重新加权后的成本称为物理期望成本。

## 5. 可实现的 primal-dual 梯度

令 j=0 表示 moment 增量，j=1,2,3 表示上述三个 hard 增量；a_i^j=v_i·d^j，λ_i^j≥0：
\[
 {\cal L}(\theta,\lambda)=\bar m_P(\theta)+
 \sum_{j=0}^3\sum_{i\in C}\lambda_i^j a_i^j(\theta).
\tag{7}
\]
基线项固定，不对它求导。令 Λ_j=Σ_iλ_i^j；对 x∈C，
\[
 b_x^j=(1-\epsilon)\Lambda_j/|C|+\epsilon\lambda_x^j.
\tag{8}
\]
于是 moment 的总梯度系数是 1/|P|+1_{x∈C}b_x^0；其他三个量的系数是 1_{x∈C}b_x^j。这给出了复用原 uniform1078 batch 的精确权重，不需要先算当前全量 max。相反，直接 min F 的 moment 权重是 (1−ε)/n+εν_x，其中 ν 在 simplex 上，是另一个显式 saddle 表述。

有限正则化条件下可用投影/镜像随机原始-对偶法；其标准凸-凹保证要求凸决策域、适当可积且无偏的随机次梯度、有限二阶矩等。[N] 当前共享神经网络与 Adam 不满足已证明的全局凸性，因此这里不宣称全局最优或有限步硬可行，也不以平均参数冒充策略随机混合。

实际实现必须限制 dual 状态以保持有限权重。例如预先选择 λ≥0、Σ_{j,i}λ_i^j≤1，步长1/512，投影到该固定集合；它是一个明确的有界试验配置，不是已证明最优超参数。有限 cap 可能放弃硬约束：min_{0≤θ≤1} max_{0≤λ≤1/2}(−θ+λθ) 在 θ=1 取得，仍违反 θ≤0。最终硬门必须独立全量核验，不能把 dual 更新完成计为通过。

## 6. 保留概率、reward 和物理成本三条依赖

固定叶成本 c_l 时，
\[
 \nabla m_x=\sum_l e^{-5r_l}
       [\nabla p_l-5p_l\nabla g_l],\qquad
 \nabla E_p[c]=\sum_l c_l\nabla p_l.
\tag{9}
\]
奖励若另有参数化成本，须额外包含其导数；当前固定成本 buffer 不需要该项。无除法式(9)不要求对零概率作 log。每个实际用到的节点 softmax 仍覆盖该节点全部合法选项；只对被采叶重归一化会变更 p。

每条路线 s 是一个 stratum。给定历史 H_t，θ_t、λ_t、样本计划及全支持 proposal π_{t,s} 先固定，之后抽取 L_{s,r}。原下界 π≥1/(8×width_s) 和五路各至少一叶保持：
\[
 \widehat m_x=\sum_s\frac1{n_s}\sum_{r=1}^{n_s}
 \frac{p_{\theta_t}(L_{s,r}|x)e^{-5r_{\theta_t,L_{s,r}}}}
 {\pi_{t,s}(L_{s,r}|x)}.
\tag{10}
\]
只 detach proposal/dual/基线；p、reward 的整个已选依赖图保留。有限和及合法导数存在时，条件期望消去 proposal 分母，得到 E[\widehat m_x|H_t]=m_x 及 E[\widehat{\nabla m_x}|H_t]=∇m_x。importance sampling 的基础是这一加权抵消，而非免费取得最优 proposal。[Z]

对任一 hard 叶量 c^j，使用同样 Σ p_l c^j_l/π 的估计。共享 encoder/prefix、同一 context 和同批多指标产生相关性；不影响期望线性，却不许可把方差直接按独立项相加。梯度可积/有限二阶矩及普通浮点实现误差仍是条件；不能称已证明 Torch 返回值等于理想实数导数。

对于 uniform P 的独立 context 样本 X_b，输入 loss 的 moment 权重为 1+|P|1_C(X_b)b^0_{X_b}，hard 权重为 |P|1_C(X_b)b^j_{X_b}。对一般历史 proposal ρ(x)>0，权重改为原目标系数/ρ(x)。这些分母必须用真实抽样分布，不是模型的物理 p 或 q+。

dual 的每个顶点可用同 batch 的无偏估计：
\[
 \widehat{\bar d_C}=\frac{|P|}{B|C|}\sum_b1_C(X_b)\widehat d_{X_b},\quad
 \widehat{d_i}=\frac{|P|}{B}\sum_b1_{\{X_b=i\}}\widehat d_{X_b},\quad
 \hat a_i=(1-\epsilon)\widehat{\bar d_C}+\epsilon\widehat{d_i}.
\tag{11}
\]
先以 λ_t 形成 primal loss，再用本批已保存的 detach 统计更新 λ_{t+1}。没有要求 primal/dual 两个估计互相独立；但不能在本批选择 λ_{t+1} 后回填为本批 loss 权重并仍引用条件无偏证明。

若基线表只是保存 F64 值，式(11)对该冻结数值基线的偏移目标无偏；要约束理想函数或实际认证基线，还须包含基线数值误差。基线常量不改变模型梯度，但会改变可行性的阈值，不能把差异填0。

还可给不依赖路线独立性的保守二阶矩条件。令 z_{xsl} 是式(8)系数乘各叶梯度后相加的完整梯度项，P有N项，每路线一叶。单context估计 G=NΣ_s z_{xsL}/π_s(L) 满足
\[
 E[\|G\|^2\mid H_t]\le5N\sum_{x,s,l}\|z_{xsl}\|^2/\pi_{t,s}(l|x).
\tag{11a}
\]
这是 \|\sum_{s=1}^5 a_s\|²≤5Σ\|a_s\|² 再对context/叶求期望的结果，包含共享prefix相关性。B个条件独立context时，均值的方差迹不超过该右端/B。proposal下界给有限系数，但 \|z\| 的全域上界仍需证明或另计计算；历史已观测梯度只可用作下批proposal的估计，不能冒充未观测叶的认证界。

## 7. noisy max 与历史冻结提议的边界

E[max_i \hat m_i]≥max_i E[\hat m_i]；逐项无偏不推出 max 无偏。更直接地，令 m_1=1/2+θ、m_2=1/2−θ，0<θ<1/4，Z=±1/4 等概率，\hat m=(m_1+Z,m_2−Z)。当前精确最大项是1，导数1；同批 argmax 各以1/2选两项，平均导数0。θ=1/8 时，robust F 的真导数ε，选中导数均值0，目标向上偏差1/4096。

换一批独立数据估计被选项的梯度，只使它对“冻结的所选线性目标”无偏；如果选择错误，它仍不是当前 max 的次梯度。历史 ν_t 的正确声明也是对 L(θ,ν_t) 的条件无偏，不是对精确 F 的无偏。用随机 ascent 学 ν，或定期付费全量扫描并保存内层 gap，才有明确的剩余误差记录。

精确全量 argmax 在局部可微时给最大函数的方向导数；并列处取活跃项梯度的凸包，凸情形是通常的次梯度公式。[B] 有限个 C1 分量时，非活跃项存在严格值差，局部一阶展开即可得到方向导数=max_{active}∇m_i·d；这不把非凸网络变成凸优化。

历史 pilot proposal 可以降低方差，但未知全梯度范数不是免费 oracle。旧数据产生的表/计数及更新只在下一批生效，并计入费用。第一版保留已有 balanced counts 就能获得无偏接口；不需要新增 pilot。梯度裁剪、丢弃极端 importance 样本、自归一化或按随机已花成本选择 N，一般会引入偏差，须另立目标或证明。一个手算例是 Bernoulli均值：首样本0就停，首样本1再取一个，最终样本均值的期望3/8而目标1/2。

## 8. 不把模型计算预算与物理预算混在一起

固定形状、每context五路各一叶的前向线性费用：
\[
 5792+288+3776+8704+5504+8704=32768.
\tag{12}
\]
共享初始 encoder/heads 的5792只计算一次；五个被选后续依赖各按实际算子计量。64项batch为2097152，600步为1258291200 forward MAC。固定全1078 initial/final 两次评分共2156×646432=1393707392，总计2651998592；600 reverse、Adam、dual投影、softmax/exp、指标算术与 I/O 另计，不能把这些称为免费。

对应一条真实生成路径的最大成本仍是5792+8704=14496≤原18000；这是固定完整可达路径目录的逐路径事实。训练一次同时计算五条已选路径，不是一次物理生成。降低训练 forward MAC 不证明低 walltime、更低 backward成本或更高科学质量。

有界后继必须事前固定600×64、每路样本数、shape gate、每算子 MAC 预留及固定扫描费用；不依赖期望费用来承诺硬上限。若放开样本分配，只能在抽样前由历史决定一个满足最坏成本的有限计划。未完成 batch/读取/反向/更新保留首错和 partial 费用，不能删除不利轨迹以取得“无偏”样本。

## 9. 最小下一候选：只加 dual 与逐叶指标，不换 owner

建议独立命名为 uniform_root_moment_with_same_mu_constraints_v1，不能覆盖当前 frozen selected-fit。以下是可落实设计，不是已获运行授权的源码：

1. 原1103初值、原1078训练数据、原600×64 batch流、原η/FEE、旧Adam和五路一叶/独立leaf RNG保持；C512由完整ID表验证。外部k4/k6/k4及其原始负结果不参与选种子、步数或候选。
2. 原 initial scoring 已返回每context root_M、quality、MAC，可保存固定基线表。它不提供独立 pixel 值：g=1_correct(1−pixel) 在错误token处为0，不能由g还原pixel。新分支必须在同一已计算image上显式返回原加权平方误差，并在 initial/final full scoring 同步保存；无需新generator前向，但增加的算术/输出必须计账。
3. 新 selected evaluator 仅增加各stratum已选叶的 pixel_error 字段和相应加权统计。原 p/reward/成本/proposal 图不 detach；不先调用fulltree再选。四个512维 dual 向量与一份基线表是全部新增状态，不增加通用运行owner。
4. 每步开始冻结 λ_t 与当前proposal；用式(8)–(11)构造loss和dual估计。λ_{t+1}投影到非负ℓ1球半径1，预定step1/512；本批模型更新只使用旧λ_t。零初始化允许第一步与原selected loss一致。投影排序/阈值处理和失败费用是需要固定测试的新增小核。
5. 600步终点唯一，不择最优checkpoint。保存 root主目标、各constraint估计和dual分开，不能把拉格朗日loss曲线称为root-M曲线。完整initial/final评分和所有原actual九门仍独立执行；soft-law训练约束不是F64/q+硬门的证明。
6. 先新增有限回归：N不同于|C|时的权重等式；baseline常量不求导；概率/reward/固定cost梯度；同批dual不得回灌；pixel不能从错误token的quality反推；零/非零/超预算及失败partial。当前的旧12、公共shape8和完整fit并不覆盖这些新语义。
7. 最终验收逐项保存：同μ的moment增量最大值、ratio最大值、hard支持、uniform根值、实际费用和所有失败。没有positive结果也须完整交付；已证明δ/B仍未知的桥不填0。

该新arm增加训练约束是明确的方法改变；与原mean/full-root/selected-root对照在同seed/batch/epoch下分别比较。它既没有宣称可满足全部硬门，也没有将外部集合的有限反例推广成总体定理。下一独立域如用于验证，须先冻结信息/曝光边界，不能事后从这批已看context中挑“未见”样本。

## 10. 原始理论与证据索引

[B] D. P. Bertsekas, Convex Optimization Theory, author-hosted summary, Proposition 5.4.9 and §5.5：[MIT 原作者文件](https://web.mit.edu/dimitrib/OldFiles/www/convexdualitycondenced.pdf)。用于精确最大函数的活跃项/方向导数及凸性前提，不为 noisy argmax 或当前神经网络提供全局证明。

[N] A. Nemirovski, A. Juditsky, G. Lan, A. Shapiro (2009), Robust Stochastic Approximation Approach to Stochastic Programming, SIAM J. Optim.19(4),1574–1609, DOI10.1137/070704277，§3：[作者托管原论文](https://www2.isye.gatech.edu/~nemirovs/JudLanNemShap.pdf)。引用的是明确凸-凹、有界及随机oracle假设；本文当前非凸Adam设计未满足该全局结论。

[Z] P. Zhao, T. Zhang (2015), Stochastic Optimization with Importance Sampling for Regularized Loss Minimization, ICML/PMLR37，§3式(3)：[正式论文](https://proceedings.mlr.press/v37/zhaoa15.pdf)。引用条件加权无偏原则；本文全支持分层/当前图和硬预算由上文单独推导，不移植其特定优化率。

实际与源码的精确 blob/SHA、13个已执行JS手算源和结果另附清单。所有理论式均对同一固定模型、输入、context law、叶语义和baseline定义；任一 epoch或信息结构变化需重新绑定，历史结论不自动迁移。
