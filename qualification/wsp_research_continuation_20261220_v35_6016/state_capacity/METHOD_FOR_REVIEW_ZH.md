# 固定保存对偶的状态错误容量检查：冻结准备

2026-12-20。key: wsp601614-b49-state-capacity-20261220-v1。仅源码/协议准备；当前0次数值执行。依据已保存 outer RESULT、原 INNER_ROWS、全部2271条 RHS_TRANSFER_TERMS 和根节点独立标量复核。此检查不求新lambda，不重新累计原g，不读取H或权重。

## 1. 两个必要外域与两个参数域

状态身份、原2271目标、mask、first-legal、固定Q0..3和H全部继承原 protected2271。记x=B−B0，d0=B0−R_B，eta=1/2。原4640个对偶行包括每状态2行与98个硬盒行。所有lambda与g均使用此前实际输出并经完整SHA绑定。

C：理想sigmoid、零margin first-legal目标的闭必要外域。
N：指定已资格native B49链、固定保存Q0..3、相同H的必要外域。它不包括NumPy exp，也不包括任意Q147或改变body/Reset后的Actor。

原R4域使用已保存可用B49半径平方rho2，Delta_R4=g−rho2/2。删除R4但保留eta盒的域使用根节点已独立证明的 ||d0||<1；49维盒内 ||x||≤7/2，故 f=||x+d0||²/2<81/8。采用保守 Delta_box=g−81/8。两套阈值复用同一容量，不新增参数候选或科学arm。

原外域严密包含证明和native误差已分别审阅并实际验收；本检查只核既有资格与身份，不把实际有限测试当作全域误差证明。actual_FP_exclusion_admitted及NumPy_Actor_exclusion_admitted保持false。N下的状态下界必须明确称“指定native B49 + 保存Q合同”。

## 2. 固定弱对偶到状态错误

保存的必要外域是 Ax≤b，lambda≥0，g=inf_x[f(x)+lambda·(Ax−b)]。对任何允许参数：
lambda·(Ax−b)≥Delta。
98个硬盒行的加权残差≤0，因此所有状态正违反量之和至少Delta。

每个状态理想logit z=z0+h·x，对上下行定义
F_s(z)=lambda_L[ell−z]_+ + lambda_U[z−u]_+。
该状态实际正确 ⇒ 其必要行全满足 ⇒ F_s=0；反向不成立。必要外域已闭化strict端点，不能据它可行推实际tie可行。

对任意错误状态集合W，Delta≤Σ_W C_s，只要C_s≥sup F_s。状态计数单位保持原状态身份；alias、多个world、重复观测不合并。无正lambda的状态容量为0，但仍属于2271分母。

## 3. 复用reserve恢复L1，零H读取

旧prefix已实际逐状态核验 r_s=Σ49|h_j|epsilon_j；INNER_SUMMARY保存全部49个epsilon_j恰为2^-25，bias亦在49维内。故
||h_s||1=2^25 r_s，
z_minus=z0−eta*2^25*r_s，z_plus=z0+eta*2^25*r_s。
本次核全部49个epsilon原字段、原prefix计数、原source/input绑定，读取旧r与z0；0新H解码、点积或norm求和。

原dyadic cut为L80/2^80与U80/2^80，旧MU=2^-16、端点宽上界w=2^-64。C使用
ell_C=L80/2^80−w−MU，u_C=U80/2^80+w+MU。
N再使用旧实际RESULT精确K：
ell_N=ell_C−K，u_N=u_C+K。
RN32 reserve不再留在必要外域中；不能把旧内域容量当真实目标错误数证明。

F_s是凸分段仿射函数，因此C_s=max(F_s(z_minus),F_s(z_plus))。每状态、每外域固定计算两个端点，2271×2×2=9084端点评估、4542个max；相等选minus端点以固定输出。只此耦合版本，不追加独立行界或新的球界。

## 4. 精确编码、完整排序和k边界

所有数学操作为stdlib Fraction。K具有大分子/分母，为避免逐行重复膨胀，输出容量为精确表达式a+b*K；C约定K=0，N用原保存K。端点激活判断、max、排序和阈值比较仍用完整Fraction，不使用近似float。a/b本身亦为规范有理数。每个域的前缀和保留同样精确表达式；最终阈值交叉另存完整Fraction值。

ALL_STATE_CAPACITIES.jsonl固定按原2271身份顺序保存全部容量和正支持标记。C/N_RANKED_PREFIXES.jsonl分别包括全部正支持状态，按精确容量降序、原state_position升序排，并逐条保存累计和。正支持但容量0也不得删除；零支持的完整身份列表写入RESULT。

每个外域、每种参数域固定一项阈值：
k_min=min{k:sum_topk C≥Delta}。
必须保存前缀k−1严格小于Delta、k前缀大于或等于Delta，以及是否精确相等。相等不增加k；不预设k>1。Delta≤0输出k=0。若全容量和仍小于Delta，输出绑定/非空域矛盾，k=null；不得输出n+1或假称一个可实现的错误数。没有达到下界的候选、最优性、必须牺牲哪些状态或root收益的结论。

## 5. 输入、资源与失败保全

9个文件：原INNER_ROWS、原RHS_TRANSFER_TERMS、原OUTER_RESULT、原OUTER_ENVELOPE、原OUTER_PROTOCOL、原OUTER_WORKER、原23件EVIDENCE文本包、ROOT_SCALAR_REVIEW、ROOT_BOX_REVIEW。完整绝对路径、字节和SHA见PROTOCOL_FROZEN.json。EVIDENCE含私有几何，完整包仅Library；公开目录只有源码/方法/协议pins，不公开原输入。

只执行一个create-only子进程、一次诊断；CPU soft5/hard6秒、wall15秒、AS256MiB、单CPU0、nice15、FSIZE4MiB、NOFILE64、CORE0。内部CPU4/wall10软检查给失败回执留余量；这不是已经测得的运行时间承诺。排序最多两个2271元素数组，有限Fraction运算和输出；若预算不足保持失败，不提高预算重跑。监督器15秒阈值后kill/wait成本另报，不冒称整个父进程严格15秒。

逐条JSONL≤4096字节，数学中间输出总预算3500000字节，预留最终RESULT；science总输出≤4MiB，监督封套总输出≤8MiB。结果不递归打包自身。输入/源前后核SHA；全失败、部分输出、denied events、真实child exit/unknown和成本保留。无网络、SDK、额外child、ctypes、solver、模型、训练、DP、候选或HIA调用。输出总量不足/超额同样为失败，不缩小原状态集合重跑。

## 6. 来源与执行状态

父证书来自 b49_savedlambda_outer_execution_v1/scientific/RESULT.json（13827B，SHA bde586464bcd02a0383501c840c54b602488d36500c9a07c37577ba358b9a2a7）及其完整原件；根 no-R4 独审4955B/a740a672ad529802624a16ed6621aab36772bad5fa92a28acd10df3fe9f103b8。方法继承 Hepta_B49_Fixed_Dual_State_Error_Lower_Bound_20261220_ZH.md §5；没有重做原外域运行或原乘子对偶核。

本准备只AST/compile源文本，不import、不执行函数、fixture或reference。READY需根节点全文审阅后单独准入。输出误差数诊断仅针对历史已曝光保护集，不称OOS质量。
