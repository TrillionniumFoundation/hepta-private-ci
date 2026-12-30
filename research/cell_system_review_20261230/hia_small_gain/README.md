# HIA Q24 小增益条件检查核

本目录将 [状态—可塑性推导](../COUPLED_PLASTICITY_DERIVATION.md) 的代数条件实现为一个有明确输入域的 HIA 原语。它接收已经确定的非负增益上界，不承担从 checkpoint 或任务轨迹估计增益的职责。

## 数学与整数合同

设实数比较矩阵为 `[[q, alpha], [beta, p]]`，四个量使用同一个预先固定的状态/参数范数和同一更新顺序。对 `0 <= q,p < 1`、`alpha,beta >= 0`，严格稳定条件是

\[
(1-q)(1-p)>\alpha\beta.
\]

本核取 `S=2^24`，参数次序为 `(q_raw, p_raw, alpha_raw, beta_raw)`，ABI 均为无符号 64 位整数。合法域是 `q_raw,p_raw < S`、`alpha_raw,beta_raw <= 2^32-1`。返回值：

| 返回码 | 精确含义 |
|---|---|
| 1 | `(S-q_raw)*(S-p_raw) > alpha_raw*beta_raw` |
| 0 | 输入合法，但上述严格不等式不成立，包括等号 |
| 2 | 输入超出本核声明的增益域 |

合法域中，左乘积至多 `2^48`，右乘积至多 `(2^32-1)^2 < 2^64`，因此显式 wrapping 运算与数学整数运算完全一致。域外的中间运算可按 u64 wrapping 计算，最后的合法域 `select` 总是返回 2；整个函数没有 trap、内存或宿主效果。它是一个函数、一个块、19 个显式 Core 操作。

若真实有效增益非负，可先分别向上取整：`q_raw=ceil(S*q)`，其余同理，并检查得到的 raw 值在域内。设量化后的增益为带横线的量，则 `q <= q_bar`、`p <= p_bar`、`alpha <= alpha_bar`、`beta <= beta_bar`。在合法域有

\[
(1-q)(1-p)-\alpha\beta
\ge (1-\bar q)(1-\bar p)-\bar\alpha\bar\beta.
\]

所以向上量化后的正 margin 是真实比较条件的充分条件。舍入到最近值、只提供平均 Jacobian、不同范数/单位或遗漏反馈边，均不满足这个推论的前提。返回 0 或 2 也不表示真实非线性系统必然不稳定。

## 可复现输入

`prepare.py` 生成完整 Core、448 个冻结案例、目标与成本策略。前 400 项是原有有理比较网格的四个增益坐标；额外项目覆盖一 tick 正/零/负 margin、大于有符号 63 位范围的乘积、u64 极值、域边界及固定种子的合法扰动。Python 参考直接使用任意精度整数不等式，不调用 HIA 解释器或重用 wrapping 中间值。

冻结案例包含 271 个返回 1、168 个返回 0、9 个返回 2。`PREPARATION.json` 中的 `native_calls=0` 是准备阶段事实，不是后续运行总数。大于 `2^53` 的参数作为原 UTF-8 JSON 文本保留，未经 JavaScript number 重编码；服务材料 SHA-256 与本地字节相同。

本次使用真实 `h` 的 HIA 服务发现、不可变材料、Core 准入、直接机器码生成及独立 native refinement 路径；准确 profile、源和构建身份保存在同目录。编译、验证、运行和采用是不同步骤，最终状态以各原始回执和 RESULT 为准。上下文成本策略明确外部模型/发现成本尚未完整量测，不推导加速或净成本优势。

本核没有安装为默认学习准入规则，也不证明真实 HCSN 的完整四个增益已取得。真实 renewal 与稠密堆栈的可证明贡献和待量测项见 [HCSN_FLOW_GAIN_DERIVATION.md](../HCSN_FLOW_GAIN_DERIVATION.md)。

## 实际资格和回放

真实服务的 Core 准入、编码检查与独立 `lowering_refinement` 均已完成。原始 Core、规范 Core、object、shared ELF、上下文和不可变证明回执分别保留；shared ELF 为 13,736 字节，SHA-256 为 `7c9bf66e0c061124534d6a618d0b2798f45c4522fb00dac108da1cfdf7913463`。独立检查覆盖该一函数、无符号标量、无环 profile 的所有输入模型语义；ABI/加载器/验证器/硬件模型假设保持原样。

[成功运行](native_execution_run_02/RESULT.json) 实际执行 **448 次** guard 调用，448/448 匹配，三种返回码分别为 168/271/9。完整逐例 intent/return 日志保留 896 条记录。首次运行因 Python 未导出 `fcntl` 常量在加载 ELF 前失败，实际调用 0 次；按本机 Linux UAPI 补齐同义常量后，在新目录运行并成功，旧记录保留。完整范围、源/回执绑定、资源约束与复现方法见 [NATIVE_EXECUTION_REVIEW.md](NATIVE_EXECUTION_REVIEW.md)。

一次父程序总墙钟 2.610181698 秒包含材料核对、子进程和持久记录；它不是性能基准，也未包含整个编译/证明/发现成本。该调用数不与已有 53,760 次有限图状态核调用混成同一种试验。

本判据适合已定义、可证明共同增益的更新 profile。HOLD 参数路径的 p=1 不满足严格双变量收缩前提，这并不否定有意保持参数的合法性。长期记忆、保持不变域或其他稳定性目标可有不同分析；不能把此充分条件盲目安装成所有学习/保持分支的统一准入要求。
