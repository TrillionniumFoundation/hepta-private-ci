# 原始 F64 字节入口与四字银行：新独立版本

本版本只改新入口与新 driver，不改变已完成 Unit9、CSE、三 Gram 的来源或负性能结果。银行算术来自已审的 `reference.bank4.core.json`（SHA-256 `9f5d3aee4ccb3d6da879cb1c997b4c338f9664fde723b3c45bd82325c98a60aa`），两个内部 helper 按对象原样复制；尚未进行新官方 verifier、编译或 native 资格。

## 原字节输入域

公开入口仅为 `pft_unit_f64_bytes_gram9(readbuf, mutbuf)`。输入为 LE64 的 m、k，随后是 m×k 个未经重新编码的原 IEEE-754 binary64 字节；1≤m≤32、1≤k≤33，长度严格等于 16+8mk，最大 8,464 字节。输出与旧版本同为 46,656 字节工作区，其中前 5,610 个 u64 是九个 radix-31 limb 的规范有号上三角结果；后 222 words 是 scratch，不声称为零。

接收域恰为有限 x、|x|<1 且 2^124 x 为整数。正零和负零均接收并映射为整数零；输入原字节必须保持不变。非零次正规数、NaN、无穷、|x|≥1 和离开此网格的有限值全部在首次 workspace 写入之前拒绝。只支持单位权，不接收任意 52-bit 权或所有一般 124-bit 整数。

设符号位为 s，11 位偏置指数为 E，52 位 fraction 为 F。非零 normal 数的 M=2^52+F，则 Z=2^124 x=(-1)^s M·2^(E−951)。必须 899≤E≤1022。E≥951 时直接保留 M 与 shift=E−951；E<951 时，d=951−E∈[1,52]，要求 M 的低 d 位全零，再以 M>>d 得到整数。E=899 只允许最低有效网格点，E=950 检验一位整除，E=951 不再右移；E=1022 保留严格 |x|<1 的上界。

整数字去除最多 52 个尾零，得到非零奇数 a、shift u，满足 a<2^53、0≤u≤123、bitlen(a)+u≤124。代码对循环次数、尾数和耦合 shift 再作内部门：u≤71 自动满足；72≤u≤123 时验证 a<2^(124−u)。两个 checked subtraction 分别放在 E≥951 与 E<951 的独立块，未在条件分支前计算不合法的一侧。

## 不变的四字银行

a=a0+2^32 a1，a0<2^32、a1<2^21。四个 u64 乘法以 32+21 分解获得最多 106 位精确乘积。移位后的单项严格小于 2^248；超过四个 u64 的非零部分拒绝。正负项分开累加至四字无号银行，各自任意 32 项前缀小于 2^253，即最高 u64<2^61。末尾每个输出只做一次 P−N，并转为原九-limb 规范有号 wire，最高 digit<32。

`unit53_add_bank4` 和 `unit9_finalize_bank4` 仅供新主入口内部调用，具有生产者前置条件，不能成为外部导出。新 ELF 必须只导出公开主入口；任何内部错误允许 workspace 已部分改变，不能与输入拒绝的“不写入”保证混为一谈。对入参原始字节的数学证明也要求调用期间原输入不可并发改写，harness 的两个存活独占分配落实此条件。

## 原始 B 来源

输入从已冻结 B recovery ZIP 的两个原 NPZ 读取，先对 archive 和 NPZ 完整 bytes/SHA 校验，再从已校验内存 BytesIO 解析。以原 `protected_reduction.py` 固定定义复算完整 768×224 C-order F64 array identity，并匹配原 metadata、旧 lift 的全部 source_identity。所选前 32 行×32 列只作字节切片，不从 lift 反造浮点值。两件新输入各 8,208 B，包含 16 B 形状头。

已完成的来源准备核过 344,064 个原 B 值有限和 2,048 个选定 lift 整数相等；CPU 0.184826664 s、wall 0.229864586 s。此为本地独立来源准备，0 Gram/native/model/forward，不是 ROG、Colab 或新资格执行。来源包 SHA `770064fba3a62e8a0233d8d1c36ab3760832def75595568aa4113fcdbeaa2bf0`；打包 CPU 0.010246054 s / wall 0.011972597 s 单列。

## 同权强 Python 路径

两种 Python 基线从同一 raw bytes 开始，C struct.unpack 后检查 finite 和 |x|<1，再用 math.ldexp(x,124)、is_integer、int。对已限定输入，缩放不溢出、不下溢，且是精确的二进制移位；它与位域入口的域相同。随后调用原冻结 rowwise/columnsum 大整数 Gram 的原函数和原 globals，包括其原范围检查。

独立的 bit-domain oracle 只作来源和合成用例核验，不拿更慢 oracle 当性能基线。native 路径的输入头验证、两个带护栏分配、全部 HIA 域检查与编码、FFI、完整 allocation 检查、规范九-limb 解码，以及双方同一序列化都计费。只读源文件、ELF 加载和耐久证据写入在外层阶段成本中另记，不能以移出计时声称成本消失。现阶段无 per-algorithm packed/decoded 缓存。
