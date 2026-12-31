# 后续原始 binary64 字节入口：完整路径候选（未派发）

## 目的和原件

CSE 实际比较中，host 其他工作和序列化的均值已接近整个强 Python 路径。因此四字银行内核之外，需要一个新的原始 F64 字节 ABI，让数值域验证及 dyadic 编码在 HIA 内完成，减少host逐元素重编码。此方案不修改旧 packed ABI、旧共享库、原计时窗口或历史负结果。

拟议唯一导出名 pft_unit_f64_bytes_gram9，输入固定 little-endian 的 m、k 两个u64及 m*k 个原始 binary64 word，精确长度16+8mk，m≤32,k≤33，最大8464 B。输出仍为46656 B、前5610 words为原九limb规范结果，分母指数248。它是独立schema和候选身份，不能把旧 packed 数据发送到新入口。

真实输入必须从原固定 B 的F64数组字节取前32×32，不从整数lift反造后冒称原字节。已知原 NPZ身份分别为1397049 B/SHA525a0b635a8673a74348196c32a2608a8160b5c9d5c11fe6978735fd5d7341b7及1397044 B/SHA88c1f9929a8059618a1de2292781e695826f6d62dc270522ad948b6a47c78778；原B数组身份135e74be84f8148eb34cdff82ce8a06a7a64a1b9595cd49b55097e8173e6a54f及f8f016ca68a77ca9b4d63f513c6ac2704d2ec827833d89e25ab4f7aed83979d9。实际准备须沿既有数组身份函数，先hash整个NPZ，再从同一raw BytesIO加载，绑定完整数组及行列索引后拷贝选中原字节。没有新SVD、模型或forward。此原字节准备尚未执行，不能提前给输入SHA。

## 可证明的字节域

对raw word，s为bit63，E为11-bit exponent，F为52-bit fraction。令 M=2^52+F（正常数）。

接纳的数值域恰为：有限binary64，|x|<1，2^124*x为整数。显式接纳+0和-0并归一为整数0；它们的原始SHA仍不同，不更改源文件。

- E=2047的NaN/无穷全部拒绝。
- E=0且F非零的subnormal全部拒绝；非零subnormal乘2^124不可能成为整数。
- 非零正常数必须899≤E≤1022。因为 x=(-1)^s M·2^(E-1075)，故 Z=2^124x=(-1)^s M·2^(E-951)。
- 951≤E≤1022时直接取整数M及非负shift E-951。
- 899≤E<951时 d=951-E在1..52，要求 M & (2^d-1)=0，再取 I=M>>d、shift=0。E<899时即使最大M也不可能给非零整数。

如保持内部 odd53 规范编码，针对非零I逐步右移至奇数，每步将shift加1；最多52步。对 E≥951，bitlen(odd)+shift=E-898≤124；对 E<951，总位长≤52。得到的Z与原lift完全相同，数值范围、单位权、248位乘积及253位银行前缀界不变。只用整数读word、位操作和有界检查，不在HIA做浮点乘法、舍入或近似Gram。

在首次workspace写入前，完整扫描并验证所有F64输入。后续行预处理再次读取word并编码，保持外部拒绝不改workspace的边界。最多1056个word，每个奇尾数规范化至多52轮；不能把输入表示转换称为零成本。若未来改用非奇53-bit mantissa直接进入私有银行helper，也必须另列内部前置条件与源码身份，不能沿用odd53 producer资格。

## 公平的完整路径比较

初次主比较从同一已加载、不可变、已来源绑定的F64字节开始。

native窗口包括原始字节的两份受保护allocation、复制、一次FFI、完整allocation边界检查、九limb解码和相同宽整数序列化；数值域检查和编码已在新Core内，因此落在FFI窗口中。Python基线也从相同原字节开始，必须获得同样的immutable/批次权限。

强Python候选不强制用逐bit慢解释器。可用struct.unpack加math.isfinite/abs界，再以math.ldexp(x,124)作精确二进制幂缩放，检查is_integer并转Python int，随后调用原未削弱的rowwise和columnsum两种大整数Gram；scaling在该有限幅度内不溢出，乘2^124精确，非网格值明确拒绝。额外的bit-exact解码仅作独立来源/域oracle，不冒充性能强基线。两基线都采用同一预先冻结的快速入口和原有Gram函数，比较其较快者；common serializer与首次输入处理全部计入。

默认第一份协议不缓存逐元素验证、packed输入或输出allocation；不把native专属工作移出窗口。若需要immutable复用/批处理，必须另冻结真实工作负载，例如一次处理两个不同父本，双方都可缓存已绑定原始字节或等价验证后的整数表示，并同时报告初次建立成本及整个批次成本。禁止事后选择复用次数、只给native缓存权利或把更多重复测量当作效率目标。

## 建议的有限资格与新资源上限

这仍是源码/协议提案，没有新科学请求。可选择同packed银行验证，或等raw-F64完整源审完后直接验证组合新入口，不自动排队执行两版。

raw-F64路线建议固定26个有效native案例：将原24个数学例精确转为新字节schema，再加入signed-zero组合和899/950/951/1022整除边界组。增加的两例服务于新字节域，不是单纯扩大重复样本。

拒绝预计46例：24个维数/精确长度/extent/null/alias/partial-overlap/address-wrap ABI例，以及22个F64数值例——正负qNaN/sNaN共4、正负无穷2、±1共2、正负最大有限值2、正负最小subnormal2、正负最大subnormal2、正负最小normal2、±2^-125共2、E950且M=2^52+1的正负非整除2、最后元素NaN/非整除2。所有返回分别核高32 ABI和低32 Core，且全allocation边界检查。

因此计划72次新native资格，加两父各1预热+4测量的10次actual，native硬上限82；26合成bigint oracle加20次真实两强基线，bigint上限46；1次独立build；0模型/forward/训练。完整case源码、host拒绝清单、driver和protocol仍须冻结复核后才能派发。若源审要求改变case，必须给新明示上限，不能隐式扩容。

沿用现有正常H四阶段资源上限：prepare CPU5/6s、build30/31s、qualify20/21s、actual10/11s；wall20/60/45/30s，AS512MiB/1GiB/512MiB/512MiB，单文件4MiB、单核/nice15、相同内部OS生命周期和外层正常终态。新的来源/ABI验证并不借用Colab准入或旧未知请求。实际CPU是否够由一次新的正常有界实验决定，失败保留而不偷偷调大。

## 仍未满足的条件

原F64子块尚未在本候选中按完整来源链冻结；新HIA字节解析主入口和相应完整driver尚未实现/资格；正负银行Core尚未官方验证或编译。以上全部保持待完成。现有测量不能证明该方案的速度、多个真实物理节点的分布式收益或全矩阵先验完成。
