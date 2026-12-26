# PEN 按点续行与付费 Emit：实际计算停止接口

状态：本包仅源码、证明与固定真实输入测试计划，未编译或执行。父 trace 包为 cde669c0d5c14de42d472e9f0344520db825a55e；它的全 predict 观察不授予中途停止权。本后继才把真实 forward 拆成一点评估与单次 readout；不是新增 Owner、通用策略框架或已实现的物理 NDU 最优控制。

## 1. 固定来源和不变部分

本次精确父 commit 为 d1c91705aead6a68ed77806f51ce77954ab93ed9；其 PEN、lib、trace tests 已从该 ref 全文读取，与冻结包同字。父数值源是 HcsnPenPhaseV1：原 blob 74946f3a54486a8d9f191001baa418d0e1bd1ea7，trace 后继 f9a036c86f0ab703979a9f076ac8b0a18f9348cd。此次父文件只追加 child module 声明；原 predict、loader 与已冻结 trace 逐字保留。lib 只追加八个导出，不整体覆盖并发改动；Cargo/feature/lock 均不改。

新 hcsn_pen_point.rs 是该模块的子模块，因此可以读原模型私有数组。公开 Session 持有不可变 model borrow，全部数值状态和余额字段私有，无 Clone、恢复/setter、换权重或 reset-session API。原模型仍只能从原 load 的独立字节 pin 合同建立；本 Session 没有凭调用者提供字符串就宣称模型身份已验证。外层须保留原实际 load/input/runtime pin。

输入是原全部16字节，入口先按原规则校验长度/坐标，再保存同一完整数组。策略的 view 含这16字节、point索引、完整数值状态词和余额；不含标签或参考class。但一个外部策略仍可能私自捕获标签，故“未向API传标签”不证明任意caller都遵守信息边界。后继固定测试只按预注册point数停止，从不读fixture的reference class字段。

## 2. 精确 API 与 decoder 合同

start_point_session_v1(points, operation_limit)：
- 原输入合法且操作余额覆盖一次startup与一次Emit后才计算原decay；
- v、filtered、sum、last四个24维数组为零，point=0，spike_count=0；
- 计算一次原 exp(-0.2_f64) as f32；不提前normalize或计算任何point网络；
- 初始化读取完整模型/输入不是免费；loader、内存和实际Owner费用另计。

refine()：
- 只计算 point=k 的两个坐标和24个cell，顺序/表达式来自原循环；
- 保留 v/z/sum/last、全部既有事件、used/remaining，不重新初始化任何余额；
- 成功后point变成k+1，虚拟模型时刻为(k+1)·delta_m；
- point=8时拒绝Refine；没有第九点和自动readout。

emit()：
- 构造48特征并实际执行原480个FMA的48→10 head、10个截距加法及finite检查；
- 每次合法Emit均计24个feature division、480个readout FMA；额外算术/读写另计；
- 成功后Session永久Emitted；head失败后永久Failed。两者都不能再次Refine/Emit；
- 没有免费peek/readout。若未来允许多次peek，它必须是另一个明确付费动作，不能沿用本包一次Emit的预算。

提前Emit的特征固定为
H_k=(sum_k/8,last_k)，k=0..8；H_0=0。
分母始终8。它保留原固定八步head的均值分母；未计算的sum贡献按这个特征定义缺席。它**不**等价于把剩余原始坐标填0后继续运行神经动力学，因为那些零坐标仍会产生drive和状态更新。last_k是最近完成point的输出，不是虚构未来输出。若用sum/k将是另一decoder profile，本包没有该分支。提前Emit准确率、目标质量和风险是新的待评估量，不由原终点训练结果保证。

## 3. 资源预留不变量与失败前缀

操作向量固定15槽：
(normalized coordinates, decay exp, projection FMA, table FMA, sigmoid exp,
shape exp, hit ln, hit exp, hit expm1, readout FMA, feature divisions,
cells started, cells completed, points completed, boundary-state finite words)。

用b表示startup、p表示单point最坏工作、e表示Emit：
b=(0,1,0,0,0,0,0,0,0,0,0,0,0,0,0)；
p=(2,0,24,48,48,24,24,24,24,0,0,24,24,1,96)；
e=(0,0,0,0,0,0,0,0,0,480,24,0,0,0,0)。
每个point原程序每个cell最多执行一次hit分支，故p覆盖所有机器分支；这不借用理想ODE的“最多一次hit”定理来替代代码边界。

命题1。入口余额w≥b+e且每个Refine只在当前q≥p+e时接受。每项实际支出在相应操作之前扣减，成功point实际向量c满足0≤c≤p。则每个Ready状态都保留q≥e；八次Refine以内不会因已经接纳的正常操作向量超支而失去最后一次Emit。

证明。入口扣b后q≥e。归纳步接受条件和c≤p给q'=q−c≥e；used'=used+c且used'+remaining'=原limit逐坐标保持。point只增加，至多8次。hit/reset仅更新cell与累计hit数，不改时刻/已用/剩余账。Emit至多消费e且随后关闭。所有计数增量上界小于full_pass_limit，used的u64加法不会溢出；外部limit允许很大也不会增加动作数。证毕。

这里的q是**选定操作向量余额**，不等于全物理资源余额。p/e不包含所有scalar、检查、copy、控制器、日志、内存、I/O或时间费用。只有外层提供完整非负费用映射/正支上界，并将这些额外项与绝对deadline一起预留，上述形式不变量才可被用于对应物理帽。物理价格未知保持unknown，不能把一套操作cap写成“全费用已过”。

Budget/Horizon/Closed在numerical work之前拒绝，保持数值状态和操作账；这些拒绝的检查/调用本身仍有外层费用。外层还须限制调用次数，不能把无限拒绝循环说成有界总CPU。内部Arithmetic或意外debit错误保留实际已执行前缀/账并标Failed。point边界新增96个finite-word检查；它可能比whole predict更早拒绝非有限中间状态，此差异明示，不倒称原错误位置逐字相同。complete point只在全部24cell与finite门完成后增加；Failed中的数组可能含本point部分更新，active_cell/stage/last_error明确区分它与上一个完整状态。无回滚/免费重试。

## 4. 同一数值图与实际停止的两个命题

命题2（end-at8）。对同一已加载模型、同一16字节输入、同一数值执行epoch，假设原primitive算术调用在相同输入/顺序下返回相同字，且各point有限边界门通过，则8次Refine后Emit与原predict具有同一数值操作图、10 logits和spike_count。

证明。decay各只在入口算一次。初值全零。设前k点四数组/事件数相同，第k+1点原normalize表达式相同；j=0..23依次执行同一projection、两通道interp（1后0）、signal、drive、free、filtered衰减、同一hit/no-hit、phase/shape、sum顺序。新增debit、word记录及finite检查不改这些浮点值，所以点末四数组相同。归纳到8。特征sum/8和last相同，head的k=0..9、j=0..47 FMA归约顺序与截距加法相同，故结论成立。源映射不是编译器定理：新增函数边界/优化若导致实际位差，固定8行测试必须原样拒绝，不能改成allclose。证毕。

命题3（真正未执行的后缀）。若Session在k<8点后Emit，则本Session只调用了24k个cell计算，没有执行任何点k..7的normalize/projection/sigmoid/reset/shape；Emit后任一后续动作均在Ready门前拒绝。因此它与先完整predict再选k的post-hoc过程不同。

证明直接来自唯一推进函数的point索引、24次循环及模式单向转移Ready→Emitted/Failed。输入16字节的预检查仍已发生；这里“未执行后缀”指神经计算，不声称未来字节未读取。新controller、状态观察、finite检查等开销仍需加入实际成本。仅有较少cell/FMA次数不推出墙钟、能耗或任务NDU必然改善。证毕。

## 5. 从可中断机器状态到停止算子 B

点边界状态定义为
S_k=(固定model/input identity,k,v,z,sum,last,完整event前缀,时钟identity,used,remaining,mode)。
model/input与epoch是外层真实绑定，不由可变字符串代替；view是观察投影，不是恢复凭据。当前完整输入已知，forward确定；未计算的将来不是内部Brownian噪声。观测字段包含完整输入以免把未来不同的两个输入仅凭相同当前state误并。标签/用户目标的未知性若影响终端utility，仍需独立条件law或belief，不能因forward确定就宣称reward已知。

对成功Refine记录的每个hit，检查其remainder实数满足0≤r_e≤delta_m后，定义本point时间tau_e=delta_m−r_e。该时域门是停止算子准入的条件，不是当前Rust新增finite门自动证明的事实；超域时保留原生成/trace，拒绝该affine解释，不夹紧。此处使用上一包已明示的native schedule lift，仍不声称理想连续voltage轨迹和机器完全一致。

声明一个具体affine model-time profile，净running rate r、hit效用扣项κ≥0；Refine在起点另有声明效用支付a_R(S)，Emit的付费readout/最终输出总支付a_E(S)。它们与操作数向量不同，未知仍不提供物理NDU值。记d=exp(−delta_m)、K_k=sum_e exp(−tau_e)，则
B_R(S_k,y)=−a_R(S_k)+r(1−d)−κK_k+d y。
此式只适用于成功且事件时域门通过的point。Arithmetic等失败必须另绑定其实际停止时刻/前缀支付和有界G_failure；未给该合同就不能把失败当作完整delta步或零费用终端。操作预留本身不证明数值成功。下面的控制定理要求目录内每个动作的完整成功/失败停止算子已给定。
Emit在该虚拟模型时钟上不追加一个point；它真实消耗readout工作。若声明其效用支付发生在边界，B_E(S_k)=G(decoded(S_k),S_k)−a_E(S_k)。这项零模型步长是选项时钟约定，**不**表示实际readout时间或成本为0。若任务用墙钟折现、running utility或deadline，必须记录真实readout时长/filtered segment，重建相应停止算子，不能沿用此简化。

G若涉及隐藏标签/用户结果，B_E应使用同一可见过滤下的条件终端效用，或扩充belief。接口不向策略提供label；训练/评分器的真实标签仅可用于离线损失或事后评价。策略在决定Emit前若额外算head来查它的logits，那个计算已经要付费，不能将它藏在actor/argmax里。此次接口没有免费head查询。固定测试的stop索引预先给定，既不看label，也不先算被跳过的point。

命题4（有限受控合同）。固定上述完整状态、同一已声明affine profile与utility/付款时刻，终止/失败效用有界；只允许本接口已实现的Ready动作且其完整成功/失败停止算子已明确，逐正支资源准入由命题1及外层完整物理预留成立。则有限模型的递推
V(S)=max{B_E(S), B_R(S,V(S_next))}
在Refine合法时取两项；否则仅保留合法Emit或规定的failure/forced-terminal项。point=8不再有Refine。它在该明确模型中存在唯一有限backward值，给出可实现菜单内最优停止策略，且对所有终端continuation保序。

证明。最大剩余point数是有限rank。rank0只有已定义终止值；rank逐级时下层值已定，两项均有界，有限max达到。d>0保证B_R单调，局部最优选择可按同一状态/预算接续，故按rank归纳得到该菜单全部合法策略的上界，并由所选动作拼接达到。此结论以所比较完整选项law和付款条件为前提；label不可见时必须取合法条件law，不是对实际标签做oracle max。若真实系统有未准入resource/数值域/decoder条件，则该动作不属于此菜单。证毕。

对常r、κ和同一端点V，连续点的B_R复合正好恢复上包的事件绝对时刻折现和终端exp(−k delta_m)，再加各声明a_R的对应起点折现。因此不是把每步独立CE平均，也没有在同一input内重新抽一个不同模型。失败和Emit/readout支付必须出现在相应边界，不得把失败条件化掉后求“成功law”。

这只落地affine特例。一般f(c,u,y)需要完整区间路径/过滤和停止算子；此前证明的单调条件必须逐option满足，Lipschitz本身不能代替单调性。本包既未实现整段Brownian驱动，也未将单neuron解析解提升为完整神经网络全局最优。原same-μ根quality/pixel/MAC/moment硬门仍非逐point矩形菜单，必须保留根统计/条件预算分配；不得在各点独立挑最坏μ后称等价。

## 6. 新真实测试与计量边界

固定输入/model沿父包，不新增挑选：
- 三个exact Rust名称，第一项对原八行各一次旧predict＋一条8-Refine/Emit；
- 第二项只选原fixture第0行，预先固定stop=0/1/4/7。一次已付费full trace给四个prefix的state参考；每个prefix另付一次原raw模型head参考，和真正早Emit逐字比较；
- 第三项三项入口指定拒绝、head-only/one-point预算、一次原head溢出变体，以及一次合法正规sd=F32最小正正规数导致的首cell projection失败，保留资源/失败prefix/关闭状态。变体独立pin，不冒充训练模型成功。

这些测试合计19个start调用（16成功/3指定拒绝）、103个Refine（85成功/18指定拒绝或Arithmetic）、29个Emit（14成功/1Arithmetic/14Closed），共151个这三种API调用。另有旧predict8次、full trace1次、raw-artifact head4次。view/events/class/断言和metadata工作不计为这些151个numerical API调用，也不据此说它们免费。

正常全部用例按预期完成时，计划计量157个完整point/3768个完成cell，另一次首cell projection失败：新Session85point，旧predict64point，参考trace8point。含4个额外head参考，共28次完整head，即13440个readout FMA和672个feature division。新Session启动16次、旧predict8次、trace1次，共25次decay exp；normalization共316个坐标。计入部分失败后，cells started3769、cells completed3768、projection FMA3769、table FMA7536、sigmoid exp7536、shape exp3768；hit ln/exp/expm1各以实际hit总数计且≤3768。新boundary finite检查8160个word。5次模型load含240个softplus入口，其exp/ln1p各≤240。全部加载/验证、普通算术、控制与I/O费用仍另列未知或由实际Owner计量。

新资格不重跑旧trace的三个exact名称；它直接使用同一原fixture但检查新的中断语义。真实逐字结果、命中数、elapsed与原始输出都不预填。编译必须使用独立source/target或Root明确的新epoch，不碰活动Native35 TREE。具体compiler/cache/Owner预算尚待实际方案，source-only不可直接dispatch。

## 7. 训练、推理与尚缺的真正闭环

固定生成器下，可以用这个真实操作接口采集每个已付费prefix的合法状态与terminal评估，再训练可见state上的critic/actor。训练中枚举多个stop或重复head也要完整计费；不能把离线全轨迹oracle的开销记成在线早停。推理只用当时合法state和已固定策略，实际动作沿上述Session执行。

原610参数模型的训练并未证明提前Emit的质量。若更新生成器权重，状态转移、head、hit事件、数值门和资源账全变，必须建立新模型身份并重新验证；旧end-at8/早停表不能跨版本继承。此前两时间尺度改进界只在其模型漂移/critic/actor/资源条件全部验证后可用，不凭这一机械接口推权重训练收益。

下一步尚需：真实三项资格、已付费prefix输出的任务utility/label过滤绑定、完整物理价与controller/argmax/decoder费用、真实deadline/Owner checkpoint接线、以及在合法菜单内的实际策略评价。当前已给出真正可中断的计算原语和检查方案；这些未闭项保持明确未知，不把“能够停”当作“停得最优”。
