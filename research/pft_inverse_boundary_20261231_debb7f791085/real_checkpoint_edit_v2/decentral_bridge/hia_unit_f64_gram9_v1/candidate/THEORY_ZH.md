# Unit F64-dyadic 九 limb Gram：数学域与边界

本版本目前为源码方案。尚无本版本官方 HIA verifier、编译或 native 资格结果。原 full-Gram48+4 和三 Gram R2 全部保持不变；R2 相对同 ROG 上预声明较快 Python bigint 基线的总 wall 中位比为12.2261027522、11.4631548728，均较慢。其已存计时中 FFI 占约80%，支持研究新核心，但不能由三次调用改一次直接推断速度。

## 输入域与唯一编码

非零 Z 必须等于 (-1)^s o 2^e，其中 o 是正奇数且 o≤2^53−1，0≤e≤123，bit_length(o)+e≤124。零仅用全零word。输入为 unit weights，1≤m≤32、1≤k≤33；不提供一般N参数。

LE64输入为m、k和m×k个word。odd在bits0..52，shift在53..59，sign在60，bits61..63必须为零。最大8464B。负零、尾数为零但 shift 非零的编码、偶数尾数全部拒绝。e≤71时53-bit尾数自动满足耦合界；72..123时检查o<2^(124−e)，检查自身只需1..52的u64左移。

本域严格小于一般|Z|<2^124。2^124−1属于旧R2域，却不属于新域，必须拒绝，不能截断。两份原B的32×32冻结输入逐项检查已确认odd最大53bits、Z最大122bits；shift分别15..75与16..76，2048项exact roundtrip。那次只读检查无Gram/native/model，且不是整份768×224 B的证明。实际前缀中无零项，合成资格另覆盖零。

## 尾数乘法

b=2^31，o=a0+b a1，a0<b、a1<2^22。另一项为z0+b z1。计算：

1. p00=a0 z0；d0=p00 mod b，c0=floor(p00/b)。
2. cross=a0 z1+a1 z0+c0；d1=cross mod b，c1=floor(cross/b)。
3. high=a1 z1+c1；d2=high mod b，d3=floor(high/b)。

p00<2^62，cross<2^55，high<2^45；四次乘法及相加均在u64内。完整尾数乘积<2^106，d3<2^13，源码另检查最后界。

## 耦合shift与scatter

每项已满足o2^e<2^124，因此移位后乘积<2^248，最多八个31-bit limbs。每个shift先分成31q+r；两项合并商和余数进位。内部product helper只接收whole≤7、bits≤30。

四个未移位product limbs按低到高scatter。先跳过零digit再检查目标，避免把零padding写出界。非零低段和非零高段只准写indices0..7；TERM[8]必须仍为零。前digit的高段只占低bits位，后digit的低段低bits位全零，位域不交，OR等于整数相加。高段目标尚未使用，可直接写入。

这些是主入口全量admission后的生产者前提。unit53_shift_term和unit9_accumulate是私有helper，不允许作为consumer export。

## 有号九limb累加

单项绝对值<2^248；最多32行的任意有号前缀满足abs(sum)≤sum(abs)<2^253。因此九个31-bit limbs足够，第8个digit严格<32。

同号做低到高加法；异号从高到低比较幅值，以大减小并选大项符号；相等时清九limbs和sign。主入口跳过任意零因子，成功product helper保证TERM非零，所以内部accumulator可省重复的TERM零扫描。这不构成一般调用API的承诺。

## 输出和证据范围

workspace5832words=46656B。规范区为561个sign加561×9digits，共5610words=44880B。后222words=1776B为scratch，不要求全零。当前k的上三角按j、ell≥j紧密排列，未用slots必须零。

sign只准0/1/u64(-1)，sign0当且仅当九digits全零；每digit<2^31，第8digit<32，abs输出≤m(2^124−1)^2，对角非负。host decoder检查这些必要条件，科学资格还要全部上三角逐项等于同源exact bigint oracle。必要条件和hash都不能替代Typed/source/context验收。

整数Gram使用公共分母2^248。两份32×32前缀不等于完整768×224物理先验，未将M换成I，未修改旧reduction identity。

## ABI与失败

唯一导出pft_unit_f64_gram9，foreign_buffer_exports仅该名及46656。ELF唯一export同名、imports仅abort。ctypes返回u64，高32位ABI、低32位Core u32，禁止截断。

固定4fd4…工具链的byte ABI源SHA65393efd…规定extent/null/address-wrap/alias分别为1/2/3/4，均在Core前拒绝。主Core全量packed验证也先于任何workspace写入。这些外部拒绝应保持两份完整allocation原样。内部算术错误可能已部分写入，不能把所有非零状态称作无写入；任何非零都不算成功。

自有SSA/边类型结构检查不是官方HIA admission、编译成功或backend refinement证明。本版本不声称self-hosted编译、一般124-bit/一般权重支持、冷启动通信节省或分布式训练效率。性能由新冻结方案实测，负结果保留。
