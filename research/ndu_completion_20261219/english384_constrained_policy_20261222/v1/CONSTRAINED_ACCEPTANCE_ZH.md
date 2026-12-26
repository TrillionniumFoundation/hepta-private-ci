# 固定 English384 完整策略的独立风险与资源接受门

## 1. 本包边界与审查结论

本包只给一个有限、确定性的完整策略选择器：输入已经按同一根 law 得到的递归效用改善下界、两路 paired-risk 上界、完整结构支持上的资源上界，输出满足全部门的一个策略，或保留原 baseline。它不读取 fit/cal/test、不拟合、不运行 encoder/actor、不计算新的模型预测，不重新执行既有 credible-policy 资格。8 个手算案例及 49 个检查均为新的、尚未运行的源码计划。

稳定 critic 的数值修复与本门各自解决不同问题。实际 dyadic 拟合目标下降，不推出两路风险不劣，也不推出 actor 的 selector gap 为零。全局递归 NDU 提高仍可能损害某一个输出；凸 Phi 也不能称为风险厌恶效用。

本次对已冻结 saved-fit bridge 的审查未发现其声明的固定 fit64、完整共同核、共同付费 LR 范围内的确定算术错误。但它的 comparator 不是原廉价 baseline。字段 beats_original_cheap_baseline=null 必须保留。缺少原廉价程序在同一非零目标下的值，不允许把共同付费结果改名接入本门。正文第 7 节列出必须补齐的实际接口。

这里的“选择”是有限完整策略目录的离线优化，不是重新拼接节点动作，也不是训练得到全局最优神经网络。新源码不会改变原 f0、非零 8/37、旧 ridge、固定家族或稳定 fitter。

## 2. 同目标、同根 law 的完整策略合同

固定有限集合 Pi={pi_0,...,pi_(M-1)}，M<=8，pi_0 是具有明确程序身份的 baseline。每个 pi_m 是一个事先冻结、按完整可观察 history 执行的程序。它包括读入特征、真实 P 演化、合法动作、paid-head 顺序、failure/deadline、结果与费用结算。不能只给一张理想成功动作表。

固定 K<=4 个根 law mu_k。每次评估从开始到结束使用同一个 mu_k 及其正确条件化。baseline 与 candidate 在同一个世界/任务/明确共同随机源上配对；不得单独改变其中一方的重加权。评价使用同一个外部终值、driver、P 动力学和成本单位。程序选择可以改变实际消耗和可控状态，但不能改变目标标尺。

记 Y_km 为 pi_m 的完整 Episode 递归值，e_jm 为第 j 路的固定外部错误评估，0<=e_jm<=1，j=0,1。失败是否计错由外部合同固定，不得在看到结果后删除失败或改终值。定义

g_km = Y_km - Y_k0，
theta_kmj = E_mu_k[e_jm-e_j0]。

输入给出 G_km<=g_km、theta_kmj<=U_kmj；baseline 的差严格为 0。G 来自同一完整递归问题的精确值，或包括全部误差的统一下界。U 必须是 paired 增量上界；“新风险上界 <= 旧风险上界”一般无效。例如真风险 0.4 与 0.1，可分别由 0.4 与 0.5 上界覆盖，但前者风险仍更大。

每条结构上可能的执行路径（包括零频率、失败、paid 前缀）都有非负资源向量 c_m(omega)。有经过独立执行分析的逐坐标上界 H_md，且 H_md<=B_d 才允许选取。B 是共同预定绝对帽，即资源模式 B。它不证明 c_m<=c_0，不证明物理成本更低，不证明模式 A。模型载入、计算、额外 reader/P、序列化与实际失败工作不能免费省略。

上述 law、闭合 history、资源上界和统计前件由实际外层验证。JSON 中写 complete_bounds=true 或 complete_structural_support=true 只是必须满足的输入声明，不是本算术函数已经证明这些前件。

## 3. 接受算法与有限最优性

令
F={m>0: 对所有 k，G_km>0；对所有 k,j，U_kmj<=0；对所有 d，H_md<=B_d}。
若 F 为空，输出 pi_0 并明确没有严格改善结论。否则输出

m* = 最小索引的 argmax_(m in F) min_k G_km。

因此选择的是同一个完整程序，而不是每个 mu 选择一个不同程序。

**命题 1（条件接受正确性）。** 若第 2 节的全部前件成立，且 baseline 自身满足资源帽，则本算法返回非 baseline 时，对每个同一 mu_k 都有
Y_k,m* > Y_k,0，
E_mu_k[e_j,m*] <= E_mu_k[e_j,0]（j=0,1），
且每条合法结构路径的资源均在 B 内。

证明：m* 属于 F，故 g_k,m*>=G_k,m*>0，theta_k,m*,j<=U_k,m*,j<=0。路径资源满足 c_m*,d<=H_m*,d<=B_d。三组推论各自使用独立前件，互不替代。目录有限，逐列比较必得到 F 中最大最坏下界；同值保留较小索引。该“最大”只针对已验证下界和冻结目录，不等同真实值最优，更不等同无限参数最优。证毕。

若 F 为空，pi_0 是已经准入的原程序，不新增质量宣称。baseline 身份、目标或自身资源不合法时，源码返回 admission failure；不能用“fallback”掩盖缺少可信 baseline。

**命题 2（同时事件与选择后有效性）。** 若 G、U 在同一个事件 E 上同时对全部 m,k,j 有效，P(E^c)<=delta_V+delta_R，则数据依赖选择 m* 后上述质量结论失败的无条件概率不超过 delta_V+delta_R。

证明：在 E 上命题 1 对每列同时成立，选取哪一列不改变 E。错误接受事件包含于 E^c。这里是无条件错误接受概率，不是“条件于已经接受”的覆盖率。证毕。

目录必须在独立校准前冻结；完整向量的条件独立采样、cluster 单位和根密度必须真实成立。已暴露校准或 test 只能作为明确的有限经验 law 诊断，不能把字段改成 fresh 来获得概率结论。源码对显式 exposed_diagnostic + independent_population 的组合拒绝，但它不会自行审计数据来源。

本包只枚举有限 mu 目录。线性风险差在全凸包上的界可另由顶点成立推出；一般非线性递归 Y(mu) 没有这个自动延拓。min_k(Y_km-Y_k0) 不能改成 min_k Y_km-min_k Y_k0。例如 baseline=(-1,0)，candidate=(-3/4,-1/4)，两个最坏值的差是 +1/4，而第二个同 law 的差为 -1/4。

## 4. G 怎样由递归 critic 误差得到

在每个固定 mu_k 的有限 DAG 上，策略 pi_m 的真实单步算子 B_h^m 单调，且在共同不变 continuation 盒上有 sup 范数 Lipschitz 常数 L_h>=0。所有 child 必须是该动作的完整实际结构支持，不能漏掉 failure 或零频率分支。

设模型单步算子 Bhat 满足对盒内所有向量 v 的统一缺陷
|B_h(v)-Bhat_h(v)|<=d_h。
critic u 的策略残差满足
|u_h-Bhat_h(u_children)|<=rho_h。
终值误差为 e_h。按实际 child 逆拓扑定义

E_h=e_h（终端）；
E_h=rho_h+d_h+L_h max_(c in actual children) E_c（非终端）。

**命题 3（有限递归评价界）。** 对所有 h，|u_h-V_h^pi|<=E_h。

证明：终端即前件。非终端插入 Bhat(u_children) 和 B(u_children)，用三角不等式得到 rho_h+d_h+L_h max_c|u_c-V_c^pi|，再用子节点归纳。边可跨 rank，递推必须访问真实 child，不能用不存在的 t+1 层。根揭示若另有非线性聚合器，要把它当真实节点一并计入；只有声明为线性 prereveal 平均时才直接按权重平均根误差。证毕。

于是可用
G_km = u_km(root)-u_k0(root)-E_km(root)-E_k0(root)。
这对递归效用成立，不是把加性 reward 界搬来。完整 joint operator 缺陷 d 包含表示/条件核、时钟、paid/failure/reset、driver、decoder/终值等实际差；未知误差不可填 0。

若已知全部合法动作的真实最优 continuation Q*，并有实际导出 Qhat，定义
delta_h=max_legal|Qhat_h(a)-Q*_h(a)|，
alpha_h=max_legal Qhat_h(a)-Qhat_h(sigma(h))>=0。
则
Q*_h(a*)-Q*_h(sigma)<=2delta_h+alpha_h。
对所选动作的子节点再传播 L_h E_child，给出有限 actor gap。只有实际合法 argmax 才有 alpha=0；tie 后固定选 Abstain 若不在最大集合，必须保留正 alpha。MSE、梯度残差和拟合目标下降都不能自动替代 delta。

saved-fit bridge 已按原非零 Phi 实现该界，并保存实际 Q32 分数与精确 Q* 的端到端误差；它没有由此证明人口风险、失败 law 或廉价 baseline 的值。

## 5. 风险资本、完整家族与 credible-policy 复用

对每个已冻结完整策略、同一 mu_k，定义
C_kmj(h)=E_mu_k[e_jm | F_h]。
终端为真实错误评估，中间为同一 joint kernel 的 child 条件期望。由条件期望塔，C 是该有限 law 下最小条件风险资本，根为真实风险。相对 baseline 的根差需要 paired gate；不能把一条 baseline 的不可达后继当 candidate 任意节点的免费 fallback。

若使用 credible-policy 的 TV 资本外包，可沿其同一参考 law、终端 density、完整结构支持递推。那是独立可行性前件，不因本选择器返回一个索引而自动成立。原有限 family 是完整程序集合，本选择器不要求它对节点级 pasting 封闭，因为不产生任何新的拼接程序；若未来做局部 backoff，必须另行证明程序、paid 状态和风险资本的可行性。

本模块复用原 credible-policy 的 standalone mixture 接口语义，但不运行旧代码或旧 16 例。选中一个候选后产生两列 [baseline,selected]、权重 [0,1] 的兼容请求。这里是退化的一点选择，根入口为 identity，无随机 seed 执行/费用；不能据此推断非退化混合在线性入口之外也成立。

该父接口的 gain 范围为 [-1,1]。本包仅对已经严格为正的 G 使用 min(G,1)，仍是原效用单位下更弱的正下界，不是效用重标定。父请求必须沿用原完整家族同时事件和所有 provenance；不得因派生请求只剩两列就缩小原 union 预算重新校准。没有候选时不生成父请求。

若所有非 baseline 列在某一路的真实 paired 增量为正，则任何对这些列给正权重的常数混合在该路仍为正。有限 risk 上界全非负且部分正时，同理说明该保守门拒绝正权；这不证明所有条件策略不可行。Root 已报告原 f0 的 exposed CAL32 learned/P0 全弃答、廉价 baseline 错误 4/32 和 5/32；仅该已知经验 law 的差为 7/8 与 27/32，正比例常数混合不能修复它。本包不读取原表，不把该事实推广人群。

## 6. 两个精确非零反例

固定真实 P=0，Phi(y)=y+y(y+4)/64，y in [-4,0]。它严格递增、凸，不是风险厌恶的声明。每个例子的两程序使用相同的本节费用和一个 Refine 递归层。

### 6.1 NDU gain 严格为正，右风险仍恶化

设共同终值费用
c=3/32+2/1024+2/4096+1/4096=395/4096。
两个等概率世界，在同一个付费 Refine 后可见世界指示。外部标签可固定为 (0,0)，两个程序只按该可见指示输出固定类别，并各自完成 paid 输出；因此不需要在线读取标签。baseline 的错误始终为 (1,0)；candidate 依次为 (0,1)、(0,0)。因此左风险差 -1，右风险差 +1/2。这是封闭有限程序的数学反例，不是已实现 English384 权重或新数据实验。

baseline 值为 Phi(-1-c)，candidate 值为 [Phi(-1-c)+Phi(-c)]/2。精确差为
[1+(3-2c)/64]/2 = 136821/262144 >0。
同一个目标与同一个 law 下，效用改善仍不满足右路风险门。C02 直接使用这一手算差；没有通过额外求解器生成 expected。

### 6.2 凸递归偏好产生收益，但两路准确率都不变

baseline 在两个世界的错误为 (1,0)、(0,1)；candidate 为 (0,0)、(1,1)。两路风险都为 1/2，终值均值相同。candidate 的总错误多一个方差 1，因此相同费用 c 下
E Phi(Y_candidate)-E Phi(Y_baseline)=1/64。
这可作为声明的凸递归效用收益，不能称准确率提高、风险厌恶收益或模型泛化。C08 保留这一范围。

## 7. saved-fit bridge 的实际接点与尚未证明部分

| 输入 | 实际来源要求 | 不能替代的内容 |
|---|---|---|
| family/program | 每个完整 actor、tie 规则、真实 paid/P/终止程序先冻结 | 不能在 calibration 后新增 backoff |
| objective | 同一外部 G、Phi、P 动力学、成本单位及 clock | 不能把 f0 与非零目标直接作 gain |
| baseline role/program | 原廉价程序或共同付费程序，名称与完整值一致 | 共同付费 LR 不能改名原廉价 |
| Q32 分数 | 实际导出 reader 对同一 800D 特征的完整量化分数 | F64 fit 预测不是原 reader 资格 |
| G | 完整同 law 递归值差下界，或第 4 节完整误差组成 | 训练 MSE/下降/终端一次 CE 不能替代 |
| U | 同世界 paired 两路风险；精确完整 law 或原同时事件 | 两个风险上界互比无效 |
| resources | 逐结构路径完整上界，包括 paid/failure、额外 critic/P | 均值或已见路径不能替代硬帽 |
| confidence | 事先冻结目录和真正独立完整 calibration 向量 | 暴露 cal/test 不是新 IID |

saved bridge 的 full-history 组内同分数/同动作检查是必要条件，但不能证明任意 800D encoder 表示 Markov，也不能证明分数确由同一模型计算。不同完整 history 可能有相同特征；实际 producer 身份、逐行 joins 和表示误差要另核。它的精确 finite delta 可以暴露有限表上的误差，不能由样本增多自动消除混叠。

在原 f0 成功、输出相同的 LR 路径上，廉价 baseline 抽象费用是 520/4096；共同付费基线另付三个 decision 和两个 P，费用为 525/4096。因此相对后者 +3/4096 仍可相对前者 -2/4096。非零情况下真实 P 与递归层也要对齐，不能一律用 +5/4096 修正。本新模块只拒绝身份替换，不补造尚缺的同目标廉价值。

## 8. 稳定 fitter 的限定源码窄审

已全文读取 f7257 INDEX 中固定 core 88fea676、proof b76aa1cc、quant/selector 38cabc3b。检查范围是：每列 masked 分母、含 bias 的 trace-Hessian 上界；二进制步长 <=1/Lbar；精确 L1 KKT 与向内 F64；L2 根号外包及实际 norm；四列实际 dyadic 目标全部通过后才提交；导出/量化回原效用单位的误差；selector alpha。该范围未见新的确定正常路径阻断，未执行候选、投影、12 例或 fit。

这个结论不扩及 saved adapter、outer、实际依赖或生产收益。作者后来独立发现 named persist receipt 的三字段匹配问题并封 FIX01 6854225c；其数值 core/proof/quant 原字不变。本包不代替该接线独审。L2 是包围精确投影目标的可行 F64 近似，不赋予实际实现理想 PGD 的全部收敛率。

## 9. 实现与失败规则

入口 constrainedEnglishFamily(asciiJSON) 使用有界 BigInt 有理比较，最大 8 策略、4 law、2 输出、16 资源坐标。全部输入矩阵先读完整；某候选不满足质量或资源时保留其拒绝原因。身份/形状/算术预算错误返回 complete=false、first_error、已完成 prefix，且 result=null；不会把错误当“已证明家族不可行”或“baseline 安全”。

49 检查包括每个案例 6 个独立字段断言及 1 个全体计量断言。未来唯一固定 driver 按 8 例顺序，先保存该次原始返回，再断言；遇首个意外立即停止，不换输入、不重试、不调用旧 credible 资格。调用方必须先完整核源码与 fixtures；本交付所有 actual 槽为空。
