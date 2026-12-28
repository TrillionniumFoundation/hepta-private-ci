# 全局 NDU 训练敏感性与有限梯度参考

## 已接合的理论

同一共享参数的完整策略目标 J(theta, pi_theta)，需要同时保留策略、生成规律、
服务指数和原停止成本的导数。global_shared_parameter_gradient_v1 给出完整
反向 B+LD、非归一前向信用、路径 score 和可预测 baseline 恒等式，以及
current-policy critic 数值误差如何传到梯度误差的显式界。独立全文审阅后，
仅补充控制币揭示之前的价值时点和末端虚拟 stop；20 个显示公式原字不变。

optimal_output_envelope_v1 处理另一个目标：固定共同 generator 参数后，内层
允许全部合法历史策略时的最优值。它给出有限 Bellman 的 Hadamard 方向导数、
固定紧 QP 的 envelope、移动约束的条件化乘子项、强凹情形的梯度误差界。
该最优值与受限共享 actor 族的目标必须区分。

平坦最优面上的稳定选中动作可能具有零分支导数，而最优值仍有非零方向导数。
因此精确动作求解不能独自保证训练梯度正确。唯一动作间隔、活跃分支共同梯度、
QP complete 成功和完整策略类的条件拼接前件均写入最终稿。

原稿、独立同行报告与 Root 接合记录完整保留。此处理论针对声明的有限模型和
显式紧性/光滑性条件；自然生成规律的导数、真实 encoder、物理等待和终值
评价器仍需各自实现并核对。

## 梯度参考 v2 的原实际失败

shared_gradient_reference_v2 保存独立双数、解析反向梯度、非归一前向信用、
完整路径评分以及可预测 stop-gradient baseline 的固定无参参考。

该唯一入口实际失败，首错为 bounded work exceeded: gcd。
它在原 4,000,000 GCD 步上限后拒绝第 4,000,001 次尝试；
已完整完成 26/27 个配置和 444/486 条原路径。
六个固定错误版本均已与完整梯度区分，但这不使全协议变为通过。

外层耗时 2,892 ms，计量为 rational 82,573、integer 4,586,440、
GCD attempts 4,000,001、最大观察位宽 1,739、已执行 assertions 3,209。
models=27 与 nodes=216 包括已进入但尚未完成的最后配置，
不能把它们报告成完成 27 个模型。完整失败快照和原异常位于 ACTUAL_FAILED.json。

后继计划保持同一模型、配置、负控和全部预算，只消除已经约分的有理数运算中
重复完整 GCD；其源码和实际状态分别留存。v2 入口不重放，原失败不覆盖。

## 文件与出处

两份 PROOF_ZH.md 是 Root 接纳文字；ORIGINAL_ZH.md 和 PEER_REVIEW_ZH.md
是对应历史原件。ROOT_REVIEW.json 绑定原 blob、最终字节和适用范围。
有限参考的 frozen/ 是该次入口的固定源码、合同、请求和独立源码审阅；
源码中的 source-only 记录执行前历史状态，实际状态以 ACTUAL_FAILED.json 为准。

Merton 1971 原刊论文与 Danskin 1966 出版社书目/摘要的读取范围在
optimal_output_envelope_v1/PROOF_ZH.md 明确标注；本文全部有限证明自包含。
