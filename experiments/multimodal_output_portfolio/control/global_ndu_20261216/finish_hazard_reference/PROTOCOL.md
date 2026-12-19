# FINISH/CONTINUE conditional-action reference：候选工程合同

状态：候选源与 fixtures 已冻结；没有 import/run Torch、没有训练、没有模型素材或自然 scorer 真值。
建议目录：control/global_ndu_20261216/finish_hazard_reference/。
本合同不修改旧147actor、gap kernel、3-step graph、CE cohorts或原云任务。

## 1. 明确实现范围

- finish_budget.py：纯整数部署预算 topology；没有模型调用。
- finish_hazard.py：CPU/F64、policy-only、小型两logit controller和固定world条件动作期望。
- 固定 risk token 为 neutral(eta=0) 或 eta3(eta=3)，根中心0；不接受任意float eta，更不把极小eta静默当0。
- 输入外部 Q 必须在[0,1]，所有 terminal 总fee≤1，故 R∈[−1,1]。
- 任意更一般eta、费用尺度、joint encoder/flow参数或GPU版本均不属于本候选已验收范围。
- 源码只接收显式参数，不初始化 nn.Linear、生成 RNG、更新optimizer或调用MUNI/CLIP。
- 所有 planned counters 是预声明在线路径账本，actual_backbone_calls=0仅说明此loss代码本身没有backbone/decoder调用，不表示自然生成免费。

## 2. 状态与费用

线性grid含S段，S∈{1,...,64}。终止前唯一CONTINUE前缀已有k段，u=k/S<1。
integer成本为 init≥0、output≥0、policy>0、field>0。所有Budget整数≤2^53，防止合法整数账本转F64时丢掉整数身份；期望计数仍是F64数值近似，不是精确有理数。
每次field在声明CFG=4的生成adapter中计划包含2个backbone NFE；此处不会把integer field单位当成实际FLOPs或时间。

初始检查 B≥init+field+output，扣init并reserve(field+output)，得到 R0。
在prefix k：
若 k=S−1，下一CONTINUE已经等于FINISH，直接forced completion；
或Rk<policy+field，也forced completion。
forced completion调用一次真实field到u=1、一次输出变换；不评policy、不造log-probability。
两条件同时成立时保留两个原因，不把它当isolated horizon/budget例子。

否则有真实两动作decision，先付policy。
FINISH消费reserved field和output，结束；CONTINUE付一个field并保留原reserve。
在线到达u=1后不再生成decision row、field或policy。更一般preexisting-u=1输入不是本topology的入口，真实adapter须另有终点guard。

在第k位置结束：
field queries=k+1；
policy calls=k+1(若voluntary FINISH)，否则k；
spent=init+output+(k+1)field+policy_calls*policy；
remaining=B−spent。
utility fees用独立非负精确Fraction输入，按相同调用数记账；cost不自动等于fee。
默认工程fees是1/50、1/100、1/100、1/200，不是自然任务已选择的价格。

## 3. 条件action law与controller

调用者先提供detached observed_prefix_features[world,K,width]。
K是topology中真实decision数；每一行只允许当前prefix可见信息。
Features不能包含target、未来suffix、terminalquality、离线枚举候选收益或尚未付费的field。
源函数分离features与terminal_quality，但不能单凭Tensor形状证明语义无泄漏；真实bank构建与provenance还须独立审计。

theta显式给2*width个weights及2个bias，计算A*tanh(Wx+b)，A=1.5。
两logit顺序固定[FINISH,CONTINUE]。F64 softmax近似声明实数law；数值程序不自动拥有“精确可微抽样law”。
本候选只做有限action求和，没有categorical抽样程序。

令h_k=softmax(logits_k)[FINISH]，s_0=1，s_{k+1}=s_k(1−h_k)。
terminal mass为s_k*h_k(k<K)，末位为s_K；末位是forced completion，无h_K。
K=0时只有mass1，theta梯度结构为0；没有多付policy。
不把数值mass重新归一化隐藏错误；检测误差>1e−12则失败。

## 4. 根目标与独立梯度参照

给定整个world，包括caption/posterior noise/flow noise，terminal rewards R_k不依policy参数。
J_world=Σ p_k u_eta(R_k)，root objective是 supplied worlds的平均J_world。
它是对动作的条件精确边缘化；只要未揭示world与原policy action RNG独立，就等于E[u_eta(R)|world]。
不能把它称为noise总体精确积分，也不能把mean conditional CE冒充root CE。

独立梯度：
从末端V_K=u(R_K)反向递推V_k=h_k*u(R_k)+(1−h_k)*V_{k+1}。
dJ/dlogit_FINISH,k = s_k*h_k*(1−h_k)*(u(R_k)−V_{k+1})；
CONTINUE项为其负数。
再乘A*(1−tanh(linear)^2)以及features/bias，按world平均，得到全部2*(width+1)坐标梯度。
另独立逐terminal累积完整path log-policy score，其加权utility和应等于同一梯度。
Forced末位只含之前CONTINUE factors，没有虚构FINISH factor。

这只是policy-only合同。官方MUNI.sample no_grad、scale_grad训练损失、joint path/law分解都未在此处理。
如后续更新生成模型，需要新接口/新gate，不能把fixed bank当新模型真实law。

## 5. 固定工程cohort

fixtures.json固定6个profile、每个3个world、width3、同一个8参数theta、两个risk token。
六profile为isolated horizon、isolated budget、minimum budget、one segment、joint boundary、zero fixed cost。
全部features与quality是明确有理数engineering fixtures，不是自然数据或真实质量。
最后grid forced/profileK0必须包含在实际验收；不能只测有多个decision的正常情况。

拟验收组：
1. 整数topology与独立穷举path ledger；全部terminal费用、unusedbudget、policy/field/NFE数；非法预算拒绝，包括超过2^53的整数。
2. 3行有理hazard的Fraction terminal masses与F64 softmax构造；neutral Fraction/eta3 Decimal高精度utility参照。
3. 六profile×两risk的controller gradient，与独立backward-value解析全8坐标相符；K0为合法全零。
4. 每个terminal完整LR score的概率加权与解析梯度相符；forced无额外score；8坐标及2个dense方向、两h中央FD，profile/risk均预声明。
5. future quality干预不改变policy logits/masses；非contiguous features/quality与原值一致；Q/fees只改变objective而不泄露给hazard。
6. 非法type/shape/finite/domain/grad连接/fee下溢/risk token拒绝；保留所有失败traceback。

工程容差与输入在fixtures内，运行前固定；若失败保留原结果，不能改阈值后冒称原run通过。
尚未启动此gate。Parent审源/合同/独立review后才决定一次有界执行与实际版本。
自然素材、数据split、externalquality、费用、资源和训练参数都未准入，因此不得执行学习。

## 6. 复用与后续

固定world只有唯一CONTINUE前缀，可以一次枚举stop times；offline所付的完整bank采集费用与部署一条路径的费用分账。
若field可显式cache并由真实counter证明共用，CONTINUE/FINISH的两个Euler代数候选可以共用field；本纯loss不证明这个实现已存在。
部署如果真的预计算未来候选，也必须支付该工作并重新声明策略可见信息/目标。

与前瞻自然协议配套：旧147的内部G、默认STOP退化、官方EmbeddingGemma基底、外部CLIPtarget、FastFlow source待准入、IID/OOD与paired candidate gate都保持原边界。

固定 fixtures Git blob：54b1aecc8d094ee930c3ab6cdaf4a8bf3c4f51ec。

执行前静审修订：新增Budget整数上界、两个metadata更名；原6个positive profile、risk、theta、容差均未改变。当前fixtures含27项非法输入名与Q=0/1合法边界，仍未执行。
