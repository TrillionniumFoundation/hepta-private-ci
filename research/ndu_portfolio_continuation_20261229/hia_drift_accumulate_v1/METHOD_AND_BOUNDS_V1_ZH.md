# HIA Core 有界漂移账本更新：定义与全输入范围证明 V1

状态：SOURCE_ONLY_NOT_VERIFIED_OR_EXECUTED。当前只有完整 Core 源、纸面证明和固定未来案例；没有调用 HIA verifier、compiler、SMT、解释器或 native。

## 1. 在 NDU 系统中的作用

受控漂移理论使用 \(U'=\min\{N',U+N'\eta\}\) 上包历史样本到更新后条件律的距离和。本算子实现它的同分母整数形式，供整表账本逐行调用。设 \(Q=2^s\)、\(U=u/Q\)、漂移上界 \(\eta\le a/Q\)，则返回
\[
u'=\min\{N'Q,\ u+N'a\}.
\]

HIA 在这里承担一个可独立核验的状态更新算子。行身份、模型版本、实际观测、固定失败预算和全部受影响行的遍历由外部整表合同负责；本算子没有保存这些对象，也没有采样、输出生成或执行权限。它不能凭参数版本差建立真实条件律的漂移界。

## 2. 精确入口与合法域

Core schema 为 hepta.hia.program.v8；模块 ndu_controlled_drift_u64_v1；入口 drift_accumulate；五个参数依次为 n_old、n_new、u_old、drift_numerator、denominator，全部为 u64，返回一个 u64。

对数学记号 \(N,N',u,a,Q\)，合法域为
\[
0\le N\le10^9,\quad N'\in\{N,N+1\},\quad N'\le10^9,
\]
\[
Q=2^s,\ 0\le s\le20,\qquad 0\le a\le Q,\qquad 0\le u\le NQ.
\]
u64 本身给出非负整数域。任何超出 u64 的外部文本必须在 ABI 封装中拒绝，不能先截断；22个预声明 native 案例自身均是合法 u64 位字。Q 的幂次条件由实际指令检查，不由调用方口头保证。

入口是纯标量函数，没有 borrowed/owned buffer，没有内存写、网络、循环、递归或除法，效果只有 trap。预期 native ABI 是 SysV AMD64；本文件不建立其他目标平台的 ABI 资格。

## 3. 21 个操作及准入顺序

四个 const 分别是 count_cap=1000000000、denominator_cap=1048576、one=1、zero=0。之后17个操作按完整源中的顺序执行：

| 操作 | 结果或约束 |
| --- | --- |
| checked count_cap−N | 强制 N≤10^9 |
| checked count_cap−N' | 强制 N'≤10^9 |
| checked N+1 | 新样本计数上限 |
| checked (N+1)−N' | 强制 N'≤N+1 |
| checked N'−N | 强制 N'≥N |
| checked Q−1 | 强制 Q≥1 |
| checked denominator_cap−Q | 强制 Q≤2^20 |
| bit.and(Q,Q−1) | 得到非幂次位 |
| checked zero−非幂次位 | 强制 Q 为2的幂 |
| checked Q−a | 强制 a≤Q |
| wrapping N·Q | 计算旧容量 |
| checked 旧容量−u | 强制旧账本不变量 |
| wrapping N'·Q | 计算新容量 |
| wrapping N'·a | 计算漂移增量 |
| checked u+漂移增量 | 计算未截断账本 |
| compare.lt(未截断值,新容量) | 得到选择条件 |
| select(条件,未截断值,新容量) | 返回裁剪后账本 |

所有 guard 的值可以不再被引用；它们的 trap 效果仍必须保留。已有 mac32 Core 使用相同的 checked subtraction guard 方式，实际 native 是否保留该效果仍由本次最终机器码的独立核验决定。

## 4. 全合法输入的无溢出与结果等价

前两个 guard 已保证 N,N'≤10^9，因此 N+1≤1000000001<2^30，checked addition 不会溢出。随后两次差给出 \(N'\in\{N,N+1\}\)。

Q−1 的成功先保证 Q>0。对正整数，Q&(Q−1)=0 当且仅当 Q 是2的幂；结合 Q≤2^20，得到完整 \(s=0,\ldots,20\) 域。a≤Q 在任何与 a 有关的乘法前被检查。

由于 \(10^9<2^{30}\) 且 \(Q\le2^{20}\)，
\[
NQ,\ N'Q,\ N'a <2^{50}.
\]
因此三个 wrapping multiply 都等于自然数乘法，未丢高位。旧容量精确后才检查 u≤NQ，故大 u64 旧账本不会因容量取模逃过检查。

由 N≤N' 和旧账本不变量，
\[
0\le u+N'a\le NQ+N'Q\le2N'Q<2^{51}<2^{64}.
\]
第二个 checked addition 对全部合法输入均不会 trap。两个待比较量是精确非负整数；unsigned less-than 与 select 恰好返回最小值，相等时选择新容量也不改变结果。因此
\[
0\le u'\le N'Q,\qquad
u'/Q=\min\{N',u/Q+N'a/Q\}.
\]
若 a/Q 是真实本步漂移的有效上界，整数算子因此保持理论账本的不变量。这个“若”是上游模型和观测合同，不能由数值指令代替。

当 N=N'=0 时，旧账本门强制 u=0，结果仍为0。本算子不做 U/N；外部统计组合在多结果零样本行上仍需返回半径1，不能把这里的零账本当成已经校准。

## 5. 非法 u64 输入必有 guard 拒绝

本节讨论五个 ABI 参数已是 u64 的全部输入。按顺序，count_cap 差检查两计数；N+1 的计算在旧计数准入后安全；两次计数差检查不减且至多增加1。Q−1、Q上限以及 zero−(Q&(Q−1)) 检查全部分母条件。Q−a 检查漂移范围；精确 NQ−u 检查旧账本。

若一个输入不属于第二节的合法域，取其中最早失败的条件；之前计算均已被先前条件约束，该 checked subtraction 必然产生指定的 unsigned underflow trap。若全部条件通过，第四节证明后续三个乘法和加法均精确、最终正常返回。因此 Core 的 return 域恰为第二节合法域。原生 ABI 只保留 return/abort 区别，不能从 SIGABRT 推断是哪一个 HIA trap code。

这不是浮点 saturating conversion：大旧账本、非法分母、丢失计数不能先裁剪再被接纳。唯一裁剪发生在已经合法的 u+N'a 与 N'Q 之间。

## 6. 当前 HIA 验证器支持范围

本次读取的 Hepta commit 为 0f6d37fe78e9947a436e5eb510207173fd17bf57。其 hepta/hia_safe_core.py 的 OPERATIONS 明列 const、int.add.checked、int.sub.checked、int.mul.wrap、bit.and、compare.lt、select；这里恰好只使用这7种操作。

所选 profile1 接受 primitive Core v1..v8，单函数、至多16 blocks、64 operations、6 ABI words，以及 read/write/trap 的子集。本源有1函数、1 block、21 operations、5 ABI words和trap效果，没有 foreign extent。依据当前源码，它落在这些结构限制内；这只是源码对应关系，尚不是调用 verifier 后的通过结果。

独立模型将 checked subtraction 的坏路径写成 unsigned a<b；wrap multiplication 归一到u64；compare.lt 使用 unsigned比较；select 根据布尔条件选值。该模型与原生解释器在本源使用的操作语义上相符。最终 native 资格仍必须绑定实际 producer、checker 全部依赖、固定 Z3 4.15.4、原 Core、object 和最终 ELF 字节。

需保留的独立模型义务为 caller_contract_nonvacuous 的 SAT，以及 memory bounds、SysV stack/register preservation、全部路径终止、Core-to-final-image return/abort/caller-bytes refinement 的4项 UNSAT。任何超时、unknown、unsupported、源码/最终字节不匹配都不能转为通过。模型使用的 Python/Z3/x86/ELF/loader 假设也应随回执保留；本证明不把其扩大成全硬件、整个HIA语言或其他CPU平台的形式化结论。

## 7. 固定22例与独立锚

FIXED_CASES_V1.json 预先固定10个正常返回、12个abort输入，各调用一次。P04为 \(N=10,N'=11,u=16,a=1,Q=8\)，结果27；P05的 \(u=80,a=0\) 结果80，给归一化漂移10/11。P06计数不变却有漂移，结果26，专门覆盖未访问行的更新。

P03从空行新增样本后发生全幅漂移，结果Q，覆盖必须使用新计数 N' 的情形。P09覆盖最后一次合法计数递增；P10覆盖最大合法旧账本和漂移项。最大容量精确为1048576000000000，最大未截断和为2097152000000000，仍小于2^51。这些是纸面整数恒等式，尚无函数求值。

12个拒绝例分别命中计数上限、倒退、一次加2、分母0/超上限/非幂、漂移超过1、旧账本超容量和空行非零账本；最后一例保留完整 u64最大位字18446744073709551615。所有参数和预期返回使用规范十进制字符串，避免JavaScript Number丢失整数位。

预期abort必须由单例受监督子进程确认 SIGABRT；segfault、timeout、加载失败、未知终态或缺失输出均为不同失败，不能充作正确拒绝。每个输入在调用前保存，返回/abort与原始 stdout/stderr 立即保留。正常返回须解析唯一完整 u64值，不能用浮点 tolerance 比较。任何失败不得更换案例、提高边界或用第二次调用覆盖。

## 8. 资源、集成与下一门

完整正常 Core 路径有21个显式 ops 项和1个 ret 终结项；22例的 ops 数上界是462，另有至多22个终结项（不含 producer、SMT、ABI封装、进程监督、记录和系统成本）。这不是已有运行数据，也不是实际收费或端到端性能。真实机器指令、耗时、资源及费用仍须从具体 RUN 记录取得。

本源没有单独的 runtime wrapper，没有创建一个长时间实验。下一步是独立源码复核、准确工具链/最终映像资格以及一次带资源与产物容量上限的执行。SMT查询、原始源码、原始object/ELF、所有22例结果及失败、进程树终态必须完整保留。Native 资格通过后，才可考虑将该算子接到整表 Rust/HeptaRuntime 账本，并另核集成 ABI。

对多行账本，调用方须先验证同一版本下完整行集合和观测，再使所有受影响行进入更新，形成一个新snapshot。候选 b 与代理 h 仍只用于临时误差合成，不进入该永久漂移算子。u64核不负责全局失败预算、time-uniform平方搜索、除以N、posterior、NDU求根或神经权重更新；这些层的证明和执行状态单独记录。

当前 production slot 未被改变，没有新模型训练，没有已有旧结果被回填数值误差。该来源文件是一个待验证的 HIA Core 算子，原生编译、全输入模型验证及22例native执行目前均未运行。
