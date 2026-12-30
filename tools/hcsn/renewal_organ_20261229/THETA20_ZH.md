# 将 Theta 正谱记忆直接写入 HIA 听觉通道

原始双状态细胞与原始声学特征保留为两个对照。本通道使用仓库 [Theta 正谱构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/theta_memory_20261229/memory.py) 的同一张对数网格。模式数 151，容差 10⁻⁶，ρ=1/2。时间单位是一帧。将当前特征和历史加权和各占一半。以 K(k)=exp(k/4) erfc(√k/2) 为边界核，预期的每路离散系数为

$$
h_k=\tfrac12 [k=0]+\tfrac12 (K(k)-K(k+1)),\quad 0\le k<4096.
$$

正谱中的每一项以权重 w、速率 λ 贡献 w exp(−kλ)(1−exp(−λ))/2。这样从初始零状态到单帧的因果递推等于直接卷积。表中无说话人、词汇或题号。保留长度 4,096 内的全部历史，任一帧只依赖当前和更早的输入。

[权重生成](film_theta.py)给出 [4,096 个 Q38 整数](weights/film_theta.json)。[直接调用仓库原函数](theta_check.py)重新生成后逐项相同，见[对照收据](results/theta20_grid.json)。尺度为 2³⁸，总和 272,455,928,488，最小值 295,420。各项均正，总和小于一，故在各通道最大范数下不放大输入误差。外部有 20 个 MFCC，先经[统一预处理](film_seek.py)裁到 [−3,3]。舍入至 Q20 后送入 [HIA v9](theta20.hepta)，每一项用有符号 64 位整数乘加。先加入 2⁶¹ 和 2³⁷，末端除 2³⁸ 后减 2²³，以非负整除实现平局向正方向。所有前缀均保持正，被除数上界 3,162,915,389,663,346,688，小于 2⁶³。

## 直接约束已交付的整数

[整数区间证明器](theta20_proof.py)不调用浮点数学库。所有非整值用 2²⁴⁰ 为分母向两端舍入。由 Machin 公式和交错余项包围 π，整数平方根向外扩一单位。K(0) 直接为一。对 k 从 1 到 255，令 y=k/4，有

$$
K(k)=e^y-\sqrt{k/\pi}\int_0^1 e^{y(1-t^2)}dt .
$$

分别展开两组非负级数。第 j 项相对于上一项的比分别为 k/(4j) 和 k/(4j+2)，后者由积分分部得到。累计到 320 后后续比值小于 1/4，尾和不超过最后一项的 1/3。对 k≥256，用

$$
K(k)=\sqrt{4/(\pi k)}\int_0^\infty e^{-u} e^{-u^2/k}du .
$$

将第二个指数展开到第 23 和 24 项作为逐点下界与上界。此处用 Taylor 余项的符号，未假设渐近级数收敛。积分后绝对项为 (2j)!/(j! kʲ)。核端点作差得到全部 h 的区间，与实际写入表逐项比较。这样包括生成端浮点网格、舍入与 Q38 量化的综合误差。

[严格收据](results/theta20_proof.json)给出总绝对误差在 8.666435163615×10⁻⁸ 与 8.666435163616×10⁻⁸ 之间。任意长度不超过 4,096 的合法输入，输出标量误差不超过三倍系数误差，再加输入和输出量化各半个 Q20 单位，合计小于 **1.214×10⁻⁶**。起点是已经裁剪的特征。没有约束 MFCC 提取、标准化前舍入、后续向量单位化或排序决策。

## 原生验收

[两次链接](results/theta20_build.json)产物相同。[本地合成输入](results/theta20_local.json)和[桌机复核](results/theta20_desktop.json)的 28,160 个正负、极值、随机数与卷积对照逐项一致。另对 288 条无答案训练录音的 959,200 个标量逐项一致。检验此时不打开新盲测特征。声音识别表现需要独立评分。

```bash
python3 -I -B theta20_proof.py
python3 -I -B theta_check.py ../theta_memory_20261229
python3 -I -B theta20_build.py "$HEPTA_CHECKOUT" "$NEW/theta20.so"
python3 -I -B theta20_native.py "$NEW/theta20.so" "$AUDIO"
```

[构建器](theta20_build.py)使用和[相位网络](PHASE24_NATIVE_ZH.md)相同的公开编译器与 GNU ld 2.44。[原生驱动](theta20_native.py)使用字节固定的 ELF。省略最后一个目录参数时只执行合成对照。
