# 同一共享 N32 表的终值包络与第二固定权重点 V1

SOURCE_ONLY：六件生产 595 行；未做 AST、import、fixture、h1、图求值、test、model、provider 或 ref。
依据：终值包络定理 bcf27b960d67cd6d13bbb68f33f4c0fc5402da0f；
独立 peer a83e1213295467f08b93581277d1f813dff4dc6a；
ROOT 理论接受 5e7b7a37c3afb399fc61dc0c73109b47a44f0bdd。
生产预览 c22b1441a455f8a36a1313dc0ccd2990bce752d5 已获 ROOT
42d515362a1be2dc42cb68945a418ef4c8e88c01 有范围源码接受；最终闭包/ordinary 尚须另审。

## 1. 唯一新入口与保留的父程序

solve_joint(session, expected_session_digest=..., work=..., trace=...) -> JointEvidence。
session 必须来自原 prepare_shared_table，指向同一 PreparedFamily、同一 Work、同一保留的构表 intent；
不接 caller Grid、不生成银行/owner、不重置全局库计数、不清空既有费用/原件。
严格 K=2 且两个分量均已 paid；源 family 构造和 Gram/目标/fee/topology 仍是原程序。
父 shared241 e5883374fb17e9ef47afd569a09973c156ef2673 全文保留；
其 generation=2537525c8bbf87da411e401caf7d6f0f3bf302643a6cf46331ed305402c89b6b。
原 graph/family/point/cover、M4/P256、owner、decoder 与所有旧测试均不改。
新模块不进入默认 dispatch，不给 PreparedFamily 或 evidence 增加执行权限。

该函数在任何选择/扫描前持久到原进程内 Journal 的 joint_envelope.intent.json；
先核原四点总帽尚余至少两次。第一个 envelope 与第二个原 point 各实际占一次点尝试。
同 Journal 已有 intent 时拒绝重来，包括先前失败；原 64 cover event、128 件/64MiB、100M/绝对 deadline 不变。
Journal 是进程内原字日志，不冒称磁盘事务、跨重启恰好一次或认证边界。

## 2. 从真实保存的 Gram 到四个精确格点最优

Q=2^127，k_min=ceil(Q*epsilon)，k_max=Q-k_min；原合法区间保证 Q/2 可取。
每 mask m 直接读两个完整 signed Gram，形成 M_m=3*d_s*A_I 或/及 4*d_i*A_S，
a=M00-2M01+M11，b=M01-M11，c=M11，D=10*d_i*d_s。
损失为 (a*k²+2*b*k*Q+c*Q²)/(D*Q²)，不枚举 Q 个点。
a>0 只比较 clamp(floor(-bQ/a)) 及不越上端的相邻点；等值取较小 k。
a=0 必须 b=0，取 Q/2。负 a 或平坦非零线性项真实拒绝。
随后仍调用原 admit_weights 和原 terminal_masks，逐一验证所选 raw 比值完全相等；
利用 gcd 化成最简分数比较，不生成两个 1024 位数相乘的无预算叉积。
四个完整原 mask 返回及每个相邻比较/有号部分和全部保存到 selector 原件。
它不是训练中的可微分算子；它求冻结的两个记录输出在当前固定目标中的权重。

原每个 Gram/正分母最多 313 位。M 元素绝对值<2^629，a<2^631、|b|<2^630；
stationary numerator<2^757，候选 k≤Q。三个有号二次项及部分和<2^887；
D*Q²<2^884，epsilon*Q<2^639。原 terminal 的保留 ratio 输入亦<2^1024。
源码对所有进入算术的整数类型/范围设门；bool 不当整数。所有循环固定四 mask/2×2，
没有按 Q、分母或访问样本数循环。Python 大整数为有界实现，不称固定机器字。

## 3. 第一次是独立 envelope，第二次才是同权重点

第一次将四个 mask 各自的格点最优原终值行交给原 compile_terminals，
原真实 tick/单次 floor/[-4,0] 闭盒/fee 门全部保留。
这允许不同终止 mask 用不同最优权重，故生成独立 EnvelopeEvidence；
它绝不冒充某个固定权重的 PointEvidence。
原 numeric.sweep 保留 2478 节点、7844 service、2415 TAIL、同 child policy 的 affine/table 交集。
TAIL 仍从实际剩余槽逐 WAIT，当前 TAIL 另按真实 slot 计算，不插入额外风险时刻。
完整回溯原取得 lower 的政策，到达唯一终止 mask 后取其已保存权重 w*。
第二次只调用原 h36_weight_table_v1.point.evaluate_point(session,w*)，得原 PointEvidence；
二者复用同一张真实 h1 N32 表，图扫描本身必须使全部 11 个原库计数逐项不变。

bind_path 沿 envelope 的实际完整路径，核每个 slot/progress/合法动作/费用/资源 cost、
服务 child、WAIT 费、最终 progress/mask、raw mask 行、tick 和 P256 terminal 完全相同。
原 complete graph 含全部声明动作；对 off-path 节点不要求两者的 terminal 或 value 相等。
原 numeric layout 的旧 point_digest 字段仅被无损 codec 复用；新增 wrapper 明确它指 envelope scope，
fixed_weight_node_values=false，不能拿这份码流当固定权重点送给旧 cover。

## 4. P256 单位、误差与有限模型联合 gap

令 S=2^256、T=10^10、n=36-actual_slot；所有 pair/raw gap 均除以 S 才是 NDU 值，
tick 则除以 T，两个单位不混用。使用原同点 P/S 表给出的 C^n 向外上端 cn。
整数修正为 delta_tick=ceil(cn/T)、delta_grid=ceil(7*cn/(5Q))，各只加一次。
L=fixed.tick.lo；U=min(0,envelope.tick.hi+delta_tick+delta_grid)。
delta_tick 覆盖一次完整终值取整，delta_grid 是已审连续权重域到合法 dyadic 格点的传播界。

确定成功、共同费用/时钟、每政策唯一终止 mask 条件下，
envelope 取得政策在对应 w* 有完全相同 raw/tick terminal 和所有路径费用。
因此 envelope.lo≤该政策 tick 真值≤固定权重最优 tick 值≤fixed.hi。
第二次政策的 raw 值≥其 tick lower；两次扫描给出声明完整图/权重族的下上包络。
源码同时检查上述端点次序；不能用失败的端点检查替代数学前提。
U-L≤(envelope.hi-envelope.lo)+(fixed.hi-fixed.lo)+delta_tick+delta_grid。
每图数值宽度继承原 1+36*(eta+E+3)；保留真实 h1 返回宽度和每端量化。
这不是动作依赖随机分支的一般证明；在随机分支、权重改变 law/fees/clock/可行动作时不得套用。
真实 owner 的额外约束需对整条取得政策另验后才成为 owner lower；
未来 replan 规则、自然校准、物理模型覆盖及全神经参数最优均未由本接口证明。

## 5. 原始计数、失败与有限交付

先保留 33 个真实原 Problem/Solution/输入/库 before-after-delta、完整 grid；
构表失败仍收费，不重试，不把 numerical h1 fee 变成 owner 服务。
两图全部 signed 变动字段/完整政策 raw/子版本、全 query 及轴、P/S 表、actual TAIL 原样沿父 codec 保留。
每个新名义结果仅在末次同 Work/profile/identity 检查通过后返回。
失败保留原 primary/secondary、完成的 selector/envelope/point、当前局部 row/原 bytes 与 provisional；
已完成的 conditional upper 可以保留为带其原条件的局部结果，不伪造 JointEvidence 返回。

原点上界32334784，envelope 仅增加 recover1024、bounds额外4096、wrapper32768，共37888。
协调器含四 mask 选择和原编码/hash/完整路径检查总863232。
含原 family11270116 和构表10858893，总87699697<100000000；既有 earlier Work 继续扣，余额不足即拒绝。
逻辑 steps 上界：coordinator117、envelope Weight7492、fixed Weight7530、
每图 Table177960、构表Table71；分别低于原200000/260000。所有循环和原件上限列在完整账 JSON。
同 Journal 最坏保留一次 envelope、其他三次旧大布局 point、64 cover、joint intent/result：
107 件、61423616 B < 128 件/64MiB。这个账故意覆盖混合旧布局，不删旧原件。
完整 success Work snapshot 仍按父 85824 B 保守界及入口/总记录门解释；没有新增伪称的65536末快照门。
这些是源码推导和硬门，不是实际 CPU/heap/文件系统用量或已运行测量。

## 6. 当前可运行入口的条件

ordinary8 使用明示的两份保存 F32 夹具，原完整图入口不需要 Torch/model/owner。
真实使用仍需与实际同任务/同 target/同 fee-clock/family/context 绑定的两个已完整记录输出，
并证明对应 paid 含所有 decoder、评分、读取成本和正确可见信息；本模块不会免费取得这些输入。
源哈希/字符串/名义 token 只保身份与编程约束，不是统计可预测性、模型真实性或 owner 权限证明。
科学实际由 Runtime 单独绑定完整冻结 source、时限、真实原件和一次执行；此包不能自己启动。
