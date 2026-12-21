# 原 κ 与附加基线限制：前瞻性的有限恢复筛选附录

## 1. 下一方法建议与旧结果分开

原科学任务要求三 law、八 context、四模态的96个位置满足原 κ，并保留原文本、域、公开信息、动作、参数与资源合同。既有 Phase I 额外要求全部质量不低于原 θ0。两层约束必须分开。

本附录只建议下一独立版本，不修改旧源码、INPUT、选择或失败记录。原L2三端点依旧按旧合同得到thetaF=null；下一建议不改写其不接受结论。

前稿 full_theta_text_subspace_and_law_error_v1/THEORY_ZH.md §5.1 的 \(b=\max(\kappa,Q_0)\) 针对已有增强Phase I。其不可行证书不能当成原κ-only问题的不可行证书。

新增源审：endpoint_data_core.py（Git5dbc45ca872243b91e313226c2dd7a67abc49b43）539–680，chunk334b97；l2_restoration.py（Git542e83a7e44e3110876f9c5a929a052cbdde7fcc）294–332及此前315–566，chunks f3dba4/986701。旧classify分开保存original_quality_pass和baseline_nonregression_pass，但progress/共同seed要求后者；旧模型target=max(kappa,q0)，并加96行硬 \(Ac\ge0\)。

## 2. 集合关系与严格反例

记H为本建议不改变的其他合同门：

\[
\mathcal F_\kappa=\{\theta\in H:Q_i(\theta)\ge\kappa_i,\ \forall i\},\quad
\mathcal F_{\rm aug}=\{\theta\in\mathcal F_\kappa:Q_i(\theta)\ge Q_i(\theta_0),\ \forall i\}.
\]

有 \(\mathcal F_{\rm aug}\subseteq\mathcal F_\kappa\)，且增强集可为空而原集合非空。

取 \(s\in[0,1/8]\)，两个非文本质量

\[
Q(s)=(1/2+s,\,9/10-s),\qquad
\kappa=(3/5,\,2/5),\qquad\theta_0:s=0.
\]

原问题对 \(s\in[1/10,1/8]\) 可行；但 \(Q(s)\ge Q(0)\) 的第二行要求 \(s\le0\)，使增强问题无可行点。其余模态可固定质量1、文本κ=1；每个物理叶质量相同，则该逻辑例子也不依赖law零支持。它不声称当前神经参数实现这条曲线，不替换项目κ。

令真实余量 \(m_i=Q_i(\theta_0)-\kappa_i\)，原约束等价于

\[
\Delta Q_i\ge -m_i.
\tag{1}
\]

正余量允许在仍满足κ的范围内下降；负余量要求补齐缺口。旧 \(\Delta Q_i\ge0\) 禁止使用全部正余量。最终仍应最大化原NDU；恢复原可行集范围不保证立即找到更好NDU点。

## 3. 四类门与原失败保持可追溯

| 类别 | 下一版本建议 |
|---|---|
| 原质量 | 全96个原κ；评分、阈值、三law不变 |
| 有效性/预算 | 原text/domain/动作和law/F32 box/L2/存储与运行边界保留 |
| 旧附加锚点 | 全96个Q−Q0、布尔与负坐标继续保存，不默认作新硬门 |
| 算法状态 | CELL_EXIT/PARTITION_CHANGED保留；实际有效域失效仍拒绝 |

沿用本轮半径1/8时，恢复的完整实际F32编辑仍锚定同一θ0，不能通过多次“每步≤1/8”扩大累计半径。轮数或半径的未来变化须独立合同。

原三端点仍没有通过完整原κ；去掉额外锚点不会使它们自动成为θF，也不在旧记录上重新选赢家。


### 3.1 已独立接收的真实分类支持什么

本次只读取已有独立数据接收器的分类与有理margin，不重新评分、分解ΔQ、运行模型或求解器。ROOT_NORMAL.json 正常原件为5702B，SHA256 a6a9829a354d296c7c18facbad1fca55d50b500cac63f5af6bbb4943492cfb69，Git ad14467dff81f9b5798a805e7a1650a216ee50a8；其绑定的 RATIONAL_AND_QUALITY.json 为946801B，SHA256 b415cd4da161ed5640e877ad07c69d380d580640182d1a67bc14556ff8850a1c，Git df9c573ffdab4f5eacdf1660ea7c2257a53f2ee7。该接收由ROOT执行，记录25774308个检查；本附录没有新增接收执行。

context沿原零起点编号；audio为modality 2，video为modality 3。下表计数直接来自保存的布尔分类。

| 原候选 | Q−Q0为负的位置数 | 其中仍满足原κ的位置 | 原96κ全过 |
|---|---:|---|---|
| λ=1 | 7 | legacy的context 5、6 audio，共2个 | 否 |
| λ=1/2 | 7 | legacy的context 5 audio，共1个 | 否 |
| λ=1/4 | 11 | continuous/fine64的context 7 video，及legacy的context 5 audio，共3个 | 否 |

λ=1另外5个下降位置均κ失败；λ=1/2另外6个、λ=1/4另外8个下降位置也均κ失败。除此之外仍有未下降却未补齐κ缺口的位置，所以不能把“下降位置”当作完整κ失败集合。完整保存分类摘录另存 SAVED_CLASSIFICATIONS.jsonl。

因此，附加nonreg门确实在当前数据中拒绝了一些原κ容许的坐标变化，但仅删除这道门仍不能得到一个完整κ可行的旧候选。这里没有判断这些差值分别由媒体、分配、codec或VJP误差造成；该归因需要另一个独立数据诊断。

## 4. 局部模型必须使用带符号 deficit

在实际基点 \(\theta_t\)，原质量约束的一阶模型为

\[
A_i c+t_{\rm slack}\ge d_i,\qquad d_i=\kappa_i-Q_i(\theta_t).
\tag{2}
\]

\(d_i\) 可以负。若只删实际Q≥Q0门，却仍用 \([d_i]_+=\max(\kappa_i,Q_i)-Q_i\)，则零slack时仍要求所有 \(A_i c\ge0\)。只删除96行显式nonreg也不够；RHS必须改变。

建议新模型：

\[
\|c\|_1\le1,\quad Ac+\gamma\tau\mathbf1\ge\widehat d,\quad
0\le\tau\le\tau_0,
\tag{3}
\]

不加全行 \(Ac\ge0\)。若需保守F64proposal，\(\widehat d\) 应是exact signed d的向上F64包围并保存证明；负值不能裁成0。采用别的表示时，独立证书仍须回到exact d，不能降低阈值。

取 \(t_0=\max(0,\max_i\widehat d_i)\)。dyadic尺度包含 \(\max|A_{ij}|\) 及 \(\max|\widehat d_i|\)，精确保存 \(\tau_0=t_0/\gamma\)。零系数是弹性锚点，但t0>0不是科学可行点。dyadic缩放保持表示明确后的模型集合；固定τ步长的轨迹不因此与旧模型相同，conditioning仍须独立观察。

48个正负系数加τ仍为97变量；96质量行、96非负parts、一个ℓ1和两个τ边界，共195行。固定16×16 sweeps只有49920 visits，低于旧74496；这不是收敛证明，仍须新源码/合同。

### 4.1 不能照搬旧slack证书的自动上界

对新c，精确计算

\[
\tau_{\rm req}=\max(0,\max_i(\widehat d_i-(Ac)_i)/\gamma).
\]

只有 \(\tau_{\rm req}\le\tau_0\) 才能沿用该上界。旧证明借助全行Ac≥0；现在去掉该限制后，上界不再自动成立。若不满足，应拒绝该proxy证书、保留锚点或求另一个有界proposal，不能偷偷扩大t0。

通过者可用canonical parts \(u^+=\max(c,0),u^-=\max(-c,0)\)，向上F64包围τ_req，再对195行做exact验证。记 t*=min γτ 为未缩放的slack最优值，固定模型的dual下界为

\[
t^*\ge\max(0,\lambda^\top\widehat d-\|A^\top\lambda\|_\infty),\qquad
\lambda\ge0,\quad\mathbf1^\top\lambda=1.
\]

这只属于signed represented模型，不是实际质量证书；本附录没有计算新点积、LP或dual。

## 5. 文本结构、模型证书、实际筛选分别负责什么

文本采用前稿证明的四块逐字冻结：adapter_w/b、head0_w/b，保留291920 word，仍有535203自由坐标。在固定输入/后端下，它保留全部19个文本emission和73叶文本质量；不保证其他κ、NDU、domain或法则不变。

以坐标投影P把方向基变成PB，范数和逐坐标headroom不增，但必须重新绑定 \(G^\top PB\)。不能求解后清零参数再沿用旧 \(G^\top B\) 证书。四块应直接复制原checkpoint字节，避免数值加零冒充bitwise冻结。

这个mask与48方向span是下一候选生成方法的限制，不是原科学问题的新约束。mask内没有找到可行点不能证明全参数问题无解；本文证明的是保留文本的充分结构，不声称这535203维包含所有需要的可行方向。

共同恢复只解决找到原κ可行起点，筛选不读NDU或heldout。模型证书只验证小型线性模型；实际筛选只相信完整codec/law和F32端点记录。三者没有互相替代关系。

## 6. 一个明确、前瞻固定的有限菜单

建议首个新版本保持一轮，预先固定：

- K=1个proposal；同一原θ0、原八个train context和三law；
- λ按1、1/2、1/4固定顺序，三个端点全部实际评估并保存；
- 48个原native VJP可作为同一θ0的已绑定输入；不冒称在新点求得的Jacobian；
- 采用text投影基并重算全部2304收缩，原norm/basis条件及最终F32范数门保留；
- 新195行模型固定16×16 sweeps；系数和约束证书另记录有穷工作；
- 不自动追加轮数，不增加原模型/codec菜单或默认提高CPU/wall/内存帽；
- 若未来进入第2轮，必须另固定新基点、真实梯度/forward成本和累计半径；旧θ0 VJP不自动成为新点导数。

这是方法规格，尚无新可执行source/PROCESS或运行授权。具体预算必须按实际新实现核定；减少模型行数不等于测得运行更快。

### 6.1 只按原κ定义违反度

在所有原law可用、其他硬门通过的端点，定义exact rational

\[
v_i(\theta)=[\kappa_i-Q_i(\theta)]_+,\quad
V_\infty=\max_i v_i,\quad V_1=\sum_i v_i.
\]

不使用max(κ,Q0)定义违反度。原96个Q−Q0仍完整报告。若某law unavailable，保留全部None位置并拒绝候选；不把缺值算零。domain/text/box/norm失败也独立报告，不用较小违反度掩盖。

若原基线 \(V_\infty(\theta_0)=0\) 且其他门通过，直接选θF=θ0，跳过恢复；不能沿用旧版本“infeasible-start必须正缺口”的断言。

### 6.2 单轮的确定性筛选与merit

对不满足原κ的基线，记 \(H_0=V_\infty(\theta_0)>0,S_0=V_1(\theta_0)\)，预先固定 \(\gamma_f=1/16\)。候选通过其他硬门后，还需

\[
V_\infty\le H_0,\qquad
V_\infty\le(15/16)H_0
\ \text{或}\ 
V_1\le S_0-H_0/16.
\tag{4}
\]

这是本文自定的有限可行性filter-style规则，不是原Fletcher–Leyffer算法实现。常数须在新实验前冻结，不能根据heldout或本次候选结果后调。

在通过者中最小化固定元组

\[
(V_\infty,V_1,\|\theta-\theta_0\|_2^2,\text{λ ordinal}).
\tag{5}
\]

第三项使用实际F32编辑的exact平方和。恢复选择不使用NDU、均值收益或heldout，因此后续两目标可以共用同一θF。

若候选达到 \(V_\infty=0\)，式(4)自动成立；它没有因旧基线不回退而额外排除真实原可行点。其他有效性和范数门仍不可省略。

## 7. 能直接证明的有限性质与状态

式(4)通过时，exact merit \((V_\infty,V_1)\) 必严格字典序下降：若第一分量下降则已成立；若第一分量相等，第一支不可能成立，第二支使V1至少下降H0/16。该证明不要求模型光滑，也不要求每个Q都不下降。

固定三个端点、固定次序与exact比较使选择确定，不依赖浮点误差容忍或后来观察。没有被过滤的失败/不可用端点会被删掉。

结果状态应分开：

1. 无端点通过硬门和式(4)：NO_ACCEPTED_RESTORATION_STEP，thetaF=null。
2. 最佳通过者仍 \(V_\infty>0\)：ACCEPTED_INFEASIBLE_RESTORATION_STEP，保存checkpoint但thetaF=null，不启动双目标臂。
3. 最佳通过者 \(V_\infty=0\)：FOUND_COMMON_KAPPA_FEASIBLE_SEED，才提供共同θF。
4. 输入、预算、传输或运行未完整：记录相应未完成/失败/UNKNOWN，不伪装成科学不可行或正常完成。

只有有限接受/停止性质获此处证明。一次没有找到θF不证明原可行集为空；一次找到也不证明NDU全局最优。实际耗时、正常终态和完整端点menu仍靠ROOT的原运行合同接收。

## 8. 只有共同θF后才比较两个目标

共同恢复选择只用原κ违反度和实际编辑大小，不使用mean或NDU；所有方法成本按共同前处理记录。若θF存在，两臂须从其完全相同字节出发，使用同预算、同原κ/三law/实际质量定义和预先固定的候选菜单。

可行阶段中，原κ持续作硬门；不把Q≥Q0或Q≥上一点默认加回。NDU臂的接受需要其原profile的真实NDU改进；若使用区间证书，候选下界大于当前上界是严格改进的充分条件。mean臂按原mean目标选择，另完整报告其所有候选的主NDU，以保持强mean比较。

继续同时报告θ0、共同θF、mean推荐/强mean家族及NDU推荐。原θ0若不满足κ，其较高utility不是一个可部署的原可行基准，也不能从报告中删去。若两臂继续用文本子空间，应使用相同mask；若重新开放adapter/head0，必须重新接受实际文本门，不能沿用冻结保证。已有heldout曝光历史保留；新旧heldout均不参与本附录的恢复、选步或菜单设计，后续评估只针对预先固定端点。

## 9. 固定媒体LP证书须标明所证问题

保持媒体时，实际policy叶分布是simplex的子集。对每个context/law：

- 原任务用 \(b=\kappa\)；
- 既有增强Phase I用 \(b=\max(\kappa,Q_0^L)\)。

\[
\lambda\ge0,\qquad
\lambda^\top b>\max_\ell\lambda^\top q_\ell
\tag{6}
\]

排除的是相应b的固定媒体问题。对增强b成立，不一定对κ成立，不能越级推出原任务无解。

各law分别任意simplex是共同policy的外松弛；强制三law同一分布并取max_l b是额外方法限制。后者不可行不证明原三law耦合无解；叶LP可行也不保证115参数、公开信息、Hamilton/fine64或参数帽可实现。本附录未算新的LP或λ。

## 10. 与经典filter的关系及限制

Fletcher–Leyffer把目标改善与约束违反度改善分开作为接受的依据；其研究问题假设目标与约束两次连续可微。这里借的是区分目标与可行性改善的思想，不移植其SQP或光滑全局收敛结论。原文及作者所在大学的出版记录可核标题、出处与前提。genui{"citation":{"refs":["turn612805174search0","turn612805174search6"]}}

本repo的F32、贪心文本、整数媒体codec和Hamilton cell不满足通用的全域C²前提。本文共同Phase I还特意用两种质量违反度作有限筛选，以保持恢复起点与两臂目标无关；它不是经典filter算法的直接实现。

参考：Roger Fletcher and Sven Leyffer, *Nonlinear programming without a penalty function*, Mathematical Programming 91(2),239–269(2002), DOI [10.1007/s101070100244](https://doi.org/10.1007/s101070100244)。[大学出版记录](https://discovery.dundee.ac.uk/en/publications/nonlinear-programming-without-a-penalty-function/)；[原文PDF](https://citeseerx.ist.psu.edu/document?doi=2b010cefc5e40fa3d4897d84e58d8d6e8d4be27a&repid=rep1&type=pdf)。

## 11. 下一实现必须显式分版本的字段

新source、INPUT、receiver和报告应分清：

- original_kappa_margin与original_problem_feasible；
- baseline_nonregression_margin及其report-only身份；
- signed_original_deficit、represented_rhs及有向舍入证明；
- proxy_elastic_feasible与actual_scientific_feasible；
- filter_step_accepted与common_feasible_seed；
- CELL_EXIT/PARTITION_CHANGED诊断与真正domain失败；
- 本轮/累计参数距离、模型/solver/codec预算和全部端点来源。

不能给旧receiver输入新schema并绕过其max(κ,Q0)断言；也不覆盖旧NO_ACCEPTED结果。本附录没有新增科学执行、代码运行、AST/import、H或ref变更，后续源码和具体请求仍由ROOT审核并唯一发起。
