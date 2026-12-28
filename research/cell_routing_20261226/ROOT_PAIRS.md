# 从已归档的 32,768 个世界恢复方法之间的净胜场

[原始范围和决策规则](../wsp_continuation_20261226_29b5/root_terminal_32768/ROOT_TERMINAL_RESULTS.zh.md) · [复算](root_pairs.py) · [12 项精确结果](root_pairs.json) · [穷举和原实现对照](test_root_pairs.py) · [旧九臂的独立障碍](NINE_EFFECTS.md)

**仅在原始提交方向可变的策略下，直接编辑的经验均值和净胜数都低于两种 Adam。** 这是事后比较。新增世界数为零。没有使用旧预算的余量，也没有把配对表当成一次新检验。未取得原始逐世界记录，因此不报告实际胜负各有多少场或精确的配对均值检验。原九臂的 216 项联合条件仍未通过。

原记录中 BallDirect 和 BallAdam 各允许 49 个头参数，FullMLP Adam 允许 4,324 个网络参数。每个世界以原评估律下的条件期望判胜，使用同一个父决策和同一个端点概率。负号即表中左侧方法更差。ΔJ 是 OOD 的经验值。IID 整个支持上恒等，等权混合的经验 ΔJ 是表中一半。两种评估律共享世界，不能把两行算作两次独立重复。

|左侧相对右侧|评估律|ΔJ|净胜|非平局数的外包范围|单侧符号尾概率上界约值|
|---|---|---:|---:|---:|---:|
|BallAdam 对 BallDirect|learned|0.00079464|111|111 至 1,285|0.0010693|
|BallAdam 对 BallDirect|independent|0.00093737|111|111 至 1,285|0.0010693|
|FullMLP Adam 对 BallDirect|learned|0.00362533|395|395 至 1,549|3.93e-24|
|FullMLP Adam 对 BallDirect|independent|0.00417587|405|405 至 1,549|2.75e-25|
|FullMLP Adam 对 BallAdam|learned|0.00283069|284|284 至 1,644|1.31e-12|
|FullMLP Adam 对 BallAdam|independent|0.00323850|294|294 至 1,644|2.16e-13|

## 不需要猜测两种方法有多相关

只对范围内、父动作已经是 4 或 5 的初始状态改提交方向。记两个候选各自相对父动作的条件收益增量为 $X,Y$。在一个固定世界、固定评估律下只有“保持”或“切换”两个可能。切换的共同增量 $g$ 由父动作和 $p$ 决定，$X,Y\in\{0,g\}$。这还包括无变动和端点相等的情况。因此

$$\operatorname{sgn}(X-Y)=\operatorname{sgn}(X)-\operatorname{sgn}(Y),\quad
|X-Y|\le 2,\quad (X-Y)^2\le X^2+Y^2.$$

设两组相对父动作的正负场数分别为 $(a,b)$ 和 $(c,d)$。净胜 $\Delta=a-b-c+d$ 精确可得。例如 learned 下，BallAdam 是 650 正和 40 负，BallDirect 是 547 正和 48 负，故净胜为 111。若正场重合数 $u$、负场重合数 $v$，非平局数 $m=a+b+c+d-2u-2v$。本次各组总和不超过世界数。只看符号边际时，$|a-c|+|b-d|\le m\le a+b+c+d$ 的同奇偶各值均可实现。其他汇总限制可能缩窄范围。

给定 $m$，胜场 $w=(m+\Delta)/2$。以独立对称非平局符号作参照，尾概率为 $P(B_m\ge w)$，其中 $B_m$ 是公平二项变量。把 $m$ 增加 2，尾概率变化为 $[P(B_m=w-1)-P(B_m=w)]/4$，两端就给出极值。这个比较针对胜负频率。少数世界的大额损失能使均值方向与胜率方向相反。表中均值方向来自原精确分数，不能从符号概率推出。

## 从原单臂检验记录限制均值比较

原均值菜单的第一项 $c=1/16$，目标 $t=1/10000$，令 $b=c/(2+t)$。归档的截顶、向下舍入结果 $L$ 不超过未截顶的 $\prod_i(1+b(X_i-t))$。定义

$$h(z)=(z-\log(1+z))/z^2=\int_0^1 u/(1+uz)\,du.$$

$h$ 在 $z>-1$ 上单调递减，$h(0)=1/2$。因为 $b(X_i-t)\le c$，有

$$\sum_i X_i^2 \le \frac{b(\sum_i X_i-nt)-\log L}{b^2h(c)}
+2t\sum_i X_i-nt^2.$$

两个上界之和记作 $V$。对 $D_i=X_i-Y_i$ 及每个原菜单比例 $q$，利用 $qD_i/2\ge-q$，

$$\sum_i\log(1+qD_i/2)\ge(q/2)\sum_i D_i+
(q+\log(1-q))V/4.$$

精确复算使用二进制缩放和有余项上界的有理数级数。七个未截顶正乘积的等权平均取自然对数，保守下界取上述最大值减 $\log7$。上界用 $\log(1+z)\le z$。结果文件以百万分之一为单位向外取整。方向 1 对应表中顺序，方向 −1 为交换左右。

FullMLP Adam 相对 BallDirect 的下界为 16.058769 和 12.447850。BallAdam 相对 BallDirect 的下界为 −0.642812 和 −0.598046，均不足以证明该乘积平均大于 1。反方向的上界全部为负，任何正比例的这类线性乘积都不能为这批数据上的直接编辑优胜提供大于 1 的证据。该代数比较没有事先注册，不能变成总体错误率承诺。它也没有包含训练成本、辅助推理成本或真实使用价值。

~~~sh
python3 -B root_pairs.py | cmp - root_pairs.json
python3 -B -m unittest test_root_pairs test_nine_budget test_nine_capacity test_nine_effects
~~~
