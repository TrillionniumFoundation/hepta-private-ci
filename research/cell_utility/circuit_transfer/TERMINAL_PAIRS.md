# 直接编辑与 Adam 在新终端实验里各证明了什么

**三个受限方案都通过了相对父策略的条件门槛。没有一个结果证明直接编辑比反传强。** 本轮读取[主干原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf/research/wsp_continuation_20261226_29b5/root_terminal_32768/ROOT_TERMINAL_RESULTS.zh.md)及四份固定公开表，核对末点与收益恒等式，并从公开边际量推导成对比较界。没有拿到逐世界的私有配对观察，未复跑原生环境。下文额外的比较是结果公布后的分析，不能拿去追加或替换原登记的统计决策。

[统计表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf/research/wsp_continuation_20261226_29b5/root_terminal_32768/STATISTICS.public.json) · [运行汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf/research/wsp_continuation_20261226_29b5/root_terminal_32768/RESULT.public.json) · [原始观察复核表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf/research/wsp_continuation_20261226_29b5/root_terminal_32768/independent_raw_review/RESULT.public.json) · [统计复核表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf/research/wsp_continuation_20261226_29b5/root_terminal_32768/independent_statistics_review/REVIEW.public.json) · [摘取的数值](terminal_projection.json) · [复算](terminal_pairs.py) · [全部有序对](terminal_pairs.json)

## 先看编辑在哪里生效

声明的同分布初始公开价格只取 0.03 或 0.12。新策略只在该值小于 0.03 或大于 0.12，且父策略已决定初始提交时，询问建议器选哪一侧。其余情况沿用父策略，父策略若继续则整条后续路径不改。新试验提前冻结了模型和范围，并未训练。32,768 个新分布外模拟世界中有 23,374 个这样的父动作。总前向次数为 32,768 加四倍的 23,374，共 126,264。两个评估律各查询同一组端点，共 46,748 次。

| 建议器 | 改变提交方向 | learned 平均增益 | independent 平均增益 | learned 正 / 负 | independent 正 / 负 | 原条件门槛 |
|---|---:|---:|---:|---:|---:|---|
| B17 | 808 | −0.00945115 | −0.01074003 | 43 / 765 | 38 / 770 | 未通过 |
| BallDirect | 595 | +0.00605652 | +0.00694819 | 547 / 48 | 550 / 45 | 通过 |
| BallAdam | 690 | +0.00685116 | +0.00788556 | 650 / 40 | 653 / 37 | 通过 |
| FullMLP Adam | 954 | +0.00968185 | +0.01112406 | 924 / 30 | 932 / 22 | 通过 |

程序核对四个 Git 对象的内容标识、预测数、查询数、八个收益末点、两个尾质量末点和三条通过结论。对每个末点以分数重算保守分量的平均值，检查保存的向下舍入与阈值，八项过线。不能由末点还原所有中间状态。对任一方向修改，正确收益为 +1、错误为 −1，所以若父初始错误质量为 $T$，平均收益增量为 $g$，则子初始错误质量恰为 $T-g/2$。两个评估律下八项分数逐项相等，父子质量均超过 1/10。这里是模拟研究的任务收益，控制开销没有计入。总体风险与泛化仍依赖原模型、支持和取样前提。新结果不撤销[原九臂结果](UPDATE205.md)。

## 没有原始配对表还能推导什么

令 A、B 相对 E6 的逐世界变化为 $a_i,b_i$。由于只能改同一个二元选择，一个世界里两个非零变化必然相同，因而 $X_i=a_i-b_i$ 在 $[-2,2]$。若有不同的父轨迹、额外费用或连续动作，这个结论需要另证。记正负计数为 $p_A,r_A,p_B,r_B$。A 独有的正变化和 B 独有的负变化互斥，A 严格胜出的次数至少为

$$
(p_A-p_B)_++(r_B-r_A)_+.
$$

比较 BallAdam 与 BallDirect，两种评估律下都是 $103+8=111$。两种均值差分别为 0.00079464、0.00093737。每种评估律是对同批世界的不同估值，不能将两次下界相加。该下界没有确定反方向的失败次数。

设 $G_A=\sum a_i$，正变化总量为 $P$，负变化幅度合计为 $R$。则 $P-R=G_A$，$P\le 2p_A$，$R\le 2r_A$，故绝对值和上界为 $H_A=\min(4p_A-G_A,4r_A+G_A)$。设 $G=G_A-G_B$。对差值应用三角不等式、两侧计数和单次幅度界可得

$$
\sum |X_i|\le H=\min(2n,H_A+H_B,4(p_A+r_B)-G,4(r_A+p_B)+G).
$$

对事先固定的 $0\le x<1$，若任一步在历史给定下的条件均值不为正，则 $\prod_i(1+xX_i/2)$ 非负且期望不超过 1。对数在正、负两个半区间上分别高于端点连线。代入 $H$ 后得到该乘积对数的一个保守下界

$$
L(x)=\frac{H+G}{4}\log(1+x)+\frac{H-G}{4}\log(1-x).
$$

在 $x=1/2$ 时，对第一项的指数向下取整、第二项向上取整即可完全用整数比较。相对 E6，三个通过者在两种律下都能由汇总表本身给出至少 10000 的乘积下界。这里对零增益做数值诊断，目标与原预登记的正改进量不同。

对于 $0<G<H$，函数在 $x=G/H$ 处最大。由 $\int_0^t\operatorname{atanh}(u)\,du\le t^2/[2(1-t^2)]$，得 $\max L(x)\le G^2H/[4(H^2-G^2)]$。若 $G\le0$，最大为 0。若 $G=H>0$，上确界不超过 $H/2$。对三位通过者的下列比较，即使事后在全部 x 中寻找最有利的下界也达不到 $\log 10000>9$。

| A 减 B | learned 的上界，向上取整到百分位 | independent 的上界，向上取整到百分位 |
|---|---:|---:|
| BallAdam 减 BallDirect | 0.22 | 0.30 |
| FullMLP Adam 减 BallDirect | 4.36 | 5.59 |
| FullMLP Adam 减 BallAdam | 2.66 | 3.33 |

这是对此处汇总量下界方法的限制。它没有排除用真实逐世界配对数据和更强统计量区分方法。事后选 x 也不能当作预先指定的检验。验证编辑是否节省训练时间，还需要统一训练目标、缓存、验证成本和硬件，单看推理点估计无法回答。

## 重放

从本目录用标准库运行。最后一项可选，令 ROOT_TERMINAL 指向固定提交 48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf 的上述主干目录。

~~~sh
python3 -B -m unittest test_terminal_pairs
python3 -B terminal_pairs.py | cmp - terminal_pairs.json
python3 -B terminal_pairs.py "$ROOT_TERMINAL" | cmp - terminal_projection.json
~~~

小表测试枚举每个世界 13 种合法配对的三世界组合，共 2197 组，逐一比较胜负下界、绝对值和及定点乘积界。另检查混合分量、尾部值和胜数被改动时拒收。
