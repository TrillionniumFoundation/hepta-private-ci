# 正核 NDU：有限时域误差传播与实际九案验证

本模块将单步正 Gaussian 漂移算子接到有限时域控制问题。核心结果是：同一近似动作表上的选择误差可以直接控制；初始 critic 的未使用标量残差可以消去，未来残差和真实算子误差必须保留。原理论及源码交接的 source-only 记录不改写；新实际运行独立保存在 `qualification_v1`。

## 数学接口

固定生成器、完整状态/动作域、转移 law、费用位置、终端效用和时域。每个继续动作须具有正核灵敏度包络

\[
|T_a(v)-T_a(w)|\le D_a|v-w|,\qquad
D_ae=\lambda_a\max_{K\in\mathcal K_a}Ke,\quad0\le\lambda_a\le1.
\]

Stop 不依赖未来，故其 D 为零。对同一近似表、实际选择和 critic，令

\[
d=|U-\max_a\widehat Q_a|,\quad
\xi=\max_a\widehat Q_a-\widehat Q_\pi,\quad
|T_a(U_{t+1})-\widehat Q_a|\le\epsilon_a.
\]

从终端误差向后定义

\[
E_t^*=d_t+\max_a(\epsilon_{t,a}+D_{t,a}E_{t+1}^*),
\]
\[
E_t^\pi=d_t+\xi_t+\epsilon_{t,\pi}+D_{t,\pi}E_{t+1}^\pi.
\]

直接策略界是

\[
0\le V_t^*-V_t^\pi\le E_t^*+E_t^\pi-2d_t.
\]

无剩余决策时，真实策略损失为零。若使用逐层统一界，令 `Lambda(0,t)` 为 t 之前灵敏度的乘积；对 N>=1，统一直接界等于终端项 `2 Lambda(0,N) e_N`，加 `xi_0+2 epsilon_0`，再加各未来层的 `Lambda(0,t)(2 r_t+xi_t+2 epsilon_t)`。它只消去初始 `2 r_0`。完整证明见 `FINITE_POLICY_BOUND_ZH.md`；动作间隔的严格比较须按 `NOTATION_ADDENDUM_ZH.md` 排除动作与自身比较。

完整状态覆盖和真实误差上界是外部前提。训练 MSE、某条记录的低残差或压缩特征本身不能认证这些前提。可执行接口使用明确有限状态层、完整概率核和 Fraction，不推断实际模型的未知误差。

## 费用位置

对 `F_h(y)=y+h(rho*y+kappa*y^3)`，非负 rho、kappa 给出反解灵敏度 `lambda=1/(1+h*rho)`。积分、running payoff、控制求解和真实求根残差若都是 pre-root score 层误差，则

\[
\epsilon=\lambda(\epsilon_{\rm integral}+\epsilon_{\rm payoff}
+\epsilon_{\rm game}+\epsilon_{\rm root})+\epsilon_{\rm postfee}.
\]

当前后置费用误差的系数为 1；祖先层传播可以再受到祖先算子收缩。`INTERFACE_AND_FEES_ZH.md` 给出了将后置费用移进反解时的精确差异。已经经过反解的 value 层误差也不能再乘一次本层 lambda。

## 首次实际运行

原 9,020 B `error_bounds.py` 及 5,007 B 外层运行器逐字继承。固定协议唯一运行 child exit 0，wall 约 0.172 秒，峰值 RSS 14,464 KiB；源码、协议和 manifest 前后相同，stdout 66 B、stderr 0 B。完整 ZIP 为 89 个成员、67,690 B，SHA256 `f3607d0f2d884cff5c769a90b6de417724294eaaec427b93050f76727164226f`；返回目录为 78 个文件。

九案共有 22 次命名 API 尝试：16 次正常返回、6 次指定拒绝，另有 75 个内部断言。这些计数不代表 75 次独立实验。

| 案例 | 实际验证的性质 |
|---|---|
| Q01 | 无决策时 direct regret 为零，终端 value error 仍保留 |
| Q02 | pre-root 总误差 1/5、lambda 1/2、后置误差 3/100，总计 13/100 |
| Q03 | 同表平局选择次优 Stop，实际损失与直接界同为 1/5=2epsilon |
| Q04 | 固定两层世界的全部 27 个确定 Markov 策略及逐状态误差 |
| Q05 | 初始 critic 加 100；直接界不变，symmetric 界增加 200 |
| Q06 | 未来 residual 由 1/10 到 3/10，直接界相应变化 |
| Q07 | Stop 不传播终端误差 1000；1/50 是松界，单动作真实损失为零 |
| Q08 | 六个类型、概率质量、支持维数及灵敏度约束的指定拒绝 |
| Q09 | Fraction 精确投影；tuple/list 类型恢复必须使用外部布局 |

Q04 的真最优值为 `689/2000=0.3445`，所选 Stop 值为 `3/10`，真实损失为 `89/2000=0.0445`。逐点直接界为 `337/3200`，统一直接界为 `1821/8000`。独立参考枚举仅执行一次；枚举与 Bellman 共享参考动作公式，该公式另经独立手工核对。

全部逐次输入、完整返回和指定异常先保存再判断。首次结果、两流、源前后身份和完整归档均保留。实际独立回读另核 89 原成员、78 返回、65 个完整类型图、22 次调用及原有 27 条策略记录；没有重新枚举或执行候选。其 847 个只读检查与原科学运行的九案/75 个内部断言分别记录。

## 与全模态项目的接线

本结果给 encoder 初值到多步输出组合控制提供了一个明确误差预算接口。状态闭包、真实 decoder 质量、成本标定和未见数据上的 critic 误差仍须独立建立；任意共享神经网络的非凸训练不因此获得全局最优保证。

当前 B2 使用动作 CE 与后置 critic fee。已执行的接口是确定动作的有限 outer-max 控制。应用于 B2 必须单独处理固定实际策略的动作 CE、选择 gap、支持集和费用，不能直接更换目标。Gaussian entropic 风险代理与动作 CE 位于不同位置，须分别计入误差与目标定义。
