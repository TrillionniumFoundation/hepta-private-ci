# 调用、整数及原件预算 V1

以下均是执行前纸面上界或固定协议，不是实测结果。原新 core 的上界沿已审方法；本资格额外公开自己的参考与保留费用，不把有限 Work 当机器周期或完整 host 费用。

## 1. 候选工作账

令 u=1 表示两个 upstream identity 声明均存在，否则 u=0。
准入 A(N,Y,u)=35+Y+6u+10N+2N²+6N²Y。
floor 返回 F=A+12+Y(7+9N²)；N,Y≤4 的最大值1117。
adapter 返回 G=A(N,Y,1)+14+15N+2N²+13N²Y；最大值1439。
输入、源 wire 和 work 字段的语义不因该计数改变。

10 floor 正例依次 82,105,211,211,105,279,82,211,1117,105，总2508。
18 floor 拒绝有16个真实 Work，attempts296、completed294；两个顶层拒绝无 Work。
floor 总2804/2802。两个 adapter 返回124+1439=1563，五拒绝90+109+75+81+5=360，因此 adapter 总1923/1923。
完整35案总4727/4725。原量化器和 directional_moments 调用数必须实际观测为0。

q_calls 对进入每个顶层函数只计一次，包括构造 Work 前的两个拒绝。Step/require、内核入口、检查器步骤、host 时间是不同计量，不混加成一种费用。

## 2. 独立参考界

正例中每项非负计数≤Q，Q≤2^61。观察行边缘≤Q；p,d∈{0,1,2,3,4} 且0≤p≤d，插值分子≤4Q，完整观察概率分子≤16Q²≤2^126。
a,c≤Q²，s≤2Q²。曲率 a−s+c 的绝对值≤2Q²，顶点分子 2a−s 绝对值≤2Q²。可行内点最小值的原分子/分母计算严格小于2^250；与 floor/端点比较的交叉乘积小于2^380。采用512位参考界；没有依赖 host float 或采样式数值容差。

add/mul 在执行对应有界整数操作前核位数，ratio 检查正分母。标准 Fraction 的约分/比较在上述有限整数范围内，但逻辑 step 不是这些库内部 bit-operation 的计数。候选的128位系数边界与参考512位中间量分别记录，不把候选底层宽源上界等同此固定fixture值。

一次输入+输出的独立 typed 解析不超过2048个节点。最大的合成桥输入按字段树计1694节点；其返回≤271节点，kwargs仅3节点。每节点最多13个 Budget 步，关系、工作账、边缘化/五节点/顶点与 wire 对照额外保守少于32768步，故固定案例每案小于65536逻辑步。硬帽仍固定131072步/案；35案合计最多4587520步，整组另有45s合作deadline。未运行，不把此上界写成实际用量。

12个正例参考、60个完整观察节点、27个二次分支、135个节点恒等式。所有23拒绝没有参考数学求值。未测试时间帽边界本身的晚到触发；唯一候选 deadline 负例是预先过期。

## 3. 类型 wire 的有限容量

候选输入/输出以独立 typed JSON 保存；整数和 Fraction 分子分母用规范十进字符串，bytes 用小写hex，tuple/list、类全名及字段顺序均保留。普通元数据不接受 JSON 浮点数、重复键或超过24字符的数字词元。typed整数最大256位、深度24、节点8192、序列256、映射32。固定数据远小于这些硬帽。

最大合成桥包含282个 Ratio小记录、至多265个 Fraction标量、264个网格整数、9个32-byte digest，以及有限容器与字段名。对 Ratio逐个192B、Fraction64B、网格整数40B、其它整数至多64×64B、字符串32×256B、digest96B、至多320个其它容器各256B并另为最外层保留1024B，合计小于192KiB。这里是对固定源码构造的完整字段计数，不是任意 caller 提供对象的容量承诺。

floor源wire理论≤8191B，evidence≤4096B；独立reader会核实际长度。两份wire的hex嵌入≤24574B，配全部分支、binding、work仍小于64KiB。adapter返回亦小于64KiB。固定拒绝traceback显式帽16384字符；本次源/路径和固定错误为ASCII，含转义的原exception/outcome小于64KiB。超过帽是保留失败，绝不截掉后宣称通过。source/output路径固定ASCII≤256，防止无限长路径破坏该固定输出估计。

因此所有105个INPUT_BEFORE/INPUT_AFTER/OUTCOME的固定实际单件估计<192KiB；执行硬帽256KiB。正例原wire仍另存原字节，与typed内嵌bytes逐字联结。未构造对象验证这些估计；ROOT可由固定代码独立复核后才执行。

## 4. 名单与总原件

正常244个文件：
- 14个根级全局文件，见q_contract.GLOBAL_FILES；
- 35案各5个：ENTERED、INPUT_BEFORE、OUTCOME、INPUT_AFTER、DONE，共175；
- 10个floor正例各SOURCE/EVIDENCE原wire，共20；
- 35个独立checks记录。

前置seal恰201件：前6个全局前置件+175+20。seal自身是第202件；CHECKER_IMPORT、CHECKER_EVENTS、CHECKER_SUMMARY加35 checks共38件到240；SOURCE_AFTER/RESOURCE_AFTER到242；QUALIFICATION/ENTRY_RECEIPT到244。
只额外允许FAILURE.json与RETENTION_ERRORS.json，总246。无任意文件名扩展，无分包绕cap。任何失败形成的部分文件也占bytes和文件数，绝不删除或回收其预留。

分类硬帽：typed256KiB、ENTERED/DONE8KiB、raw wire16KiB、checks16KiB、两JSONL各256KiB、其它metadata512KiB；所有单件小于FSIZE2MiB。总bytes硬帽32MiB。固定checks每件完整关系与参考记录<4KiB；CHECKER_SUMMARY收35件后<256KiB。全部根级其它元数据由≤128源记录/≤37模块与35案例组成，每件<256KiB。

正常固定保守估计：
105×192KiB+70×8KiB+20×16KiB+35×16KiB+2×256KiB+12×256KiB
=25788416B。另两失败元数据各512KiB后为26836992B，小于33554432B硬帽。
这不是对任意OS故障输出长度的成功保证；若发生超帽/磁盘/cleanup失败，原文件保留且资格失败。writer在写之前预扣完整目标字节；写到一半失败也不退回预留。未来外层收取还必须按真实原文件再次计容。

## 5. 时间与来源闭包

35次每call最多5s合作门，加全checker45s为220s。phase300s包含上述源码/序列化/收取检查开销；异常后只留15s cleanup且不再进入science。外层330/360s只是未来运输建议，未创建RUN。AS512MiB、单CPU、FSIZE2MiB的实际读回须匹配。

source manifest本身用外部SHA绑定；manifest列所有runtime/原basis/协议payload，最大128件、单源读2MiB。新四个控制元数据不参与自身递归hash，未来transport必须另pin。前后逐字核payload和manifest，并核实际加载的package path、module file/spec.origin和4个受观察函数code filename。

本包只freeze源码；0 Python AST、0import、0fixture、0candidate、0checker、0provider、0Git ref。新资格没有被视为既有false或UNKNOWN结果的重跑，也不赋予真实控制权限。
