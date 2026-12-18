# 共享秩一 current：独立静态数学审阅

绑定源：

| 文件 | Git blob | SHA256 |
|---|---|---|
| rank_one.py |811c336a086209791b8d5983a956d8c62d1f0a86|0ec6ef4effecbb263fdef989ba5169feb8991d91305f81fce6a7cc3728f9b62f|
| DERIVATION_ZH.md |8aef4fb2a58990688d333de24f324eeae970d032|00871dec962c8bc89a2c5e8f84f0196a7a392d16688b58751039974ffa945e18|
| verify_rank_one.py |56242e309e8e791b2a96f9285f7c92b27594e490|62d88ea00d4b45632e7e1008f82ec0c08bf2d066ca97e4a01439d9cc96f9960b|

本审阅只读了 DERIVATION_ZH.md、rank_one.py 与 verify_rank_one.py；未导入模块、未计算首达积分、未运行数值或模型。结论限于已注册的对齐正 loading、固定阈值/reset、有限 cell 族。未发现推导或312项有限检查设计的实质数学阻断。

## 1. 同时事件、联合核与物理费用

正 a_m 和成比例 drift 允许用同一 Z 坐标归一化全部阈值。连续路径先到最低归一化阈值，全部精确并列的 J 同时命中。源码的 Fraction 几何与精确相等检查保持这个结论；1e-20 的归一化阈值差虽可能被 float 折叠，仍不应变成同时事件。

首达密度与带 drift 的 killed 密度表达式一致。对共同路径 pushforward 产生的状态核通常是奇异的 M 维分布，不能解释为独立高斯。hit 后 budget 扣实际 c*u 与 sum_J reset_fee；timeout 不扣未发生的 reset。T=0 作为确定 timeout；交付仍是后续真实费用义务。预留 sum_J 而非 max_J 的反例正确。

## 2. 固定 deadline 的两种质量

完成指标由共享最大值阈值给出嵌套事件，所以两 cell 的 E[I1 I2]=min(p1,p2)。把指数因子展开得到共同/独立指数矩之差为 (1-exp(-eta*w1))(1-exp(-eta*w2))(min(p1,p2)-p1*p2)，对非负权重非负。eta>0 时 CE 随指数矩递减，故加性质量下共同噪声 CE 不高于独立比较；eta=0 的加性均值相等。

互补质量 I1*I2 是成功概率为 min(p1,p2) 的 Bernoulli，而独立比较成功概率为 p1*p2，因此共同噪声的互补 CE 不低。该方向不是风险厌恶强度造成的矛盾，而是质量函数不同。固定 deadline 探针持续工作到 T 的费用口径与首次事件即停的动作核有明确区分。

## 3. Reset 阶梯与不爆炸

若 cell 在全局 Z=L 时命中并 reset 到 r_m，则之后 X_m=r_m+a_m(Z-L)。下一次该 cell 命中 b_m 的全局水平恰为 L+(b_m-r_m)/a_m。因此 h_m+n*d_m 阶梯由逐次归纳得到；其他 cell 的 reset 不改变共享全局 Z，也不改变本 cell 的待触发水平。

不同阶梯合并排序允许不同 cell 之间的间隔任意小，但每条阶梯的 d_m 为固定正数。有限时间内连续 Z 的 sup 有限，每条阶梯在该高度以下只有有限项，有限 cell 并集也有限，故不爆炸。这里不需要 Brownian 命中耗时的统一正下界。计数指标与 Tonelli 给期望事件数 sum_n F_{h_m+n*d_m}(T)。用 mu_+ T+sigma sup W 的反射 Gaussian 尾支配足以证明该和有限；负 drift 的未命中质量仍保留。任意控制使 reset 距离趋零的情况不被本结论覆盖。

## 4. 全局风险时钟与有限数值范围

g_eta(r)+D exp(-eta*r) U_child(eta*D) 的联合积分是指数乘积与条件期望的正确变换。r、D、事件时间、后状态与物理费用必须保持联合；秩一协方差不能通过普通可逆协方差的 Merton 内点公式求解。

312项计数逐源码核对为：11组首达/killed 每组7项及零时刻1项，共78；36个(mu,T,eta)组合×两种质量×三项，共216；四cell unique/tie 各 support+4 marginals，共10；精确几何/费用/阶梯8项。独立 oracle 通过密度积分与反射差构造，与生产 erfc CDF 的路线不同；CE oracle 使用直接高精度 exp/log。

这些检查只覆盖预先固定的参数点。特别是 domain 接受很小的正 time，但 binary64 的 t**3 可能下溢；本审阅不赋予所有可表示 time 上的总函数性或统一舍入保证。有限点协议应保持已有明确边界，不将数值通过写成一般满秩相关、自然生成器 law 辨识或真正多模态组合的闭合。

## 5. 执行记录修正已复核

初读版本将ROWS缓存至结尾；提出硬超时会丢失已完成项后，根在科学执行前仅修正record为立即write/flush/fsync，最终reader已从上述不可变blob完整回读。检查与容差未变，CHECKS文件create-only，结束不截断重写。此持久化缺口已在本审阅绑定版本闭合。Colab launcher不属于本次数学三件审阅；未执行任何积分或模型。
