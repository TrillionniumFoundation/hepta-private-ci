# 实际整数律的控制改进：不连续性、公开别名与生成器边界

状态：只读源码后的理论诊断；不读取本轮结果文件，不运行模型、DP、资格或优化器，不修改冻结实现。针对已报告的 proxy 上升而 actual CE 下降，本稿解释为什么这不矛盾，以及已有固定 portfolio 求解器能承担什么。本文不将任一可能机制认定为该次下降的实际原因；2×2 saved-only 重加权另由既定诊断处理。

## 1. 微小代理梯度为何不是实际目标的导数

固定目标、研究价格与合法路径。实际目标只依赖每条路径的整数 action counts、创新质量、序列化 payload 及其 codec 分数。只要全部 counts 和 payload 保持原字，实际 CE 就不变，即使 F64 state、logits 和 normalized loss 已变化。

在理想连续计算区域内，若所有 text argmax、EOS、整数 residual 排序、像素/PCM 舍入判定均有严格余量，连续性保证存在保持这些决定的小邻域。因此实际目标局部常数，边界上可能跳变；F32 参数与算术另有离散边界。代理梯度可完全正确，却不是 count16 / codec 目标的经典梯度。

五动作均匀时的整数律是 \((4,3,3,3,3)/16\)。另一动作 residual 略领先可转移 \(1/16\) 的质量；实际 F32 仍须跨过舍入/排序边界。text 首 token 或 EOS 变化还会改变反馈、后继 state、policy 和输出。费用下降不能排除质量下降，也不证明条件控制已学习；反号本身不能将原因全部归为整数平手。

提高分辨率只改变这一误差项。对相同归一化 F32 raw 概率 \(\widehat p\)，固定同一 \(1/16\) floor：
\[
r=1/16+(11/16)\widehat p,\quad
n^{16}=1+\operatorname{LR}(11\widehat p),\quad
n^{256}=16+\operatorname{LR}(176\widehat p).
\]
原取整 TV 界分别为 \(3/40\)、\(3/640\)。这不是把 floor 改成 \(1/256\)；也不修复反馈差、reward 定义差或训练外泛化。分辨率诊断须完整报告已固定各档，不能按好结果选档。

## 2. 可以冻结而不新 forward 的对象

固定生成器 checkpoint：stem、head、完整 phase body、反馈投影、codec 和两点创新核不变。每个context完整9个决策发生项、76个payload、73个terminal、81个条件分支均保留；只换控制器。目标仅用于离线原 codec 净回报
\[
R_i(\omega)=G_i(\text{saved actual cache at }\omega)-C(\omega).
\]

公开键 \(s=O(i,h)\) 严格采用原 canonical 字段：模型身份、root/current F64 state、mask、初始/当前实际缓存、完整有序 action/payload 历史、剩余预算及停止标志；hash只是该描述的索引。**同键必须使用同一五维counts**，不论隐藏context或创新解释是什么。context编号、target、质量表、未观察创新符号不进入运行时actor输入。

\[
n_s(a)\in\mathbb N_{\ge1},\quad\sum_{a=0}^4n_s(a)=16,\quad
P_i^n(\omega)=
\prod_{(s,a)\in\omega}\frac{n_s(a)}{16}
\prod_{\text{innovations in }\omega}\frac12. \tag{1}
\]
原counts全正，新表共用同一完整支持；也可用旧路径质量乘逐路径counts比值。所有终止方式保留，逐context总质量为1。若旧codec评分已固定绑定，无需重做head、phase、decoder或评分。新增输出、参数、反馈核或预算路径必须重新建立生成律。

## 3. 公开后验 Bellman 的适用证明

给定完整公开历史 \(h\)，隐藏解释 \(o\) 的未归一化质量为
\[
\mu(o)K(o,h)\prod_{t<h}\pi(a_t\mid s_t). \tag{2}
\]
若相容解释具有相同公开前缀键序列，policy乘积相同并在后验中约掉，因此后验独立于待优化控制表；条件质量允许 \(1/3\) 等非dyadic数，不能重舍入成count16。

原完整历史保存模型/root/cache/action/实际payload，确定生成规则下具有上述性质；adapter仍应核同键前缀一致。若删掉history或action，把经不同公开前缀到达的解释合并，基线后验通常会随新策略变化。此时固定基线后验做普通DP不正确；完整式(1)的共享表评价仍可用。

对合法公开后验图、训练先验 \(\mu_i=1/8\)、\(\eta=1\)，定义
\[
Z(n)=\sum_i\mu_iZ_i(n),\qquad
Z_i(n)=\sum_\omega P_i^n(\omega)e^{-R_i(\omega)}. \tag{3}
\]
终端边值为 \(e^{-R}\) 的条件均值，非终端边值为后继 \(M\) 的条件均值；完整路径费已在 \(R\)，中间不重复扣费。五个动作条件值为 \(A_s(a)>0\) 时，
\[
M_s=\min_n\sum_a\frac{n_s(a)}{16}A_s(a)
=\frac1{16}\sum_aA_s(a)+\frac{11}{16}\min_aA_s(a). \tag{4}
\]
证明：写 \(n_a=1+m_a\)，\(m_a\ge0,\sum m_a=11\)，把全部余量给最小值动作即达下界。顶点为一个12、四个1，已在count16格上；无需每节点遍历1365个向量。反拓扑归纳给出该固定公开表类的全局pooled CE最优；别名发生项先共同聚合，不能各自选12的动作。

式(4)复用已有solver，不是新算法。指数值仍需既有外向区间；未完成比较、witness或resource_limit不等于最优。附加跨路径机会/模态耦合约束时，不再自动适用无约束式(4)。

## 4. Mean-conditional 不能默认为同一个出口

本轮主要目标为
\[
J_{\rm mean}(n)=-\sum_i\mu_i\log Z_i(n), \tag{5}
\]
不是 \(-\log\sum_i\mu_iZ_i(n)\)。

**可分充分条件。** 若每个公开键只由一个context拥有，同context内可以有创新别名，则八个控制子图不共享变量。分别最小化各 \(Z_i\) 的Bellman表逐context支配原表，mean与pooled都不低。需从保存键分组核实，不能由context编号不同推断。

**跨context别名。** 同键动作耦合多个 \(Z_i\)，uniform先验下的公开后验DP一般只优化pooled。一个一般有限律的代数反例：两等权context共享根；动作0的终端指数值为 \((1/2,1)\)，其余四动作均为 \((23/32,23/32)\)。表A给动作0计数12，表B给动作1计数12，则
\[
Z^A=(71/128,119/128),\quad Z^B=(361/512,377/512).
\]
pooled moment从 \(380/512\) 降为 \(369/512\)，但两项乘积从 \(135184/262144\) 升为 \(136097/262144\)：B的pooled CE上升、mean CE下降。count全部合法；这不是本轮实测，也不主张当前NN可实现该奖励表。

**无需新forward的保守出口。** 用式(1)完整叶表直接评价式(5)，一个block仅改变某公开键的共同counts；预定五顶点和保持候选，严格认证整个mean目标的改善才接纳，不能按隐藏context分别选动作。

固定其它键，任一路径至多访问该键一次时，
\[
Z_i(\pi_s)=\alpha_i+\sum_a b_{ia}\pi_s(a)>0.
\]
故 \(-\sum_i\mu_i\log Z_i(\pi_s)\) 对该block凸；floor-simplex点是五顶点的凸组合，至少一个顶点不比当前值低。完整比较加保持选项给出非下降；区间未分离时保留或明确未决。

这还说明无额外耦合约束时，存在所有键均取顶点的全局mean最优表：从全局最优表逐block移到不更差顶点即可。但局部Bellman不能据此求出它；全枚举仍有 \(5^{|S|}\) 个组合，有限共同block改进不等于全局最优。若同一路径会重复访问一个键，affine前提失效。本文不新增或执行搜索组件。

## 5. 公共表仍不等于当前共享actor

原actor读取16维F32读出、2个预算特征和4维mask，不直接读取完整public key中的history/cache/F64词。因此同public key同counts是必要限制，不意味着任意这样的表可由当前共享神经actor实现；actor输入相同也必须同输出，即使完整public key不同。

源码另有固定 \(1.5\tanh\) logits。理想实数下
\[
p_a\le e^3/(e^3+4)<10/11,
\]
所以 \(11p_a<10\)，原largest-remainder不能给某动作12个counts（每项至多11的保守界已足以排除12）。这不声称完整刻画原F32程序可达集合。式(4)顶点一般属于更大的公开表控制器类，不能称当前NN全局最优。

可实施接线须明确选择：
- 新的公开history-table控制器：runtime用声明公开键查counts，私有reward/target表不下发；未知键拒绝，或另订固定回退，最优性仅覆盖固定支持。
- 当前共享actor：把表用作离线参考/critic或训练目标，但其输入别名、有界logits和参数可实现性另行处理；拟合后实际律须再评价，不能继承表最优证明。

仅改policy而不改head/phase，发生项上的生成状态和输出可以复用，但控制身份与策略输出必须重新绑定。新表counts不能写回旧GENERATION并冒称原integer_policy由那些F32词算得；必须显式新controller profile。改变head、stem、body或projection则改变生成律和公开分组，不能仅搬旧counts或posterior。

## 6. 2×2诊断与最小接线

2×2表将before/after完整payload分别用old/new counts重加权，可分开控制质量迁移和输出变化，但交叉项是有条件的反事实，不是唯一因果归因。按context/创新路径将old counts搬到new发生项时，必须核**目标树同public key收到相同counts**；反向也同样检查。冲突时该角只能叫occurrence重加权，不能叫可执行公共策略；禁止默默平均、再取整或按私有context分流。两个checkpoint的key含模型身份，本来不同，不能直接旧hash查询新状态。

复用现有posterior/solver即可，不新增DP内核：
1. 为Stateful实际schema建显式adapter，绑定source、checkpoint、完整树/payload/codec评分、价格、prior与public-key定义，不冒称旧profile已PASS。
2. 核式(1)逐context质量1、同键共享counts及context所有权/alias；只在适用条件下调用pooled或逐context Bellman。反拓扑算术工作与图大小线性；指数区间精化及位宽成本另有预算。
3. 独立核完整leaf质量、原codec质量、费用、每context CE、mean和pooled。改善门固定一个原目标，不按更好的一列切换；不能证明就保留原表和未决状态。
4. 可部署部分仅含绑定的公开键、counts和已定回退合同；私有reward/occurrence/证据另留。table lookup与旧NN actor的实耗不同，固定研究价格不证明计算经济收益。

固定表优化只重分配已有输出概率，不能生成原支持之外的内容。所有动作保留positive floor时，任何不可完成叶仍有正质量；不完整初始cache的根STOP至少 \(1/16\)，控制优化不能修复hard completion。即使原codec CE严格改善，也可能主要来自费用或已有好输出的选择，不等于生成器能力、正确配对语义或训练外泛化。生成器能力改进仍需改变生成机制/参数并建立新完整律；本稿不启动该工作，也不把控制求解称为BP-free神经训练。

## 源码与范围

- StatefulPhaseMedia：SHA256 d51fc56bf1a751773903d93e705996236e54276707ea9c4bfc6c43e784fbf4c8；public readout/policy/head/observe合同。
- 原neural_media_model.py：54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c；F32 22维actor输入及 \(1.5\tanh\)。
- 原integer_policy，neural_media_tree.py：ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179。
- [冻结actual producer](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd166db8a1c78668a035a2f52241d38a07f0a806/research/ndu_stateful_actual_20261223)，manifest 6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3；完整public key、9/76/73/81及先生成后评分。
- [soft→actual误差说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c58b463e15e2c41248dde459b94deeb02bd32cb/research/ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md)及其中绑定的既有整数化证明。

未从本次符号反转推断具体误差来源，未读取新数值原件或执行求解。新结论只关于固定有限生成律、明示公开信息和控制表类，不是共享生成器参数的全局最优定理。
