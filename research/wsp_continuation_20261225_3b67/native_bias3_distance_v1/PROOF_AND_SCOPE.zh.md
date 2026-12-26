# 三偏置新旧 binary64 字的精确距离门

状态：独立新组件的源码准备。仅做 Python AST、HIA 文本生成及文本指令上界核算；尚未构造菜单、调用参考、Hepta 编译器、Core、native、模型或实际参数。既有 norm159、RN64、LDL 和 D/A 结果保持原字。

## 1. 新接口与零半径

唯一计划资格入口为 `exact_bias3_distance_ball(readbuf, mutbuf, mutbuf) -> u32`。三个 buffer 必须互不别名，由调用方保持所有权；本组件不分配、释放或发布参数。

| buffer | 长度 | 内容 |
|---|---:|---|
| input | 56 B | 7 个 little-endian u64，依次为 old0,new0,old1,new1,old2,new2,R |
| workspace | 3168 B | 三组各132个 u64 槽，每槽仅低32位有效；完成后依次为距离平方整数 D、负项整数 N、半径平方整数 Q |
| output | 8 B | little-endian u64，D≤Q 为1，否则为0 |

令 F(w) 是有限 binary64 字定义的精确有理值，a_i=F(old_i)、b_i=F(new_i)。目标为 `Σ_i (b_i−a_i)² ≤ F(R)²`。差是精确实数差，不是先计算 RN64(new−old) 后再平方。即使两个有限数的差超过最大有限 F64，仍是合法可判定输入。

本接口明确接受 **canonical +0 半径**。这允许核验零预算下的相同值和量化平台；old/new 的 +0、−0 数学值相同。半径的 −0 则作为非 canonical spelling 拒绝。既有 norm159 的正半径合同不变，不能把这个规则追写到旧结果。

状态和优先级：

1. 任一 extent 不符，返回3，不读取输入字、不写 workspace/output。
2. 顺序检查全部7字，任何 NaN/±Inf 返回1，不写 workspace/output。R 非有限也属于此门，优先于半径符号检查。
3. R 符号位为1，返回4，包括 −0 和负有限数；仍不写 workspace/output。
4. 预检通过后计算；球内或球外均返回0，output分别1或0。
5. limb 高位、最终 carry 或最终 borrow 不变量失败返回2；output仍未写，workspace可能已有前缀。下文证明主入口合法输入、正确整数/内存语义下这些状态不可达，不伪造合法输入的“status2测试”。

output 最后逐字节写入只保证正常完成路径和输入拒绝路径的合同，不承诺进程在最后8次 store 中途被杀时具有跨进程原子性。未知、faulted、budget终态仍由外层原记录保存；部分输出不能授通过或采纳。

## 2. 格点和正负累积

设 P=2^1074。有限字指数域 E、尾数 f 定义非负 M,h：E=0 时 M=f、h=0；否则 M=2^52+f、h=E−1。于是 `P·|F(w)|=M·2^h`，且0≤M<2^53、0≤h≤2045。

每对平方差为 `(a−b)²=a²+b²−2ab`。设 C 为正项累积，N 为负项累积，全部已乘 P²。先将各 a²、b² 加入 C；ab<0 时将2|ab|加入C，ab≥0时将2|ab|加入N。零符号如何分类不影响结果，因为对应积为0。三对完成后精确 D=C−N=P²Σ(a−b)²≥0。

第三组独立计算 Q=P²R²。从低位到高位做 C−N，覆盖第一组；第二组 N 和第三组 Q 保持。最终全部3168字节均有确定数学含义，可由独立 Fraction 参考逐字比较，不仅比较最终布尔值。

单个未加倍乘积严格小于2^4196；加倍项小于2^4197。每对可能正项小于4·2^4196，三对 C<12·2^4196<2^4200；N<6·2^4196<2^4199，Q<2^4196。D≤C。132×32=4224位覆盖所有中间累积及最终距离；三个坐标均取相反符号最大有限值也不会丢高位。

## 3. 一般 53×53 位无舍入乘积

本核只复用原 RN64 emitter 的文本构造 scaffold 和 load helper。新 product helper 使用整数部分积，不调用会舍入的 F64 mul/add/sub，也不声称原组件存在独立106位乘积ABI。

写 M_a=a_l+2^32 a_h、M_b=b_l+2^32 b_h，低段<2^32，高段<2^21。计算：

`p00=a_l*b_l; p01=a_l*b_h; p10=a_h*b_l; p11=a_h*b_h;`

`cross=p01+p10; middle=(p00>>32)+(cross & mask32);`

`lo=(p00 & mask32) | ((middle & mask32)<<32);`

`hi=p11+(cross>>32)+(middle>>32)`。

有 M_a M_b=lo+2^64 hi。p00<2^64，p01/p10<2^53，cross<2^54，middle<2^33；最终 hi<2^42，全部中间加数也远小于2^64。lo 的两个或字段互不重叠。每次 helper 使用四个 unsigned checked 部分乘积；每对两平方加一交叉共三次 helper，R²另一次，总计至多10次helper、40个尾数部分积。

位移 d=h_a+h_b+t，t=0表示普通积、t=1表示二倍交叉项。主入口保证 t∈{0,1}，故0≤d≤4091。四个32位积数字 a0..a3 对齐为五个数字，first=floor(d/32)≤127、s=d mod32∈[0,31]：

`v0=(a0<<s)&mask32;`

`vi=((ai<<s)&mask32) | (a(i−1)>>(32−s)), i=1,2,3;`

`v4=a3>>(32−s)`。

与 norm159 平方的偶数位移不同，本核必须覆盖 s=31。单个32位数字左移最多31位仍小于2^63，右移1..32，不执行移位64。每个 vi<2^32，或字段不重叠；first+4≤131。任一M=0直接返回0，不改累积。

## 4. carry 和 borrow

累加从 first 到131单向遍历。current、term均<2^32，carry∈{0,1}，因此 total=current+term+carry<2^33；低32位存回，新carry仍0或1。每个已处理前缀与未处理高位保持整数恒等式。workspace先全部清零，每个helper后仍是规范32位数字。容量界保证最高位carry为0；代码仍保留独立检查。

减法从0到131遍历。设 p 为当前C数字、n为N数字、borrow∈{0,1}，令 r=n+borrow≤2^32。若p<r，先选安全被减数 p+2^32，再做 checked subtraction，下一borrow=1；否则先选p，再减r，下一borrow=0。两种情况结果均在[0,2^32)。

**select 之前不构造会下溢的候选差。** HIA select 的操作数通常已经求值，不能写成选择 `p-r` 与 `p+2^32-r`。当前源先选择被减数后才做一次减法；p+2^32<2^33也安全。

逐limb归纳得原C−N等于已写低位加剩余高位减借位。全局D≥0保证最终borrow=0；不是假定每个低位原p≥n。相同大数完全抵消和跨大量零数字的borrow链均被覆盖。最后从高到低字典序比较 D 与 Q，完全相等接受 ≤。

## 5. 索引、借用与状态保持

主入口只访问input字0..6、workspace槽0..395、output字节0..7。末尾字节分别55、3167、7。内部base仅0/132/264，product最高slot为base+131；减法只覆盖第一组，读取第二组，比较读取第一/第三组。所有usize索引与offset乘8都远在机器范围内。

非有限、extent、半径域拒绝均发生在clear之前，故两个可写buffer保持调用前完整字节。内部状态2发生在预检之后，不能承诺workspace回滚，但完整output仍保持。所有helper是主入口约束下的内部函数，不能将任意外部base/twice或重叠buffer调用当作本证明的合法输入。

外部非别名来自正式工具路径：borrowed adapter 为每个argument创建独立bytearray owner并验证root/ident/backing object；native runner为各argument建立独立文件和存活mmap。原字来源保留在reference目录及RUNTIME_CONTRACT_SOURCES，不把这一证据推广为任意外部C地址的别名证明。未来资格仍须绑定实际相同adapter/runner。

## 6. 有限循环及独立 Core 上界

输入预检7字；清空396槽；3对各做3次product，R²再1次；每个非零product至多132轮limb；减法132轮，比较至多132轮。没有递归、内部owner分配或浮点算术。总外部buffer字节为56+3168+8=3232，最大调用深度3。

`STATIC_BOUND.py` 只解析生成文本，逐函数、块、操作、terminator和call边计数，不运行 HIA。采用已保存 `_Machine.invoke` 的计数语义：函数进入1 tick、每op1 tick、每terminator1 tick，call还加被调用函数完整上界。循环次数来自上述不变量；互斥的拒绝块也加在上界中，不以样例覆盖推断最坏情况。

本版文本静态上界为 **268,787 ticks/次主入口**，product helper上界19,786、读字helper59、写字helper51。合法路径product limb总轮数≤1320，减法与比较各≤132。冻结默认Core单例预算10,000,000，不增加既有研究profile上限。预算余量不证明Python VM墙钟或RSS必能完成；出现资源失败仍保留原终态，不自动扩大预算。

该计数是独立源码结构界，不是新Core测量。原 norm159 已保存的26例/52Core/52native结果只证明其原菜单和后端资格；不能替代本新乘积、符号和borrow逻辑的实际资格。

## 7. 独立参考与32例固定菜单

`REFERENCE.py` 从7个IEEE字直接解码Fraction，用三次有理差平方求 D，另用2Σmax(a_i b_i,0)求最终第二组N。序列化使用无界整数除2幂和取模，不复用HIA的部分积、carry或borrow。参考也不使用F64减法。所有拒绝保留输入workspace/output的完整原字。

菜单在源码中定义，但本准备不调用构造器或参考。32个预声明输入分为22个合法输入（16个球内/边界、6个球外）以及10个拒绝（4 extent、4 nonfinite、2 radius）。成功/失败必须同时比input不变、完整3168B workspace、8B output与u32状态；不能只验证一个布尔值。

合法例覆盖：R=+0相同值和异值；old/new两种零；最小次正规相反符号；两坐标次正规距离；正常/次正规邻字；1附近邻字及半径前一字；2^53附近大数相消；非零父向量的3/8、1/2、5/8勾股边界；第三坐标定位；一般交叉项31位移；长borrow链；最宽指数跨度；最大有限值相等、邻字、相反符号以及三对最大容量。

两个关键手工例：a=1、b=−2^−1074、R=1时，精确距离为1+2^−1074，必须输出0，虽然先舍入的F64差会等于1。a=MAX、b=−MAX、R=MAX时差不能装入有限F64，但整数核仍正常返回0而不是overflow错误。三对a=b=±MAX、R=0则大正负累积精确抵消，输出1。

拒绝包含extent优先于NaN/坏R、非有限new优先于负R、R NaN/Inf、−0半径和负有限半径。source输入词的正负零与radius的canonical规则分开。status2不可达来自证明，不由“菜单没触发”替代。

## 8. 下一阶段资格协议与成本

本次交付包括新emitter、生成HIA、独立参考、固定菜单、静态计数器与协议；不包含已批准科学入口。后续必须先单独编译准入，冻结真实Core/native工件，再批准一次32参考、64Core、64native资格；baseline/candidate两角色使用同一核，不称64个独立算法或输入。0模型、0实际bias、0阈值/PMF/训练/TEST、0owned调用。

建议沿用已核source closure与默认10M每例：编译阶段1CPU/512MiB、AS1GiB、CPU45/65、alarm60、外75；数值阶段1CPU/512MiB、AS1GiB、CPU60/65、alarm90、外105。父hard65兼容原native child60/60，不能再次出现父hard50使child设置失败的旧入口问题。实际launcher须核所有父子limit兼容性、源码/依赖beforeafter与真实进程终态。

总工件含最终RESULT上限32MiB、单文件8MiB；不能只检查RESULT写入前目录大小。未来driver应预留最终receipt容量并在写入后核总量；或使用独立最终工件门，不把预结果检查误称全目录限额证明。任何失败/未知不换key、不缩菜单、不改预算继续运行。当前尚未创建远端stage、资格driver、请求或批准。

## 9. 数学门不是采用权限

组件输出只回答三对实际存储字的欧氏距离是否在该实际R字以内。调用方仍须绑定三坐标确为目标bias、其余参数不变、父/子模型身份、真实半径合同及完整结果来源。它不检查实际动作、质量、NDU、前缀条件、pooled CVaR或回滚，也不判断R业务上合理。

它补足非零父参数下不能先舍入difference的数值基础；不是完整λ控制器、全原生信赖域优化、模型改进或生产采纳。所有旧核和旧冻结证据保持原字；新接口的R=+0规则明确仅属于本组件。
