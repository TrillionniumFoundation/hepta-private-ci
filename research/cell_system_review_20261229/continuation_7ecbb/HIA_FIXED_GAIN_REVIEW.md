# 六参数 fixed-gain HIA 候选的独立数学与源码复核

日期：2026-12-29。只新增本审阅文件，没有修改 builder、测试或冻结输入。
结论：在声明的 u64 / bool Core 操作语义下，新候选精确实现两种固定增益公式。
错误商见证被拒绝，接受域内全部 wrapping 乘法实际不发生溢出。
本地源码和解释器检查不替代 HIA admission、独立精化或原生执行回执。

## 1. 固定身份与独立 profile

| 对象 | SHA-256 |
| --- | --- |
| build_hia_fixed_gain.py | a43b05618b52ddd7dd8b110bb7b519a5dd8b3884de9534412a98d022cd5114d5 |
| test_hia_fixed_gain.py | 30cb29c991bdfe000289e55e487f2aa3eb57e71e9218a416be3c1b8ea2da4ed5 |
| fixed_gain.core.json | e0857bc6e82e5fec89a388ff392c08f8775a61ae7c6ac4c7c0bfbdb768184273 |
| workload.json | d42ea3db21ff6a884da8e4b4184eedd077402ec69c6cf8a767d3ef76ca5d73d0 |
| CONTRACT.json | ed3bc8f7f71aca7b20eb2fa354b385a338fdfad5295828770a1abf7fbf3ead50 |
| SOURCE_MANIFEST.json | b8413aa63bf84bc08cda39deacc4ed7e6ab2848e41fdf5879dd39759265cbd5a |

冻结目录：[graph_gain/hia_fixed_gain_inputs](graph_gain/hia_fixed_gain_inputs)。
五份输入文件的长度、摘要与 manifest 全部匹配，builder 摘要也匹配。
新函数 cell_fixed_gain_step 使用顺序固定的六个 u64 输入 x,y,qx,qy,mode,noise。
Core 为 52 个操作；新 workload 为 512 个不同输入，其中 399 returned、113 trapped。
它是独立的 fixed-coefficient ABI，不是旧五参数一般仿射候选的修复或同一 profile。

## 2. 接受域与商见证唯一性

令 X=2^32-1，Q=2^29-1，N=2^30-1。
Core 首先通过 checked subtraction 保证 x,y<=X、qx,qy<=Q、mode<=1、noise<=N。
全部输入是 u64，因而这些量均非负；这里的全域指所有六个 u64 字值。
超出字值范围的宿主序列化或类型错误不属于数值函数本体。

由于 0<=qx<=Q，乘积 8*qx<=2^32-8，不会发生 wrapping。
接下来的 checked subtraction 要求 rx=x-8*qx>=0，余数 guard 要求 rx<=7。
这等价于

\[
8q_x\le x\le8q_x+7,
\]

所以 qx 唯一等于 floor(x/8)。y 和 qy 的证明相同。
反过来，对于合法 x，真实 floor(x/8) 位于 0..Q，并产生 0..7 余数，因此不会误拒。
商偏大时，x-8*qx 下溢而 trap；商偏小时，余数至少为 8 而 trap。
商越界则在乘法之前被 quotient guard 拒绝。

qx=2^61、x=0 是重要的 wrap alias：若遗漏上界，8*qx 会在 u64 下变成 0。
本候选提前检查 qx<=Q，因此该别名不能通过；qy 同理。

## 3. 两种图模式与向上舍入的精确性

mode 只能为 0 或 1；令 a=4+mode、b=2-mode。
两模式分别得到 (a,b)=(4,2) 与 (5,1)，且始终 a+b=6。
由商分解，

\[
\frac{ax+by}{8}=a q_x+b q_y+\frac{a r_x+b r_y}{8}.
\]

令 k=a*rx+b*ry。因为余数在 0..7，所以 0<=k<=42。
Core 计算的 carry 为

\[
C(k)=\sum_{t\in\{0,8,16,24,32,40\}}\mathbf1[k>t].
\]

当 k=0，六个比较均为假，C(0)=0。
当 k>0，令 h=ceil(k/8)，则 1<=h<=6，且 8(h-1)<k<=8h。
恰有 h 个所列阈值严格小于 k，因此 C(k)=h=ceil(k/8)。
比较必须严格为 >；若改成 >=，零和 8 的倍数都会多计一个单位。
所以最终结果精确等于

\[
a q_x+b q_y+C(k)+noise
=\left\lceil\frac{ax+by}{8}\right\rceil+noise.
\]

mode=0 即 ceil(x/2+y/4)+noise；mode=1 即 ceil(5x/8+y/8)+noise。
它们与合成图的两种局部数值公式一致；图邻居选择、历史读取和调度仍由调用者负责。

## 4. 接受域内的完整溢出界

| 中间量 | 上界 |
| --- | ---: |
| 8*qx、8*qy | 4,294,967,288 |
| a*qx | 2,684,354,555 |
| b*qy | 1,073,741,822 |
| a*qx+b*qy | 3,221,225,466 |
| a*rx+b*ry | 42 |
| carry | 6 |
| base+carry | 3,221,225,472 |
| 最终输出，包含最大 noise | 4,294,967,295 |

所有乘法结果均小于 2^64，因此 int.mul.wrap 在接受域内等于普通整数乘法。
base 的上界利用 a+b=6；不能把 a 与 b 的独立最大值同时取到。
checked 加法的所有结果也在 u64 范围内，最终输出仍落在 0..X。
合法输入不会因额外算术溢出而 trap；不合法的域或商见证则必须 trap。
即使 guard 输出没有后续数据消费者，checked subtraction 的 trap 效果仍必须保留。

## 5. 实际独立执行与测试质量

本审阅实际执行了专项命令：

```bash
python3 -B -m unittest discover -s tools/hcsn/cell_graph_20261229 -p 'test_hia_fixed_gain.py' -v
```

结果为 5 项测试全部通过。
测试覆盖冻结 workload、全部余数与商极值、错误商和 wrap aliases、状态/模式/噪声 guard，
以及将严格比较变成非严格比较的边界回归。
测试中的局部解释器明确不声称 HIA admission 或 ISA 证明。

另外独立读取冻结 JSON，不调用 builder.reference，用整数式
((a*x+b*y)+7)//8+noise 重算全部 512 个不同输入，399 returned、113 trapped 全部一致。
再独立枚举 2*8*8=128 个 (mode,rx,ry) 组合，验证六阈值计数和 ceil 完全一致；
实际残差分子最大值为 42。以上计数是本地检查，不记为 native workload 次数。
这组穷举覆盖有限余数状态，商和状态的全域结论来自上文代数证明及界限。

## 6. 与异步误差定理的连接

对这两个固定模式，整数取整残差最多为 7/8，不能忽略。
当图实验 noise 位于 0..8 时，统一扰动 r=9 及 q=3/4、S=36 仍然有效。
原语本身允许更大的 noise 上限；不能把整个 ABI 接受域都套用图实验的 r=9。
调用者若使用不同噪声范围，应按实际上界重新构造扰动预算。
向上舍入值持续为正不等于违反收缩定理，因为数值取整已经属于非零扰动。

## 7. 独立候选与仍开放的旧问题

本次重新核对旧 graph_gain/hia_inputs 中四份文件的摘要，与其原 manifest 全部一致。
旧五参数一般仿射 ABI 与这次六参数 fixed-gain ABI 的输入、函数、Core 和 workload 不同。
此前一般仿射候选的 lowering_refinement 失败仍保留；新候选结果不得转记给它。
TemporalTrace V2 borrowed-buffer 的独立精化和真实消费链也仍开放。
本候选的冻结 objective 继续要求 core_admission、behavior_equivalence、encoding_check、lowering_refinement 四项。
本审阅没有修改或降低这些 required claims；原生链状态由 root 的后续完整回执记录。
allow_unchanged=true 和零最低改进比只适用于正确性资格，不能据此声明性能、任务收益或 RSI 提升。
