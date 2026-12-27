# 十二个符号 LDL159 fixture 的静态 Core ticks 上界

状态：源码/代数证明，0 菜单构造、0 oracle、0 Core、0 native。此界供100M-per-case预注册方案静审；不是实测时间，不保证任意有限输入矩阵，也不替代将来的资源失败记录。

## 1. 固定来源和计数单位

- kernel `LDL159.hia`：50688B，SHA256 `394f5f65e8806ab1f6b3f92bb091af2b4b1bc60d881e021645647f21a781987e`。
- generator `BUILD_LDL159.py`：18310B，`ba385115f51cdedd0b3b96d1aeb6a91b0513bf124a17d38435efbe385472b160`。
- frozen menu `CASES.py`：5500B，`7352fff5941b091d3d6b7c39767dcc4bf81202fb09f7153016dc4979e4fef48f`。
- symbolic proof：8941B，`61aa6878b16d6e89a470f834bd3eeb2715351be4e4626492df4e910735ea1290`。
- original `hia_program_runtime.py`：30899B，`db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0`。overlay 不改 tick/invoke/operation 的计数位置。

一个 Core tick 是函数进入、每条 op 或每个 terminator 各一次。call 指令自身计入 caller；被调用函数的 entry tick、ops/terminators 另计。因此下表的 routine 上界包含 callee，但外层自己的 call op 仍保留，不能少算。Python adapter、验证与报告开销不计为 Core ticks，但仍消耗原wall/CPU预算。

## 2. 限定符号输入下的数值路径

mixed、zero_rhs、late前两块的非零中间数均为正常、可精确表示的短 dyadic；active 的非零中间数仅固定R及其2倍、正的2/4/8。既有独立符号证明给出每一步，不依赖被测求解器输出。

乘法/除法的非零输入均为 normal，所以各自 `normal_a`、`normal_b` 只检查一次，不进入 `step_a/step_b` 次正规规格化循环。零输入走更短早返回。54次 quotient_step 是固定上限。

加减进入 `round_pack64` 的结果或为零，或仍为 normal。需要左归一化的减法中，最大输入幅度与非零结果幅度之比不超过3：

- dense因子化是正整数逐次减1，末步2−1；
- dense前代第i行末步的两个量是 `(107−2i)/64` 与 `(54−i)/64`，结果 `(53−i)/64`，最大比为3；更早步骤剩余量更大、减数不更大，比例更小；
- dense回代是 `(53−i)/64` 逐次减1/64，末步2/64−1/64；
- 2×2块仅有7/128−3/128、3/128−1/128以及2.5−0.5；
- diagonal/active 的其余操作减零或相加。

故最大操作数的二进制指数到非零结果的指数至多下降2，`left_step` 至多2次，`left` 检查至多3次。首次加法溢出例只走有限加法后overflow分支；不增加归一化循环。不存在偷偷假设全有限G都满足此性质。

## 3. 单 routine 的保守界

按实际HIA块中“ops+terminator”文字计数：`shr_jam64` 最大为函数进入1+entry3+nonzero3+small14=21。

`round_pack64` 在上述normal路径可用122：
`1+12+3+3+5+21+3×6+2×5+3+21+5+17+3`。
这里故意把互斥的right与left分支都加进来；不包含次正规分支，因为本菜单的非零实际结果均normal。zero/invalid/overflow路径更短。

| routine | 由源码得到的上界 | 统一采用的界 |
|---|---:|---:|
| f64_add_word | 1+34+60+21+122=238 | 256 |
| f64_mul_word | 1+37+8+3+3+57+122=231 | 256 |
| f64_div_word | 1+37+3+5+3+3+15+55×3+54×15+10+122=1174 | 1280 |
| load_word64/load_mut_word64 | 1+58=59 | 64 |
| store_mut_word64 | 1+50=51 | 64 |
| ldl_schur_word 自身，不含3个RN callee | 1+8+8+4=21 | 24 |
| ldl_axpy_sub_word 自身，不含2个RN callee | 1+8+4=13 | 16 |

## 4. 完整53维三块求解的访问次数

令 `H=53×52/2=1378`，`T=53×52×51/6=23426`。因子化Schur调用为 `3(H+T)=74412`；前后代axpy为 `6H=8268`。

| 项目 | 最大次数 |
|---|---:|
| add/sub | 82839 |
| mul | 157092 |
| div | 4293 |
| readbuf word load | 21309 |
| workspace word load | 240567 |
| workspace/output word store | 4929 |
| schur 自身 | 74412 |
| axpy 自身 | 8268 |

readbuf计数是全8587字finite扫描、另1次λ、8268次对称pair读取、主入口再1次λ，以及三块各1484次G/b读取。workspace每块80083次，再加最终完整finite检查159与copy读取159；stores每块1590再加159输出字。

`ldl_solve_block` 的不含callee自身tick数为998646/块。可独立按块访问数核对：factor_column54、diagonal_init53、diagonal_loop1431、diagonal_step1378、positive_pivot53、store_pivot53、lower_row1431、lower_init1378、lower_loop24804、lower_step23426、lower_divide1378、store_lower1378、forward_outer54、forward_init53、forward_loop1431、forward_step1378、store_forward53、diagonal_solve54、diagonal_solve_step53、store_diagonal_solve53、back_outer54、back_init53、back_loop1431、back_step1378、store_back53，再加单次entry/complete与函数进入。

全input validator自身279246 ticks，主入口自身5313 ticks；三块加这两者为3280497。给这组外层逻辑（并包含一个可能的error/status转换）统一取 **5,000,000**，留出保守余量。数值status helper只在首次 arithmetic_error 返回路径调用，正常成功没有每RN一次的额外status函数；callee已在上表另计，不能重复遗漏或猜测。

因此一个完整成功例可用的统一保守界为

```
82839*256 + 157092*256 + 4293*1280
+ (21309+240567)*64 + 4929*64
+ 74412*24 + 8268*16 + 5000000
= 90911072 < 100000000.
```

late例是同样全input验证后，两块完整求解加第三块首add/positive拒绝；其余拒绝例是更早的前缀。overflow首add上界也包含于256。故这同一90,911,072界覆盖全部12固定fixture；它不是这些输入实际ticks的等号。

## 5. 结论不能外推的范围

这把“10M必不足”推进为“在原符号输入、原算序、原tick语义和已绑定helper正确性的条件下，100M足够覆盖Core步骤”。不是对有次正规、严重相消或近奇异任意矩阵的100M保证，不是墙钟/内存容量证明，不是已经完成的Core/native资格。新 profile 的硬上限仍是100M；未来若实际运行因任何资源停止，应保留原key/实际终态和完整prefix，不能用此证明掩盖失败或自动调大。
