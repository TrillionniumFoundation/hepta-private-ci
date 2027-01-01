# Brownian 双折现 Laplace 区间反演：V8 BigInt 移植合同 V1

## 1. 状态、入口与不变范围

本包为source-only，尚未编译、实例化factory、调用核心或运行资格。原Python源brownian_laplace_box.py（13517 B，SHA256 1c455927610a9c5c94ef55099e5a69d278014bbb16eb53233877793c6b663ddd）及其未执行的Python操作器保留。未来V8结果不得表述为Python实现已通过。

唯一公开入口为：

    const api = createBrownianLaplaceV8();
    const trace = {};
    const result = api.invertLaplaceBox(request, trace);

文件只定义factory，不在顶层调用。核心无文件/网络/进程/工具、clock、随机数、模型、数组输入或动态源码求值。Root在另行审阅后才可显式编译固定原文并实例化；本次源码编写不做这些动作。

输入保留Python的9字段/schema/无条件连续首达合同。全部有理数用两个十进制字符串表示，规范约分、正分母、每整数至多128 bit、每字符串至多39字符。rho1>0、rho2>rho1、距离a>0；两q区间严格位于(0,1)。q=0或1、不合法顺序、未约分、过位长或conditional-on-hit合同拒绝。law_id/source_id只是声明，不认证来源、独立性或统计覆盖率。

数学数值全部用BigInt规范有理数。Number仅用于有界整数计数、字符串长度、bit数及循环下标，不将q、log、根或参数值转成Number。普通plain JSON对象是调用前提；不支持恶意Proxy/getter或并发修改，不把本核描述为安全沙箱。

返回有理数/整数见证转为字符串，trace与返回值可JSON序列化。Error的name/reason及完整trace由外层保存；不要求直接JSON化Error对象。

## 2. 严格log包围与方向

设S=2^256。每个q=n/d精确取e≥0，使d≤2^e n<2d，故m=2^e q∈[1,2)，z=(m−1)/(m+1)∈[0,1/3)。

固定96项：
log(m)=2 Σ[j=0..95] z^(2j+1)/(2j+1)+tail。

先用floor(Sz)、ceil(Sz)包围z；平方、power更新、除奇数、求和每一步分别用非负BigInt floor/ceil除法，全部留在固定S网格。非负性及乘法/向外取整维持上下界。BigInt除法只用于非负被除数/正除数，语言toward-zero在此即floor；ceil为(a+b−1)/b。

真正解析余项：
0≤tail≤9/(4·193·3^193)<2^-256。
因为3^5>2^7，3^190>2^266已足够。输出log上端再加一个S单位，z=0时尾精确零。逐步舍入均已包含，不把analytic tail当总误差。

ln2同样以z=1/3计算一次。−ln q=e ln2−ln m的下端用e·ln2.lower−lnm.upper，上端反之，不能忽略减号方向。已知−ln q≥0允许把负的舍入下端截为0。每个完整或充分门失败请求固定5次series、480项、4次range reduction；无精度自适应、根搜索或重试。

## 3. 参数保守盒

q_i∈[q_iL,q_iU]给
k_i∈[L_i,U_i]=[−ln(q_iU).lower/a,−ln(q_iL).upper/a]。

已知rho1<rho2、常系数mu及v=sigma²>0满足rho_i=mu k_i+v k_i²/2。只在L_i>0、L2>U1及nL=rho2/U2−rho1/L1>0时建立统一正variance盒。令nU=rho2/L2−rho1/U1，dL=L2−U1，dU=U2−L1：

vL=2nL/dU，vU=2nU/dL；
muL=rho1/U1−vU U1/2，
muU=rho1/L1−vL L1/2。

这是忽略相关性的保守盒，不主张最紧joint可行集。真实共同law及观测区间可靠性是前提，算法不创造统计置信。

充分门未满足返回not_established、enclosure=null和已算root区间，不证明所有模型不相容。输入无效抛InputRejected；算术/位长预算失败抛ArithmeticBudgetExceeded。保留部分账本，不加精度重试。

sigma固定256位网格。对v=n/d>0求q=isqrt(floor(2^512 n/d))，再精确核q²d≤2^512 n<(q+1)²d。lower=q/2^256；upper在左等号成立时取同值，否则(q+1)/2^256。sigma报告lower可为0；真实sigma>0由vL>0推出，两事实单列。

## 4. 整数算法、有限预算和账本

Python库isqrt改成逐base-4位对恢复算法。每个前缀保持prefix=root²+remainder，0≤remainder<2root+1。追加一对bits后先令root'=2root、rem'=4rem+pair；比较rem'与2root'+1，决定是否加1并相减，保持不变量。循环恰ceil(bit_length(n)/2)步，没有收敛判断或浮点近似。输入受32768-bit retained门限制，最多16384步。

规范化用Euclid gcd，每个remainder严格减小并受独立helper步数cap。负分母统一转正，零规范为0/1。符号有理比较用精确cross product，不用有符号截断除法近似floor/ceil。

| 每次公开调用 | 固定门 |
| --- | --- |
| 输入整数 | 128 bit |
| canonical fraction分子绝对值/分母 | 各8192 bit |
| retained integer primitive result | 32768 bit |
| 显式temporary整数 | 65537 bit |
| 原主要arith admitted | 20000 |
| 新helper admitted | 1000000 |
| log | 256位、96项、最多5个series |
| sigma | 2次isqrt及逐端点平方见证 |

主要arith的attempted/admitted/returned/validated保留Python语义。超cap尝试可留下attempted=20001而admitted≤20000；helper类似最多1000001次attempted。公开trace另加validated：合法enclosed或not_established返回为1，输入/算术拒绝为0；enclosure_completed仅enclosed为1。

helper记录gcd.remainder、comparison.cross_product、isqrt.base4_pair，不是每条机器指令计数。BigInt底层乘除、字符串转换、GC/分配、factory/JSON/读取/哈希均有真实成本，不会因未列入主账本变成0。

canonical8192-bit不等于所有中间数8192 bit：两canonical数cross product至16384 bit，加减至16385；两个retained整数乘积至65536 bit，ceil numerator可增1 bit，公开shift最多512位。新临时值均受65537-bit门；bitLength先观察返回值才拒绝时，不声称事前阻止该一次分配。已准入输入及固定算式给出有限临时位界，非OS级内存限额。

主要arith成功路径手算仍≤3976；新增比较/gcd/isqrt细账不混入原expected_work。有限cap保证有界拒绝，不保证每个合法输入都建立盒或在cap内成功。普通异常保留trace；isolate/进程终止或无法写回内存不承诺完整回执。

## 5. 原固定8请求与独立oracle（第6节另列唯一第9例增量）

REQUESTS_V1.json原字节来自tree8ab100d014677c329843514d9c48df247f9547fb、blob efeb782fce0c1cb03a430068a9666429fadb0b1c；3654 B/SHA256 9a9a800997f16ce7836fb1d56471e99a30825dc2be97faa20338632638be97c5。原样复制，不新增或调参。

| 请求 | 源码预期，尚未运行 |
| --- | --- |
| analytic_ln2 | enclosed；主要work3972 |
| analytic_ln3 | enclosed；主要work3976 |
| same_root_not_established | root未严格分离；work3933 |
| box_contains_valid_law | 统一variance正性未建立；work3936 |
| conditional_contract_rejected | 输入合同拒绝；work0 |
| zero_q_rejected | q域拒绝；work10 |
| noncanonical_rational_rejected | 非规范分数；work1 |
| input_129_bits_rejected | 129-bit输入；work0 |

两个正例用另一作者移植的独立ordinary-log oracle：z=(m−1)/m，log m=Σ[j=1..1024]z^j/j+tail，
0<tail≤z^1025/(1025(1−z))。
不调用生产atanh-log、生产sqrt或其输出构造答案。参照为k1=log m、k2=2log m、variance=1/(log m)^2、mu=1/(2log m)、sigma=1/log m。必须验证oracle整个参照区间被production盒包含，不只是float点或区间相交。

原Python oracle blob8d9d0b47debff5342f3447270d708b38b097ec12，16498 B/SHA256 911a9cec8a3f728d2175d5e9b6048dcb0e94943eae4778c5fdcad01cd196138c。8请求和oracle数学沿用；新V8 checker由greedy_and_frontier独立保存，Root须另核其freeze，本core包不把未交付checker当已完成资格。

## 6. 执行前唯一R1增量：负mu正例

Root在任何V8执行前追加唯一第9例，原8例不替换：rho=(1,3)、a=1、q1=[1/4,1/4]、q2=[1/8,1/8]。令L=ln2，则k1=2L、k2=3L、v=1/L²、mu=−1/(2L)、sigma=1/L。这一mu<0的共同law具有无条件命中概率exp(2mu a/v)=1/2；未命中时exp(−rho·infinity)=0，不能偷偷改成conditional-on-hit观测。

第9例复用原第1例已算的独立ln2区间；负mu上下端取反并交换。oracle仍只有ln2与ln3两次，共2048项，不新增series求值。源码预期该power-of-two正例主要work3972；尚未实测。唯一九例请求JSON及checker由greedy_and_frontier独立冻结；原8例JSON保留，只有新R1追加，不改变生产数学核或精度。

## 7. 未来唯一调用、成本和留存

若获Root准入，只在一个functions V8调用中显式实例化固定factory，按原8例顺序再第9例，每请求一次，共9次。第1、2例各一个独立1024项oracle，第9例复用第1例参照；不调用Python、不回放旧实验。结果未知，不预填passed。

core无clock。外层可Date.now前后记原值及差，仅有限非负差可记observed wall；Date.now不是monotonic或CPU时钟。CPU_seconds=null、RSS_bytes=null、OS_resource_enforcement=false；不能借Python协议宣称V8已实施1 CPU、512MiB或30秒rlimit。provider/isolate成本未知，不填0。

请求全文、每请求返回/拒绝、完整trace、oracle包围/包含判定、源码前后bytes/SHA、真实计数及成本未知字段应即时store/未引用Git保存。Root另审checker及输出cap/分块留存；超cap不能报全通过。不得丢弃失败后重跑替换首条记录。

本核仅是已知连续无条件首达law、两个已知折现率及有界Laplace观测的常系数参数反演。不覆盖完整reset价值V→q转换、未知事件费用、conditional-on-hit、隐藏统计误差、LLM全权重识别或新的Brownian模拟。
