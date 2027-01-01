# Secondary 剩余四个 η：只提 dual 的受约束上界

状态：新冻结设计，科学0执行。原固定η1 q1、全ηQ64结果和独立root审计均不改写。本文不授权运行；须根审阅源码/协议后单独保存批准记录。

## 1. 恰好四点的完整性

已完成的全ηQ64来源证书从276个正概率终端loss原子中，按原secondary CVaR cap保留192个η。187点根上界严格负，η=1/ordinal184精确0，仅188、189、190、191为正。

完整支撑证明、原437边/396节点/1453动作证书、T/K完整history条件充分性及原E6预算绑定均继承固定证据。本轮不重跑192个Bellman，也不传播策略PMF。

任何原可行策略的至少一个最优CVaR η在192项内，原增益等于该fixed-hinge增益。严格正策略只能落在剩余四点。因此只对四点给出原预算有效上界，再与旧188项原样合成即可覆盖全域。η取原精确numerator/denominator/SHA，不从小数重构；顺序固定188→189→190→191，不按结果改序或加点。

## 2. 通用 η LP

x_j≥0，j=(node,legal action)，1453变量，无z列或free tau。396条flow等式为

Σ_a x_(v,a)−Σ_(u,a)T1(v|u,a)x_(u,a)=1[v=root]。

原finite DAG每次continuation沿tick增加，6时必须终止，最多7次logical calls。条件T/K对完整history充分时，任意随机history策略的聚合occupancy满足上述等式和相同终端矩；这里没有把两law分别Markov化。

只在终端非零的r_j=E[R|j]、h_j(η)=E[(−R−η)_+|j]。终端质量1，因此

H_η=η+20h(η)^T x；
G_η=J_η−J_root=(r−5h(η)−1/100)^T x−η/4−J_root。

三条原预算是

−r^T x≤−M_E6；
20h(η)^T x≤C_E6−η；
1^T x≤7。

原目标/收费不变，−η/4−J_root只在offset出现一次；每动作调用价1/100保留。终端reward已含fee，不重复扣费。

当η是策略CVaR最小点时G_η为实际原J增益。固定η预算H_η≤cap可比真CVaR预算更强，但所有最优η子问题的union仍覆盖原可行问题。

## 3. Root 可行性与负的固定 hinge 下界

四点1≤η≤原cap。Root SUBMIT_0的loss为±1，所以h_root(η)=0、H_η(root)=η≤cap；mean仍不低于E6，calls1≤7。

它的fixed-hinge增益为 G_η(root)=(1−η)/4，对四点严格为负；但真实CVaR仍1、实际原J增益仍0。源码逐点检查root唯一非零occupancy的396流行、三预算、h_root=0、H_η=η及上式。

因此dual和retained fixed-η上界只需≥该负可行下界，不能继承旧q1的upper≥0，也不能把合法负上界截0。

源fee≥0，terminal reward≤1、hinge≥0、calls≥1，还可用
U_struct=1−η/4−1/100−J_root。
它是备用外上界，不是正收益策略。

## 4. 数值求解仅提 dual

固定4个highs-ds，每点time_limit4秒，primal/dual tolerance均1e−9。复用现有环境并记录实际Python/NumPy/SciPy/HiGHS；不安装、不换backend、不做synthetic LP。

对max c^T x+offset，y为396个自由flow乘子，z≥0为3个预算乘子；须满足全部1453非负列：
s=Aeq^T y+Aub^T z−c≥0。

从SciPy最小化−c的marginals取y=−eq_marginals、z_raw=−ub_marginals，再将每个有限F64转成精确Fraction。负z截0仅作为新合法dual提议；y不截断。

不使用数值x生成策略、不将其称作可行性见证、不传播PMF。原marginals、solver状态、迭代和成本全部保存。数值infeasible/time limit/optimal均不直接变成数学结论；有效性只由完整精确列核验决定。

## 5. 全列修复

提议先计算全部1453列和
B=b_eq^T y+b_ub^T z+offset。

令e=max(0,−min s)。calls行对每个非负列为1、RHS为7；把calls非负乘子增e，得到
s'_j=s_j+e≥0，U_dual=B+7e。

程序分别用真实原matrix、y和两套z重算前后完整列/RHS，再核每列差e、RHS差7e、全部z'非负、U_dual≥G_η(root)。不是只把保存旧向量加e冒充重新核列。无free tau归一化问题。

matrix、y、raw_z、截断z、repaired_z、e、两套1453列/RHS全部保存。证书与保存不包在数值转换的宽泛except中；只允许向量转换/形状/非有限导致无可用提议，来源、精确列、序列化或资源异常进入硬失败/global=null。

## 6. 每点保留界

以有效原Q64根上界U0为初值，按固定顺序考虑结构界及认证dual，仅严格更小才替换，并记录实际retained_source：

U_retained=min(U0,U_struct,U_dual[若可用])。

无可用marginals时保留U0/结构界，不声称不可行。solver.fun不用于收紧。每点最多一次dispatch，无warm restart、第二solver、调容差或策略候选菜单。失败、无改进、正负界全部保存，完成后才进入下一点。

## 7. 全域唯一结论门

四点完成后保留其他188项原bound不变，对192项取最大。旧η1精确0确保全域上界≥0；原root真实J提供容量下界0。

四点全部retained≤0且完整覆盖、输入/控制after都通过，才宣称原secondary全η容量0。若任一点仍正，仅给[0,U_global]，不推断正容量，也不自动追加LP/PMF/固定λBellman/训练。无证数值失败保留该点原正U0，不能产生零结论。

来源、精确验证、资源或保存硬失败使本轮global为空。旧完整证书仍可单独引用，新前缀不能作为全域闭合。

## 8. 观察和信息范围

这是原已曝光archived_independent law、固定T/K、原mean/CVaR/calls/目标和own-root参照；不是新holdout、world、159 actor、native概率接口或实盘结论。

若此门得到全域0，给定law后与当前episode环境独立的law识别信号只能选择/随机化原history策略，不能创造该law正增益。带来当前episode新reward信息、改变预算/目标/成本或条件核的扩展不在此范围。

经验聚合图不证明T/K对完整canonical history充分，这仍是继承模型合同。

## 9. 原件、差分和资源

共17运行输入：原七来源、q1 source/protocol/result，以及all-eta source/proof/protocol/result/coverage/summary/global。新source/proof/protocol和CORE_SOURCE_DIFF.patch四控制文件before/after均须通过。

CORE_SOURCE_DIFF.patch由原q1四个函数的完整原字节片段与新通用η对应函数形成真实unified diff，供数学审阅；它不是可直接对旧整文件应用的部署patch，旧q1完全不改。

最多4LP、4matrix、1584root flow检查、4×2×1453=11624精确dual列（有可用提议时）。其他188点Bellman重算、policy/PMF/world/model/BP/native均0。来源E6保存PMF解码一次、root原两个终端原子直接指标一次；4次条件列构造不是完整策略PMF传播。

资源冻结为CPU软/硬25/30秒、AS1GiB、alarm40秒，H50秒/CPU100%/MemoryMax512MiB/nice19。四个solver时间上限合计16秒，其余用于冷import、来源/矩阵/有理列/写入/after。超限保留失败，不自动扩资源。记录真实getrlimit/affinity/nice、冷import、每点构造/solver/精确验证及总成本；H请求不冒充运行中cgroup enforcement证明。

每文件8MiB、总产物64MiB、Fraction65536bit。所有矩阵/原marginals/权重/列/根检查/保留来源落盘。未知durable状态只查原stable key，不另开key重跑。
