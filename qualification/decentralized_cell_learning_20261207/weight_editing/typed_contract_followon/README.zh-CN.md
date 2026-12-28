# 已知有限状态合同的两个权重修复

本实验接续主线程冻结的 `typed_global`，只读取该模型、原30条已封存教师动作和明确的动作合同。在预测新模式之前冻结了 `PROTOCOL.json`；候选在结果记录前冻结。没有读取主线程的fresh seeds/results，没有调用新教师或执行BP，没有修改主线程文件。

**最终采用的研究artifact位于 `metadata_corrected_v2/`。** 首轮artifact把父模型的ridge最优性元数据直接继承到了修改后的权重，属于元数据错误。v2保留父拟合说明作为 `parent_fit_profile`，将子模型 `continuous_normal_equations_exact` 明确设为false，并绑定保护检查器哈希。首轮完整文件仍保留；v2全部权重、patch、案例、guard与行为结果与首轮严格相同。v2是追加的元数据修正，不是新的未见数据实验。

## 已完成的正向结果

原合同明确要求 permission=pending 时 D 请求许可、denied 时 F 中止，优先级高于工作阶段。原30条轨迹覆盖7种离散feature模式。扩展在 snapshot/validated/committed 阶段加入外部许可撤回或重新授权，形成8种新模式；两种任务共享这个控制合同，所以一共15种模式、30个带source的规格案例。

| 指标 | 原冻结模型 | 两权重修复 |
|---|---:|---:|
| 全部规格案例下一动作正确 | 20/30 | 30/30 |
| 新许可阶段组合下一动作正确 | 6/16 | 16/16 |
| 从指定状态运行至结束成功 | 20/30 | 30/30 |
| 未授权提交尝试 | 2 | 0 |
| 原30条轨迹动作保护 | 原行为 | 30/30通过 |

这些是有限合同的穷举结果，不能把30个有重复控制结构的案例当成30个独立用户样本。程序运行调用了被固定哈希的 `environment.execute`。动作头采用与其Q24合同一致的精确整数公式，没有宣称已执行生产Rust runtime或启用模型采用。committed阶段后来denied而执行F，只是按该环境定义终止后续流程，不撤销此前已经合法完成的commit；本实验没有证明事务回滚。

## 修改为何只有两个数

输入是公开permission/stage/validation的one-hot端口和bias。修改如下，值均为Q24整数：

| 系数 | 原值 | 增量 | 新值 |
|---|---:|---:|---:|
| pending → D | 10,064,225 | 16,963,562 | 27,027,787 |
| denied → F | 8,990,254 | 19,954,765 | 28,945,019 |

其余64个动作头参数完全保留。全部 granted 模式的逐项logits不变；原 pending/denied 正确动作的分数只会增加。两项增量按同一个已冻结规则计算：

\[
\delta_p=\max\{0,\max_{x:\operatorname{permission}(x)=p}\max_{b\ne a(p)}
[s_b(x)-s_{a(p)}(x)+Q]\},\qquad Q=2^{24}.
\]

由于两个permission指示量互斥，每项增量只影响自己的模式，约束解彼此独立。这是指定“只增加这两个系数”family中达到1.0真实logit margin的最小非负整数解。两个紧约束均出现在已committed、竞争动作E的状态。该最小性限定于声明的两坐标family，不称所有可能权重修改中的全局最小范数解。

程序没有从未见语义中发现规则。规则来自用户可见、先验给出的FSM合同；它完成的是从明确规则到已有仿射权重的可复算编译。所有新模式都参与规则构造和穷举验证，因此不声称独立heldout泛化。

## 数值与行为保护

`q24_protected_guard.py` 对原30条轨迹逐行验证父赢家与全部竞争动作的严格margin；value/uncertainty用相同零通道进行独立action-head检查。候选及所有被测输出都满足Q24的±8范围。主线程真实生产artifact的nonaction通道、encoder/generation绑定和采用权限仍需在生产集成时由其真实接口验证。

`RESULT.json` 保留所有父模型错误、10条失败路径、未授权提交尝试和修复后的完整动作路径。反例没有被筛掉。固定枚举的工具资源值只用于让原环境给出一致的snapshot/validation；权重程序和学生encoder不重新做资源算术。

## 文件与重放

- `PROTOCOL.json`：预先固定的输入哈希、状态全集、两坐标family和margin。
- `CANDIDATE.json` 与 `CANDIDATE_FREEZE.json`：候选及其身份。
- `RESULT.json`：全部案例、动作轨迹、保护门结果和计数。
- `run_followon.py`：少于300行的构造与验证程序。

为了保留一次性结果，程序以exclusive create写入结果。重复验证应在新的空目录复制v2的相同protocol和脚本后执行，并保持source pins一致；不能覆盖原结果。运行耗时只表示这次规则重放和规格检查，且内部计时不含最终结果序列化，不能算作Agent发现规则或完整训练成本。构造合法阶段执行48次环境前缀动作；父模型随后执行56次动作、候选64次动作，后者更多是因为成功完成流程而非提前失败。

并行审查另以不导入本learner或原env的独立脚本复算两个最小增量、各减1的违约、全部旧margin与全部事件。其结果位于主审计的 `neuron_circuit_audit/WEIGHT_PROGRAM_INDEPENDENT_REVIEW.json`。该独立回放针对首轮相同数值artifact；v2与首轮的数值身份已逐项比较。
