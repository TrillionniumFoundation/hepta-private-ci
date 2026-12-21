# 持久 MEM 与衰减 PRED 的组合界

本文衔接原 `CELL_COMPOSITION_AND_RSI_PROTOCOL_ZH.md` §4，给出第二轮实现的条件性证明。它不改变旧冻结报告，不把尚未运行的代码计为完成。

## 1. 非衰减记忆与稳定预测分别证明

精确寄存器 HOLD 时满足 `m_next=m`。把它纳入严格收缩网络会得到至少一个单位特征值，原全网络 `rho<1` 条件不成立。状态仍可有界，但必须把记忆保持与快速预测状态对扰动的稳定性分别证明。

下面把 MEM→PRED 看作有界输入通道。两条被比较的执行必须有相同已接纳操作和 epoch 边界；若写入由 PRED/CTRL 学习产生，门控一致性另证，不能暗中视为外生输入。

## 2. 精确记忆界

记忆 `m` 为 Q24 向量，另有独立 empty/filled 标志；零向量也是合法 cue。每个 epoch 至多一次 WRITE，filled 写入拒绝：

| 操作 | 记忆转移 | 占用状态 |
| --- | --- | --- |
| WRITE(c)，原来 empty | `m_next=Q(c)` | filled |
| HOLD / READ | `m_next=m` | 不变 |
| RESET | `m_next=0` | empty，新 epoch |

“最新 cue”需要显式 RESET→WRITE 或另一版可覆盖协议。下述任意长度只指未越过 ABI 的 revision/epoch/request sequence 上限的有限接纳序列。

令 `E_m(t)=||m_hat_t-m_t||`。初始差≤eta_0，每次对应 WRITE 的编码值差≤eta_w，HOLD/READ 精确复制，RESET 两边写同一零向量，则

\[
E_m(t)\leq\max\{\eta_0,\eta_w\}=:M_e.
\]

**证明。** 初态满足。WRITE 使用本次 cue 差界；HOLD/READ 保留前一差；RESET 将差清零。按接纳操作数归纳即得。HOLD 没有浮点运算和再次量化，故无逐步舍入误差累加；首次编码误差仍需计入。两边写入/初始字节相同则 M_e=0，状态逐字保持。这是协议性质，不是学会门控或任务记忆的证据。

## 3. 快速子网络的条件性误差界

令 x 包含纳入证明范围的 PRED 及其他快速数值状态。假设在实际允许域中存在**共同加权范数**与固定常数，使所有冻结参数/调度满足

\[
\|F_t(x,m,u)-F_t(x',m',u')\|
\leq\rho\|x-x'\|+c\|m-m'\|+b\|u-u'\|,\quad0\leq\rho<1.
\]

数值残差≤epsilon_t，外部输入误差≤E_u(t)，三角不等式给出

\[
E_x(t+1)\leq\rho E_x(t)+cE_m(t)+bE_u(t)+\epsilon_t.
\]

归纳展开并保留事件位置：

\[
E_x(n)\leq\rho^nE_x(0)+\sum_{k=0}^{n-1}\rho^{n-1-k}
(cE_m(k)+bE_u(k)+\epsilon_k).
\]

若 E_u≤U_e、epsilon_t≤epsilon，则由几何级数

\[
E_x(n)\leq\rho^nE_x(0)+\frac{1-\rho^n}{1-\rho}(cM_e+bU_e+\epsilon).
\]

证明只用逐步不等式与归纳，没有假设完整系统收缩。HOLD 区间的比较矩阵为 `[[1,0],[c,rho]]`，谱半径等于1；快速状态仍有上述有限界。持久记忆误差可产生 `cM_e/(1-rho)` 平台，不能声称全部误差最终消失。各时刻分别存在不同收缩范数不够替代共同范数假设。

## 4. 绝对状态界与实际行为

若另有 `||m_t||≤M`、`||u_t||≤U`、`||F_t(0,0,0)||≤a`，同一递推给出

\[
\|\hat x_n\|\leq\rho^n\|\hat x_0\|+
\frac{1-\rho^n}{1-\rho}(a+cM+bU+\epsilon).
\]

仅增量收缩不能限制任意常数驱动。每坐标≤8的 d 维寄存器在无穷范数下 M≤8，欧氏范数下 M≤8sqrt(d)，不能混用。

若读出 g 满足 `||g(x_hat,m_hat)-g(x,m)||≤L_x E_x+L_m E_m`，即可代入读出误差界。这不证明使用了正确经验：把 MEM 的读出权重训练为零也能完美保存字节。因此实验需分别测字节保持、读取命中、移除/替换记忆后的行为差、动态目标误差与完整成本。

## 5. 离散写入门的反例

empty 时按 z 的符号写入+1或−1。对任意epsilon>0，z=+epsilon与−epsilon相差2epsilon，写入后记忆却相差2。放大率1/epsilon无界，故任意学习门控不自动满足§3的Lipschitz假设；一次合法写入已足以构造反例。

可观测 cue/reset 字段可以先验证精确机制，必须说明没有学习门控。学习门控需另行冻结模型/阈值，报告漏写、误写、冲突和下游损失。若确有评分 Lipschitz 上界 L 与扰动界 E，只有实际 margin>LE 的样本可由此保证相同离散决策；其他样本按实际错误或预定 HOLD 计入，不能剔除。

## 6. 实现验收边界

- native 先全帧校验再写输出；拒绝保留原 checkpoint 和输出哨兵。
- generation、memory epoch、revision、request sequence 分别核验，都不能替代 owner 权限。
- 原研究 CellOwner 的真实 commit/checkpoint 才是持久事实；已提交 request 重放不应增加 native calls。
- kernel返回后、owner commit前若无可信原执行读回，应保留 pending；再算一次不能冒称恢复原执行及原成本。
- 主实验若用可见事件，只证明机制；学习门控、普通Agentd接入与跨任务RSI各自验收。

`check_bounds.py` 用标准库 Fraction 做有限精确实例核验：多次重置写入、误差递推、达到界的同号实例及门控反例。它不替代本证明，也不证明未测映射满足 rho/b/c 假设。实际结果由执行程序另存新目录，保留源码身份和环境，不覆盖旧记录。
