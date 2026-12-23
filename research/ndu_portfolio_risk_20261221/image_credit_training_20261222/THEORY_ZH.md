# 正确文本条件展开：保留联合质量与 OCE 的图像信用分配

## 1. 已观察事实与本稿范围

保存记录诊断针对既有 8207_lhs_zero 的 600 步、76,800 条路径。189 条 TI 的最终文本全部错误；I/IT 为零。166 步连接 image_refiner 图却没有非零梯度，另 434 步未访问；四张量初末字节相同，Adam 时钟均为 600，两类动量全零。诊断没有调用模型、重放梯度或新增优化更新。这解释该次样本贡献，不证明真实期望梯度为零，更不证明收敛。
本稿给出训练梯度估计方案，尚未实现或执行。部署策略仍不读取标签。本稿仅使用已固定 digits 终端联合质量和 OCE 部分梯度；一般非线性递归 NDU 仍需原伴随，不自动化成此终端公式。

设训练输入、目标图和标签为 \((x,t,y)\)，模型参数为 \(\theta\)，独立 critic 参数为 \(\omega\)，\(v=v_\omega(x)\)。原回报为
\[
 R(d)=1_{\{J(d)=y\}}q_\theta(d)-c(d),\quad
 q=1-\frac{\sum_k(1+3t_k)(I_k-t_k)^2}{\sum_k(1+3t_k)},\quad
 c=5\cdot10^{-6}\,\mathrm{MAC}(d).
\]
没有把它改成两种模态质量之和。对固定 \(\gamma>0\)，定义
\[
 \psi_\gamma(r;v)=\frac{1-e^{-\gamma(r-v)}}{\gamma},\quad
 w_\gamma(r;v)=e^{-\gamma(r-v)},\quad
 {\cal J}(\theta,\omega)=E_{P_\theta}[v+\psi_\gamma(R;v)].
\]
这保留原训练的两组部分梯度：model 求导时固定 critic；critic 求导时固定模型、回报和路径律。未声称任意当前 critic 已达到真实 CE 的最优 OCE 表示。
\[
 g_\theta(d)=w_\gamma(R;v)\nabla_\theta R+\psi_\gamma(R;v)S_\theta(d),
 \quad S_\theta=\nabla_\theta\log P_\theta(d),\qquad
 g_\omega(d)=(1-w_\gamma(R;v))\nabla_\omega v.
\]
这里用零额外 score baseline；\(vS_\theta\) 的期望为零，因而原模型 score 系数可以使用 \(\psi\)。若 critic 与模型共享可微祖先，必须另推相关链式项，不能沿用此独立参数约定。
在 \(\gamma=0\) 的数学极限，\(\psi_0=r-v,\ w_0=1\)，model 公式退化为原期望回报梯度；这不是新增训练 arm。

## 2. 条件信息与真实的后续路线概率

在初始 token \(I=i\)、第一动作已经选择 T 的公开前缀 \(H\) 上，尚未抽取 refinement token \(J\) 或第二动作 \(A\)。记
\[
 p_j=P_\theta(J=j\mid H),\qquad
 \pi_{a|j}=P_\theta(A=a\mid H,J=j),\quad a\in\{0,I\}.
\]
0 表示本次真实 STOP；选 I 后两种 refinement 已使用，直接完成，不附加第三次 actor 或 STOP score。\(H\) 包含实际已付费、预算、旧 token、live hidden/image 和 text 概率；对固定离散 \(H\) 求导时这些连续祖先仍保留计算图。
\(\pi_{a|y}\) 必须由正确 token 的完整状态算出，包括该 token 的 text 概率、max/margin、used 标志和真实剩余预算。不能在原错误 token 的 actor/image 上仅换一个 indicator。
本冻结模型的 post-T context 为 \([h,\mathrm{onehot}(j),\mathrm{image0}]\)。两分支总部署费用分别是 T=9,568 MAC、TI=14,496 MAC；一般扩展若费用依赖 \(j\)，以下每个 \(c_{ja}\) 都保留其真实值。
若学习 quota \(K\) 改变费用、缓存或后续合法菜单，\(K\) 与已付费必须留在 \(H\)；只平均即时费用或在平均预算下运行一条 continuation 不满足本条件化。

## 3. 原目标的精确分解

定义两个原分支回报及其费用基准：
\[
 R_{ja}=1_{\{j=y\}}q_{ja}-c_{ja},\quad
 B_{ja}=\psi_\gamma(-c_{ja};v),\quad
 D_{ja}=\psi_\gamma(R_{ja};v)-B_{ja}.
\]
则 \(D_{ja}=0\) 对所有 \(j\ne y\) 成立；这只是恒等式，不是替换奖励。令
\[
 C(H)=p_y\sum_{a\in\{0,I\}}\pi_{a|y}D_{ya}.
\]
逐项求和立即得到
\[
 E[\psi_\gamma(R;v)\mid H]
 =\sum_{j,a}p_j\pi_{a|j}B_{ja}+C(H). \tag{1}
\]
指数函数必须作用于每个完整分支回报，包括其费用；不能把 \(E[R\mid H]\) 先代入指数。正确 token 下的 STOP 质量增量也属于 \(C\)，不能只给 I 奖励而漏掉竞争动作。

假定有限固定支持、合法菜单固定、所有局部核与连续载荷在当前点可微；含排序 confidence 时要求处于相同严格排序区域。参数邻域中概率/梯度有限，非有限或数值支持消失直接拒绝。由有限求和可交换微分。
令 \(S_H=\nabla_\theta\log P_\theta(H)\)，\(s_{ja}=\nabla_\theta\log[p_j\pi_{a|j}]\)。在 T 前缀上定义
\[
 \widetilde g_\theta
 =\nabla_\theta B_{JA}+B_{JA}(S_H+s_{JA})
  +\nabla_\theta C(H)+C(H)S_H. \tag{2}
\]
对非 T 前缀保留原完整 \(g_\theta(d)\)。式 (1) 对局部参数求导给条件 \(\nabla C\) 项，再对前缀概率求导给 \(CS_H\)；故整体 \(E[\widetilde g_\theta]=\nabla_\theta{\cal J}\)。
该证明包含 encoder→text/image→confidence→actor 的所有 live 链，且没有把 actor state 当作 \(\theta\) 无关。错误地 detach \(p_y,\pi_{a|y}\) 会丢 model 梯度；错误地再次加入其 score 会重复计算。
critic 的对应估计为
\[
 \widetilde g_\omega=\nabla_\omega[v+B_{JA}+C(H)], \tag{3}
\]
其中局部概率与回报按原 critic 合同 detach，但 \(v\) 保留梯度。前缀律不依赖 \(\omega\)，因此没有 critic 前缀 score。非 T 前缀仍使用原 critic 估计。
可实现的 model surrogate 是
\[
 B+\operatorname{sg}(B)\log P_\theta(d)
 +C+\operatorname{sg}(C)\log P_\theta(H).
\]
在 model surrogate 内固定 critic；式 (3) 独立构造 critic surrogate。只执行一次求和反传，不把原完整质量项和 \(C\) 同时累加。若从原梯度做差分修正，必须先减去原采样的完整质量增量贡献。

## 4. 针对 image_refiner 参数块的更强保证

令 \(\xi\) 仅为四个 image_refiner 张量。在当前 T-first 图中，\(\xi\) 不进入 prefix、text kernel、post-T actor 或费用；TI 的 image 后没有随机决策。T→STOP 的图像也是原 image0，故
\[
 g_{\xi,\mathrm{TI}}=
 1_{\{J=y,A=I\}}\,w_\gamma(R_{yI};v)\nabla_\xi R_{yI},
\quad
 E[g_{\xi,\mathrm{TI}}\mid H]
 =p_y\pi_{I|y}w_\gamma(R_{yI};v)\nabla_\xi R_{yI}. \tag{4}
\]
这里按 \(H,J=y\) 实际构造 counterfactual image。I/IT 的 actor/text 可能依赖 image_refiner，必须保留原完整梯度，不能套用式 (4)。
令 \(\mathcal C\) 在 T-first 事件保留 \(H\)，在其他根动作保留完整路径。则“仅替换 \(\xi\) 块”的估计是 \(E[g_\xi\mid\mathcal C]\)，由全协方差公式
\[
 \operatorname{Cov}(g_\xi)-\operatorname{Cov}(E[g_\xi\mid\mathcal C])
 =E[\operatorname{Cov}(g_\xi\mid\mathcal C)]\succeq0.
\]
固定输入和参数下平方可积即可；IID 批均值继承除以样本数的界。若其余坐标保持原估计，全向量 Euclidean trace 不增加，但任意度量或全协方差序不能由此推出。
式 (2) 的全参数费用残差估计不一定降低全向量方差，因为随机费用项与被积分项的协方差也改变。LHS lanes 相关，逐 lane 的条件化不自动是整批的联合条件化，亦无整批方差下降保证。
正的正确分支概率不保证非零图像导数或学习改进；实际 \(\pi_{I|y}\) 很小、输出局部导数为零时，条件估计仍可能很小。

## 5. 一个说明错误替换的精确例子

给定前缀，\(p_y=1/4,\ \pi_{I|y}=1/8,\ \pi_{I|j\ne y}=3/4\)，\(\gamma=0\)，正确分支局部图像质量导数为 2。真实 image 块均值为 \(2/32=1/16\)，原采样梯度的方差为 \(31/256\)，式 (4) 是常数 \(1/16\)。
即使把两个 token 对应的未门控质量导数都设为 2，错误地对原随机 I 路线把 indicator 换成 \(p_y\)，也得到
\[
 2p_y[p_y\pi_{I|y}+(1-p_y)\pi_{I|j\ne y}]=19/64\ne1/16.
\]
偏差仅由路线与 token 的相关性已经产生，不需要额外图像上下文差异。若错误 token 的图像函数也不同，偏差还会改变。

## 6. 与当前有限中点采样的边界

上面的无偏性定理针对数学分类核 \(P\)。既有 IID-grid/LHS-grid 在 \(Q=2^{52}\) 个中点抽样并用实际 F64 归一 CDF 分类；返回的 log-probability 仍是原 log_softmax。二者不能被称为逐字同一个采样律。
对实际 CDF 边界 \(F_j\)，令
\[
 N(F)=\min(Q,\max(0,\lceil QF-\tfrac12\rceil)),\quad
 q_j=[N(F_j)-N(F_{j-1})]/Q.
\]
应从实际已舍入 CDF 的整数比精确计算这个计数，不用另一遍浮点乘法猜格点边界。\(p_j>0\) 而 \(q_j=0\) 可能发生，原“CDF interval>0”检查并不排除它。
若要求保留原有限格点估计器的均值，可对其完整被积梯度本身做条件期望：把每个正确分支乘 \(\operatorname{sg}(q_yq_{a|y})\)，保留原 \(S_H+s_{ya}\)、\(\nabla D_{ya}\)，不对 \(q\) 求导。这是原已实施估计器的 Rao–Blackwell/残差恒等式，不宣称它消除了原 ideal-\(P\) 偏差。
这里的精确恒等式是同一数学条件核、载荷函数及被积梯度下的结论。实际反事实 actor/image 采用不同 batch 行数时，GEMM 的 F64 舍入可能不同于原 rollout；程序只能由本次固定状态、固定容差的梯度资格支持，不能把理论写成任意 batch 下字面 F64 均值精确保持。P 与 Q 两个 profile 都保留这一数值边界。
对 image 块，此时式 (4) 的两项概率换成实际 \(q\) 即可。理想 \(p\) 公式与保留格点均值的 \(q\) 公式是两个明示 profile，资格必须逐项区分，不能静默混用。
若另行采用重要性纠偏，须覆盖完整未积分前缀及余下随机分支的 proposal；仅纠正末尾 token 不会纠正 prefix 分布。必须证明所有 \(P>0\) 的目标支持都有 \(Q>0\)，将完整权重 detach 乘原完整梯度，并控制二阶矩。此稿未实现或宣称已经完成该纠偏。

## 7. 计费、接口与下一步判据

该方案是 selected 路径加有界条件展开，不再称“一条路径同成本”。保留原 target-blind 抽样和其 RNG；训练目标随后使用标签来构造正确 token 的 counterfactual，绝不能作为部署时的 label oracle。
对一个 T-first prefix，已有 live \(h,\mathrm{image0},p_T\)。新增 correct-token actor 288 MAC 和 image_refiner 4,928 MAC，上界为 5,216 forward MAC；两分支标量质量/指数/CDF/计数/记录以及反向 wall 均另计。旧 actual path 的全部前向仍保留，不凭标签省略旧执行再声称路径相同。
当前纯确定 image 函数在同一输入上只依赖 \(h,\mathrm{image0},y\)，与初始 token 无关；若缓存到每输入一次，可共享同一 live AD 节点，但必须资格核对函数/上下文/参数邻域相同，不只当前数值相等。actor confidence 依赖各 prefix 的 \(p_T\)，不能同样合并。
部署回报仍用原完整路径费用；额外条件展开计入训练总成本。若未来目标把训练/规划费用摊入每请求损失，需先明示新会计合同，不能当免费步骤。
实现返回 actual sampled path、prefix logp、原后续 logp、correct-token state、\(p/q\) 的明确来源、\(B,D,C\)、model/critic surrogate、所有实际 Work 调用与失败证据。不得把 root=T 的抽样率当作常数，也不得 detach prefix continuous state。
下一资格先固定源码、两个已保存检查点和训练输入；独立 full-law 参照只用于资格，不用于新训练。比较 complete model/critic 梯度、image 块条件矩、有限格点计数及每条费用。失败和不改善均保留，不根据验证集选输入或阈值。
matched-cost 首先报告 \(\mathrm{Var}\times E[\text{actual forward cost}]\) 与实测 forward/backward/loop wall；方差下降不保证该乘积下降，更不保证训练更快。只有三对旧 LHS 结果，不能充当本新方法效果。
如要硬固定计算预算，须预先确定样本数/分配或证明随机停止后的估计规则；不能按同批随机路线费用停采后仍把普通均值称固定样本无偏估计。当前仅完成机制推导；后继具体资格与新 fit 按预注册、源码冻结和静态审阅推进，保持用户已经授权的持续研究范围。

## 8. 来源

- 原质量、费用和公开状态：冻结 path_math.py SHA20cb52cf…，selected_paths.py SHA757fd3cf…；仅只读回收。
- 原 OCE 部分梯度：selected_risk.py SHA82151f2c…；格点合同 coupled_uniforms.py SHA51d88c34…。
- 九 fit 公共结果：hepta-private-ci b6ac20123565dd519523d95cd93793d40286453e。
- 保存记录诊断 RESULT SHAa8941d5f3eef664a84b2c187aeeddae9af7de7f4db5562a99cc54b4b5c6b479a；actual job1a2a0c43f4e-d253-e941，exit0。本节初稿没有新增科学调用；V2 额外诊断另列于下。

## V2：声明的共享 prefix 有限参考树

V1 的完整资格真实失败，原件与阈值保留。随后唯一有界诊断在 initial / 原训练行 357 上观察到：141 个完整公开离散前缀中，7 个前缀的重复 forced rows 有不同的 F64 CDF，最大差为 2^-53；其中一个跨过 Q=2^52 的中点整数边界。逐叶各取该行局部条件核时，总质量残差为 −3361122892909627064386863449249960905887 / 411376139330301510538742295639337626245683966408394965837152256，约 −8.17e−24。诊断另计 4,029,760 实际 forward MAC、0 backward/optimizer，不是资格成功。

最小反例是一层两叶：第一叶使用 (1/2,1/2)，第二叶使用 (1/2+1/Q,1/2−1/Q)。两局部分布各自归一，但选中叶权重的和为 1−1/Q。错误在把依赖叶评估位置的多个核当作同一个条件核，并非 Fraction 算术精度不足。

V2 将完整的离散抽样历史（draft token、已选 actor 动作、已生成 refinement token）与下一 draw 类型作为节点键；固定参数和输入，使用冻结 forced 顺序中该节点第一行的归一化 F64 CDF，构造一个声明的共享 prefix 有限参考树。每个节点的中点区间计数非负且总和精确为 Q；完整 320 历史按节点乘积得到的总质量必须精确为 1。没有除以旧叶权重之和、没有修改任何旧 rollout 或训练参数，也不按目标标签选择核。

所有重复节点的 p/logp/CDF 位差、整数界、首次代表行、原逐叶质量/残差与新的精确参考质量均保存；24 次参照/候选测度调用写入 common_kernel_checks.jsonl。重复 CDF 使用原有 law 容差 2e−13+2e−11·|reference| 核对，528 个梯度的 2e−9/2e−7 阈值完全不变。参考 direct+p-score 积分项仍由原 forced 路径求导，q 权重 detach；候选另批计算的条件后缀仅按既定梯度资格进行数值比较。

这是对参考对象的明确修正，不是任意有限 batch 程序的精确 Q law 证明：实际批内矩阵舍入可能依赖其他行和活动子批大小。数学条件均值等式要求相同条件核；V2 验证的是声明参考树上的积分项与当前实现之间的固定案例数值一致性。不能从中推出任意 batch、任意新参数上的逐位均值保持，也不能把 q 加权的 p-score 误称为 q 目标的解析梯度。
