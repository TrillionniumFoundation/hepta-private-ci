# signed-slack、单侧余项与两轮 288 坐标诊断的独立静态审阅

## 结论与审阅边界

**主代数成立；三个通用表述需要补充条件。原两轮结果保持原判定，尚无共同可行的 θF。**

N 的 THEORY 372a95e7c4de3e45caefd69d4ba7c32ae0a820b0 正确区分了完整评价三个步长、其中至少一个共同可行、三个步长全部共同可行。signed b、单侧余项、固定目标半步 LP 与 proposal/coverage 分解也正确。两个诊断程序完整保留原96行、三law、三个端点和原选择规则；未发现以正部替代 signed κ 差、删去最差视频行、或把经验余项声明成未来保证的实现问题。[T1,P1,P2,R1,R2]

需补的条件是：

1. 固定 A/E 后，单个步长给出的线性不等式是半空间交，还须与提议域 C 相交。只有 C 本身凸或多面体，才能相应声称代理域凸或为多面体；精确球约束不自动是普通 LP。
2. text 的 a=b=E=0 需要当前 anchor 已满足 Q=κ、声明域内真实文本质量不变，以及代理行明确为零。单凭“输出恒定”不能推出 b=0。
3. 原 H/S filter 的严格势函数下降限于 H(anchor)>0 的未完成恢复阶段。H=0 已经共同质量可行，不能继续声称每个被接受零步都严格下降。

这些补充不改变诊断的数值结果，也不给旧失败增加容差。MINIMAL_CLARIFICATIONS.json 提供对固定 THEORY 的精确替换建议，未修改其原 blob。

本次是 T 对 N 的数学与源码的独立静态审阅。已全文读取两套诊断源码、输入、执行合同、执行回执及中文分析；完整接收并核两份大型 RESULT 的字节身份，按原字段读取总体、失败分类、focus、保留状态和结构记录。没有重新执行诊断函数或计算288个分数。实际计数、数值结论来自原正常回执，不能给 T 记第二次算术执行信用。没有 H、模型、VJP、Gram、LP、codec、科学脚本、Python import/AST/compile、测试或 ref 操作。

## 1. 固定对象与身份链

每个坐标 i 是固定 law/context/modality 位置，共3×8×4=96行。三个law为 continuous_q、fine64_q、legacy_hamilton16。全部保留原κ，不能把当前anchor质量、原q0或max(κ,Qanchor)偷换成阈值。

固定同一anchor \(\bar\theta\)、原球心θ0=677ddee8…、四保护块及提议域C。名义方向 \(d=Bc\)，保存的线性增量 \(a_i(c)=(Ac)_i\)。实际序列化候选为 \(\theta_\lambda(c)\)，\(\Lambda=\{1,1/2,1/4\}\)。乘加、box投影、F32 RNE、保护字节copy和真实媒体/分配行为均属于实际映射；不能无条件把它等同于实数直线 \(\bar\theta+\lambda d\)。

| 记录 | 分析anchor | 原实际选择 | 状态 |
|---|---|---|---|
| 父轮P1/P2 | d0827d…，原79/96 partial | 接受half，得到5f668da… | 80/96，θF=null |
| R2的R1/R2 | 已接收5f668da… | 三候选均拒绝，selected=null | 保留80/96，θF=null |

θ0球心未随anchor改变。R2源以完整前驱endpoint的96个Q/κ/q0对应当前anchor，不只比较名称或H/S；本轮cold另绑定ROOT接收657646…，没有把前驱d54a…当成本轮证明。[R1,R3]

## 2. 一个共同步长的充分条件

设对声明域内实际候选有有效的一侧界
\[
Q_i(\theta_\lambda(c))\ge Q_i(\bar\theta)+\lambda a_i(c)-E_{i,\lambda}(c),
\qquad E_{i,\lambda}(c)\ge0.
\]
记 \(b_i=\kappa_i-Q_i(\bar\theta)\)。则
\[
\lambda a_i(c)\ge b_i+E_{i,\lambda}(c)
\Longrightarrow Q_i(\theta_\lambda(c))\ge\kappa_i.
\]
证明是将右端代入下界。一个共同checkpoint要求
\[
\exists\lambda\in\Lambda\quad\forall i\in\{0,\ldots,95\}.
\]
不能替换成 \(\forall i\,\exists\lambda_i\)：后者可能将96行的通过拼在不同checkpoint上，不能形成单一θF。

定义
\[
C_\lambda=\{c\in C:\lambda a_i(c)\ge b_i+E_{i,\lambda}(c)\ \forall i\}.
\]
至少一个菜单点满足该充分条件等价于 \(c\in\bigcup_\lambda C_\lambda\)；三个点都满足则为 \(\bigcap_\lambda C_\lambda\)。完整评价三点不把实际问题改成交集。交集为空不能推出并集为空，更不能推出原神经问题不可行。

\(\Lambda_{\rm cert}(c)\)为空也不推出真实三点全失败：界可保守，保存模型可能未利用有利余项。实际全门通过的点不能因proxy flag=false改判。

当E对c固定且A固定时，质量条件线性，但仍须保留C。若球、box、保护已由B及L1域的证明保证，可使用相应有限线性模型；若直接加入一般二次球约束或硬codec条件，则不能只靠命名“LP”消除它们。有限并集一般非凸；一次普通LP针对一个预定λ，不等价于搜索整个并集。

当前原filter为 \(H'\le H\) 且 \(H'\le15H/16\) 或 \(S'\le S-H/16\)。在H>0的恢复阶段，真实全部96κ通过意味着H'=0，故自动满足此H/S条件；仍须text/domain/actions/protected/原范数及规定cold。filter约束尚有缺口的partial更新，不用过门数量替代最坏缺口。[T1,Φ1]

## 3. signed slack 与步长轴

若非负E_i确实统一覆盖当前菜单，置u_i=b_i+E_i。对固定方向，
\[
a_i>0:\lambda\ge u_i/a_i;\qquad
a_i<0:\lambda\le u_i/a_i;\qquad
a_i=0:u_i\le0.
\]
除以负系数必须反向。b>0的恢复行可能要求较大步长；b<0的退步方向可能要求较小步长，不存在一般“越小越安全”。

若所有零系数行满足u≤0，定义
\[
L=\max(0,\max_{a_i>0}u_i/a_i),\qquad
U=\min_{a_i<0}u_i/a_i
\]
（空上界取+\(\infty\)），可认证的固定步长恰为
\(\Lambda\cap(0,\infty)\cap[L,U]\)。该结论只适用于给定方向及有效常数E；E随λ或c变化时不能直接沿用区间形式。

若另要求三个点全部满足，正确门为
\[
a_i\ge\max\{u_i,2u_i,4u_i\}
=\begin{cases}4u_i,&u_i\ge0,\\u_i,&u_i<0.\end{cases}
\]
换成 \(4(\max(b_i,0)+E_i)\) 总是更强，会取消负b代表的既有余量。它是额外方法限制，不是原κ的等价写法。

text行不能从菜单删除。只有anchor文本质量恰为原κ、整个声明提议域的实际文本质量恒定、且保存模型明确零行，才能取a=b=E=0。任一前提缺失就按真实b/a保留；不能凭保护块名字补造事实。对已严格恒定的等号行人为加正E造成代理无解，也不证明原text门无解。[T1]

## 4. 一次 LP 针对半步，不等于证明未知误差

预先固定 \(\lambda_*=1/2\) 后，可以研究
\[
\min t,\qquad \lambda_*Ac+t\mathbf1\ge b+\widehat E,\quad
\|c\|_1\le1,\quad t\ge0,
\]
连同原提议域、保护、box与原θ0剩余半径的合法实现。

t仍是原质量单位。若数值行除以λ*，t同样除以λ*；γ和正行缩放后必须回到原单位不等式核验。exact b与提交时upward RHS不能混成同一个t0或证书。

若Ehat来自历史观测，它仍是经验提议。精确t=0只证明保存模型；t>0仅说明弹性系统，不证明原门已满足。solver的optimal或极小t不能替代这一区分。父/R2源保留极小负有理数，正确。

固定目标半步修正“按全步补缺口，再缩为半步”的设置，但不保证容量或真实可行。把旧方向加倍会把新半步推回旧全步附近；旧全步已有实际失败。新目标步长必须与真实误差、分配结构及原域一起处理。

若新合同仍声明完整三点评估，不论目标LP状态如何，都必须保存三点实际门及原筛选。分别为三步长解LP是三次调用和另一预算，不能放进原一次LP计数。删减视频行或为某个目标臂加预算，都不属于本方法的等价修复。[T1,P2,R2]

## 5. 有效余项与经验余项

### 5.1 条件 Taylor 推导

令 \(\varphi_i\) 是在整条声明线段及候选域内定义的同一个参考函数，且
\(\varphi_i(\bar\theta)=Q_i(\bar\theta)\)。令 \(g_i=\nabla\varphi_i(\bar\theta)\)，\(z_\lambda=\bar\theta+\lambda d\)。假设有足以应用Taylor下界的二阶正则性，且沿声明域
\[
|g_i^\top d-a_i|\le\delta_{A,i}(d),\quad
\|D^2\varphi_i\|_{\rm op}\le L_i,\quad
Q_i(\theta_\lambda)\ge\varphi_i(z_\lambda)-\varepsilon_{{\rm phys},i}.
\]
则
\[
Q_i(\theta_\lambda)\ge Q_i(\bar\theta)+\lambda a_i-
\left[\lambda\delta_{A,i}+\tfrac12L_i\lambda^2\|d\|^2+
\varepsilon_{{\rm phys},i}\right].
\]
这是合法一侧界；若需E≥0，应使用有根据的非负上界。各项前提不能省略。

δA不是“已存A所以为零”；它连接声明的参考导数、方向Bc和represented收缩。εphys要覆盖实际参数形成/写入、反馈、媒体质量、codec、分配律、公共信息结构及适用域，不能只计浮点乘加。先有 \(\|\theta_\lambda-z_\lambda\|\le r_\lambda\)，且同一参考函数在舍入邻域Lipschitz常数M、硬输出一侧误差εcodec有效，才可进一步取Mrλ+εcodec。

固定点F32-primal/F64-adjoint一致性不提供uniform Hessian。在每个扰动点重新capture/detach可能换参考函数；hard codec、Hamilton和min/分支边界也不能默认光滑。论文保留了这些限制，没有把旧功能验收扩大成未来真实质量保证。

若有效界写成 \(E_i(\lambda)=e_{0i}+e_{1i}\lambda+e_{2i}\lambda^2\)，e2≥0，则充分条件为
\[
e_{2i}\lambda^2+(e_{1i}-a_i)\lambda+(b_i+e_{0i})\le0.
\]
只在常数真实覆盖的域内成立，不能用三个观察点事后拟合后跨离散跳变。

### 5.2 后验量与可证伪出口

令 \(R=Q_{\rm new}-Q_{\rm anchor}-\lambda a\)。无论E是否有效，都有
\[
Q_{\rm new}-\kappa=(\lambda a-b-E)+(R+E).
\]
proposal_slack与coverage_slack之和必须等于actual margin。两者均非负才可由这个充分判据推过门；真实过门而proposal负时，以真实事实为准。

\(E^{point}=(-R)_+\) 和 \(E^{menu}=\max_\lambda(-R)_+\) 在已知点上覆盖是定义造成的，不是预测表现。它们没有跨anchor、方向或cell的自动效力。未来coverage<0应原样报告经验规则失效，不能改κ、加容差或删行。

“统一覆盖当前三个固定点”与“统一覆盖以后整个系数域”量词不同。缩放经验E使其在零方向消失，是新的误差形状假设。R2最差行三个已保存余项足以反驳“这三个点的余项按λ同比分缩小”，但不能推出任意正步都会跳。[R2]

## 6. Hamilton、公共分区与冻结权重

对同一canonical物理叶，单模态质量恒等式
\[
\Delta Q=\sum_\ell p_{1\ell}(q_{1\ell}-q_{0\ell})
+\sum_\ell(p_{1\ell}-p_{0\ell})q_{0\ell}
\]
成立，交叉项归入第一项。若p0/p1为同一有限叶集合上的概率分布，
\[
\left|\sum_\ell(p_{1\ell}-p_{0\ell})q_{0\ell}\right|
\le(\max q_0-\min q_0)\mathrm{TV}(p_1,p_0).
\]
证明利用概率差总和为零，再以q0区间中点居中。这是可用的分解形式，不是本次诊断已经计算过的M/P因果份额。

当前五动作allocator每动作base quota=1、总额16时，残余配额是11。固定实际输入概率、floors k和winner集W的充分条件包括
\[
k_j\le11p_j<k_j+1,\quad
11(p_i-p_j)\ge k_i-k_j\quad(i\in W,j\notin W),
\]
并遵守真实tie规则：小索引优先时，i>j的winner/nonwinner比较必须严格。还须固定剩余winner数、合法动作和正常化约定。不同k/W也可能形成同一最终counts，这个分支域不是所有相同counts的精确全集。

仅冻结policy权重并不能固定p：媒体输出变化可经feedback、flow、shared state进入相同actor。public partition UNCHANGED只说等价类成员未变，也不固定概率。只有对应物理拓扑、所有实际动作节点counts、chance和合法动作都固定，才可推legacy叶law固定。要讨论递归全局NDU，还须公共条件信息/分区合法且固定；固定legacy law仍不能消除媒体/codec和代理误差。

参数空间的线性化cell条件不是充分证明，除非其非线性/舍入误差也受控。新mask改变子空间时，应重算所需归一、收缩与真实端点，不能用旧Gram充作新模型。只搜索一个cell的无解属于额外方法限制，不能外推神经全域不可行。[T1,R2]

## 7. 两轮真实记录对下一方法的约束

以下均为已接收原件的读取，不是T新算术。

| 轮次/λ | 模型过门 | 实际过门 | 原filter | Hamilton变化 |
|---|---:|---:|---|---:|
| 父轮1 | 86/96 | 81/96 | false | 72/72 |
| 父轮1/2 | 79/96 | 80/96 | true | 26/72 |
| 父轮1/4 | 79/96 | 79/96 | true | 0/72 |
| R2的1 | 92/96 | 86/96 | false | 46/72 |
| R2的1/2 | 80/96 | 79/96 | false | 32/72 |
| R2的1/4 | 80/96 | 79/96 | false | 29/72 |

父轮half全部16个真实失败在缩放模型里已不足。R2的half/quarter也各有16个此类失败：continuous/fine64各七项audio与context2/video。R2全步十个实际失败则全部发生在预测非负的位置。步长提议不足与不利实际余项可以同时存在，不能拿一种替代另一种。

R2模型仍有四个约10^-24的严格负margin，实际恰被有利余项补上；不能把92/96写成精确96/96。父轮约1.36e-22的总模型缺口也不能写成零。源码没有以容差抹去这些符号。[P2,R2]

### 7.1 最差视频行不可丢弃

R2三点共有的唯一最差位置是legacy_hamilton16/context2/P14_03/video（index75）。原记录
\[
b=-6077/204550963200<0,\qquad a>0.
\]
该行在anchor本来可行，三点模型都预测过门；实际margin却分别为
\[
-65939/136367308800,\quad-137/283115520,\quad-65693/136367308800.
\]
因此这不是“半步未补完旧缺口”，而是已有裕量被实际变化耗尽。只对16个模型短缺行增大恢复步，不能保证这行安全。

ROOT原算术给三个H约4.83539644e-7、4.83901412e-7、4.81735693e-7，均高于anchor H≈1.87221814e-8，全部不满足原filter。过门数提高到86不改变判定。保留点仍为5f668da…80/96，θF=null。[R3,R4]

该context九个after-count向量在三个步长下相同；节点1、2、3、4、7、8均从[3,2,2,3,6]变为[3,3,2,2,6]，其余原已相同。单节点这次交换TV=1/16是纸面结果，不是整个73叶law TV。诊断尚无完整逐叶p/q分解或原始actor概率/tie margin，不能说Hamilton是唯一原因、anchor恰在边界，或任意更小正步都会发生同样变化。[R1,R2]

### 7.2 最小后继接口建议

这里只列前瞻合同必要项，不运行新实验：

- 绑定同一真实anchor、96行canonical ID、原κ、θ0、保护块、text等号与实际F32候选形成规则。
- 预先固定一个目标λ、经验E来源/公式、一次LP的单位及预算。不能观察新结果后再在Epoint/Emenu中择易。
- 按已声明规则保留三端点与全288位置；不得只留成功行或丢最差视频行。
- 每行保存b、a、λa、E、proposal、coverage、actual margin，分别标记represented模型、经验覆盖和实际门。
- counts、public aliases、概率正常化及物理叶匹配各自留证。仅冻结policy参数时明确counts未获保证。
- 全96原门与原H/S、半径、text、冷验决定接受；旧negative、partial、UNKNOWN不回写。不新增heldout选步或隐藏目标臂预算。

## 8. 源码和回执静态核对

父源35c0fa86…与R2源0d0091f7…已全文审读。

| 代码链 | 结论 |
|---|---|
| qualityTable | κ门、q0诊断、96顺序、符号和H/S分开；无附加nonreg门 |
| 原件准入 | 全bytes/SHA、固定输入、manifest到消费文件、前驱/当前ROOT接收分别绑定 |
| 三点循环 | λ与checkpoint固定，三law×8context×4modality全部进入 |
| 误差分解 | P=λa−b，R=ΔQ−λa，M=P+R；缺口新增/救回恒等式正确 |
| 后验reserve | Epoint、Emenu及两个slack保存；明确不推future uniform |
| counts/partition | 全九节点与前驱endpoint连接；root、跨context child、局部分区分别检查 |
| 选择 | 原hard gates、filter、H/S/norm/order；本轮真实null保留 |
| 调用范围 | 既有JSON诊断，无模型/VJP/Gram/LP/codec/H/ref调用 |
| 预算 | 合作wall与操作/字节/整数位帽；不冒称OS CPU/RSS强制 |
| 历史 | 合法0-byte stderr的计算前准入修正保留；未执行草稿与旧失败不改 |

TEXT_CHANGES的24处文字替换已由T机械正向/反向重建，与两个完整源逐字相等；没有eval诊断表达式。两份RESULT的大整数算术、54,156/48,373检查及wall仍是原作者回执，不记为本peer运行。本包不增加数值验收成功。

## 9. 可采用结论与未闭合事项

补充C/text/H>0三个条件后，可采用THEORY的充分条件、signed区间、半步LP原单位与余项分层。它们是条件化方法论，不是已找到θF、已证明有效uniform E、方向存在或有限轮恢复。

本次不重证神经VJP/Gram，不给全参数域Hessian/codec-TV界，不作媒体/分配因果归因，也不证明原非线性不可行。全部96κ和最差视频行保留为原硬门。下一实际合同仍需完整源码/菜单/预算事前冻结，由ROOT唯一决定执行。

## 原件索引

- [T1] THEORY372a95e7c4de3e45caefd69d4ba7c32ae0a820b0；DEL8d69022a8fb752637df82c4510f4a464d6ebbb58。
- [P1] 父RESULT9103dcae162827e9be1d513666821da39da586d4；DEL e5f86fc5414c4c565b284e9d237d026aa70b93f1。
- [P2] 父分析23add8575fc2bd62f17c7f58a91d3265892a8abf；源35c0fa86e376514bc2a7346779bad8f81e31c5be；回执a421323effa741969b3dc5f47c80a3662a68af6a。
- [R1] R2 RESULT59c11984c56c5c7fce32db992f5faccd224748a3；DEL85c30907eb92d4ef6f494497d55663b641aa9ba1。
- [R2] R2分析392c56d4267452b9fa74105e7abebe2376a6c280；源0d0091f75446197239dfaae303b7e5d725f8b458；回执dda09e54e5518eaf7ecc4d15c6e7160a33313d56。
- [R3] ROOT完整R2接受657646740977280314a49d2e1c07ccd8d233c18a。
- [R4] ROOT原算术375cef9b174d6ae45d6d27a830ca2663900c3fc5。
- [Φ1] 既有势函数全文审阅72a25cc9187101e44e30a4a2ff54b3fe70fca72e；DEL b70ac7f34c4f3db13a021c9ce098486e36d3477e。

本包仅正常不可变Git发布，未声称新文件已物化至本地或任何branch tree。
