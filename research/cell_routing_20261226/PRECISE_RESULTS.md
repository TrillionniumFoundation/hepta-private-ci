# 提高精度并展开逐字节读写

[22 位结果](FIXED_RESULTS.md) · [26 位循环版](border_precise.hepta) · [26 位展开版](border_precise_fast.hepta) · [22 位展开版](border_fixed_fast.hepta) · [任意精度整数参考](border_precise.py) · [数值控制](precise_checks.py) · [数值结果](precise_checks.json) · [配对复算](precise_trial.py) · [七轮结果](precise_trial.json)

**26 位小数的两种实现都重现了十个服务的 80 次选列及全部 391,680 个动作。** 同一精度下单独改变字节读写方式不改变输出。更新成本中位数降到约 109 毫秒。相同任务上，逐列完整重算仅需约 27 毫秒。此前 128 步 BP 用时约 78 毫秒，只拟合最终权重。尚无相对 BP 的训练时间优势。

## 区分精度和速度

仍用前次十个服务、相同编码和派发。三种变化分别为定点精度、每个字的 8 次字节读写是否展开、保留全部 195 个候选还是只生成 15 个中心。展开版在 HIA 中把偏移 0 至 7 的读写操作写成直线代码。重复验证循环版的边界，不使用外部读写捷径。软件双精度、两种精度各两种实现、26 位中心缩减和全量重算共七个方法。一次正确性执行后轮换七次。每格是十个服务合计的中位毫秒数。

|方法|候选|构造特征|选列|230 次更新|总计|
|---|---:|---:|---:|---:|---:|
|软件双精度|195|25.205|35.310|293.152|353.656|
|22 位，循环|195|24.752|33.964|220.620|280.168|
|26 位，循环|195|25.053|34.885|220.653|280.857|
|22 位，展开|195|24.884|31.112|109.446|165.644|
|26 位，展开|195|24.751|30.738|109.378|165.026|
|26 位，展开|15|16.024|9.603|108.497|134.365|
|逐列完整重算|15|14.897|9.011|27.346|51.530|

每个方案在每一步用自己的状态选下一列。二十二位重现原有的五个开发差异和一个末段差异，均未派发且不属相应本域。二十六位在本次回顾性比较消除了这些差异，仍为末段本域 1,049 次正确和派发 931 次正确。前轮未通过的跨任务门槛不变。计时不计输入编码、编译、复核和评测。每轮完整计时均保留，不能从一次机器计时推断其他机器必有相同效应。

## 保证适用在哪些地方

令 s 为软件双精度分数，t 为定点状态得到的分数，δ 为同一条输入的最大逐项绝对差。首两名差大于 2δ 时，第一名与任意对手的差仍为正。按实际测得的 δ 统计，22 位中有 46 个组合这条判据不能确定首名，其余都相同。26 位中只有末段 1 个组合不满足这个充分条件，实算选择也一致。此判据需要两个分数向量，不能代替部署时的事前误差界。

相同设计下，每步对照双精度全量重算。26 位的最大绝对差为权重 3.24×10⁻⁶ 以下，逆矩阵 1.99×10⁻⁶ 以下，训练预测 1.15×10⁻⁶ 以下，正规方程残差 5.78×10⁻⁵ 以下。逐位对照整数参考使用另一批 200 次独立、120 次连续扩展和拒绝边界。链接库分别双构建，记录见[循环 26](border_precise_build.json)、[展开 26](border_precise_fast_build.json)及[展开 22](border_fixed_fast_build.json)。

## 缩小输入域以留出四个小数位

二十六位采用 Q=2²⁶。保持 [22 位版本](BORDER_FIXED.md) 的尺寸、布局和舍入，但两个接口不可串用。旧矩阵元素和 u=PC 的已舍入元素均限 ±2，T 限 ±256，B 限 ±128，C 的绝对值和限 256，主元 H 在 [3/4,256]。C 的每项和总和各自核验。输出仍限 ±2。任一要求不满足即拒绝。

内积的绝对值不超过 512，除以主元前的分子绝对值不超过 640，新行至多 640/(3/4)+1/(2Q)。外积单项小于 1,707，乘 Q² 仍小于 2⁶³，因为 2⁶³/Q²=2,048。累加任意前缀同样受绝对值和控制。所有移位和比值分母均有界。检查主元之前拒绝超过限值的 u。新旧接口都只核验形状、数值范围和对称性，可信历史及正定性仍是外部前提。

## 复算

按[软件双精度](BORDER_GROWTH.md)和[22 位](BORDER_FIXED.md)的构建环境先生成 cp-border 和 fixed22。以下保留原始计时文件并复核新的语义结果。

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for src in border_fixed_fast border_precise border_precise_fast; do
  python3 -B signed_build.py "$TOOL" "$COMPILER" "$PROBE" "$BINARY64" "run-$src" "$src.hepta"
done
python3 -B precise_checks.py run-border_precise/kernel.so run-border_precise_fast/kernel.so run-border_fixed_fast/kernel.so | cmp - precise_checks.json
python3 -B precise_trial.py inputs . . . cp-border/kernel.so fixed22/kernel.so run-border_fixed_fast/kernel.so run-border_precise/kernel.so run-border_precise_fast/kernel.so > rerun-precise.json
python3 -B - <<'PY'
import json
a,b=[json.load(open(k)) for k in ('precise_trial.json','rerun-precise.json')]
a.pop('timing')
b.pop('timing')
assert a==b
PY
~~~
