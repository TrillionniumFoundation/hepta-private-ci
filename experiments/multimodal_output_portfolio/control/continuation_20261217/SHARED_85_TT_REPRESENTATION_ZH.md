# 共享 85 参数策略对真实 TT 反馈的四状态表达障碍

## 1. 结论与适用对象

本页给出一个来自既有实际原件的结构性障碍：同一冻结 teacher 下，两个 prompt、同一原 gap bin 内的四个 count 状态，要求 TEXT 与 STOP 的偏好沿 count 向相反方向改变。原策略在所有 prompt 间共享同一个 count 系数，无法同时满足四个严格偏好。

这不是由参数数量推测容量，也不依赖新训练或积分。下文从原 q 区间直接证明四态的唯一局部 bounded-odds 最优反馈，再得到任何原策略至少一态的 normalized partition 损失严格大于 19/48300。它首先是四态最大局部残差结论；转为 root 值需另外计 TT 占用，见 §6。它不证明原策略无法胜过 static STOP。

对象是冻结 psi、理想实数运算下的原 actor 函数类、固定 eta=7/10 的 joint-root entropic 目标。F64 tanh/矩阵乘法/采样的统一误差尚未由此封闭；不把严格实数证明称为机器程序全域证书。一般递归 NDU 不由本页的 partition 线性混合公式覆盖。

本次实际工作只有 Git 原字节读取、JSON 解析、SHA256 与整数端点比较。没有执行 CDF、LP、actor、RNG、native、VM、Torch、训练或新数值 gate。原 1152 状态 q 运行及所有训练/候选结论不变。

## 2. 实际源码给出的受限特征

[S1] 是完整 147 参数 actor；policy 块 theta[42:127] 为 85 参数。按 [S2] 固定 psi，编码为 z=(tanh x0,tanh x1)，四 barrier 均 B=39/40，初始 gap 均 g0=log(1+exp(-7/10))。

TT 后、第三次 policy 前总剩余 6，decoder reserve 2，free remaining 4；调用 policy 先付 1，故实际特征中的预算/步数是 3/14、2/4，合法动作 T/A/I/STOP，mask=23。其他三通道 gap=g0、latest count=0。T 的 latest count 是第二次 refinement 的 count，不是累计 count。

将其他常量特征并入截距，四个合法动作各自的 raw score 恰为
\[
 a_j(x,g,n)=c_j+u_j z_0+v_j z_1+
 d_j\tanh g+e_j\tanh(B-g)+f_j\tanh n .
 \tag{1}
\]
实际 logits 为 ell_j=(3/2)tanh(a_j)，再在合法集合做 softmax。于是
\[
 \operatorname{sgn}(\pi_T-\pi_S)
 =\operatorname{sgn}(a_T-a_S),\qquad
 a_T-a_S=A(x,g)+\beta\tanh n,\quad
 \beta=\theta_{92}-\theta_{96}.
 \tag{2}
\]
beta 对所有 prompt、gap 共用。16 维原特征中 T-count 的下标为 10；预算参数的常量项没有被误当成剩余 4/14。

式 (1) 只描述 TT 子族的 raw 函数，不能把整个轨迹策略的参数维数改称 24。policy 的 V 列在此被 mask，但在前两次 decision 仍可能使用。

## 3. 四条原始记录与严格 q 区间

所有状态使用原 bin
\[
 I=(10^{-6},39/80].
\]
可在同一 prompt 的两个 count 状态选择任意同一个精确 g∈I 的内部；两 prompt 也可取相同 g。例如 g=1/4 只作为数学取点，仍使用原整 bin 包络，没有生成新 row、网格点求值或积分。原 q 区间对整个输入 bin 有效，而不是把 bin 中点当真实状态。

记录来自 [S5] 的原运行、[S6] child receipt、[S7]/[S8] prompt00/10。完整原 decimal 端点、catalog 引用、selector tuple、身份及下面有理外包保存在 accompanying witness JSON。下表单位均为 1/1000；为方便手核仅将原区间向外放宽。

| 状态 | prompt | latest n | qT | qA=qI | qSTOP | 原 Rlo high mask |
|---|---|---:|---:|---:|---:|---:|
| A0 | (-7/8,-7/8), target T | 0 | [502,542] | [601,602] | [561,562] | 1 |
| A1 | 同上 | 1 | [502,542] | [531,532] | [495,496] | 16 |
| B0 | (3/8,3/8), target V | 0 | [592,628] | [602,603] | [561,562] | 16 |
| B2 | 同上 | 2 | [592,628] | [684,685] | [638,639] | 1 |

这里 q 是含未来全部 count 尾、第三 policy/refinement/decoder 费用的预算势 normalized partition [S3,S4]，不是动作概率或原候选的 F。外部质量仍是固定 one-hot 平方对齐；T 覆盖旧 count，A/I 保留旧 T count。四态的 current count 均在原 family 内。

第三次 decision 后，T/A/I 都因预算而 forced-terminal，STOP 则直接完成并支付 decoder；没有剩余可优化的 policy decision。因此这些 q 正是同一固定 psi 任务在该节点的真实 terminal Bellman Q* 的共同预算势归一化，不依赖候选 continuation。它们不是更早节点或所有预算状态的 Q* 表。

原理想 killed/reset count-gap 密度对每个有限 n、g>0 为正；T 在前两次均合法且 bounded softmax 给正概率 [S3]。因此这些开 bin/count 组合有共同可达支持。精确单点本身为零概率；§6 使用整个 gap 区间，未把四个点当有正原子质量。

## 4. 不重解 LP 的唯一最优反馈证书

令 R=exp(3)，20<Rlo=20085/1000<R<Rhi=20086/1000。局部闭赔率类为
\[
 {\cal P}_R=\{p\ge0:\ \sum p_j=1,\ p_i\le Rp_j\ \forall i,j\}.
\]
每态最小 q 的动作记 i；按表依次是 T、STOP、STOP、T。令
\[
 t_*=\frac{Rq_i+\sum_{j\ne i}q_j}{R+3},\quad
 p_i^*=\frac R{R+3},\quad p_j^*=\frac1{R+3}.
 \tag{3}
\]
因为 i 的上端也严格小于其他动作下端，且 R>20，
\[
 t_*\le U_{20}:=\frac{20q_i^++\sum_{j\ne i}q_j^+}{23}.
\]
原区间放宽后的全整数证书是：

| 状态 | 23000 U20 | 23000(min other q lower − U20) |
|---|---:|---:|
| A0 | 12606 | 297 |
| A1 | 11526 | 20 |
| B0 | 13074 | 542 |
| B2 | 14569 | 105 |

故每个非最优动作均有 q_j−t_*≥m:=1/1150。对任意 p∈P_R，
\[
 p\cdot q-t_*=
 \sum_{j\ne i}(q_j-t_*)\left(p_j-\frac{p_i}{R}\right)\ge0.
 \tag{4}
\]
等式只有每个 p_j=p_i/R 才成立，所以 (3) 为唯一最优分布。这同时证明了四态 high set；并非只凭两动作排序或原 selector mask 推断，也没有重新枚举 corners/运行 LP。

## 5. 跨 prompt 矛盾及正的局部缺口

若同时复制四态最优偏好，则 A0 要求 A(xA,g)>0，A1 要求 A(xA,g)+beta*tanh(1)<0，故 beta<0。
B0 要求 A(xB,g)<0，B2 要求 A(xB,g)+beta*tanh(2)>0，故 beta>0。矛盾。

因此每套原 85 参数至少在一态，把唯一最优动作 i 的概率设为不高于其 T/STOP 对手 j。结论不靠 tanh 的有限 logits 上界不可达到：即使只要求四个严格排序，也已经矛盾。

还可定量。若 p_i≤p_j，赔率约束给另外两个动作概率至少 p_i/R，因而 p_i≤R/(2R+2)。由 (4)，
\[
 p\cdot q-t_*\ge m\left[1-\frac{R+3}{R}p_i\right]
 \ge m\frac{R-1}{2R+2}
 >\gamma:=\frac{19}{48300}.
 \tag{5}
\]
故对任意固定 g∈I 的内部，
\[
 \inf_{\phi\in\mathbb R^{85}}\ 
 \max_{s\in\{A0(g),A1(g),B0(g),B2(g)\}}
       [\,p_\phi(s)\cdot q(s)-T_R(q(s))\,]\ \ge\gamma>0.
 \tag{6}
\]
最后用 ≥ 是为允许 infimum 不达到。四个 q 的 exact domain 含于 [1/3,1]；在至少一态，局部 CE regret 严格大于
\[
 \frac{10}{7}\log(1+\gamma).
 \tag{7}
\]
正的共同预算势因子不改变同状态 regret。式 (5) 比只说精确 Rlo 表不可复制更强：它排除原架构在这四态同时任意逼近局部最优值。

## 6. 与 root 值的区别：占用条件及可证明的扩展

式 (6) 本身不是从四个零概率点推出 root 改进。下面明确所需的理想模型占用量；没有计算它的数值。

令 f^A_n(g)、f^B_n(g) 是固定 psi 下“强制先执行 TT”的两次物理核产生的第二次 latest count/gap 联合密度。策略 action 概率不吸收到 f 内；f 不是原策略在已经观察到 TT 后的条件密度。实际 TT 占用是沿途 action 概率加权的测度。取任一紧区间 J⊂I 的内部且长度>0，定义
\[
 M_A=\int_J\min(f^A_0(g),f^A_1(g))\,dg,\quad
 M_B=\int_J\min(f^B_0(g),f^B_2(g))\,dg,\quad M=\min(M_A,M_B).
 \tag{8}
\]
[S3] 的非退化理想核给 M>0。若只拥有抽象状态集合而没有该密度/可达性合同，就必须把 M>0 当额外条件，不能从 q 区间自行推导占用。

前两次 T 均处于五动作合法集合；任意原策略的 T 概率至少 a=1/(1+4R)。若 beta≥0，在 prompt A 的每个 g∈J 至少 A0/A1 一个错序；若 beta≤0，在 prompt B 每个 g 至少 B0/B2 一个错序。因此其真实 TT 占用加权 partition 改进至少 a²*gamma*M/16，而不是任取一个样本态的质量。

具体地，在四个 count/gap 子域将原策略替换为 (3)，其余历史保留原策略。这是同一固定 psi、mask、收费的完整可测反馈策略，不宣称仍属 shared85。TT 前已付8单位，TT 时剩6；预算势给 root 因子 exp(eta*14/100)。于是
\[
 Z_\phi-Z_{\rm override}\ge
 e^{14\eta/100}\frac{a^2\gamma M}{16}.
 \tag{9}
\]
这里 prompt 按原16个 heldout 均匀混合，使用 joint-root CE；不是平均 conditional CE。与同收费、可逐状态选择 P_R 的 rectangular 全反馈类比较，若上述理想密度合同成立，
\[
 {\cal C}_{\rm fb}^*-{\cal C}_{85}^{\sup}
 \ge\eta^{-1}\log\!\left(1+\frac{a^2\gamma M}{16}\right)>0.
 \tag{10}
\]
证明用 Z_fb*≤Z_override、对所有 phi 取 inf、Q≥0 且总费用≤.14，故 Z_fb*≤exp(.14 eta)。这里没有假定 shared85 最优参数达到。M 未经数值下界认证，(10) 不提供有实用大小的实际收益保证；它也不比较无 policy fee 的 static STOP。

(9)–(10) 只属理想 law、固定 per-decision fee 的模型命题。实际反馈实现增加的计算费用、数值拒绝或不同可观测域必须重新入账，不能由这个存在性 override 获得免费计算。

## 7. 一项交互特征即可消除本见证

保留原可见信息，新增一个特征
\[
 \chi(x,n)=z_0\tanh n.
\]
这是 prompt 与 count 的交互，不是读取 target、未来输出或改 scorer。给五个 raw heads 增加这一行会把 policy 参数85变成90；也可只为 T/STOP 加绑定系数。此处只给数学构造，不修改原源码/预算或启动训练。

令 t=tanh n，任取 lambda>0，设置
\[
 a_T=\lambda z_0(t-\tfrac12),\quad
 a_S=-a_T,\quad a_A=a_I=-\lambda.
 \tag{11}
\]
其实现只使用新 chi、旧 z0 与偏置；其余系数取0，V 列在此无关。

prompt A 的 z0<0；n=0 时 T 为正、STOP 为负，n=1 时相反。prompt B 的 z0>0；n=0 时 STOP 为正，n=2 时 T 为正，因为 tanh1>1/2、tanh2>1/2。A/I raw 恒负。四态赢家因此正确，且与 g 无关。

本见证还有有限参数的严格比较，不必只用极限。取解析指定的 lambda=40；这不是对原 lambda500 候选调参。由
\[
 \tanh(7/8)>2/3,\quad \tanh(3/8)>1/3,\quad
 \tanh1>3/4,\quad \tanh2>19/20,
\]
四态 winner raw 的绝对值都大于 (3/20)*lambda，其他三个 raw 为负且绝对值也大于该量。令 ell* 为一个 +3/2、三个 -3/2 的最优角点 logits，则
\[
 \|\ell-\ell^*\|_\infty<\epsilon_\lambda:=3e^{-3\lambda/10}.
\]
沿 logits 线段，令 d=ell−ell*，softmax 给
dE[q]/du=Cov(q,d)。由 covariance 的范围界
|Cov(q,d)|≤span(q)*span(d)/4≤epsilon_lambda/3，积分得到
\[
 0\le p_{40}\cdot q-T_R(q)<e^{-12}
 <\frac1{160000}<\frac{\gamma}{4}. \tag{12}
\]
相应局部 CE regret 小于 (10/7)*log(1+3/160000)<3/112000。

所用四个 tanh 界分别由 exp(7/4)>1987/384>5、exp(3/4)>65/32>2、e>27/10⇒e²>7、e³>20 且 e>2⇒e⁴>40>39 给出。e³>20 已包含于冻结赔率夹界；e>27/10 可由五阶正 Taylor 部分和163/60证明。因此 e¹²>20⁴=160000。所有不等式都是符号/有理推导，没有执行超越函数。

故这套有限90参数构造在四态的最大局部 partition 残差严格小于 gamma/4，而原85类的 infimum 至少 gamma。进一步令 lambda→∞ 可得新类在四态的残差 infimum 为0；有限权重比较已经成立。此构造不表示有限 lambda 精确达到 exp3 边界，也不表示逼近固定 Rlo 分布。

还可在有限参数下精确复制这四条 Rlo 反馈，而不假设 policy 已读取 target one-hot。令
\[
 z_A=-\tanh(7/8),\ z_B=\tanh(3/8),\
 \kappa_0=-z_A/(z_B-z_A),\ \kappa_1=1/(z_B-z_A),\
 v=\kappa_0+\kappa_1z_0.
\]
在这两个 prompt 上 v 恰为0/1；它在全部16 prompt 上不等于 target-V 指示器。v 使用旧编码与偏置，vt 只需旧 t 和新 chi。

置 \(t_1=\tanh1,t_2=\tanh2,\Lambda=1/t_1+1/t_2\)。对任意 \(1<\rho<e^3\)，令 \(a_\rho=2\operatorname{artanh}(\log(\rho)/3)\)，并设
\[
 d=a_\rho(1-2v)-2a_\rho t/t_1+2a_\rho\Lambda vt,\quad
 a_T=d/2,\ a_S=-d/2,\ a_A=a_I=-a_\rho/2. \tag{13}
\]
T 的 (bias,z0,t,chi) 系数明确为
\[
 a_\rho\big((1-2\kappa_0)/2,\ -\kappa_1,\
                -1/t_1+\kappa_0\Lambda,\ \kappa_1\Lambda\big), \tag{14}
\]
STOP 取其相反数，A/I 只保留所写偏置。四态 d=(a_rho,-a_rho,-a_rho,a_rho)，所以恰有一个 raw=+a_rho/2、其余三个=-a_rho/2；高低 logit 差为3*tanh(a_rho/2)=log rho。rho=Rlo 即精确实现四条原可行反馈；rho↑exp(3) 又给相同四态的局部最优逼近。所有系数是符号实数构造，没有执行 artanh、训练或参数搜索。

这只消除了已经证明的四态障碍，不证明全部1152抽象状态、其他预算/历史或自然任务可同时拟合；新参数若全局使用，也不保证保留原前缀策略。新特征的实际算术成本和训练合同另需冻结；不能把这个构造写成已训练收益、全神经全局最优或原轮的修复运行。

## 8. 现有结果应怎样解释

原85策略已看见当前 gap、voltage、count、prompt、budget 和 step。这里的缺口是 raw-score 对 count 的作用没有 prompt 交互，不能归咎于缺失这几个状态变量。更一般的信息态充分性仍沿原 encoder 合同，不因本页而自动满足。

四条证书来自同一原 q producer 的完整 future count law，并包含合法不同动作的终端费用。没有把原 lambda500 候选系数换成 statewise Bellman 系数。原 teacher 的一次SGD与 static 比较、原 lambda500 多轮仍 inconclusive 的记录均保持原状。局部架构缺口不能单独解释一次有限样本SGD的增益大小，也不证明 shared85 无法获得任何相对 static 的改进。

最小后续结构检验可固定式 (11) 的 lambda=40：新 chi 行系数 T=40、STOP=-40；旧 z0 行 T=-20、STOP=20；A/I 偏置=-40，其余系数0。只需对本四态验证新 feature/参数布局接线、机器数值误差与额外计算费用；实数残差包络已由 (12) 证明，无需搜索参数或重解原 LP。对原85类也无需另跑优化搜索来重证 (6)。该结构利用已读取的原 heldout q 事后设计；同四态的再次检验只属机制验证，不能当独立泛化评估。后续训练若需统计比较，须另冻结 fresh evaluation。当前没有新增这一计算，不搜索 lambda、不再抽样，也不把成功复制 high masks 视为全局训练验收。

## 9. 精确来源与可复核原件

| 标记 | 内容 | Git blob / commit |
|---|---|---|
| S1 | 原 actor；全文读，重点 _policy / _run | 39a098712a83959c9484a92588299a60b7d1aa37 |
| S2 | 冻结 teacher/参数/profile/目标计划；全文读 | d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c |
| S3 | TT q 数学合同，含真实支持域、费用和未来尾；全文读 | d8ee4b9331827d616a54bb7b65e64f4430b4283e |
| S4a | 同状态 q producer；全文读 | a993b9108233eb58cbfc4624df69d21478e052ac |
| S4b | 完整 count row 与 selection；全文读 | 68f9057a1fc04d9b8ec840e471480f11c480259f |
| S5 | 1152-state q 原件提交 | 60203a185844d76a0b9f99ce1b9e0b37145f3a0d |
| S6 | 原 child receipt；读取结构及16 prompt 身份 | 9ed3f17a2f21c0242ac9a70372889a73b7c30271 |
| S7 | prompt00 原完整 JSON；SHA256 32351bbc710f456b34356882f1d66b0b80719dafd76bf47f8875044f7e39087b | 36f59b1433e9c462f3ea08e67dd55347b7bdc960 |
| S8 | prompt10 原完整 JSON；SHA256 c986a9d29281b422342e3056c7b7f9f720eb4a318ae565a16004f16dad1c15f3 | 529571742758431bc8d394fcdae33e18096655d1 |

S5 原件目录：experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/bounded_class_partition/joint_subtree_tightening/tt_action_values/results/mac_20261217_v1/run_01/calculation/。

本页读取全部16 prompt 的原字节和 high-mask 结构，对 S7/S8 的四条 q 作逐字提取与精确有理外包比较。没有重新构造原168个LP或评估原积分；其余 prompt 数字不用于本定理。配套原记录为 [shared_85_tt_representation_witness.json](shared_85_tt_representation_witness.json)，Git blob c4beb1e15b571e27360a4363c42c68bac08067b6。
