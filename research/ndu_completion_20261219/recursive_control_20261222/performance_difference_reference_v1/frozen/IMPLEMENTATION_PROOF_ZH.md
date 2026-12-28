# 四例 performance-difference 参考：实现对应与执行合同

状态：source-only；本候选尚未调用数值入口。原证明/手算/四例协议来自
3d57c5806965d06f43803d7120a843250ab75374，原件不改。

## 1. 固定范围

只有 A/B/C/D 四个原声明有限模型。完整公共索引共12节点、12个legal动作、
7个服务后继；旧/新参数化表及D模拟器共实例化27节点、16服务后继，
也在原总节点32/后继64帽内。所有遍历另外计入结构工作。
每例均在完整合法菜单上计算Q，包括策略概率为0的动作。
B的人口context在初始时已公开，根值按给定3/4、1/4作线性平均。
公共控制币先揭示动作、没有额外时钟/费用；每个服务先对完整后继求均值、
再作用该服务的Phi，最后按actor概率混合各动作Q。

这些模型标签与binding字符串只是本数学输入的对应关系，
不构成真实host、模型来源或权限证明。没有自然模态/encoder/Head调用。
D使用固定reward及预声明theta/4终端费用，费用只扣一次；没有训练assessor。
E=1、2、4是此数学profile的输入，不能据此宣称canonical物理时钟实测。

MODEL.js每次从同一个theta生成整例表。A只有第二决策节点依赖actor；
B两个公开context共享同一theta；C是同一Bernoulli actor；
D的actor固定go，theta同时按原表达式改变完整P、E及已知费用。
没有将逐节点自由表冒作共享actor，也没有把task输出概率当环境law。
D模拟器只是明确的错误近似模型，仍保留新E和新费用。

## 2. 精确值、secant与占用

VALUE_AND_SECANT.js分别向后求旧J和新J，随后独立构造新算子作用旧J。
非终端residual为Tnew(Jold)-Jold，终端单列gnew-gold。
服务secant使用新E与两个均值Pnew Jnew、Pnew Jold：
chi=16E/[D(Pnew Jnew)D(Pnew Jold)]。
原/新值及每个条件均值均检查在[-4,0]，E检查在[1,4]。

物理nu和非归一mu都从同一初始rho向前累加全部incoming。
nu沿pinew Pnew，mu沿pinew chi Pnew；stop没有后继。
没有归一化mu，也没有把它当概率。逐节点差分恒等式和完整根求和
分别与两次向后计算的差比较；独立预先手算分数又作第三条对照。
这不是让两个同源递推互相证明而没有外部真值。

A固定检查错误归一化产生1/2而真实gain=32/45。
D固定检查省去终端项会遗漏-128/629；该项不能放进residual后再扣一次。
每一行还检查1/E<=chi<=E及nu/Bstage<=mu<=Bstage*nu。

## 3. 保守更新接口不读取新策略真实值

CONSERVATIVE_UPDATE.js的assess只接旧/新声明模型、current-policy critic C、
其固定误差界xi及可选近似新模型；没有Jnew参数，也不调用evaluate。
真实旧/新值仅由独立harness计算，用于核验结果和手算真值。
critic误差前件由harness逐节点核对|C-Jold|<=xi后记录。

actor-only使用各动作的E sum P xi及真实|pinew-piold|，stop误差为0。
identity在同一个有偏critic下仍得到paired residual=0、误差=0。
这保留了实际变化缩放，未用newT(C)-C错误替代paired残差。

joint项用同一完整branch空间上的TV=半L1和非负logE。
E比为2时，仅使用
abs(delta log E)=log2=integral(1/t,t=1..2)<=1，
上界1是有理数且标记exact=false。相同E给精确0。
程序从未调用log/exp，也不把E之差2冒作logE之差。
D的联合critic灵敏度系数为4*(2*4*(1/4)+1)=12；
D实际选用精确旧critic，xi=0，故不会凭此人为制造误差。

近似新模型的每行误差取4*max(Etrue,Eapprox)*TV加logE差上界，
stop和终端另扣净值误差。占用始终来自真实新有限模型，
不能把模拟器占用当真实占用。此处TV由两个完整已声明表直接求得；
它不是自然模型的统计置信界。

有符号全局下界使用真实nu与Bstage=各阶段E上界之积：
非负局部lower除以Bstage，负局部lower乘Bstage。
terminal也参加这一求和。所有相关节点完成后才发布lower。
逐点nonnegative gate另列；B会真实不满足此充分条件，
但全局lower仍为1/8，因此不能将局部拒绝误写为真实无改善。

D真实模型下保守lower=-8/51-1=-59/51；
D模拟器的root paired residual=8/21，模型误差4，
加terminal lower=-1后为-97/21。这些可能比[-4,4]真实差域更宽，
仍是有效保守下界；程序不把负下界当实际gain。
C及D的NotCertified与正代理分数都完整保留。

## 4. 独立输入、真值与拒绝

INPUT.json不含expected结果；TRUTH.json不参与模型或critics构造。
C的xi=1/4作为独立已声明input，真值另检查实际误差1/4。
运行按固定A/B/C/D顺序，未通过就保留已完成前缀并停止。
不存在选最好结果、调theta、换扰动、增帽或自动重试。

四个结构拒绝都附属于D，未新增数值实验点：
错误public_space、task、cost_rule，以及删掉原go菜单。
这些只调用comparison门，不对非法模型求值。
它们都必须返回InvalidComparison，而不是默认为兼容。
Malformed数值输入仍直接失败；绝不把未知/缺后继当0。

输出保留全部节点旧/新值、Q/均值、residual、terminal、chi、mu/nu、
critic/xi、局部及全局lower、完整正/负决策、所有检查和已完成primal前缀。
实际统计在唯一入口时才产生；本源稿不填实测数值或PASS数量。

## 5. 有理算术及真实计量

RATIONAL.js借用已独立审过的3381ae约分不变量，不复用其consumed入口。
它是新profile的独立源码实例，数组(n,d)始终d>0且互素。
add先求g=gcd(da,db)，新分子t与da/g、db/g分别互素，
所以只需再消gcd(t,g)；mul完全交叉消去两组分子/分母公因子。
负分子整除仍精确，零规范化为0/1。其余调用由这些不变量封闭。
reduced仅由q、add、mul、neg内部使用，无未验证外部裸有理端口。

q/add/mul/neg每次进入记一次rational attempt，成功返回记returns。
sub由neg+add计量；div由倒数q+mul计量，不虚加独立构造。
实际Euclid每轮计gcd；数值BigInt基本运算、GCD和分数比较的乘积
均过integer wrapper。分数比较另计compare。失败那次attempt计入观察值。
符号/位长观察及bounded格式化的字符串操作不冒作数值算术wrapper，
它们受输入/输出及bit门约束。各节点/动作/分支的遍历、建立及序列化
计structure；不是CPU时间或真实episode费用。

原冻结帽保持：
rational200000、integer2000000、gcd1000000、compare100000、structure200000；
接纳值与每次算术预飞上界均2048bits。
乘积预飞bits(a)+bits(b)，和差max(bits)+1，除余不扩大该输入位宽；
预飞超限在运算前拒绝。因此没有gradient参考原先允许的4096位临时乘积。
相对真实结果位宽，预飞可保守拒绝；不得换浮点补算。
gcd也受逐轮计量及位宽门，没有隐藏的无限精度路径。

cooperative wall cap10000ms从makeArithmetic进入开始，
每次tick检查时间倒退/超时；含run内输入解析、算法与输出检查，
不把模块源解析/Root封包读取称作该计时的部分。
不是不可抢占的硬deadline，也不是生产owner费用闭合。

## 6. 单次与失败前缀

prepareOnce只装载固定四模块；run开始先置consumed。
无论成功失败，再调用同实例run均EntryAlreadyConsumed。
Root必须在持久调用记录里先消费此候选身份，进程重建不授权重试。

输入和独立真值各<=32768 UTF8 bytes；每源码<524288bytes。
case/output记录先核120000byte累计保留预算再追加，
给完整状态/首错/计量留余量；最终JSON仍严格<=131072bytes。
snapshot返回深复制，无法外改保留状态。
异常时先保留已有cases/checks/events、原name/message/code/detail和计数，
再原样throw同一个异常；未完成case不会冒作已完成。
已完成局部前缀不等于完整全局准入。

0 H、Rust、模型、网络或自然任务调用。
本模块不接生产EpisodeWorkAccount；结构账与实际费用仍严格区分。
