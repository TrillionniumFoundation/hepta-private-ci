# 冻结三节点策略到 native gate：先解释计划，再选择即时动作

本版本只准备语义证明和可执行接口。没有执行新模型、拟合、策略重放、native 调用或本目录 reference。它保留旧训练实际144次全FINISH0、768次子策略全FINISH1；这些事实不能改写为已经学得自适应调度。

## 1. 固定对象与目标

策略参数来自根发布95a5dde9715957e275ef58dea984a33b2132ec99，POLICY.json Git blob bec854909138f448796fbd55be4fbdf04bebfdf7，SHA256 fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274。其core为c55224abd408692ab7335276710738d0c22290a4；policy.py、policy_math.py、observables.py不修改。head0是12×3，head1是12×2，系数SHA256 a0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16。

原native字节仍为44e30028f9dd1ddcf5b9aa829cd92d31379f74a6 / SHA256 784f46fa14700d775369fe57cde39b8413f1007bcfc8cfe706ffe5046c0fc2a4；不重编译。它的四个返回ID代表FINISH、直接到k1、直接到k7、直接到k25并交付。这个物理动作表不能用critic列号直接代替。

真实HIA→owner固定轨迹已另有40c9d14a科学源及459ca27fe37fea1e4d81f36087ec92eab1b001c4实际证据：16次decoder调用、3次native调用、15组审计通过。本目录没有把那次固定分数调用重新解释为已运行学习策略。

## 2. 五个head对应什么

令D(c)=exp(-κc)，κ=ln(2)/32，r(c)=-(1-D(c))/(256κ)，质量q∈[0,1]在真正FINISH后支付；完整路径R_c(q)=r(c)+D(c)q。令g_eta(R)=(1-exp(-eta R))/eta，eta=0取R。当前有效风险按每次实际成功动作的成本更新eta←eta D(c)，物理预算另按整数c扣除。

head1两列评估在k1分别FINISH（未来2 NFE）和continue到k7再FINISH（未来14 NFE）。冻结π1比较这两个投影后分数，精确并列FINISH。

head0第0列评估当前FINISH；第1列评估先到k1、因短预算强制FINISH；第2列评估先到k1，随后在实际S1、实际remaining与eta D(2)下执行同一冻结π1。第2列的后续可能是FINISH1，也可能是continue到k7后FINISH。它不等于“直接到k7”。短/全预算两列由预算选择其中一列，不能当两个竞争的即时continue动作。

| 当前状态 | 当前remaining | 剩余决策数H | 使用head列 | 即时动作 | native ID | 此次付费/后续合同 |
|---|---:|---:|---|---|---:|---|
| k0, cap2 |2|3|head0[0]；continue不可行|FINISH|0|2，交付关闭|
| k0, cap4 |4|3|head0[0] vs head0[1]|FINISH或到k1|0或1|到k1付2，随后剩2强制FINISH|
| k0, cap16 |16|3|head0[0] vs head0[2]|FINISH或到k1|0或1|到k1付2，在k1重新执行冻结π1|
| k1, cap4 |2|2|head1[0]；continue不可行|FINISH|0|2，交付关闭|
| k1, cap16 |14|2|head1[0] vs head1[1]|FINISH或到k7|0或2|到k7付12，必须保留2 FINISH|
| k7, cap16 |2|1|无head|FINISH|0|2，交付关闭|

这是被训练计划的完整可达状态表。H固定为3/2/1，不是可任意改变的独立参数。例如根H=2时，head0[2]仍可能估计三次决策；只改变native H会改变后续计划。本接口从已成功owner操作数导出H，并拒绝不属于上述状态表的情况，不复用这些head去声称任意时长、任意cap或任意H的等价性。

## 3. 全局NDU与子策略语义

因为r(c1)+D(c1)r(c2)=r(c1+c2)，且

g_eta(r+D R)=g_eta(r)+D exp(-eta r) g_(eta D)(R)，

对条件分布取期望后，根full计划是“先真实付2，到达实际S1，再执行π1”的变换效用值。风险时钟eta D(2)和费用/折扣必须在同一条路径上。以η0直接重置子风险，或把full列解释为另一个物理到达过程，都会改变被拟合的对象。

这里只涉及固定三节点单路径的终止/继续策略；没有同时运行多个模态cell、相关资产组合的连续Merton配置，也没有证明连续时间全局控制或LLM多模态质量最优。

## 4. 列号硬映射的解析反例

取确定质量q0=q7=0，q1=1。k1处FINISH的R2(1)>0，而继续到k7再FINISH的R14(0)<0，因此π1选择FINISH。根full计划获得R4(1)>0，而根FINISH获得R2(0)<0，所以根应选full计划的第一步到k1。

若把head0列2直接映成native ID2，则实际成本变16、质量变q7=0，得到R16(0)<R2(0)。两条路径都符合cap16，原native预算检查不会发现这个价值语义错误。R4(1)>0可由D4=2^(-1/8)>1/2与r4≥-4/256直接得出；r(c)严格随c下降，剩余不等式成立。g_eta严格递增，所以反例对所有eta≥0成立，不依赖某个有限风险网格。

此反例是人为确定性law，不是对已训练参数或新内容质量的实验结论。reference只计划数值核对这一已证解析案例。

## 5. 有序整数映射定理

固定任一上表可达状态以及冻结policy实际算出的有限投影分数。只保留当前计划的候选集合：k0为{FINISH,到k1}，k1为{FINISH,到k7}，k7为{FINISH}，再应用预算mask。至少FINISH可行。

将每个非候选native ID置为I32_MIN。若两个候选都可行，严格较大分数的候选编码1，另一候选编码0；并列时两者都编码0。只有FINISH可行时其编码0。全部输入都是范围合法的精确整数，不经ctypes截断。

**命题。** 已验证native gate在这些参数上的返回，恰好等于冻结policy的即时动作；无需任何分数间隔假设。

证明：真实候选在上表中的native预算/H条件与policy mask一致，且FINISH得分非负。非候选分数I32_MIN严格低于FINISH，纵使该物理动作在旧gate更大动作表内可行也不可能胜出。两个候选的整数严格顺序与原有限分数一致，精确并列时旧gate最小ID规则选择ID0 FINISH，与policy一致。k0的continue只有ID1；其full/short之别留在后续解释合同，而不通过ID2表示。逐节点归纳，若到达状态和实际算得分数相同，整条停止路径与同一冻结policy完全一致。

这是一种有序编码，不近似效用数值。它带来的额外动作选择损失严格为0，相对于同一次实际binary64投影分数而言；不能把0/1/I32_MIN送回CE、Bellman期望或训练目标。真实分数与选用的head列另行保留。

Python在本版本中计算critic特征、变换效用分数及其顺序；原HIA native字节只执行有界候选选择与自身物理可行性检查。没有把浮点critic、指数风险变换或Tensor骨干称作已native编译。这是旧gate可复用的准确接口边界。

## 6. 若改用定点数，什么误差界有效

若另一个方案用步长Δ的最近邻定点量化，且无溢出或饱和，每个真实分数的误差≤Δ/2。量化最大值选中的动作b满足 max_a u_a-u_b≤Δ；真实第一/第二名间隔>Δ时动作不变。若真实条件U值与所用critic分数的统一误差≤ε，则一次选择损失≤2ε+Δ。这里的统一误差是额外假设，不由旧样本通过检查自动得到。

有间隔的结论必须在所有实际可达子状态成立。若量化改变π1，旧head0[2]就仍在估计旧π1的后续值；不能把根Δ界直接冒充整个更改后的策略误差界。需要重新评估后续计划、证明子策略不变，或另加策略失配项。本实现使用有序编码保持π1的实际比较，避免引入这个额外语义变化。reference中的相邻binary64分数展示固定16位小数可能制造FINISH并列，而有序编码仍保持原strict比较。

## 7. 与真正最优控制之间仍差什么

在这棵固定三节点树内，假设head1投影分数对真实两动作U值在全可达状态/风险域统一误差≤ε1；head0对“FINISH/短continue/跟随同一冻结π1的full continue”的真实U值统一误差≤ε0。则approximate-greedy引理给子状态损失≤2ε1，根损失≤2ε0+2G2 ε1，其中G2=D2 exp(-eta0 r2)。短预算的子策略被强制终止，对应子误差项为0。

证明可先将最优子策略替成π1，根full值至多下降2G2ε1；再在替换后的根动作表应用2ε0引理。由于本有序编码严格保持实际π1和根比较，编码不增加该界。一般指数变换的G可以大于1；在本注册参数eta≤2、utility_rate=1/256、κ=ln2/32下，ln(G_c)≤(-κ+eta/256)c<0，故c>0时G_c<1。这一特别界不能搬到任意费用或风险参数。

所有真实路径R∈[-1/16,1]，所以真实M=E exp(-eta R)≥exp(-eta)，U→CE的导数1/M≤exp(eta)≤e²<8。由均值定理，真实两策略之间CE损失≤8倍上述U损失。这里没有给出ε0、ε1的数值，也没有把训练残差、有限点评分误差或733项读者检查误称为条件law/价值的统一估计误差。全局最优结论仍是有明确前提的有限树命题。

## 8. 源码接口与两个不同的权限

plan_semantics.py只解释既定决定，检查可达物理profile，构造不可变NativePlan与整数ABI参数。纯receipt是数据，不能授予消费权限。

owned_planner.py读取完整冻结POLICY并核对三份原inference源码，保持原权重只读。FrozenPlanner.bind_initial在原始noise、尚未花费的live owner上一次绑定policy、η0、cap、原state/model binding；进程内独立语义registry不创建预算。后续别名只能取回该绑定，不能重置风险或再注册同一路径。registry与owner均禁止跨进程/fork继承，不声称持久化、崩溃恢复或恶意Python隔离。

prepare先对当前真实cursor执行restore_checkpoint，从owner获取remaining与已成功操作，按原replay逐动作乘D重建eta。特征只取当前state、原context和原noise；原context/noise SHA必须匹配cursor binding。它调用原policy.decide，构造计划，并在返回前再次检查cursor/owner未变。它不调用native或模型。

调用方将计划的native_arguments交给已按原合同准入的原.so，并单独记录实际FFI进入/完成。不要调用旧HiaChoice.choose的固定SCORES来冒充学习策略。accept_native再次恢复同一live checkpoint、核计划/receipt/语义身份及native输出，返回即时kind/target/allowance。之后只能将该命令交原OwnedContinuation或OwnedTerminal；它们的owner.begin在真正模型入口前再核相同token与terminal reserve。选择与begin之间若有动作竞争，begin拒绝旧revision。任何失败后的owner都不能从NativePlan或snapshot重新开放。

本新增接口尚未实际跑过真实cursor/owner，也没有重跑原native gate。旧owner、adapter、continuation和.so的已通过结果是它的已验证依赖，不是本新接口的执行证明。下一次真实整合仍须独立冻结runner/数据合同/资源/一次性请求并保留失败；不能用本纯数值reference替代。

## 9. 本次可申请的最小验证

reference_contract.py仅使用stdlib，计划四组：六个真实可达profile及非候选列更大/正负顺序/并列；full列错误映射的确定性反例；相邻binary64与精确并列；非法reserve、entered、closed状态和旧revision。scalar gate oracle独立枚举旧物理动作成本、H条件与最大分数，不调用native。所有0模型/0native/0fitted-head/0live-owner计数均明确属于这份reference。

本次只做AST、source hash和文档静态检查。根发布此source并单独授权后方可执行一次reference，输出原始stdout/stderr与source前后绑定；不自动重跑，不放宽比较或修改源。当前没有任何本版本数值验收结果。
