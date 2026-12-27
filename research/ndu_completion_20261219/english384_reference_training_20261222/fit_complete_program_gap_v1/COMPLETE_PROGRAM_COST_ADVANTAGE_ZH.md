# 完整程序费用、fit 动作差值与约束改进

## 0. 本次闭合的范围

本稿是固定 English384 f0 参考任务的 fit-only 后继。原 task、P、稳定200步 critic、费用、Q24 clip、tie→Abstain、cheap baseline 和已完成实验原件均不改。只读取固定源码、原 fit 来源及已接受 stable 权重。新数值检查源码尚未执行；没有新 fit、encoder、teacher 重建、CAL/TEST 读取或参数选择。

直接依据：
- english_pair_math.py：b29f218ea73b73a065c147381ddf64ddbd823594，controls、预算与 terminal_utility。
- english_pair_fit.py：adef4898506466d96e14e4b4e5393aa9f29d66eb，teacher、量化与 integer critic readout。
- english_pair_reference.py：a9ff8ae53ab5f0810d46d86fa5069b03a964a2df，critic_fit 与原 baseline/learned rollout。
- 稳定核88fea676f01da443eaa4f05d80158474e028b721，目标为各合法列 MSE+(1/1024)||W||²，bias 不罚。
- 已接受 stable 实际普通07df16632c2399d004f030a4ebc9b99d1bf658e9；本次读取其中 TRAIN_CRITIC、CRITIC_Q24、量化及 teacher-rounding 四件，完整 pin 见 SOURCE_BINDINGS。没有据这些 fit 结果推断未见状态质量。
- DATA_MANIFEST 与 fit.outcomes 的原件已单独正常发表；固定64 fit世界的 terminal 标签可用于离线核验，不能交给在线控制器。

本稿的“程序”包括动作选择算法及其费用，不能只用动作序列代表。一次 Episode 才是这里的 NDU 主体；每个输出、neuron 或节点并非独立 NDU 主体。

## 1. 不能由 critic 拟合消除的费用差

原外部终值固定为
\[
J(\omega,\Pi)=-e_L-e_R-\frac{N_E}{32}-\frac{N_H}{1024}
-\frac{N_D}{4096}-\frac{N_P}{4096}.
\tag{A1}
\]
E 是 encoder attempts，H 是已付 task readers，D 是 critic decisions，P 是 preference attempts。它们是本参考任务已注册的抽象收费；不是物理 MAC、延时、能耗或货币价格。

原 cheap baseline B 固定执行 Left→Right→Emit，无 critic 与 P：
\[
(N_E,N_H,N_D,N_P)_B=(4,2,0,0),\qquad C_B=65/512.
\]
learned 程序若也完成两次 Refine 和一次 Emit，必有
\[
(N_E,N_H,N_D,N_P)_\Pi=(4,2,3,2),\qquad C_\Pi=C_B+5/4096.
\]
原源码在每次 critic 决策、P attempt 和 paid Emit 处计入相应账，比较函数从实际账取值，不能在比较时免除。

**命题 A1。** 若同一个世界中两个程序输出相同，则完整两次 Refine 的 learned 程序满足
\[
J(\omega,\Pi)-J(\omega,B)=-5/4096.
\tag{A2}
\]
若上述完整成功和同输出条件在某一根 law μ 下几乎处处成立，则该同μ期望差仍是 -5/4096，与 critic 的表示、优化或量化精度无关。失败不能删除或补作成功；固定检查遇到任何未完成程序就保留失败前缀，不能输出通过门。

**证明。** 相同输出对同一标签给出相同两错误指标；E、H 项相消，剩余恰是三个 D 与两个 P。取同一 μ 的期望不改变常数。证毕。

原 teacher 在 history 深度 d 的 Emit 分支使用 E=2+d、H=2、D=d+1、P=d；Abstain 分支将 H 改为0，E、D、P不变。其 Refine backup 承接这个收费目录；并没有“选择完整 cheap baseline 程序且未来不再收费 D/P”的分支。原 rollout 的 baseline 分支恰好绕过 critic/P。因此，teacher Q* 是收费动作目录的最优值，不能据其精确拟合推出对 cheap baseline 的改进。

这并非只存在于近似模型。取一个有限世界：两侧只有完整上下文读出正确，任一侧提前终止都产生足够大的错误代价。收费目录的精确最优策略仍可为两次 Refine 再 Emit；即使 teacher 残差、量化误差、selector gap 全为零，它仍比同输出的 cheap baseline 少5/4096。此为解析存在例，未生成或执行新的实验。

若先付一个 critic/gate，再转入 baseline continuation，先付的费用仍留在状态内，不能恢复到原(4,2,0,0)。可以在训练后离线固定选用 baseline 程序；不能把输入依赖的在线判别伪装成免费离线选择。

## 2. 两层控制问题必须分开

动作层的可见状态含已返回两侧384维Q24、32 controls、history、真实P、精确预算、paid/completion 和时钟。fit 数据给64世界×5有序 Ready history=320行，合法 action 标签数为896；两个深度2 history 不合并。

完整程序层的候选是可执行算法 Π，而不只是每状态的 action 值。Π 可以是原 B，也可以是带 critic/P 的动态程序。比较时使用同一初始世界/同一根 μ、同一外部标签/效用合同，逐程序分别记录所有费用与失败。若新增 selection 算法，其实际费用也必须归入 Π。把 B 变成“也付同样 critic/P 的 baseline”会改变比较对象，本稿禁止该替换。

本后继固定检查只消费两个原程序：B 与当前 stable learned。它不创建第三个策略、不训练 advantage head、不改变 tie、也不根据结果选择新候选。

### 2.1 动作目录到完整程序的精确连接

固定原64世界及uniform law μ。令 \(V^*_{\rm ch}(s)=\max_aQ^*_{\rm ch}(s,a)\) 是原收费目录teacher值，Π是对原teacher信息单元可测的learned程序。要求这些单元在成员记录中一致、沿每个合法Refine嵌套；因此一个可达子单元不会重新混入已被此前观察排除的世界。Refine的Q是同一条件law下后继 \(V^*_{\rm ch}\) 的期望；终止的Q是含全部累计账的外部J条件期望，不重复扣一次过程费。Π访问Ready状态 \(s_0,\ldots,s_{\tau-1}\)，其中 \(\tau\le3\)，记
\[
r_t=V^*_{\rm ch}(s_t)-Q^*_{\rm ch}(s_t,a_t).
\]
**命题 A1b。** 在这些同law、同信息与原终值前件下，
\[
\mathbb E_\mu V^*_{\rm ch}(s_0)-V_\mu^\Pi
=\mathbb E_\mu\sum_{t<\tau}r_t,\qquad
V_\mu^\Pi-V_\mu^B=
\bigl(\mathbb E_\mu V^*_{\rm ch}(s_0)-V_\mu^B\bigr)
-\mathbb E_\mu\sum_{t<\tau}r_t.
\tag{A2b}
\]
**证明。** 把终端延拓值设为实际 \(J_\Pi\)。每个Refine条件期望等式及最后终止的条件期望等式，使期望的 \(r_t\) 等于相邻延拓值期望之差。最多3次决策，按同一μ的条件塔相加，全部中间项消去，得到第一式；再减同一个 \(V_\mu^B\) 得第二式。根若已有public输入，先取其原条件teacher值，再按μ平均。不能改成另一个最坏law或用不相容的条件核。证毕。

第二式的第一项是“收费目录最优值相对cheap完整程序的差”，第二项才是“当前actor在收费目录内的损失”。每个visited \(r_t\) 用(A4)上界，便得完整程序收益下界。若第一项已负，将动作损失降到0也不能超过cheap baseline；单纯再拟合critic无法添加缺失程序。

新增固定检查先核teacher support确为一致单元、Refine子单元包含于父单元、同一单元内selected action相同，排除该actor额外区分了teacher已合并的世界；再把每个原rollout的critic事件接回320行。它只使用原已有teacher和两路原标签，精确核(A2b)，不以等式生成缺失数据、不重建teacher。对一般非线性递归，不能照搬这条无权望远镜等式；应使用第7节的正运输界。

## 3. 将拟合、量化与 selector 分开

对一个固定 fit Ready 状态 s，记 q_a=原完整条件 teacher Q*_a，m_a为实际F64 master词所定义的理想实数 affine，经原 clip 后乘64；z_a为原 integer readout 的实际Q32分数除2^32。定义
\[
\rho_s=\max_{a\in A(s)}|m_a-q_a|,\quad
\delta_s=\max_{a\in A(s)}|z_a-m_a|,\quad
\alpha_s=\max_{a\in A(s)}z_a-z_{\hat a}.
\tag{A3}
\]
\(\hat a\)严格沿原规则：唯一最大值取该动作，否则取Abstain。Abstain未必在最大值集合内，故 α 不能默认0。

**命题 A2。**
\[
\max_a q_a-q_{\hat a}\le2(\rho_s+\delta_s)+\alpha_s.
\tag{A4}
\]
**证明。** 对 q 的一个最大动作 a*，逐项插入 m 与 z：
\(q_{a*}\le z_{a*}+\rho+\delta\le z_{\hat a}+\alpha+\rho+\delta
\le q_{\hat a}+\alpha+2(\rho+\delta)\)。证毕。

源码按实际 coefficient words 与真实 fit feature/control words计算理想实数 dot，不用 F64 BLAS 模拟它；同时调用原 integer readout，精确比较两个函数。它不把理想实数 affine 到 Q24 的差说成 F64 runtime evaluation rounding。后者不在此检查中测量，字段保留 None。teacher 的原两次F64除法目标及其转换误差也独立记录。

通用量化界25728/Q24保留。仅它给出的双动作误差裕量已可能大于5/4096，因而不能用这个粗界认证所有小费用差；这不是证明实际误差达到该界。本模块直接取固定fit状态上的实际函数差，不假设量化后的feature范数恰为1，不重跑原16/104资格。

同一μ上的动作层 regret 控制仍不能补上命题A1缺失的完整程序候选。即使(A4)右端很小，也应另做完整程序风险与费用比较。

## 4. 一个不重训的优化余量证书

稳定下降只证明实际F64迭代的目标非增，并不证明已接近该凸目标的最小值。为避免凭MSE走势猜病因，本模块只对最终四列各计算一次梯度和支撑函数界，不重放200步。

固定一列的合法样本数n、真实Q24设计x_i、原F64目标y_i，定义
\[
F(w,b)=n^{-1}\sum_i(x_i^\top w+b-y_i)^2+\lambda\|w\|^2,\quad\lambda=1/1024.
\tag{A5}
\]
外层可行集合K是两个384维L2球半径1/8、32维control L1球半径1/2以及bias区间[-1/8,1/8]。实际stable用了内缩投影，本证书先独立核最终参数属于上述K；针对更大的K给界不会把内缩投影误说成理想PGD。

令梯度(g_L,g_R,g_C,g_b)，当前θ=(w,b)，定义
\[
\mathcal G=\langle\nabla F,\theta\rangle+
\tfrac18(\|g_L\|_2+\|g_R\|_2)+\tfrac12\|g_C\|_\infty+\tfrac18|g_b|.
\tag{A6}
\]
源码用有理数精确计算目标/梯度，L2范数用向上有理平方根包围，得到\(\overline{\mathcal G}\ge\mathcal G\)。

**命题 A3。**
\[
0\le F(\theta)-\min_{v\in K}F(v)\le\mathcal G\le\overline{\mathcal G}.
\tag{A7}
\]
**证明。** K紧凸，最小值存在。凸性给\(F(v)\ge F(\theta)+\langle\nabla F(\theta),v-\theta\rangle\)。K各块支撑函数分别是半径乘L2范数、半径乘L∞范数和bias半径乘绝对值，故右侧最小化恰产生(A6)。θ自身属于K，所以精确gap非负；向上包围保留上界。证毕。

平方根包围对有理x≥0取\(z=\lceil2^{32}\sqrt{x}\rceil\)，输出z/2^32。源码先用整数isqrt(floor(x·2^64))，再核平方并按需加1；方向是向上，不把binary64 sqrt当精确值。

若θ*是K内最优点，二次展开和约束一阶条件还给
\[
n^{-1}\sum_i[x_i^\top(w-w^*)+b-b^*]^2+
\lambda\|w-w^*\|^2\le F(\theta)-F(\theta^*).
\tag{A8}
\]
所以某个合法样本上的 normalized prediction优化项至多
\(\sqrt{n\overline{\mathcal G}}\)，乘64得到utility单位。但θ*相对真正teacher的误差仍未知；最小化正则MSE不等于最小化uniform Q误差，更不等于约束策略质量。

本模块也寻找“相同800整数feature words、不同teacher target”的精确混叠证据。如果同一动作两个目标差为d，则任何只依赖这些words的确定性预测函数，其两行最大误差至少|d|/2。证明是三角不等式。若未找到，输出0下界只表示这种简单证据不存在，不能证明表示充分或线性类足够。这样明确分开：
- 实际ρ：最终函数对固定fit teacher的误差；
- \(\overline{\mathcal G}\)：对固定凸拟合目标的优化余量上界；
- 混叠下界：某些不可由增加同类训练步消除的表示缺陷；
- 仍未知的正则偏差、非线性表示能力及未见状态误差。

## 5. Cost-aware advantage 的正确监督目标

设完整baseline B的两个错误为e^B_j，候选Π的错误为e^Π_j。离线同世界配对目标应记录
\[
d_j=e^\Pi_j-e^B_j,\quad
\Delta C=C_\Pi-C_B,\quad
G=-d_L-d_R-\Delta C.
\tag{A9}
\]
这里d_j属于{-1,0,1}，必须来自两个完整输出与同一标签。scalar teacher Q、总错误和、联合utility均不能恢复两个独立风险增量。本次已绑定fit.outcomes原件，不使用CAL/TEST标签。

比起直接拟合带共同负偏置的Q，可以在新的、预先冻结的训练epoch拟合质量/风险差分，把可精确计算的完整程序费用保留为确定项；或对同一合法动态动作目录拟合Q_a−Q_anchor。后一种anchor若是Emit，只是目录内动作差，不是cheap完整baseline。此代数重参数化不改变外部J或64缩放，不自动改善统计误差、表达能力或优化；本包不训练这类新head。

更一般的基线策略改进使用
\[
A_B(s,a)=B_s^a(V_B)-V_B(s).
\tag{A10}
\]
必须先在完整state/program模式中正确求V_B，包含真实历史账与可见信息。不能将原teacher的Q*−Q*_Emit命名为对cheap B的advantage，不能从已消费critic的状态抹去费用。

当前唯一可执行新增组件是固定审计与条件接受算术：源码保留原两个程序、原分数、原action选择、原费用；它只给出诊断和同fit根law的门，不修改任何已训练权重。

## 6. 两路风险与完整费用的可执行门

对一组事先固定的根law μ，完整策略候选的必要比较量是
\[
R_{\mu,j}=\mathbb E_\mu[d_j],\qquad
G_\mu=-\mathbb E_\mu[d_L+d_R]-\mathbb E_\mu[\Delta C].
\tag{A11}
\]
相对于同一个B，要求每个μ下两路\(R_{\mu,j}\le0\)且\(G_\mu>0\)，并满足所有路径的物理/计算预算及失败合同。不能拿两个分别最坏的值相减，不能到每个节点另取最坏条件μ。

若已有同law的质量改善下界q、完整费用差上界c、两风险上界u_L,u_R，以及尚未计入c的选择器费用上界s≥0，则
\[
q-c-s>0,\quad u_L\le0,\quad u_R\le0
\tag{A12}
\]
加精确物理可行性是充分条件。证明：真实收益至少q−c−s，各风险不大于其上界；逐μ应用即可。源码 certified_f0_choice 实现的只是此算术，不生成其上界来源；未知费用、风险或feasibility不能传0冒充闭合。

三个手算边界仅供阅读，没有增加一套执行资格：
1. 同质量/同错误，c=5/4096，s=0：收益下界−5/4096，拒绝。
2. 质量改善q=1/64，c=5/4096，风险(-1/64,0)，s=0：下界59/4096；仅在同law上界和预算前件成立时可接受。
3. 左修复1/64、右损害1/64，总质量差0，却节约费用1/32：utility可增1/32，但右风险+1/64，仍拒绝。

本次固定检查只采用原64 fit世界的uniform μ，不新增重加权目录。candidate在fit上训练过，故即使门通过，也只是该经验law的精确事实，不是独立校准或总体风险保证。可信有限family工具若用于后续总体声明，必须另外有未用于训练/选择的校准和明确的同时置信门；已经暴露的CAL/TEST不能重新称IID新证据。

## 7. 对非零递归NDU的边界

(A9)在当前f0、终值费用线性合同下成立。非零Φ后必须沿同一真实P、同一joint kernel、停止/paid顺序重算(A10)，不能在递归值外面随意减费用。cost-known只能减少输入不确定性，不能授予translation invariance。

有限共同值盒上，若同一可行目录的operator B保序、Lipschitz，baseline continuation估计误差E_child和backup误差d给
\[
|\widehat B_a(\widehat V_B)-B_a(V_B)|
\le d_a+L_a\max_c E_c.
\tag{A13}
\]
两边分别加上baseline本点误差即可得到advantage保守下界。候选后继真实改变量有负项时，必须按已证明的正运输/signed界传播；不能把负gain乘较小导数界。风险的条件资本另用同一联合law作期望塔，零频可能分支不免除硬资源门。完整策略同μ最终门仍保留(A11)的逐输出风险比较，但utility改用真实递归值差。

本稿没有将非零convex Φ称作风险厌恶CRRA，也没有修改runtime正在冻结的非零200步后继。原cheap baseline的0 P调用只在本文f0评价中可直接使用；Φ依赖trueP后，若将cheap程序加入非零目录，必须另明trueP演化、Refine时长及收费合同，不能从共同付费baseline根值机械减去5/4096。连续全模态、一般NN全局最优、未知运行失败law和物理价格均未由此闭合。

## 8. 固定源检查如何执行

唯一拟议调用为run_fit_audit：先核269原fit输入和四个stable输出；构造原320×800，核896合法标签、896成对action差、四个最终凸目标；随后用原rollout完成64 baseline+64 learned的保存特征评估，固定完整输出后才读fit.outcomes。所有父方法原字，0训练、0encoder、0新teacher、0CAL/TEST、0旧资格重放。保存模式沿父字段可能名为saved-calibration，外层另标saved-fit-only和split=fit，不能据旧枚举名称声称读取了calibration。

source prefix在任何首错处保留；未完成episode仍在program_state中，comparison亦使用调用方预先持有的字典保留已完成行。128次原rollout分别计attempt/return；其实际trueP与critic分数逐次接回320行审计表。成功前要完成四最终目标原件等式、所有固定结构计数与输出大小门。最后complete只在这些检查后置true。新请求需要Root独立读源码后决定执行；本交付没有任何新运行结果。
