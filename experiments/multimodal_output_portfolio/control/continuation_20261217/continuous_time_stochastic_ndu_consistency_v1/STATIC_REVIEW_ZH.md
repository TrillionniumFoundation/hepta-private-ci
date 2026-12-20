# 静态审阅记录与未闭合条件

本记录是作者在冻结前的静态数学核对，不是执行日志、独立全文审阅或 ROOT 验收。源码/案例/模型/求解器/R 均未运行，未 AST/compile/import 候选，未发 H 作业或更新 Git ref。后续假设反例实验应另建固定执行身份。

## 已在文内逐式核对

1. CE 的方向导数同时含均值和方差的中心化项；共同全支持宽度 \(2\alpha D\le1\) 保证非负权重、常数保持及 sup 范数非扩张。不是仅对扩散窄支集核门。
2. inverse 的全局唯一性来自 \(F'_h\ge1+h\beta\)；值域保持另外需要奖励/偏好不变域不等式。两件事未混同。
3. 无事件 covariance 与包含 jumps 的总 covariance 严格区分；首次/二阶 moment 的 O(h²) 精度不等于第三阶尾部条件。
4. \(p=3/2\) 的 mixed time-space remainder 使用 \(h\,E|\xi|=O(h^{3/2})\)；\(p=2\) 另用有符号三阶 cancellation、四阶绝对矩及更强时空导数。
5. mixture 均值、二阶矩、平方均值逐项相减，保留 \(E(J-v)^2=Var(J)+(EJ-v)^2\)。jump 的两项均为一阶风险，非 O(h²) 可忽略量。
6. inverse remainder 使用均值定理与合法域上有界 f'，给出显式可相加的误差常数，不引用数值 inverse。
7. 概率误差、h 依赖 mark 矩误差、hazard positivity 与控制上的统一性均列明；不在证明内把 λ 或 Ξ 放到无界菜单。
8. 有限 hazard STOP 与立即停止障碍区分；reset 保留 continuation；不把任意 reset 写为外生终值。
9. α 固定、乘 h、除 h 分别产生有限风险、风险消失、一般发散；后者还可能破坏合法单调域。
10. 固定 Ξ 的共同 Brownian 噪声给完整 cross covariance；有 jump 信息时承诺须包括补偿 jump，且离散精确鞅约束不能由一阶 drift 近似代替。
11. 固定共享 θ 的评价与允许拼接的 runtime 控制优化分开；encoder/transition/payoff 依赖都需要在同一参数链内。
12. 条件光滑解误差界仅在统一 residual、稳定域、相同终端/边界下成立；一般 viscosity 比较、资源/质量边界、feasible recovery 仍未证明。

## 同伴意见的准确范围

torch_finalize_v3 以消息对以下局部论点作静态数学核对：偏斜 {-1,2} 创新的 \(2h^{3/2}\) 反例；达到 O(h²) 的 signed 三阶/四阶充分条件；随机 jump 完整平方差与 conditional no-event covariance；h 依赖 marks 的矩精度。没有执行，也未声明通读本最终主文或本附录。本记录不把这条意见升级为完整独立审阅。

## 原证明和实测结果不变

continuous_time_ndu_scaling_v2 的20个确定性 case、4092步及原 ROOT_NORMAL 保持原义；本稿不产生新的 lower/upper、原32 κ/24 guard 的放松或 F32/Torch 部署证明。ROOT 已发布的研究提交身份仅用于出处，未改其任何文件。

真正连续时间训练/推理仍需实际 encoder 充分状态证据、合适时间核、mark/预算/承诺合同、统一数值精度、正确边界和可比较解类。对共享网络的外层非凸训练，本稿仅提供评价与局部梯度公式，不提供全局求解保证。
