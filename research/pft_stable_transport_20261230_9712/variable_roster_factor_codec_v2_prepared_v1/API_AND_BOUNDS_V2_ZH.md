# Cell factor codec V2：实现 API 与范围

状态：SOURCE_ONLY。四个纯标准库模块及一份新资格程序已经写成，尚未 import、AST、执行或运行任何 fixture。原 V1、原 patch、活动 generation 和原资格记录保持原字节。

## 1. 已实现与尚未实现

本包实现 192B 头 + 544N 原记录的 V2 容器、精确整数权重 decoder、结构性 append/legacy 导出，以及 32+520N 的新 gate-body 编码。N 固定限制为 1..64；codec 的 R 接受 0..2^57；hidden 的精确平方范数仍须大于0。真实权重计算保持共同 parent 和原整数公式。

本包没有 gate query/Core/HIA/VM/native 实现，没有 owner CAS、生产授权、Outcome 或模型执行。新 body 的高位状态码已经在源码常量和协议中写定，但不能把编码一个 body 视为执行过这些状态分支。

输入均为 immutable bytes；expected pins 和 trace 为普通 Python dict。调用端在可信串行进程内负责固定源码/输入和不并发篡改参数。本包不是恶意 Python 内存隔离沙箱。所有真实来源身份均须由外部已审输入清单提供，不能靠自己填写 SHA 获得授权。

## 2. 模块与五个入口

- codec_v2_contract.py：严格 JSON、身份/长度/类型门、工作账本。
- codec_v2_exact.py：逐位 F32/F64 公共单位、Q16 ties-even、绝对 F32 RNE。
- codec_v2.py：四个容器入口。
- codec_v2_gate.py：一个 gate-body 编码入口。

入口及参数次序：

1. encode_container(payload, parent, context_json, cell_ids, generation, trace)
2. decode_container(container, parent, context_json, roster_json, expected, trace)
3. export_legacy12(container, parent, context_json, roster_json, expected, trace)
4. append_container_structure(container, parent, context_json, roster_json, expected, new_records, new_cell_ids, trace)
5. encode_gate_body(container, parent, context_json, roster_json, expected, trace)

每次 trace 必须为新的空 dict。成功结果全部可 canonical JSON 编码，其中 binary 使用 base64；完整普通失败将 error code/type 和已发生账本写入同一 trace。非法 trace 在入口拒绝且不修改原 dict。内存耗尽、进程杀死、无法写回等仍必须由外层真实终态记录；不承诺这些故障总能留下完整 Python 对象。

### encode_container 的准确含义

它验证字节长度、N、ID、generation、context 和原件摘要并建立 header/roster，**只作结构编码**，不解码 hidden/δ/parent，也不产生权重。结果明确 numeric_records_validated=false。结构性编码允许保留尚待数值审查的原字节；之后 decoder 才执行 finite、非零 h、半径和 RNE 门。

expected pins 的精确字段为：

- container_sha256
- parent_rows_sha256
- context_json_sha256
- roster_json_sha256
- common_context_sha256
- roster_sha256
- generation（规范 u64 十进制字符串）

前四项是原 JSON/原 binary 的普通 SHA。后两个 context/roster SHA 使用各自 ASCII schema 前缀、一个 NUL、canonical JSON 原字节的拼接；不是同一种哈希口径。所有 hash 文本恰为64位小写 hex。

### decode_container

重新核对完整四原件和全部 header/roster 字段，逐字 hash 所有544B记录。parent 384词先一次逐位解码。每 Cell 独立解析128词 h、3词 δ 和 R，生成384个绝对 F32词。返回全部展开 patch 原字节/base64与SHA、所有中心/半径/精确 norm 字符串、count 和输入pins；不只留摘要。

R=0合法，h=0仍拒绝。signed-zero 原记录在 wire 中不改；精确权重有理式为0时，输出依原RNE约定为+0。不能据 δ=0 声称所有输出都逐位等于含-0的 parent。

### export_legacy12

先核完整 V2 wire，再要求N=12且每个R>0，并执行新 decoder 的全部数值门。返回原6528B payload，仍不执行旧V1。返回的 v2_decoded_patch_sha256 是本次新算法输出身份；只有另与封存旧结果逐字比较之后，才可宣称该实际旧结果的完整数值兼容性。没有这项比较时 archived_V1_patch_compared=false。

### append_container_structure

新增1或2条原记录，新总数≤64，旧 generation 不能等于2^64−1。它复核前驱全原件、拒绝旧ID冲突，逐字检查旧payload前缀和旧roster记录，生成g+1结构容器。新记录数值尚待decoder；新旧/新新几何尚待已审append几何模块。结果不会宣称旧参数场保持、生产提交或CAS。单个容器的成功编码不是活动generation切换。

### encode_gate_body

直接从同一固定四原件重新核wire并读取各 h/δ/R，复核parent finite，量化中心。它不接受一个未经来源绑定的“decoder结果字典”作为数学证据。每项R还须≤2^55，超出明确 GATE_RADIUS_CAP，绝不截断。

该入口会重新读取/量化，不把这部分计为缓存复用；没有 candidate RNE，所以不证明展开权重没有overflow。调用端必须把 body 和已完成 decoder 输出通过同一输入pins绑定。它不实现query，不处理模型hidden，也不返回一次真实命中结果。

## 3. exact types、canonical JSON 和输入上限

二进制只接受 type(x) is bytes。不能把可变 bytearray、memoryview 或整数list冒充已绑定原件。generation只接受0..2^64−1的规范ASCII十进制字符串；拒绝整数、bool、负号、前导零、指数和越界值。

JSON先核原字节cap和ASCII，再作尊重字符串/转义的深度扫描，最大6层；之后标准库json解析，重复键拒绝，所有JSON float/NaN/Infinity拒绝，整数 token 至多20字符。最终再次canonical编码并与原字节完全相等。

结构字段逐项 exact type：bool 不作为 int；N、index、维数、row IDs 必须为真正int且符合固定范围。context/roster/record/pins都拒绝额外字段。所有Cell ID是1..64个受限ASCII字符且唯一、有序、index连续。

四原始输入上限分别为35008、1536、65536、32768 B，总上限134848 B。hash累计原字节工作另设每API 2097152 B门。单API输出 canonical JSON 上限393216 B。原件哈希是绑定条件，不是密码分析或来源认证，也不证明kernel语义。

## 4. 精确算术与有限工作

h=n2^-149、δ=d2^-1074、P=p2^-149，且每个Cell独立 T=sum n²>0。绝对权重为

(p*T*2^776 + d*n)/(T*2^925)。

R不进入该式。无浮点运算、无Fraction/GCD、无自适应精度。F32溢出门严格早于后续RNE移位，tie到overflow的边界拒绝。正常/次正规/有符号下溢零按原V1标量算法执行。

继承的数学上界仍是所有临时整数≤2256 bit；8192只是显式检查门。N增大不把各Cell的norm/numerator合并，不改变单个整数界。trace只报告 explicit checks 观测到的最大位数，不能把这个观测值冒称所有临时数的实测最大值。

每API major-operation cap为2000000。major ledger 是每次 Work.op 指定操作，不计Python解释器、字符串、JSON、位拆解内部、hash压缩轮或字节写入内部步数。hash有独立 attempted/returned/validated 和字节账本。

对合法N、最昂贵normal RNE分支的静态上界：
- parent读取/解码：768 major。
- 每Cell read_record：1031 major。
- norm denominator shift：1 major。
- 每词 numerator四操作 + RNE最多八操作：384*12=4608。
- decoder本体≤768+5640N；wire header额外13。
- N64 decoder≤361741 major。
- gate-body encoder≤781+1159N，N64≤74957 major。
- legacy12额外12次radius读取；其他编解码只作结构和有界hash。

这些不是运行时间或性能结论。每个major在执行前计attempted并检查预算；实际返回之后计returned，显式bit门通过后才计validated。失败保留已观察账本，不把未返回或未验证操作写成完成。

## 5. body ABI与运输上限

body头32B，记录520B：128个biased Q16 u32LE整数（不是F32）加u64LE平方半径。N64总33312B，query仍512B，未来cache1024B。generation在头16..23B；magic/版本/维数/flags均固定。

协议规定0=parent miss，1..N=cell+1，0x80000000=invalid query parent，0x80000001=bad body，0x80000002=allocation failure，0x80000003=stale generation；其他值拒绝。当前源码只编码这一layout和状态表，并没有Core实现这些返回。

**33312B是binary body长度。它不等于执行器inline source字符限额。** 本包多源、资格源、base64、JSON、wrapper和stdin都必须按各自真实字节/字符预算运输；不能以body<64KiB宣称一份完整inline实验已符合65K字符门。没有更改任何现有工具或资源profile。

## 6. 保留与发布

完整四核心、资格源码、固定legacy原件、类型/资格说明以及两个冻结清单均由Git原始blob保留。仅创建未引用对象；没有commit/ref。ALGORITHM_SOURCE_FREEZE只含四核心且不含generation数据，避免context自哈希循环。实际外层必须逐文件SHA固定这个代码集合，并把这份算法freeze作为context的明确来源。

活动field、旧V1、旧shared W1和已发表结果均不修改。真实解码、资格与任何部署须Root完成审阅后另行准入。
