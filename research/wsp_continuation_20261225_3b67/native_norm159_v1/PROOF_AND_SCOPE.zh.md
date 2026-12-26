# 实际 binary64 参数的精确 159 维球门：源码与证明

本件是独立新组件的源码准备。它既不解线性系统，也不选择乘子，不修改已合格 LDL/RN64 核、既有 D/A 候选或任何模型。当前未调用用例构造器、Fraction 参考、Hepta 编译器、Core 或 native。后续编译资格与数值资格分别需要绑定原字的独立批准。

## 1. 输入、输出与判定对象

唯一计划资格入口为 `exact_norm159_ball(readbuf, mutbuf, mutbuf) -> u32`。三个实参必须是不同、互不重叠且在调用期间保持所有权的缓冲区。

| 参数 | 长度 | 内容 |
|---|---:|---|
| input | 1280 B | 前 159 个 little-endian u64 是实际存储的 binary64 参数字，最后一个是正半径 R 的 binary64 字 |
| workspace | 2112 B | 两组各 132 个 u64 槽，每槽只使用低 32 位；先存 S·2^2148，后存 R²·2^2148 |
| output | 8 B | little-endian u64：S≤R² 为 1，否则为 0 |

其中 S=Σδ_i²。所有平方、求和及比较都是输入字定义的精确有理数运算，不经过浮点乘法、平方根、范数归约、容差或 F64 输出舍入。R 是本次输入实际字；它不是外部十进制近似。组件不会自行判断 R 是否等于某个模型合同的预算，调用方必须另行绑定 packet、R 与候选身份。输出为 1 也不构成模型采纳、质量通过或全原生优化完成。

返回状态与优先级如下。

1. 三个 extent 任一个不符，返回 3，不读取输入字、不写 workspace/output。
2. 依序检查全部 160 字，存在 NaN 或 ±Inf，返回 1，不写 workspace/output。此检查先于半径符号，因此非有限输入与负半径同时出现时仍返回 1。
3. 半径为 ±0 或负有限值，返回 4，不写 workspace/output。δ 中的两种零都接受。
4. 预检通过后，清空 workspace，计算两组整数，写出 0/1，返回 0。球外是完成的合法数值结果，不是失败状态。
5. 内部槽高位或最终 carry 不变量被破坏时返回 2；输出仍不写，但 workspace 可能已有前缀。下面证明在入口合法输入与正常整数/内存语义下该状态不可达，所以不伪造一个“有效输入导致内部错误”的数值用例。

以上输出保持只针对函数自身完整返回路径。最后 8 字节逐字节写入若遭进程终止，不承诺跨进程原子提交；外层必须保留 unknown、faulted 或 budget 真实状态，不以部分字节形成通过。

## 2. 二进制格点及固定容量

设一个有限字的指数域为 E，尾数域为 f。忽略符号，定义：E=0 时 M=f、h=0；E>0 时 M=2^52+f、h=E−1。于是

`|x| = M·2^(h−1074),  0≤M<2^53,  0≤h≤2045`。

因此 `x²·2^2148 = M²·2^(2h)` 是非负整数。单项严格小于 2^(106+4090)=2^4196；159 项之和严格小于 159·2^4196<2^4204。132 个 32 位 limb 提供 4224 位，所以 δ 的总和与独立 R² 都不会超出固定容量。

这个容量证明覆盖最大有限 F64、最小次正规数、正常/次正规边界和任意符号，不要求浮点运算的中间值有限；核中没有这样的浮点中间值。符号位只在半径域检查中使用，平方自然忽略 δ 的符号。

## 3. 53×53 位整数平方

本核移用已审 RN64 emitter 内部的无舍入 partial-product 恒等式，写成自己的整数 helper。旧 RN64 并不存在一个可直接调用的独立 106-bit 乘积 ABI；本核也绝不调用会舍入的 `f64_mul_word`。

写 M=l+2^32·u，其中 l<2^32、u<2^21。计算：

`p00=l*l; p01=l*u; p11=u*u; cross=2*p01;`

`middle=(p00>>32)+(cross & (2^32−1));`

`lo=(p00 & mask32) | ((middle & mask32)<<32);`

`hi=p11+(cross>>32)+(middle>>32)`。

这严格满足 M²=lo+2^64·hi。p00<2^64，p01<2^53，cross<2^54，middle<2^33；hi<2^42。所有 checked u64 加、乘、左移都在范围内，不依靠截断。lo 的两个按位或字段互不重叠。

从 lo/hi 提取四个 32 位数字 a0..a3。指数位移 d=2h≤4090，first=floor(d/32)≤127，s=d mod32 属于 {0,2,...,30}。五个对齐数字是：

`t0=(a0<<s)&mask32;`

`ti=((ai<<s)&mask32) | (a(i−1)>>(32−s)), i=1,2,3;`

`t4=a3>>(32−s)`。

每个 ti<2^32；两个或字段仍不相交。左移至多 30 位、右移介于 2 和 32，不出现移位 64 的边界，也不先求一个超 u64 的移位值。first..first+4 至多到 131，因此全部项被 132 槽覆盖。M=0 直接返回，不改变当前整数。

## 4. 逐 limb 累加不变量

从 first 到 131 单向循环，选择对应 ti；超出五个项时 term=0。设旧槽 current<2^32、carry∈{0,1}，则

`total=current+term+carry <2^33`。

新槽存 total mod2^32，新 carry=floor(total/2^32) 仍在 {0,1}。每一步都精确保存已处理低位与剩余高位的和。清空后所有槽为零；每个完整平方加入后仍是精确非负整数的规范 base-2^32 表示。第 2 节的容量界保证最高槽后的 carry 为零。代码仍显式检查 current≤mask32 及最后 carry=0，以拒绝内部不变量破坏。

主入口前 159 次将平方加入 base=0 的数组，第 160 次只加入 base=132 的 R² 数组。每个 source word 的标号、符号、指数都来自原输入，算法不对 δ 做重缩放或修改。两组计算结束后，从 limb131 到0 的字典序比较等价于整数比较；全部相等走 ≤ 的成功分支。

## 5. 索引、所有权和有限循环

输入只读取字 0..159，最后一个字覆盖字节1272..1279。workspace 只访问槽0..263，最后一个字节为2111；output 只写字节0..7。base 只能由主入口选为0或132。所有 `usize` 加、乘索引都远小于 2^64，checked 下标不会溢出。helpers 不作为本次外部独立资格入口；它们的前提由唯一主入口建立。

有限循环上界：预检160字，清空264槽，平方helper调用160次，每个非零平方最多132轮，比较最多132槽。不存在递归；最大调用深度为3。核内没有 owner allocation、借用拆分或释放操作，外部正确长度缓冲总数3400 B。

所复用的正式 borrowed-byte adapter 给每个实参建立不同 `_Owner(-index-1, bytearray(...))`，并在报告时检查不同 root、ident 与 backing object；native runner 给各 case/argument 建不同文件，保留同时存活的独立 mmap。来源在 `RUNTIME_CONTRACT_SOURCES.json` 及对应原字文件中。这个已核源路径提供本资格的非别名条件，不把它推广到任意外部 C 调用者提供的重叠地址。

## 6. Core 步数上界

`STATIC_BOUND.py` 只解析生成文本的函数/块与指令行，不导入 Hepta、不解释 HIA。它按已绑定 `_Machine` 语义计算：每次函数进入1 tick，每个操作1 tick，每个 block terminator1 tick；call 操作另外计被调用函数的完整上界。每个块用上述循环不变量给出的最大访问次数，互斥失败块也一起计入，因此是向上的路径界。

生成原件 `STATIC_BOUND.json` 的入口上界为 **3,220,827 ticks**；辅助读取59、写入51、平方累加19,762。数据依赖的全部非零平方 limb 轮数至多21,120。这个上界适用于所有入口合法/拒绝路径，不是仅26例的测量值。实际数值资格仍须核每个 Core ledger≤该界。

本次请求的 Core 每例预算固定10,000,000，低于既有研究 administrator profile 上限100,000,000；不改 profile 源码、默认或安装身份。静态步数界不证明 Python VM 的墙钟完成时间、容器 RSS 或编译器正确性；对应资源上限仍可能导致真实失败，失败后不自动加额或重试。

## 7. 独立参考与预声明菜单

`REFERENCE.py` 从每个 IEEE 字独立解码为 Fraction，直接计算159次有理平方和与半径平方，最后用无界整数除幂/取模序列化132槽。它不调用 native limb recurrence、被测 HIA、LDL、NumPy 或浮点 norm。参考同时保留输入拒绝时的 workspace/output 原字。

`CASES.py` 只定义菜单，导入时不构造 packet。固定26例包含16个合法输入（11个球内/边界、5个球外）及10个拒绝（4 extent、3非有限、3半径域）。边界覆盖±0、最小次正规、正常/次正规相邻字、原研究 R 及±1字、3/8与1/2的勾股边界、最大有限字、159项密集 carry、30位部分位移与宽指数支撑。拒绝组合验证 extent 优先与非有限优先，不通过重排数据回避失败。

资格计划只构造菜单一次，参考 expected 调用26次；一次正式 evaluate 对相同实现的 baseline/candidate 各作一轮 Core 与 native，共52 Core、52 native，warmup=0、repetitions=1。每次比较返回状态、三个 buffer 的全部长度及 SHA256，独立 oracle 全字节同时保存。native runner 的报告另与父进程终止后的实际 backing file 快照核对。这里不声称保存了每个 borrowed native 实参的原始输出副本；完整字节值由独立 oracle 给出，实际回执绑定全 buffer 的哈希与长度。

## 8. 编译、执行与资源合同

先有单独 compile-only 阶段：一次 import、Core admission、native emit、encoding rederivation，0参考用例、0Core执行、0native执行。它产生本新核实际 Core/native身份；目前这两个身份未知，不拿旧 LDL 身份代替。数值协议的 draft 必须在 compile-only 可信完成后，以原结果绑定身份再冻结；只有这几项来源绑定可以填充，不能根据数值效果改菜单、算法或资源。

两个入口均核独立批准原字、协议原字、runner原字；所有新 source、既有311-package digest、204 support、121依赖文件、原inventory、linker及来源证据在前后核对。失败保留 source gate、oracle prefix、测量与 cost ledger；未得到完成报告时调用数未知，不填0冒充没有执行。

预定 compile-only 父 CPU20/25秒、AS1GiB、alarm35、外层45秒、cgroup512MiB/1CPU/nice19。数值父 CPU60/65秒、AS1GiB、alarm90、外层105秒；context总墙钟60秒、native共享墙钟10秒、child AS256MiB。既有 runner 根据 ceil(timeout_ms/1000) 设置 child CPU，两次 Core 子进程各自最多60/60秒、native至多10/10秒，因此不超过父 hard65；child AS256MiB不超过父AS1GiB，child及父FSIZE都是8MiB。父进程自身 CPU 计时与结束子进程累计CPU分别记录，不把 RLIMIT_CPU 当整个进程树 CPU 总量。

总 artifact 预定32MiB、单文件8MiB；主alarm与外层H是不同门。上界、请求或协议字段不是实际 cgroup enforcement 证明，未来必须保存真实 start/terminal/getrlimit 与产物。此次仅准备，不创建Rog目录、不启动进程、不探测云资源。

## 9. 与信赖域控制器的边界

本门只闭合实际字的 `S≤R²` 判定。SPD、残差、KKT gap、乘子搜索、真实解单调性、控制器意图、quality/rollback/采纳仍是独立门。R 的缩小 reservation 也不是本门擅自加入的预算。

独立 review 的三项澄清已经以新 `DESIGN_ERRATA.zh.md` 追加记录，旧 trust-region v1 freeze 保持原字：word二分宽度是 `ceil(width/2)` 递推；无符号word序仅用于signbit=0有限非负字；本模块使用独立整数partial product而非旧rounded乘法ABI。有限菜单通过只能资格该菜单的实际后端；一般算法正确性来自本证明及后续编译/语义审查，两者不得混写。
