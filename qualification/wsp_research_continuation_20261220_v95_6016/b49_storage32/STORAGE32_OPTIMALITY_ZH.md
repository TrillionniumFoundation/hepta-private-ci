# RN32 修复的目标差距上界与停止条件

本次将当前已通过实际 producer 的 RN32 点，与主分支 `165ac3ef` 新封存的原问题对偶下界接合。先核对原父、H48 和全部 1,977 行系统的完整身份一致，再用精确有理数重算目标差与向外取整的距离界。没有重新求解、梯度、模型前向或 PMF。

设原可行集 C 为固定动作实现不等式与原编辑球的交集，目标为

\[
P(\beta)=\tfrac12\|\beta-\beta_0\|^2.
\]

主分支保存的非负对偶乘子给出原问题下界 D₀；其来源、KKT 数学和实际执行见[原保存结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/165ac3ef22db5f4d60fed6b3eede3c0c153dc70e/research/wsp_b49_saved_optimality_bound_20261222_0b80/README.zh.md)。本次复用该下界，核对其 `P*=D0+g·Σλ` 算术关系，并不声称重新打开了原私有活动矩阵及全部乘子。

当前 RN32 点 β̂ 已由独立 A/B 事件通过原 1,977 行、原球、147 字保护及 1,236 个实际教师支持动作。因此

\[
0\le P(\widehat\beta)-\min_{\beta\in C}P(\beta)
\le P(\widehat\beta)-D_0
=1.145054439456644\ldots\times10^{-6}
<1.145055\times10^{-6}.
\]

C 是非空闭凸集，原目标 1 强凸。设其唯一最优点为 βopt，投影最优性给出

\[
\|\widehat\beta-\beta_{\rm opt}\|^2\le2\bigl(P(\widehat\beta)-D_0\bigr),
\qquad
\|\widehat\beta-\beta_{\rm opt}\|\le0.001513310570.
\]

最后一个界使用整数平方根向上取整，并以有理数检查其平方不小于右端。

再令 C32 为 C 中 49 个可变坐标都可由有限 RN32 表示的点。当前点说明 C32 非空，C32⊂C，所以

\[
0\le P(\widehat\beta)-\min_{\beta\in C_{32}}P(\beta)
\le P(\widehat\beta)-D_0.
\]

故同一个上界也覆盖此约束域内最优 RN32 点的目标差距。原线性系统是充分动作实现条件，结论没有扩张到所有能产生同样 argmax 的程序，也没有给出全局 NDU 最优性。

Agent 可据此停止对同一最小改动子问题的高成本细化：继续优化最多只能取得该目标差额。后续计算应直接检验新输入、两 law、完整 encoder 和 Q/B 联合价值；这些目标没有被当前差距界替代。

完整精确数、来源身份与范围见 [STORAGE32_OPTIMALITY_BOUND.json](STORAGE32_OPTIMALITY_BOUND.json)，实际执行的纯保存结果分析见 [bound_storage32_saved.py](bound_storage32_saved.py)。
