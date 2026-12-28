# 首次真实全局 NDU adjoint 数学验证

冻结源码后唯一入口完整通过；源码、输入、方向和帽均未变。首次 source seal：
0c724d78f287558f742b027cac38c5e8809eb310，132228 B，
SHA256 0cf92ede4e8ed68bc493f4a2dcf3616de694d2084231f772dec5ddd2ca770e84。

实际 RESULT：7416896 B，
SHA256 2b656ff044fbd3c22b2ebab16fce7728ec721f167b248562bc67d7e086e2d0d4。
entry_calls=1、first_error=null；0 H、0原模型Reader、0新候选、0训练、0风险再估计。
这是一项新的有限数学验证，不是模型升级。

## 实际导数与原值接合

原400个owner节点、64个prefix、episode值包围逐项与原件相同。
所有值保持mean-before-flow；原terminal收费位置不变。
导数针对未舍入数学函数，不是区间中点或Q96 rounding程序的导数。

| 固定方向 | 导数约值 | Q96区间宽度ticks |
|---|---:|---:|
| 全terminal reward增加 | 1.5878046666490047 | 464 |
| 全terminal cost增加 | -1.5878046666490047 | 464 |
| I0第0组增、第1组减 | -0.038177769552258455 | 20 |
| gid2两child概率相反变化 | 包围0 | 4 |
| gid0归一化held P_L增加 | 0.0000910704951038868 | 1 |
| gid0形式连续duration增加 | -0.0003642819804155472 | 1 |

小数仅供阅读，完整有理区间见SUMMARY/RESULT。cost与reward区间严格反射。
root mass项接合原两prefix值差；P与时间符号正确。duration方向保持数学terminal cost和law固定，
不是对真实owner改时长而不收费的许可。

内部概率方向的包围为
\[
[-1/39614081257132168796771975168,\ 1/39614081257132168796771975168].
\]
没有把零信号换成更显著的例子。该包围自身不证明整个邻域的child函数结构相同。

## 验证覆盖

基线6维、late actor1维、early actor1维、shared child1维，共9组forward/reverse包围相容。
预定五个中心差商在whole-box二阶界Bh/2扩展后包含reverse包围；h固定2^-20，
端点数值宽度在差商中保留。没有重新选择步长。

late actor闭式值及123E/[16(1+E)^2]导数通过独立分数检查，包含概率、P、duration。
early reveal严格高于late，其差下界为
1236631190752536356667592891/79228162514264337593543950336 > 0。
相同terminal lottery不能任意移动揭示时机。

shared child的两入边累加后导数包围1，未覆盖前一入边。
RNE反例实际得到：theta=1/4时[1,0,-2,-2]选0，
右邻262145/1048576时[1,1,-2,-2]按原tie语义选3。
严格整数gap不自动给连续参数稳定邻域。

有限检查与一般链式证明范围分开；没有把有限通过当作真实encoder自动微分认证。

## 真实计数

14 primal、4 reverse、2 box jet均完整返回。点flow3699、boxflow337，
合计4036<4096；point缓存3615命中、84项，命中仍计logical flow。

exact：691055 guards、59803 rational results、2519394 GCD；
max reduced2434bits、intermediate4814bits；10个exp参数共480 Taylor项。
interval：180039 results、1275478内部checks；max endpoint103bits、
fixed-grid intermediate199bits、原Taylor转换2529bits。
独立checker：130385内部checks、2098 rational results、108532 GCD；
max reduced821bits、intermediate1222bits。

checks包含格式/有理/GCD守卫，不是同数目的不同科学断言。
exact.flow_returns=0属于未调用的原整数duration专用wrapper；
新核实际返回在evaluator.logical_flow_returns=4036，未把二者混淆。
原Taylor/Mobius/outward函数原字不改。1422ms是缓存V8数学入口记录，
不是模型速度或完整工具传输/宿主时延。

## 对训练主线的结论

本次将全局NDU的真实局部链式项做成可运行核心：terminal payoff、initial/transition/action law、
held P、clock可分别贡献。改变law或decoder时，单用hinge梯度会漏掉这些项。

actor-only、原law/task/P/费用/clock固定且可达操作保持的稳定邻域中，NDU局部恒定。
保策略surrogate下降与NDU不变相容。此前有限law下true regret=0，
与本次对更大数学参数族的非零导数也不矛盾。

真实模型Jacobian/概率law和改变law后的owner与风险评价仍是下一接线接口。
本包没有产生或挑选第二训练候选，也没有声称风险或NDU改善。
