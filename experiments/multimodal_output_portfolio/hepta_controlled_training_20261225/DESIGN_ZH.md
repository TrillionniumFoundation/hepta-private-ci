# 真QVI有限控制树的联合root CE梯度

本轮补“固定generator后拟合critic”缺失的同一动态政策目标联合梯度。先做人工数据资格，不读digits，不外推一般连续NDU或无限时域最优性。

## 1. 物理树、信息及费用

复用相邻目录qvi_batch.py，SHA256 `40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca`；新目录不改该native已对照的HCSNQ001 full-law离散算子。

64→5 affine+tanh encoder得到x；输入相关ResetDeposit只在root调用一次。节点保存400个ambient law坐标、累计upper-boundary和H、tick及预算。8个独立质量约束下，law的局部intrinsic维数为392。最多两次refine，每次原QVI16ticks；A/B driver为`x + .25*tanh(raw_driver[a])`，不重写phase/reset。

7节点root、A/B、AA/AB/BA/BB均可Emit，第二次refine后仅Emit。actor只看readout8+x5+depth/budget2，经共享affine+masked softmax。15是feature宽度，不宣称15个独立信息维度。actor不看完整law、未来状态、奖励、标签或缺失像素；这是受限信息与共享参数政策类。

encode1、每tick1、decoder2、每controller含最终Emit1；dynamic work=4/21/38，cap38。7条static bypass路线Emit/A/B/AA/AB/BA/BB的work=3/19/35；最终validation只能选完整候选，不能免费逐输入oracle门控。该profile不冒称旧cap71问题的全局最优。

叶输出是真实categorical token及32个缺失像素sigmoid图；观察像素原样复制。

\[
R_{ilk}=\tfrac12\mathbf1[k=y_i]+\tfrac12(1-MSE_{il})-0.0005\,work_l.
\]

η固定4，控制与token随机性共同入指数。这里只实现terminal entropic NDU；无entropy/KL奖励，不把categorical控制当成连续Merton exposure。

θ₆₈…θ₇₅与adapter bias存在8个精确平移冗余。梯度接口返回两块正确VJP；下一优化器固定base θ₆₈…θ₇₅，仅更新adapter bias，避免重复Adam偏置更新。不会因此改写此前冻结实验。

## 2. 精确目标和actor score

ρ_i=1/N，P_il为路径动作概率之积，Z_il=Σ_k p_ilk exp(−ηR_ilk)。

\[
Z=\sum_i\rho_i\sum_lP_{il}Z_{il},\qquad L=\eta^{-1}\log Z.
\]

定义ω_il=ρ_i P_il Z_il/Z。W_v为经过v的所有叶ω之和，W_va为其中在v选a的叶ω之和，则

\[
\bar z_{va}=(W_{va}-\pi_{va}W_v)/\eta.
\]

由∂logP_il/∂z_va=1[action_l(v)=a]−π_va并加权求和得到。该score已经包含路径费用随随机动作的变化。终点仅Emit时该cotangent为零。

actor参数梯度为Σ_v φ_vᵀz̄_v及bias之和；输入cotangentφ̄_v=z̄_vW_actorᵀ，前8维回readout/state，接着5维汇入x。time/budget是每条枚举路径固定索引，不作连续参数微分；预算mask也不随本协议模型参数改变。

这不是free-envelope。共享、受限actor必须保留score及actor输入梯度。固定Q时τ=0 categorical最优在simplex顶点，不证明共享softmax或argmax(logit)达到该点。随机与greedy化是不同候选，后者不保证改善。

令q̃_ilk=p_ilk exp(−ηR_ilk)/Z_il，则token logits的cotangent为ω_il(q̃_il−p_il)/η。给定图像和费用不随token变时，令d=1−exp(−η/2)、C=1−d p_y，该式等价于

\[
\bar z^{token}=-\frac{\omega d p_y}{\eta C}(e_y-p).
\]

缺失像素logit的cotangent为ω(ŷ−target)σ′(z)/64。两种head产生的readout cotangent相加，再与actor的readout cotangent相加；不能只更新head或把图像loss停在日志。

## 3. DAG反向链

节点readout在t>0时为(H/t,normalized upper boundary)，t=0复制当前upper boundary。因而mean部分回到H/t，final部分回到当前boundary；t=0两部分都回当前boundary。

边v→w执行16个原tick，H_w=H_v+Σ_j normalized upper(b_j)。反传时H̄_w一份直接加到H̄_v，一份经2/SPAN注入该segment每个tick的upper-boundary cotangent。然后调用冻结qvi_batch.pullback，terminal参数是w的完整400维cotangent，返回v的完整state cotangent。所有child先在parent累加，再对共享prefix反传一次。

每条edge的16个input cotangent求和，既回到原held input x，也回到对应有界driver参数。root只做一次initial_pullback；其input项与所有edge输入项、所有actor的x项相加后回encoder。body的edge项与唯一初始化项相加；不能在child重新应用初始化链。

预算/停止为有限离散控制；exact树求和对政策概率微分，不对argmax做普通路径微分。400维cotangent是ambient线性泛函，经概率参数化自然投影到质量约束切空间，不表示400个独立随机自由度。

## 4. 复用已有理论与新贡献范围

[CONTINUUM_AND_TRAINABILITY.md，main c85ff8b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md) 已证明固定网格的质量simplex与boundary区间不变性、B3结点处C²、完整有限时域Jacobian comparison bound，并明确区分实函数导数与浮点bit-pattern映射。

该文也明确引用 [FULL_FEEDBACK_ADJOINT.md，c3a090dc](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md) 已存在的完整有限时域连续gradient条件证明及forward convergence、corridor wellposedness、renewal/cohort前提链。这里不把已有条件定理说成项目从未解决的问题，也不声称本次重新审完了整条前提链。

在这些固定网格有效邻域内，新有界driver、encoder、actor、head均是光滑映射；控制树有限，合法动作mask固定，Z为正。故新root损失的可微性由有限复合与正数log得到。新增贡献集中于**共享路径、actor score、actor-state输入、全部child状态cotangent和累计readout链的实际组装及独立资格**。当前每refine固定16ticks不是新网格refinement研究；连续极限扩展还须固定物理时间并检查相应条件，不能从本次有限差分推导出来。

## 5. 冻结资格与优化器约束

人工3-context数据、固定teacher和方向seed先写入PROTOCOL.json，再发布后执行。首先用独立逐路径QVI replay核对所有7个终点；显式70原子/context求和核对root目标。执行计数必须为一次初始化、96次共享树step、6次edge reverse、一次initial reverse，防止重复初始化或重复反传共享prefix。

54次两步长方向比较覆盖各参数族、token/image heads、两个driver、共享全参数、合法输入和初态bias gauge。另设零decoder权重的actor-only实例，故意删score或actor-state/input链；这些错误梯度必须与非零有限差分冲突。零actor权重的decoder-only实例核对reward→真实state链。

最后仅在同一人工cohort做3次预定Armijo更新，保留全部候选步长与损失，不声称泛化。raw VJP保留θ和adapter两份正确梯度；优化器固定base θ₆₈…θ₇₅，其余参数投影[-16,16]。这会把总初态bias区间改为fixed θ±16，**不宣称与旧两个bias各自±16的可行函数族完全相同**。

本轮图像是连续sigmoid输出。未来固定政策终端量化可引用相邻[QUANTIZED_UTILITY_BOUND_ZH.md](../hepta_initial_state_20261225/QUANTIZED_UTILITY_BOUND_ZH.md)，须保留其实际F64/codec边界与同一路径条件；若量化改变控制分支不能直接套终端小扰动界。正确类概率梯度的饱和及初态gauge另见[TOKEN_OBJECTIVE_GEOMETRY_ZH.md](../hepta_initial_state_20261225/TOKEN_OBJECTIVE_GEOMETRY_ZH.md)，η=4并不会自动消除这些优化问题。
