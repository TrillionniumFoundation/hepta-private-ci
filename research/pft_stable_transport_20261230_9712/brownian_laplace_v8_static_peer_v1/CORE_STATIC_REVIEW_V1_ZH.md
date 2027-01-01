# Brownian 双折现 Laplace：V8 BigInt 移植独立静态复核 V1

## 结论与审阅范围

已逐字阅读未引用tree `9f6785f3edf232f037e5257076854a075f8588e3` 的4件原件，并对照已冻结Python核心及协议。生产核的数学方向、BigInt移植、平方根、有限预算和普通trace接线没有发现实质阻断。源清单3/3逐bytes/SHA吻合。

本peer没有编译/实例化factory，没有调用V8或Python数值核心、oracle、资格、模型或云任务。原Python仍未执行。此结论只覆盖本tree生产核；另一作者的九请求checker、独立1024项oracle及最终输出cap需绑定其实际冻结源码后另审，不提前列为已完成资格。

| 对象 | bytes | blob |
|---|---:|---|
| V8 core | 17411 | f860cf1a4074debb2a3040fb4c8ca21069446bcf |
| V8 theory/protocol | 9512 | 292ff046931e7e3c9c3fe1c1a12a1698ee2e23db |
| V8 manifest | 3465 | c764b9cac762d564ffbb5914266e10b1bd05922e |
| 原8请求 | 3654 | efeb782fce0c1cb03a430068a9666429fadb0b1c |
| Python原core | 13517 | d84d0a304f1481802897e18881c0e071c321c84c |
| Python原protocol | 10087 | 54821271e67628dea18eb4786642a1c6966a0296 |

V8 core SHA256为 `625e689fa48f2f89642b56308e303327827c34ba1f943674c3b82763636323df`。完整身份列于配套JSON。下文行号指该395行原core。

## 1. 数值表示与负数除法

输入必须是固定9字段plain JSON对象，三个已知标量和4个q端点使用规范十进制有理对。词长先限39、无符号及无前导零，再构造BigInt并检查128-bit、分母正、gcd=1。q严格在(0,1)，rho1>0、rho2>rho1、距离>0。浮点或负输入不能借Python式布尔/整数等值通过。

全部科学标量使用BigInt有理数。Number仅承担有限循环下标、计数、字长等元数据。负mu由精确有理减法产生；规范化允许负分子，将负分母翻正，gcd整除是准确除法，不把BigInt向零截断误当负数floor。floorDiv/ceilDiv本身明确要求a≥0、b>0，而且全部调用满足这一前提，故a/b和(a+b−1)/b的方向正确。

canonical(0,d)得到0/1。比较用两次精确交叉乘积，不能用有限精度商代替。临时量、规范量和保留整数分别过门，负数位长取绝对值。

## 2. 96项、256dyadic及严格余项

令S=2^256。每个有理q用位长和至多一次补移位取得d≤2^e n<2d，e≤128；m=2^e q∈[1,2)，z=(m−1)/(m+1)∈[0,1/3)。ln2单独用z=1/3。

恒等式为log(m)=2Σ[j=0..95]z^(2j+1)/(2j+1)+R。真实余项满足

0≤R≤2z^193/[193(1−z²)]≤9/[4·193·3^193]<1/S。

协议给的3^5>2^7蕴含3^190>2^266，已足够推出最后不等式。代码对z、z²、奇数幂递推、每项除法分别保持非负向外dyadic上下界，再准确累加并乘2。上端额外1个S单位覆盖真实解析余项，n=0时尾精确为0。

这里即使舍入的zhi稍超过1/3，仍无漏洞：有限多项式上端已覆盖真实z的前96项，解析尾界施加于真实z≤1/3，而非错误地施加于zhi。逐次舍入误差没有被漏算或混作解析余项。

−log q下界为e·ln2.lower−lnm.upper，上界反之。因真实−log q>0，下界截至0合法；无法严格分离正根时返回not_established。点区间的两个端点仍分别计算，固定完整路径共5个series、480项、4次range reduction，无隐藏自适应或重试。

## 3. 根盒、variance、mu及sqrt

由q的反单调性，L_i使用q上端的负log下界，U_i使用q下端的负log上界。两端均除以准确正距离。令真实k_i属于这些区间；共同常系数law满足rho_i=mu·k_i+v·k_i²/2，v>0。消元得

v=2(rho2/k2−rho1/k1)/(k2−k1)。

在L2>U1和nL=rho2/U2−rho1/L1>0下，分子被[nL,nU]包围，nU=rho2/L2−rho1/U1；分母属于[L2−U1,U2−L1]且正。源码的vL=2nL/(U2−L1)、vU=2nU/(L2−U1)保序。mu=rho1/k1−vk1/2分别取反向端点也正确，允许mu为负。

这些是保守外包盒，不是最紧相关可行集。正根、分离或统一variance门未通过仅表示固定充分法未建立，不能宣称没有兼容law；原“盒内含一个有效law”的第4例正是这一边界。

isqrt使用base-4恢复算法，恰ceil(bitLength(n)/2)步。每步不变量为prefix=root²+remainder、0≤remainder<2root+1。追加两位后rem'=4rem+pair，root'=2root；与2root'+1比较、选择是否减去并将root加1，准确保持不变量。按位OR的低两位与rem<<2不重叠，因此这里OR等于加法。n=0零步返回0，n=1与非平方均被同式覆盖。

对v=n/d，q=isqrt(floor(S²n/d))就是floor(S√v)。源码随后独立核q²d≤S²n<(q+1)²d；下端q/S，上端左等号时q/S、否则(q+1)/S。因此sqrt不是近似Newton结果。sigma下界可以为0，而真实sigma>0由vL>0另证，两者字段未混淆。

## 4. 固定工作量、位宽与失败记录

每个log series的主要Work为775：前置8，96项×4，95次幂更新×4，尾部3。四个minusLog扣除series各10或11项；输入7个gcd/构造14，4个根除法4，variance部分13，mu部分8，sqrt两端18。所以完整成功路径主要Work≤3976。

独立逐式手算与原8例声明一致：

| 原请求/新增请求 | 预期主要Work |
|---|---:|
| analytic_ln2 | 3972 |
| analytic_ln3 | 3976 |
| same_root_not_established | 3933 |
| box_contains_valid_law | 3936 |
| conditional_contract_rejected | 0 |
| zero_q_rejected | 10 |
| noncanonical_rational_rejected | 1 |
| input_129_bits_rejected | 0 |
| 唯一新增负mu power-of-two例 | 3972 |

这些是静态计数，不是运行通过证据。第9例rho=(1,3)、q=(1/4,1/8)、a=1具有k=(2ln2,3ln2)、v=1/(ln2)²、mu=−1/(2ln2)、sigma=1/ln2；其无条件最终命中概率为1/2，不能改用conditional-on-hit。原8请求原blob不变，第9只作明确新增。

主要Work cap20000和helper cap1000000分别计attempted/admitted/returned/validated。上限失败可留下attempted=cap+1、admitted≤cap。helper按gcd remainder、fraction比较两cross-products、isqrt一个base-4位对计，不是机器指令数；规范化除法、BigInt内部、分配/GC、编码仍有成本，不能填0。

输入128-bit、canonical8192-bit、retained integer32768-bit、temporary65537-bit不是同一门。两个canonical cross product至16384 bit，加减至16385；两个retained乘积至65536。公开shift最多512位，正常公式有限。temp在返回值产生后检查，不能宣称事前阻止该次内存分配。isqrt接收已通过retained门的quotient，最多16384位对；gcd每步余数严格缩小，并受helper总cap截断。

trace在有效空plain对象入口即挂载；普通拒绝/预算失败保留已经发生的主/辅助账本。合法enclosed和not_established都return/validate=1，但仅前者enclosure_completed=1。无效trace、Object.assign之前或进程/isolate资源故障不保证完整回执；协议已限定普通JSON、不支持恶意getter/Proxy或并发修改。

## 5. JSON、oracle及实际准入边界

result/trace中的科学整数及有理端点全部转十进制字符串；无裸BigInt和科学浮点进入JSON。异常由外层保存name/reason/trace，core不声称Error对象能直接完整JSON化。输入law_id/source_id仅调用者声明，不是数据来源或统计覆盖的认证。

core没有clock、I/O、网络、动态源码执行或自动factory调用；外层才可编译并唯一调用。最终九请求checker必须自行限制输出字节并保存失败；生产核本身没有声称实现进程级/JSON写入限额。本peer未将尚未审阅的checker当作已完成。

独立oracle应使用ordinary-log的1024项几何积分级数，而非复用生产atanh-log/sqrt；必须比较整个参照区间包含于生产盒。负mu参照取负后交换端点，第9应复用已有ln2包围，不能暗增第三次oracle。其最终源码和请求身份需由后续delta peer闭合。

Date.now仅外层观测，CPU/RSS未知应为null，无OS资源执行保证，不迁移旧Python预算。外部区间可靠性、共同常law、已知距离及无条件连续首达假设仍由调用者负责；本算法不构造统计置信，也不识别一般parameter field。

结论：本tree生产核可保持原字节进入最终checker接线审阅，无新增数学修补或额外测试要求。0新数值执行，0源修改，0commit/ref更新。
