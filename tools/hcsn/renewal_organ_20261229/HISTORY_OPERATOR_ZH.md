# 把 FullHX 门表压缩到 4,136 字节

只改写固定算子的表示。输入为 [P2949](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/452bdc162b5f4543e9b4c0204a658b54456eb142/tools/hcsn/next/full_kernel/baseline_table.npz)。不读标签来选择结点或压缩率，不更改已有监督权重。此试验复用 [独立前向复算](HISTORY_PROBE_ZH.md) 的所有对象和同一组既有输入，新增核查对象数为零。

[两门的原表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/452bdc162b5f4543e9b4c0204a658b54456eb142/tools/hcsn/next/full_kernel/kernel.py) 共 32,782 个数值。运行时先舍入为 FP32，数值区 131,128 字节。独立复算只需每个结点的值与斜率以及 10 个标量，即 65,576 字节。固定步幅 16 抽取原 4,096 个结点中的 256 个，每门两列，共 1,034 个 FP32。保留原始端点、补片、尾部及物理坐标转换。小端二进制 4,136 字节，与完整数值区相比缩小到 1/31.70，与已去冗余的独立数值区相比为 1/15.85。Python 与 Node 两条打包路径得到相同 SHA-256 `081fbe7e3837bb4da1e8ced230e74393e0f2201c459c2bf345e7594f41b30150`。生成器保留符号零，直接抹去符号会改变二进制摘要。

## 实数误差证明

取原表每个细单元上的归一化坐标。粗细两种 Hermite 插值之差为三次多项式 D。区间 [0,L] 上的 Bernstein 控制值为 D(0)、D(0)+LD′(0)/3、D(L)−LD′(L)/3、D(L)。基函数非负且总和为 1，故控制值绝对值的最大值给出连续域上界。前 4,095 段取 L=1，末段延至 L=2，覆盖量化网格与解析端点间的偏差。风险坐标域由有理数直接比较，Call 坐标域用正轴指数的 24 项 Taylor 下界作有理数比较。两端延拓相同。算入风险输出的 1/2 因子后，[分数运算](history_operator_bound.py) 给出

- 风险概率绝对差不超过 3.553×10⁻⁸。
- Call 门绝对差不超过 1.715×10⁻⁷。

这是给定 FP32 结点、两条独立前向公式按实数求值时的插值差。它不包括运行舍入、原模型对外部理论的误差、任意长串递归传播，也不提供所有标签不变的保证。[精确分数与控制段](history_operator_bound.json) 可查。

## 经验复算

固定 20 份 FullHX 权重，分别在原始表与压缩表下重放验证、干净测试和扰动测试。350,000 个 logits 的绝对差最大 7.921×10⁻⁷，平均 1.3344×10⁻⁸ 以内。各组交叉熵差最大 7.021×10⁻⁹。50,000 次分类中类别变化为 0。对每次分类另验原第一名和第二名之差大于本项最大绝对改变量的两倍，50,000 项均满足。这里重复使用样本和种子，没有新留出。这项结果支持将固定算子写成较小的共享表，仅减少常数数据区。没有测量端到端加速，未压缩编码器和任务头。

## 复现

复用 history_probe_index.py 生成的本地映射与按 Git 对象命名的缓存。Python 只需原门表与标准库。两条打包路径已复核，完整数值比较使用同一 JavaScript 函数在 V8 按数据集分批运行。

~~~sh
python3 -I -B history_operator_bound.py "$CACHE" /tmp/operator-proof.json --binary /tmp/operator.bin
node history_operator_test.mjs /tmp/probe-map.json "$CACHE" --pack-only
node history_operator_test.mjs /tmp/probe-map.json "$CACHE" /tmp/operator-replay.json
~~~

本轮发布的直接赋权表为 [operator4136.bin](weights/operator4136.bin)。包内只是固定双门系数，按原生成器规定的小端格式读取。
