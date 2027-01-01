# Inverse-force v2 独立静态审阅

审阅日期：2026-12-21，America/New_York。范围为 `tools/hcsn/inverse_force_20261221/` 的冻结 v2 协议、目标构造、原生 collocation、参数补丁、reverse 基线及 owner。完整源码身份见 [INVERSE_FORCE_STATIC_REVIEW.json](INVERSE_FORCE_STATIC_REVIEW.json)。

**结论：在列明的源码、输入和协议范围内，静态审阅未发现执行 blocker。** 此结论没有运行模型、solver 或 owner，没有编译 Rust，也不替代实际运行的正确性、质量、速度或采用资格。Python 仅作 AST 读取和源码身份核对。root 在审阅期间执行的 Rust 格式化不属于本审阅的实验。

## 版本修订的原因

原 v1 用正类 margin deficit 构造中心化目标。正定岭投影不能保证这个方向与 CE 下降方向一致；一个秩一固定头即可构造 CE 方向导数为正的解析反例。因此在 inverse-force 及其 32 参数 reverse 基线执行之前，v2 将目标改为 `r=e_y-softmax(logits)`。历史记录与 v1 完整协议、原 solver 均保存在 `PROTOCOL_HISTORY.md` 和 `preexec_v1/`，两份旧文件的 SHA-256 与保存时一致。

这次修订依据解析反例，没有使用 inverse-force 或该基线的任务结果选择新目标。其他数据、参数支持、正则、cap、四个 scale、轨迹模板、验收阈值与基线预算保持固定。本审阅未引用任何 inverse-force 或该基线的运行输出。

v2 的固定头目标是 `d=(WW^T+I)^(-1)Wr`，再以一个非负系数缩放整个向量。`W=raw[76:156].reshape(8,10)` 的方向正确，现有 logits 已含冻结偏置。Softmax 使用减最大值的计算方式，残差再中心化仅处理浮点误差。

`diag(p)-pp^T <= I/2` 给出固定头 Hessian 界。对总步长 `alpha=cap_factor*scale`，代码与推导均使用有限步上界 `-alpha*((1-alpha/4)*d^T WW^T d+||d||^2)`。对实际计算误差 `e=(WW^T+I)d-Wr`，修正项是 **`+alpha*e^T*d`**；实现相对未中心化的 computed CE error 计算 e，因此也包含中心化的舍入影响。四个已注册 scale 的实际固定头 CE 与界均被记录，不用于改变 scale 清单。

这是输出层的解析 CE 梯度步骤。body 没有 BP、JVP 或 VJP 调用，不能将全流程称为零导数算法。固定头目标下降也不意味着回归后的自主 body 下降；它仍须通过真正的自由运行验收。浮点 diagnostics 不是区间算术证书。

## 协议与实现逐项对应

| 审阅项 | 核对结果 |
|---|---|
| 数据与选择范围 | 使用恢复的 5,999 fit 中固定 256 样本，索引 `(37*p+17)%1000`；1495 development 只在每个算法选定最终模型后评估一次。代码读取 development 文件以核对身份，不用它选择参数。官方 test 无读取路径。 |
| 可变支持 | 原始坐标 `24..28`、`36..44`、`48..68` 共 32 个，即四个上层 bias、八个 raw gains、四个 self links、十六个 lower-to-upper links。其余 134 个固定，包括所有初始边界和 90 个 head 参数。 |
| 补丁与冻结核验 | 每次 patch 对输入模型检查其他 134 坐标逐位不变；最终 owner 再对最初 raw 模型核对冻结坐标。正 gain 通过稳定 inverse-softplus 回写，没有事后截断拟合值。 |
| 目标尺度 | infinity cap 对整个 8 维向量作统一缩放。四个 scale 作用于目标轨迹，没有额外的参数插值步骤。 |
| 轨迹插值 | 80 个 post-step 样本与原 head 一致；phi 均值为 1、末值为 0，psi 均值为 0、末值为 1，初始扰动为 0。因此强制轨迹分别实现均值和终点目标。 |
| 逆动力学 | 从 desired-next boundary 与 current-forced boundary 反解速度和 sigmoid drive。边界区间、速度与严格 sigmoid 可逆条件均检查；不可行整候选拒绝，不裁剪。 |
| 状态与观测 | 设计行读取当前 forced pre-step law 的 Call/Risk。沿原 `law_step` 推进，保留相对漂移、FIFO、新边界坐标下 reset 与 escape。lower 单元没有来自 upper 的反馈，复用原 lower 速度并核对其完整状态。 |
| 回归坐标 | 列 RMS 为正、下界 1e-8，intercept 固定 1；`beta=s*c`，`beta_anchor=s*c_raw`，原 raw anchor 跨轮不变。目标是标准化系数度量中的 ridge。 |
| 正 gain 约束 | 约束 `beta_6>=s_6*1e-8`、`beta_7>=s_7*1e-8`，枚举四个 active sets。自由坐标驻点残差、原始可行性与 active 梯度非负的 KKT 符号正确。按相同二次目标选择，未把无约束解裁剪成伪约束解。 |
| 自由运行验收 | 每个可行且有有效回归解的候选重新调用原模型，固定 fit CE 必须下降超过 1e-10，correct 不得减少。各轮选择通过项中 CE 最低者，完全相同的 CE 按固定 scale 次序决胜；最多三轮。 |
| 最终 development | inverse 路线只有一处最终 evaluate；reverse 路线同样最终一次。没有候选级 development 评估。无候选接受时仍可评估最终 raw 模型，不能误报为训练成功。 |

## 失败路径与全部成本

初版 owner 在 stdout JSON 解析之前没有完整保存结构化调用，solver 数值异常也可能没有候选回执。这两个问题已在最终 v2 静态复核中闭合：

- Worker 启动前保存 started 条目；子进程返回后先保存 return code、墙钟、stdout 和 stderr，再作 JSON、类型与 counter 校验。常规异常路径通过 finally 保存调用 JSON 和 JSONL。
- collocation 的已声明不可行情况保留首个失败位置及部分工作计数。无 KKT 解、ValueError、LinAlgError 或 ArithmeticError 的回归失败按拒绝候选处理，保留 solver 时间并继续固定的下一 scale。
- 意外执行失败可以停止整个实验；此时活动候选落为 incomplete，owner 保存 `INCOMPLETE.json`、已知 counter 小计和 `unknown_worker_calls`。未返回完整 counter 的工作明确为未知，不能当作零成本或成功完成。
- 正常路径记录 retained/omitted forward examples、forced steps、forced law attempts 和 forced phase calls。不同单位不能直接相加冒充相同操作数；同一缓存结果在多份 round 文档出现也不能重复计费。
- `RESULTS.json` 的内部时间止于 summary 写入前；后续 `TIMING.json` 包含结果写入，并明确排除自身写入、最后 stdout 和 Python timer 前的启动。端到端比较还需要外层完整 process wall 与单列的编译、传输、编排时间。没有把局部 solver 时间称作完整训练时间。

这些是源代码路径的审阅，未对异常场景作动态注入。外部终止、失联或无法写出回执仍应按实际 executor 状态处理，不能由源码设计推断某个未知任务已经结束。

## reverse 对照的解释范围

基线使用同 raw checkpoint、同 fit panel、同 32 原始坐标和冻结 head，24 次每次 32 样本的 SGD，学习率 .01；没有裁剪、动量、候选选择或 weight decay。它复用完整 VJP，然后选取 32 个坐标，因此还计算了被丢弃的冻结参数和输入梯度。实际计时应保留这项成本，但不能称为最优 upper-only reverse 实现的下界。

该基线的参数度量是 raw 坐标，inverse 回归使用标准化 effective 系数；二者查询预算和选择成本不同。静态一致性不能证明等质量、等时间或同优化几何的优势。预期的 768 次 retained forward/VJP、2007 次评估 forward 只是代码预算，最终必须以真实回执验证。

固定原始模型、恢复输入以及旧分支已有手工 adjoint 的来源见本目录分支审计。这个实验定位于当前有限网格模型的局部 body 编辑，不构成从零训练、全模态大模型、生产启用或一般权重编辑替代 BP 的结论。
