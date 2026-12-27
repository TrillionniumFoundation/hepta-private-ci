# 固定参数控制网格稿：根审阅

已全文审阅 `repo_audit_global_control_grid_error_v1/THEORY_ZH.md`，16,555 B，SHA256 `9ee6e1bc95e4d42e20c4292cada2b15fe943175b56db6fc9b38ce05a6a51cf29`，并核对作者二次重算 `repo_audit_control_grid_second_check_v1/REVIEW.json`，3,685 B，SHA256 `ad55829dc5ed6d8046d94d617501a67c6e6360488d15119bc9038a302ef30fc2`。

接受其明确条件范围内的结论。动作覆盖缺陷为 `L_H delta`；cubic 平移耗散使用 `3(r+e/2)^2+e^2/4`，因此适用于负值；时间障碍导数为 `beta0 e - c`。真实经典网格解版本还要求可容许最大化控制或可容许的统一趋零残差族，以得到网格解等于网格价值。全文没有从 Borel selector 单独推出闭环可容许性。

对估计 Hamiltonian 的经典 PDE 版本，沿同一函数的 jet，所有连续动作的残差上界为 `L_H delta + eta`，被选网格动作的残差下界为 `-(eta+epsilon)`。分别构造上、下障碍，比较使用真实 driver；不要求估计 Hamiltonian 单调，也不预设连续动作价值有经典解。相减给真实可容许策略损失 `L_H delta + 2 eta + epsilon` 乘以声明的折现积分。非负损失不能改写为近似 PDE 输出本身的单边误差。

simplex 计数与 floor 覆盖、两个 eta 的来源、MSE 不控制 sup 的例子、负 tanh 平方的非凹及 KKT 局部最小反例均与条件相符。动作网格与固定随机策略 CE 的差别、共享参数 actor 表达约束、硬预算可行集覆盖问题均保留。

本审阅不声明一般经典解存在、一般 DPP/粘性解收敛、训练误差已满足全域 eta、实际网络全局最优或正收益。没有模型、目标、encoder、native、START 或远端写入；原稿保持冻结。
