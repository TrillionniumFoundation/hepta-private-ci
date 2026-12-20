# 192位 IV：可执行 HIA 设计及尚未闭合项

## 已有实际指令基础

只读检查固定目录 `../hia_temporal_identification_native/` 的 `generate_source.py`、`emitter_ops.py`、`limb_emitter.py`，及 `../../seven_cell_audit_20261219/hia_diagonal_state/generate_source.py`。前者真实LS构建来源manifest为 `9434eecae867f22ae043eff3b5829d9bd1dbc2ed58f6fe0f3140c4d98a3f12ac`；build receipt为 `b240cfef9e8af5bcc01396734ac78e7877a9fd0f0a89845ca921fe0b5bf97a99`，旧LS库为 `7e89c44cc7610a9b27398a2e395bf06cb3e80efa32be7bffc9362e2805501356`。这些是可复用的编译/算术基础，不是新IV已经构建的证据。

已有 HIA 原语包括：u64/i64 的 checked add/sub/mul，checked shift，bit.and/or，wrap整数cast，typed compare/select，基本块参数/跳转，buffer.load/store。所有新计算可由它们组成，不需要浮点、exp/sin、任意宽原语或host矩预计算。

| 已有函数/组件 | 新切片的用途 | 必要改变 |
|---|---|---|
| emitter `Function`、byte loads/stores、row parser | 同原22字节观察输入 | 保留实际源pin；新生成器单独发布 |
| f10/f11/f12 的小乘、magnitude比较、signed fold | A/B/C/E的精确矩累加 | 循环8改12；新输入范围证明 |
| f13/f14/f15 的scale比较/阈值/二分 | 192位分子与det的精确Q8候选 | scale compare循环12；新offset/ABI |
| 原f0的D>0预检 | **不可直接复用** | A/B可能跨行抵消，须新只读preflight |
| 原scalar×small product_digit | **不能计算AC或A²** | 新宽×宽Comba乘法 |
| 原80字节NativeWideLeastSquares caller | **不能解码新布局** | 新库、新runtime identity、新240字节decoder |

## 不写输出的 A/B preflight

保持三个buffer的调用形状：`f0(readbuf source, mutbuf output, mutbuf workspace)->u32`。source只读且恰22n；workspace只读且恰16字节 `<QHhI>`；output候选为新定义的恰240字节。源与workspace规则、先验证坐标再平方的顺序沿用旧LS。

IV不能通过逐行nonzero判断最终det。采用只在HIA SSA值中累加A/B的preflight：每个累加器由 `high:i64,low:u64` 表示 `high*2^32+low`，并保证 `0<=low<2^32`。

单行signed64项v满足 `|v|<=2^58`。令 `bits=wrap_u64(v)`；`vlow=bits & (2^32-1)`；`vhigh=sign_extend_i64(wrap_i32(bits>>32))`。然后

`total_low=low+vlow; low'=total_low & (2^32-1)`，

`high'=high+vhigh+(total_low>>32)`。

该分解是精确二进制整数恒等式，负数不用unsigned减法，也不依赖新的signed division取整约定。`total_low<=2^33-2`；前缀high的绝对值小于 `2^35`，加法中间量保守小于 `2^36`。HIA已有wrap cast及i32→i64符号扩展可表达全部步骤。emitter里的inline Python函数只返回SSA变量名，不对输入数据计算数值，也不需要多值HIA函数返回。

在同一次preflight循环里先验证当前行所有字段，再计算两个signed64项和更新A/B局部值；所有行结束之前没有buffer.store。非法frame立即拒绝且零写。合法frame若两个累加器均为0，返回0 HOLD且三个buffer全保持原字节。否则det必正，才初始化output并进入第二遍HIA矩累加。候选需要n次preflight及n次完整矩fold；HOLD只有n次preflight。这部分工作必须实计。

## 新候选布局建议

每个sign是i64，只允许-1/0/+1；magnitude是12个little-endian u16。zero magnitude必须sign0。能量Q使用u64。

| offset | 内容 |
|---:|---|
| 0 | u32 version1（新IV profile，不能与旧LS decoder混用） |
| 4 | u32 status1 |
| 8、10、12 | u16 L、i16 O、u32 n |
| 16、24..47 | A sign、A magnitude |
| 48、56..79 | B sign、B magnitude |
| 80、88..111 | C sign、C magnitude |
| 112、120..143 | E sign、E magnitude |
| 144..151 | Q = sum T²||U||²，u64 |
| 152..175 | D=A²+B²，unsigned192 |
| 176、184..207 | NL sign、magnitude |
| 208、216..239 | NO sign、magnitude |

返回240表示完整候选；0表示零写HOLD；0xffffffff表示零写拒绝。候选等于prior仍返回240，由owner另判NoUpdate。新ABI须有独立库pin与runtime类，不能把旧source/build qualification外推到本布局。

## 第二遍矩fold与宽乘

所有合法行的R及 `U dot Z, JU dot Z, U dot R, JU dot R` 都先用checked signed64计算。把A/B点积与T²送进12-limb小乘signed累加；把C/E点积与65536T送入同一helper。Q的每行项与总和均直接checked u64累加。没有先在64位计算C/E大乘积的步骤。

对于两个12-limb magnitude，按列产生宽乘积，基数b=65536：

`full_k=carry_k+sum(a_i*b_(k-i))`，其中索引合法才加入；`digit_k=full_k mod b`、`carry_(k+1)=floor(full_k/b)`。

每列最多12个乘积；归纳得 `carry<=12(b-1)`，因此 `full<=12b(b-1)<2^36`，checked u64足够。只生成12列是基于本调用者输入矩的范围：A/B不到67位，C/E不到75位，所需乘积及求和不到142位；超过192位的尾部已证明为零。该helper不能宣称覆盖任意192×192→192无损乘法。

计算D时先加A²，再加B²。计算NL时加AC再减BE；计算NO时加BC再加AE。两个moment operand区域始终与destination区域分离。对signed product accumulate先流式比较当前magnitude与product，再第二遍流式add/sub；同号相加，异号先比较后减，exact cancellation把mag与sign一起清零。没有额外scratch buffer，也不用将乘积传回host。

单个u16乘积小于2^32；列和小于2^36；digit加carry最多131071；signed借位差处于[-65536,65535]。使用已有f11的带符号借位办法，避免u64 checked下溢。scale comparison每列的`1537*digit+carry < 1537*65536 < 2^27`。所有高位尾carry与prefix界必须由固定primitive夹具再次验证，而非默默截断。

## 最小开发与资格化顺序

1. 单独发布preflight生成器和12-limb wide×wide compare/apply；纯数学/固定primitive参考独立保存。旧8-limb源不改。
2. 新f0生成器、240字节caller与decoder、版本/来源闭包各自模块少于500行复杂逻辑；先独立审阅，再发布冻结、真实B3编译与新库pin。
3. 真实native验收必须包含：最大det/142-bit分子、各符号、跨行A/B抵消HOLD、零drive/零time/空frame、正负半格、near-singular投影，以及晚行非法输入的零写。保存全部前后buffer和原始canary字节；独立Fraction从原物理单位复算，不使用native输出作为oracle输入。
4. 只有资格通过的新库才能接新拟合method。旧 `native_fit_requests` 的LS library/runtime/method身份不可原地替换；新method继续依赖source/epoch/exact observation manifest，并独立EVAL后才允许owner采纳。当前host噪声实验不能充当原生资格或采纳证书。

未来性能账本至少分开：输入验证/preflight行、完整矩fold行、实际native调用与耗时、宽乘/比较helper路径、host参考工作。没有尚未测量的GPU加速或dense-MAC等价主张。
