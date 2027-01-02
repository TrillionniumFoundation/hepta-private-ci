# 同12域的解析QP与梯度基线：固定协议数学

这是新的source-only训练协议，不是已运行结果。它不等待symmetry是否精确成立；24维容量解释与本主比较分开。HCSN为本轮唯一表示，EWMA另行冻结，不能重放旧UNKNOWN。

## 1. 相同对象与信息

物理字段是2×48 F32（96词），固定current的前24列两行，共48词。只允许12个非负有效后验系数a，四词模板为[-a/2,+a/2;+a/2,-a/2]。起点a0来自原current，而不是刚生成的L1/L2最小成本字段或tau恢复字段。原zero-q parent只作为预算锚；354个原sign/μ/role是动作保护锚。

使用原384 TRAIN（192镜像seed对），均权1/384；354保护与其余30全部为TRAIN。训练进程不得打开64暴露流的归档。后续所有候选冻结后可用既有五设计诊断，但不能做新holdout或选择模型。没有新增编码器/filter/样本/标签。

q是q(h,z)联合质量，每对和为π_h，并非逐对等于1。本主比较不需要关于24维函数秩或精确镜像的结论。

## 2. 共同目标、物理单位与稠密QP

取全部F32/F64原字的精确有理值。固定old分数 b_i=Σ_{j<24}h_ij(W1j−W0j)，X_ih=q_i(h,+)−q_i(h,−)，d_h=S_even²+S_odd²>0。

J(a)=Σ_i(b_i+X_i a−y_i)²/(2·384)+(λ/2)Σ_h d_h(a_h−a0_h)²，λ=1/256。

Q=XᵀX/384+λ diag(d)，f=Xᵀ(b−y)/384−λ diag(d)a0，J=½aᵀQa+fᵀa+c。

Q严格正定。域P是原354保护+原母锚预算4+12非负+12有限半词hull，共379行 c_r+A_r a≥0。原a0须在同一P中，否则是来源/构造问题，不能降门启动。P闭且有界，因此J在P有唯一连续最优点。该点不是F32全局最优。

对于两行canonical物理字段，posterior变化的加权平方为½Σd_h(a_h−a0_h)²；故此正则是λ乘该物理平方。历史primary12的H_h=d_h/2，且其目标value还有1/2：历史最小成本L2值不是本J，也不能把它的对角H直接当这里的稠密Q。

## 3. DIRECT：一次有限稠密正定QP

完整提案只允许一次，最多64个active-set迭代。对返回点a及稀疏ν，独立检查全部379slacks≥0、ν≥0、Q a+f−Aᵀν=0、ν_r slack_r=0；精确通过才可称该新监督J的连续全局最优。若失败/位宽/时间/日志cap，则INCOMPLETE或UNKNOWN，不能由cap宣称P无解，更不能把历史成本KKT点代替本QP。

已有primary12对角目标实现不能自动当作稠密Q实现。新的稠密求解器、独立checker和退化规则必须先实现、冻结、独审；本协议没有借接口名称冒充已经合格。

## 4. BP：明确F64梯度与精确投影之间的边

预定128步full-batch projected gradient，无momentum/Adam/mini-batch/随机初始化/early stopping。原a0为两臂相同起点。梯度图按完整384残差的同一J构造，不调用原C.summarize或随机bootstrap；每步记录1次loss forward、1次autograd backward及所消耗的384行。

关键有限精度边界：精确投影一般返回有理数，直接round到F64可能离开活跃面。因此权威迭代状态a_t保持精确有理、属于P；给autodiff的a_t^view是一次有限F64副本，允许它作为梯度采样位置，不声称这个副本本身严格可行或已存储为F32字段。

令L=trace(Q)>0，η=1/L精确有理。把实际返回的12个有限F64梯度词逐个精确解码为g_t；构造 v_t=a_t−ηg_t。第t步必须用新同域投影器求 argmin_{a∈P}½||a−v_t||²，并用独立KKT核全379行后，才令权威a_{t+1}等于其精确有理解。投影目标H=I、f=−v_t，不能复用先前cost-QP点。

这是真实有限精度autodiff的投影方法，不是精确实数梯度下降，也不是离散F32程序的处处导数。若g_t为精确梯度，标准1/trace(Q)步长有下降性质；实际g_t不自动满足此定理，必须保存偏差边界或仅报告观察值，禁止预签单调下降。每次F64 view转换、梯度、投影、精确检查和日志成本都属于BP臂。

128步中任一投影或检查失败，停止该臂并保留全部前缀；正式输出按预声明回原current，不能偷选早期更好点。只把step128作为目标。步骤1/8/32/128的状态与精确J可作诊断，绝不按质量选点。第128点可复用其已保存的诊断J，不重复统计。

## 5. 原保护域、F32接受与实际读出

两臂目标同样经过有限、无标签的anchor-path，不能仅把连续点round一次。复用当前已审HCSN path实际规则：总计64trial，前63个τ=1,1/2,…,2^-62，第64个τ=0直接拷贝原current词。这是对早期四格草案“64个正τ再回退”的明确修订；旧草案保持历史。

每trial用原窄RNE写12个half-word，再canonical四词映射；独立重算379完整物理约束、old48 bit equality和原parent预算。首次完整通过就停止，无任何质量读取。活动面和舍入可能只允许identity；τ>0也可能round回原字，须报IDENTITY_REALIZATION，不称非零编辑。

候选训练/物理准入阶段不调用exposed labels。两臂都封存后，单独评价进程用原NumPy2.3.5的C.score做2×(384+64×5)=1408次读出；旧parent/current/mixed分数可按当前已冻consumer复用，不重复1920 parity。实际354×2保护动作检查和理想379约束是不同证据。若实际C.score破坏保护符号，只记录该臂READOUT_INVARIANT_FAILURE，不再用标签或分数回选τ/重训。

本J是明确的新RAW_SCORE_SQUARED_TRAIN_SURROGATE，不是概率Brier、NLL、ACT/ESCALATE、金融payoff或NDU。统计所有负结果；保护集离散准确率被固定不妨碍margin或平方损失变化。

## 6. 有限成本与比较量词

共同开销包含原字解码、域构造/核验、X/b/d/Q/f/c构造、运行库初始化；要单列，并在分离进程时计复制/初始化。DIRECT最多1次稠密QP及1次独立KKT。BP最多128 loss forward+128 backward+128不同投影QP+128独立KKT；projection绝不是免费约束检查。

每solver最多64 active-set迭代，故总最多129次solver/8256次solver迭代；每次实际内部线性解、退化处理、379行扫描、整数位运算和耗时另记。这里的有限最大值不是实际耗时保证。若phase失败，只报告attempted/returned与持久前缀的下界，unknown不得写0。

共同终点物理化最多128个trial（其中126正τ），最多1512次half-word RNE；最终独立379核验2次。行核算上界需分开：共用anchor379+trial(128×379)+final(2×379)=49649次row-check。是否提前停止按实际账；不得先把计划全部记成完成。

精确目标值读数预定：共同anchor一次、DIRECT终点一次、BP四个固定诊断点、两最终F32字段各一次，共成功路径最多8次。DIRECT或BP失败时不补不存在的终点。每次目标实现实际是否用原残差或Q展开必须源固定并计费；不可在报告混用因子1/2。

这是同信息、同目标、同初态、同硬域、同最终候选配额的比较，不是同FLOPs/同forward总数。可另按相同、预先冻结的每臂240秒候选接受墙钟报告：原点曲线直到唯一终点成为已持久/合格候选，失败臂保持原点，早期诊断点不作为额外选项。单次底层运算不受Python检查即时中断；整体硬界须实际正常provider/owner覆盖。

## 7. 正常资源与未闭门

建议正常private CPU600现有profile，在不改profile/账号/旧UNKNOWN任务下，Root新metadata绑定1CPU、2GiB自身AS、CPU500/510、owner540成功/570alarm/provider600。每臂240秒候选接受界是拟定新有限预算，尚未被实际资源准入；不继承旧四格40秒草案或宣称已有实验。最多16个private files/单4MiB/总8MiB，source≤262144。输出按原profile允许的范围另核，拟自身32MiB总/单4MiB，所有部分文件和artifact cap失败保留。

稠密QP、精确投影、autodiff实际runtime、有限数值转换及独立checker尚须实现/绑定。正常Colab的旧NumPy2.4.6不能替代2.3.5；若正常配方不支持一致环境，可由Root冻结原ROG CPU退路。不得改provider配方或借newkey回避旧tomas EWMA UNKNOWN。Symmetry缺陷不属于12域主任务的阻断项；freshholdout缺失只限制泛化解释，不阻止原TRAIN上的探索性主比较。
