# 精确因子 codec：独立静态审阅

## 结论与阅读范围

未发现必须修改的数学或源码问题。已全文阅读85行解码源、最新理论（含事后2256-bit解析补充）、协议和实际中文报告；已读取固定input与actual JSON原字节并核SHA，后两者只观察schema、身份、形状、work及postcheck元数据，没有base64/浮点字解码、候选构造或数值复验。

固定树为 `af217557bc5dbb08b017231655d55381eb42d7bf`，PUBLIC仓库TrillionniumFoundation/hepta-private-ci。源blob `c3ed65affd69343dc072467fdaba7e56367c3df9`：4307 B / SHA256 `65a4bb97a5520cde6385dfdd83fc4ce8d48dbdf625f59bd596232126efa3b644`。最终理论blob `71a3bd032c7abdea34a2455c73add089ae7835fb`：4289 B / `1e7069c3abdc4746a8204883fb045d4f10e06fe57407d929b2748cef79df8dae`。

## 1. 格式与尺度

每Cell的128 F32小端词占512B，三个F64小端增量占24B，半径u64占8B；从cell偏移544i开始分别读0..511、512..535、536..543。12条共6528B。父3×128 F32行独立占1536B；所有读偏移在已检查数组长度内。u32的Number加权和不超过2^32−1，故读取不会丢整数位；u64用BigInt逐字节积累。

有限F32单位解码为signed mantissa×2^(E−1)（normal）或原fraction（subnormal），公共尺度2^-149；F64同理以2^-1074为尺度，normal尾数53位和exponent−1移位正确。非有限在构造大整数之前拒绝。hidden另先检查原始绝对位模式≤0x43800000，即|h|≤256。

令h=n2^-149，δ=d2^-1074，P=p2^-149，N=Σn²>0。则
$$
\frac{\delta h}{\|h\|^2}=\frac{dn}{N2^{1074+149-298}}
=\frac{dn}{N2^{925}},\qquad
P+\frac{\delta h}{\|h\|^2}
=\frac{pN2^{776}+dn}{N2^{925}}.
$$
这里776=925−149。正负、subnormal和零坐标均不改变恒等式。原型全零拒绝；精确绝对权重零采用+0，与原全有理构造一致。没有先经过F64权重proposal，也没有分别舍入P和增量。

中心Q16使用RNE(|n|/2^133)再恢复符号，133=149−16正确；h域门保证|Q|≤2^24。半径直接保留冻结u64；本实现要求0<R≤2^57，不是任意新几何规则的构造器。

## 2. 不约分的RNE及溢出顺序

对正分母，非负n的商余q=floor(n/d)、r=n mod d，在2r>d或2r=d且q奇数时加1。这依赖有理值，不依赖是否约分。负数先取绝对值并在最终词恢复符号，最近偶数的对称性适用。

源先检查n<d(2^128−2^103)，因此overflow中点及以上一律拒绝；该中点等号应舍入到无穷，拒绝正确。之后才执行n<<126或n<<149。exact zero为+0，非零负值下溢为-0。subnormal路径可舍入到0或最小normal，正常尾数进位及最终E/m范围检查正确。

在非subnormal分支，n/d≥2^-126且低于overflow中点，初始bits(n)−bits(d)在[-126,128]。一次二进尺度比较后e=floor(log2(n/d))位于[-126,127]；最终shift=e−23位于[-149,104]。正常最大尾数进位到e=128只会在已拒绝的overflow中点及以上发生。

## 3. 所有BigInt临时值的解析上界

以下是格式/分支证明，不能与检查点实测1365混用。有限父F32给|p|<2^277；合法hidden给|n|≤2^157；128项norm给N≤2^321。有限F64给|d|<2^2098。因此

- |pN|<2^598，|pN2^776|<2^1374；
- |dn|<2^2255；
- |pN2^776+dn|<2^1374+2^2255<2^2256；
- denominator=N2^925≤2^1246，始终正。

这些包含尚未执行任何F32范围判断的最大分子，故也覆盖随后overflow拒绝的失败路径。overflow比较的denominator×(2^128−2^103)<2^1374，不会制造更大的临时值。

能继续舍入的绝对分子a<denominator×2^128<2^1374。固定149位左移于是a<<149<2^1523；126位分支更小。指数试比较最多左移denominator128位或a126位；正常最终缩放最多左移denominator104位或a149位。nearest内部2r在shift≥0时小于2^1351，其他candidate分支小于2^1247；中心量化的2r小于2^134。商及尾数进位也更小。u64读取、F64解码、norm部分和等均小于2^2256。

故所有源中实际BigInt值绝对值均严格小于2^2256，位长至多2256；8192-bit检查点门比此宽。这个证明不是通过重放所有词取得，也不是HIA多字整数实现、CPU或进程内存峰值保证。逐坐标未约分不引入gcd，是源码性质；BigInt除法本身仍有位复杂度。

## 4. 公共父引用与表示等价的条件

6528B不是独立完整模型。解码方还需精确相同的父checkpoint、完整head、1536B父三行、行序[0,2502,4797]、teacher顺序、解码源和payload身份。input明确列parent checkpoint SHA116a0253…、full-head SHAc462f2f3…和三行1536B/c0fcabde…；这些是外部manifest/owner必须验证的绑定，不是函数内部已认证事实。本次没有再取得checkpoint或解旧NPZ。

该函数只检查Uint8Array形状、数值域和固定循环；自身不hash输入、不验证payload的来源、中心间分离或半径选择过程。radius≤2^57与hidden合法只证明机器范围，不证明新支持正确。固定payload外部准入及可信串行不可变输入是本次合同的一部分。

比较24672B显式字段与6528B因子字段，是同一12patch的两种表示，差18144B。共同parent、解码代码、manifest及网络报头另计。展开缓存仍需原18432B候选、6144B中心和96B半径；JS BigInt/数组对象还有开销。不能由通信字段减少推出完整运行速度、低峰值内存或分布式已执行。

每Cell最终选择必须保留index。旧shared-W1布尔hit不能选择12份不同权重。原门、旧W1、原native88及其结果保持不变；同字节解码不产生新native、递归EOS或owner采纳证据。

## 5. 已存记录、账本和本次未执行范围

协议冻结source4307B、input11398B/SHA111cb64df028daebe66f806dd6ada6d8663d065dbbc216c14fee77aa716427d8，payload6528B/SHA031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d及parent pin。实际JSON原98633B/SHA67c29ecb046640df180de6e2408394a184b14a4b2c3205596bfff683520560d1已做原字节身份核对。

已存work记载1920 F32解码、36 F64解码、1536平方/累加、9216坐标乘法、4608加法/固定移位、4608 candidate RNE、1536中心量化、6144商余最近偶数、0gcd/model/query。循环结构与这些分类相符。nearest次数6144对应本次candidate非零路径；一般exact zero无需除法，所以不能将它当所有准入payload的无条件固定次数。计数不是每一个底层BigInt primitive的完整账本。

原postcheck记录4608词、1536中心、12R与旧冻结原件相等，candidate SHA65e92cc3…保持不变。本审阅只观察这些已存字段，没有再次比较或构造这些数值，不计新资格。原Date.now85ms包含规定parse+decode，排除postcheck/SHA/输出/发布；CPU/RSS/version未知，不据85对425的单次粗读数宣称稳定加速。

失败partial保留work，包含已进入的attempt计数；未承诺所有未完成输出数组保留。只有正常return及独立外部postcheck成功才能宣称完整恢复。新解析2256-bit上界在原实际之后加入，属于独立静态证明，不重写原source或将历史有限观察冒充全域验证。

## 最终意见

接受当前指数恒等式、溢出拒绝顺序、RNE与全部BigInt≤2256-bit证明；无需修改已冻结source或重跑。后续机器codec/真实消费端仍需按相同格式、父版本、Cell索引和完整head图另行接线。这份peer仅保存未引用Git对象，0解码器调用、0RNE、0gate query、0模型、0新测试和0ref更新。
