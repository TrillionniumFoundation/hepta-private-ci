# Encoder 状态充分性：条件定理交付

本包包含完整数学推导、自核和一个可拒绝的接口规格，状态为 SOURCE_ONLY。没有执行新模型、求解器、优化器或 H/HIA，也没有改动已冻结的 32 次前向源与请求。

核心结论：对共同净 payoff 盒 [-M,0]、d>0、beta>=0、beta*M<=sqrt(d)，Phi=E−beta*(sqrt(d+Var)−sqrt(d)) 在同一耦合下为 L∞ 1-Lipschitz；半 L1 TV 的 law 扰动常数为 K=M+beta*M²/(2sqrt(d))。在完整动作/联合费用 kernel/策略取得前件下，精确 encoder 给最优值等价和可执行最优 lift。近似时 E_t=L_t*(E_next+c_t+K*tau_t)，STOP 另取 max；lifted 抽象近最优策略损失至多2E_t+epsilon_opt_t。

正文明确时钟、版本、预算、随机费用相关性、belief、共享参数策略类和 HIA 前后单位的边界，并给出完整 encoder 别名和 action-mask 反例。该结论不宣称当前神经 embedding 已满足前件，也不把递归目标冒充总体终值 NDU。

## 文件

- `THEORY_ZH.md`：完整定理、证明、反例与状态/HIA 接口。
- `SELF_CHECK_ZH.md`：逐式纸面自核、边界检查和 native 同伴纸面核对的准确范围。
- `INTERFACE_SPEC.json`：所需输入、拒绝条件和 UNKNOWN 语义；没有伪造实际校准输入。
- `INPUT_SOURCE_IDENTITIES.json`：两份已读本轮源文的完整身份。
- `sources/`：两份源文原字。本文逐项区分它们的风险归一化。

包内 `members` 每项保留 UTF-8 全文、字节数和 SHA256。Git blob 仅作不可变对象保存，不移动任何普通 ref。Library ZIP 供持久化与恢复；字节核对不是模型或数学候选运行。
