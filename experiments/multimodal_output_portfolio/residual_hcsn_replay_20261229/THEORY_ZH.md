# 冻结连续控制器到真实 HCSN flow 的接线验证

本阶段只消费 residual_controller_20261229 的固定训练/评估产物，不训练、不改输出目标或成本，也不重新优化策略。四个 seed 的 raw/refined、36 个持出 context 与明确已知的回归 context 全部保留，包括残差门未通过的策略。数据选择规则先固定，具体文件 SHA 在 transport 输入清单中冻结。

每个策略 q=(x,y₁,…,y₄) 都展开成四个目标分支。每条分支的四个真实 HCSN 坐标先接受服务 Bx，再从第一步的实际状态接受新增服务 By_j。调用 source commit 1466940fc26191200410096cf40a2a9f9c02e963 的 affine_coefficients 和 renewal_scan；严格使用 dt_min=.05 service、dt_max=.8 service、初态 boundary=.25、ready=4/9。实际执行没有以闭式 g_B 代替该流。

归一化分母是同一实际流在总服务 B 后的 boundary 增量，并在策略执行前固定。截止输出取第一步实际状态；继续输出取第二步实际状态。四分支复制早期动作只是在计算中展开可能的未来目标，early 不使用未揭示 J。

从真实输出组成四个截止 G_j 与四个继续终值 G_j。先独立求四个未知 late U_j，再按实际事件概率/协方差投影得到七维 Z，最后求未知 root U。对照闭式流路径的全部 U/Z、终值和策略梯度。没有把对照 U/Z 喂给真实流路径的求根器。原有有限网格最优数值仅是此前离线评分，本入口不调用动作枚举。

## 预声明的实际 flow 导数核验

只在 seed 291201 的已知回归 context，分别取 raw/refined 两个冻结策略。令真实数值根为 U₀、U_j，h₀=H′(U₀)、h_j=H′(U_j)，根后继导数为 w_e。它们从实际输出和重新求得的 U/Z 计算。把这些数值作为固定一阶链式权重，构造 Torch 标量

\[
S(q)=\sum_jw_{1j}G_j^{\rm actual}(x)
+\sum_j\frac{w_{0j}}{h_j}
 [G_j^{\rm actual}(x+y_j)-d|y_j|_1]
-\frac d{h_0}|x|_1.
\]

在当前 q 处有 ∇S(q)=∇F_actual(q)；固定权重只用于一阶微分，不代表 S 在邻域中等于完整 NDU。Torch autograd 穿过实际系数、两阶段 scan、归一化与平方终值，解析闭式流梯度只作为独立对照。

另固定四个可行端点 v：完全闲置；全部早期服务坐标 0；等待后各分支服务自己的目标；早期四坐标各 .1、晚期把 .6 服务给循环 off-target 坐标。方向 d_v=v−q 指向 P 内，q+εd_v 和 q+2εd_v 均可行。预声明 ε=2e−5，对完整真实 NDU 重算值/根/Z，检查

\[
\nabla F_{\rm actual}(q)^Td_v
\approx\frac{-3F_{\rm actual}(q)+4F_{\rm actual}(q+\epsilon d_v)
-F_{\rm actual}(q+2\epsilon d_v)}{2\epsilon}.
\]

这避免在边界策略上用不可行的负向扰动。八个方向全部记录，不按数值误差挑选方向。本阶段只报告 F64 接线验证记录及原策略残差上界，没有统一舍入误差保证；它不证明自然多模态 encoder/decoder 或完整高维 NDU 已闭合。
