# 观察误差界：独立数学复核

结论：所审 OBSERVATION_ERROR_BOUND.md 的四个指定公式及后续 resolvent 界成立。此次没有执行模型、生成标签、修改 v1 协议或触发任何新的信息门槛。

由真实离散方程 b=X theta+d，以及观察扰动 Delta b=zeta-eta-delta xi、Delta X theta=delta F zeta，直接得到 `b_tilde-X_tilde theta=(I-delta F)zeta-eta-delta xi+d`，符号正确。时间 delta 在两侧相同且已知；存在时间误差时，需要另加项，文档已指出。

记录状态形成的堆叠设计满足 `X_tilde^T X_tilde=D_tilde I`。D_tilde>0 时，其伪逆范数为 `1/sqrt(D_tilde)`，所以连续 LS 误差恰为 `X_tilde^T e/D_tilde`，并受 `||e||/sqrt(D_tilde)` 控制。这个逐数据集的确定性关系不要求噪声独立，也不证明估计无偏。以 `sqrt((1+2 delta)^2+(3 delta)^2)` 控制 `||I-delta F||` 在既定参数域内正确，delta<=2 给出 sqrt(61) 上界。

盒投影对盒内真参数不增距。Q8 网格每坐标最近点误差最多 1/512，两维欧氏增加最多 sqrt(2)/512；盒边界恰是网格点，裁剪与逐坐标最近点相容。这里真参数可以在连续盒内，并不需要已经位于 Q8 网格。`D_tilde=D_int/(256^2*2^48)=D_int/2^64` 的尺度正确。

局部 teacher 以前一步 Q24 状态作为本次精确初态、仅把精确 BE 的下一状态量化时，可以取 eta=xi=d=0，`||zeta||<=sqrt(2)/2^25`。这不等同于相对整条未量化轨迹没有历史误差；文档已作正确区分。

Resolvent 差 `z(theta')-z(theta)=delta*A(theta')^{-1}*(F(theta')-F(theta))*z(theta)` 的次序和符号正确。`||F(theta')-F(theta)||=||theta'-theta||_2`，`||A(theta')^{-1}||<=1/(1+delta*lambda')`，因此给出的单步预测界成立。两个分别舍入的输出要加两个舍入误差；多步还须递推状态误差，不能只用这一式代替评价轨迹。

可靠性条件 `D_tilde >= E^2/(tau-sqrt(2)/512)^2` 需要 tau>sqrt(2)/512 及有独立根据的误差上界 E。它是参数误差的充分条件，不是旧模型质量改进保证，也不是本轮已实现逻辑。

## 不改变当前协议的进一步充分条件

对同族、真实系数本身在 Q8 网格、只有局部 Q24 舍入误差的 teacher，还可得到精确网格恢复条件。以整数单位令 `a_t=65536+T_t L0`、`b_t=T_t O0`、`A_t=a_t I-b_t J`，未舍入整数状态为 Z*_t，观察 Z_t=Z*_t+E_t，每坐标 |E_t|<=1/2。真实整数系数在观察数据上的隐式残差正好 `e_t=A_t E_t`，所以 `||e_t||^2<=(a_t^2+b_t^2)/2`。

取 W_t=[T_t Z_t,-T_t JZ_t]，有 W^T W=D_int I。未裁剪整数系数比值的误差满足

`||theta_star-theta0|| <= sqrt(sum_{T>0}(a_t^2+b_t^2)/(2 D_int))`。

如果 `D_int > 2 sum_{T>0}(a_t^2+b_t^2)`，则每个系数误差严格小于半个整数格，固定舍入/裁剪必定恢复真实 Q8 整数。保守地，参数域给出 `a_t^2+b_t^2<=61*2^32`；n_plus 个非零时间观察满足 `D_int>122*n_plus*2^32` 就足够，最多512条时统一条件为 `D_int>61*2^42`。

该条件不是必要条件，也不是新经验阈值；没有据它筛选观察或更改当前协议。条件不成立不代表恢复失败；存在一般观测噪声、未知 drive、未观测状态或不同 teacher 时也不能照搬。未来若采用，必须先固定误差假设和整数比较位宽；当前 v1 仍只实现 D=0 HOLD，实际收益由独立 EVAL 决定。
