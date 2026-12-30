# 近似 backward 势：证明、首次资格与实际读回

## 已完成的连接

本目录把正近似势产生的**实际有限 CTMC 路径律**连接到原熵控制目标，不只给单条边的速率误差。令

\[
R=(\partial_t+A)\widehat h/\widehat h,\qquad
\omega=\operatorname{osc}\log(\widehat h_T/g)+\int_0^T\operatorname{osc}R(t)\,dt.
\]

在同初态、正势、可积出口速率、实际控制可实现的条件下，完整路径密度为

\[
\log(d\widehat Q/dP)
=\log[\widehat h_T(X_T)/\widehat h_0(X_0)]-\int_0^TR(t,X_t)dt.
\]

由归一化和有界随机变量的指数倾斜，双向路径 KL≤omega²/8，TV≤tanh(omega/4)，原目标差=beta·KL(候选||最优)。完整证明含随机初态的条件化、全局缩放不变性、按时间刷新势的额外 log 跳项，以及允许控制族的限制。

另给一条不要求小时间导数 residual 的充分路线：若真正取得全时间、全状态的势值误差界和正下界，可经实际强度的相对熵积分控制路径 KL。它与只检查几个 snapshots 的信息条件不同。

对 Cell 分解的近似势，正文给出局部 backward residual 到全局 residual 的 product-rule 恒等式，再接正下界和上述路径界。已有固定时刻矩阵作用/JVP 的严格区间输出没有自动满足这条全域条件；还需时间域、实际求比值/聚合舍入、版本刷新和控制写入误差。

## 首次资格的实测结果

科学源在 root 独立阅读后冻结，SOURCE_MANIFEST.json 的 SHA256 为 58753aae612785e123c3cf206825bc46e80aab0c7cee4a55f0d3c528c554a8e5；随后只执行一次 qualifier，保留不可覆盖的 results.first.json 和原 stdout/stderr。结果为 passed=true，五个固定模型的 33 个记录判据和概率引理的 3 个记录判据均通过。

结果文件 8,966 bytes，SHA256 ef47ff90f2e820a2f7e94083902a354499fa248178ac9689c871add9908baa89。实际 Python 3.12.16，wall 0.0028106749996368308 秒、CPU 0.0028082499999999982 秒。这个小解析资格的时间包含源读取/散列、固定输入和 Fraction/Decimal 运算，不包含研究推导、审阅、云传输，也不是大模型训练性能。

| 固定模型 | 关键实际结果 | 解释 |
|---|---|---|
| 两状态、非平凡终端目标 | Z=47/64；最优终端 p1=30/47，候选 p1=31/40；forward KL=目标差≈0.19667057113431；reverse KL≈0.20152359349730；共同上界≈0.54050964065798 | 近似势终端仅差纯标量，但非零 backward residual 仍改变完整路径。候选终端正响应更高，也不意味着熵控制目标更优 |
| 共同标量 gauge | omega=KL=TV=目标差=0 | 共同时间缩放可以有较大 absolute residual，却完全不改变速率 |
| 三个 snapshots 全精确 | 无跳概率从 e^-1 变为 e^-2；路径 TV 下界≈0.23254415793483 | 有限快照检查不足。整个连续多项式的正性和积分来自显式证明 |
| 确定时间刷新 | 正确无跳 log 比值=−1/4；遗漏刷新项会多出 log2，即密度因子2 | 分段常数势不能直接当作绝对连续势套公式 |
| 固定随机初态 | 正确条件化保持(1/2,1/2)；全局倾斜变成(1/3,2/3) | 相同初始分布是必要信息条件，不能被一个全局 Z 偷换 |

首例终端 TV 为 257/1880，完整路径 TV 的上界约 0.47759225007252。没有计算完整路径 TV，也没有把端点 TV 写成路径 TV。隐藏 bump 例只保留事件差下界和两个预定吸收路径的恒等式，没有声称已数值积分其完整路径 KL。

二点概率引理单独取得 TV=3/5=tanh(log16/4)，核对 TV 公式的常数。它不是另一个训练实验。

## 独立实际读回

readback_first.py 没有导入或重跑 qualifier，也没有使用 CTMC 求解器；它读取实际结果，用独立写出的闭式关系、100 位 Decimal 和原有 1e-60 诊断门限重新核对保存值。LOCAL_READBACK.first.json 的 21 项检查全部通过，包含六份冻结源身份、两向 KL/原目标差、两种占用、无跳概率、刷新漏项和随机初态关系。

Fraction 身份为严格相等。Decimal log/exp 的 80 位首跑及 100 位读回都是诊断，strict_machine_bound_claimed 固定为 false；没有用高精度比较冒充机器向外舍入包围。一般定理的严格性来自正文证明，不来自少量实验。

## 文件与仍需满足的条件

THEORY.zh-CN.md 是完整推导；PROTOCOL.zh-CN.md 与 fixed_inputs.json 保留首次执行前条件；qualify_approximate_doob.py 是标准库自包含资格源；SOURCES.json 区分实际读取的正式全文和仅可见摘要。ROOT_STATIC_REVIEW.json、REVIEW_CANDIDATE.json 和 SOURCE_MANIFEST.json 是明确时点的审阅/冻结快照，前者的“未执行”字段描述其创建时的历史状态。

这些小模型没有 owner adoption，没有实际异步多宿主参数控制，也不是 Transformer。要迁入真实参数场，仍须取得有效的全域数值界、共同势或实际边强度误差界、允许的参数写入映射以及计算/通信总成本。一个输入输出对定义终端损失，并不识别历史权重。
