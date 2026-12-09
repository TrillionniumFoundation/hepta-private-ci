# 真实 Hepta 新吸收 profile 的实施清单

本清单只读已保留的 numerical-v5 源，未修改、导入或执行神经代码。`SOURCE_SITE_INVENTORY.json` 绑定8个源文件hash和110个语法上的raise站点。这个数量包含结构、输入、身份、数值、梯度辅助和测量错误，**不是110个已批准的数值失败站点**。future adapter须对每个实际进入生成路径的分枝逐项决定；不能按异常类或错误字符串把整批异常转成 \(\bot\)。

## 1. 已定位的执行模式阻断

`sampled_hepta_core_v3.SampledHeptaCore._layer_step` 用 `torch.is_grad_enabled()` 选择两个分枝：

- grad开启时进入 `sampled_hepta_torch_logmass_v5.sample_interval`，在forward阶段计算H score和survivor transport，并执行这些辅助计算的数值域守卫。
- no_grad时进入 `sampled_hepta_inference_v3.sample_interval_forward`，直接保留(H,V)，不执行training transport守卫；其diagnostic probability饱和0/1允许被记录。

v5可能在endpoint和(H,V)已经可产生后，因direct-CDF survivor domain、near-barrier transport或score派生量拒绝。若新wrapper把这种拒绝作为 \(\bot\)，开启grad和no_grad就定义不同的吸收生成律。参数hash相同也不能弥合这个差异。

新generation contract必须选定并绑定**实际生成路径和全部拒绝谓词**。两种可审查的后续方案是：始终执行同一注册v5 forward及其数值接受域，或者另定义共同value sampler与共同拒绝域、把gradient辅助失效单列为训练测量失败。后一种是新的生成实现，必须有相应normal-path parity、数值域和目标身份；本清单不替它宣称已成立。部署随手加`no_grad`、资格时开启grad而不更新合同不可接受。

## 2. 应拆分的真实源码类别

| 原始站点类别 | 新profile可考虑的语义 | 必须保留的边界 |
|---|---|---|
| v5 `_terms` 的非有限首达运算、hit/survival超出声明计算域 | 在明确采用该v5接受域时，可登记为数值失败 | 合同同时绑定修订v5的complement分枝；不能更改概率后继续冒称同law |
| `_survivor_transport` 的conditional-CDF域、密度、派生梯度 | 要先决定它属于生成合同还是纯梯度辅助 | 是否转成失败会改变forward/no_grad接受域 |
| `_BridgeImplicit.forward` 的endpoint/bridge非有限、rare-log-complement失效、最终transport/score非有限 | 逐个精确site登记；不能只捕获整个forward的所有异常 | 后两类包含辅助梯度拒绝，非等同于无法产生(H,V) |
| near-barrier的profile域、非有限系数、稳定求积额度耗尽 | 若属于已选生成路径，可登记明确数值域或solver失败 | 配置类型、error limit、panel cap不合法属于合同错误，不是模型随机输出 |
| sampled core的`Nonfinite ordinary endpoint`和`Nonfinite sampled recurrent state` | 派生于合法输入/合法参数时可登记为数值输出失败 | ordinary是否在新profile内须明确；未注册模式不能借机纳入 |
| core `_validate` / v5 `sample_interval` 的混合shape/device/dtype/domain守卫 | 应拆成结构验证与纯数值谓词 | fractional mean-core checkpoint、错误RNG/innovation字段、U越界或grad innovation不能直接当成普通生成失败 |
| encoder返回的非有限派生state | 可在结构合法后增加显式数值输出检查 | public原始输入不合schema或本身非有限属于人口/输入合同问题；不能混入encoder失败率 |
| emission的decoder mean、text logits守卫 | 先验shape/device/dtype与派生finite/数值幅度条件分开 | 当前一个ValueError同时覆盖这些情况，按文本匹配不够 |
| quantize_sample的finite/range条件 | 仅在已冻结的正常transform程序产生越域时，考虑精确数值站点 | 不完整四模态、错误shape/标签语法是程序/身份问题；不能补齐dummy |
| write/read_observation与readback失败 | 测量中止，保留真实payload和失败I/O记录 | 不转成 \(\bot\)，不生成替代输出，不静默删去该样本 |
| native kernel/fullQ积分失败 | 测量中止 | 不允许由target或kernel求值结果改变已经生成的输出law |

混合守卫尤其重要。原 `kernel_control_variate_v4.registered_emission_particle` 的一个decoder条件同时检查张量类型、dtype/device、shape、非有限和绝对值32的域；text条件也同时检查结构与绝对值1e6。未来源码必须可审查地区分这些分枝，不能把所有同名ValueError一律视为合法模型失败。

## 3. 已知有限循环不等于全部primitive已证明有限

当前near-barrier修复的 `max_panels=256` 给求积bound循环最多7次：4、8、16、32、64、128、256。最终Simpson至多257个位置，hyperbolic series固定12项，参数坐标固定6个。每层near-survivor标量循环至多batch×width次，外层core层数由冻结config决定。这些源码计数可以用于未来注册algorithmic fuel。

还需审查所有tensor算子、随机数primitive、scalar math、广播/复制、codec canonicalization及可能的库内部循环。当前 `Fuel` 接口和上述Python循环上界未给出这些原生调用的全部终止证明，也不是GPU/CPU墙钟上界。内存不足、线程失败或平台中断仍是外部执行问题。

应先验证模型参数/输入/状态的结构域，再把在该域内发生的已注册数值失败变成tag。若新候选本身是NaN参数或错误checkpoint，应在冻结候选之前判为无效提案；它不是被生成的概率性失败样本。

## 4. 实物与统计接线顺序

1. 冻结新源码、grad模式、数值站点注册表、primitive合同和所有阈值；旧源不改。
2. 每次真实调用保留开始、正常返回或登记数值失败的exact record。失败只生成失败manifest，正常才有四媒体；I/O另记测量中止。
3. 新RR adapter遇已知吸收状态返回注册的M_clock，保留virtual shape和actual调用分母；不重新采样、更换模型或把失败算作一个成功媒体叶。
4. 建立新的四独立tagged-outcomes守卫，正常/失败两条实物验证分枝都完整。原full_targets守卫仍按原义保留。
5. 只有完整新目标身份被冻结后，才给旧、新参数抽新的独立qualification输入和创新。原v5成功结果和旧资本不能转移成新profile证据。
6. 同一部署程序使用与资格相同的生成合同；若后续改grad/no_grad、拒绝域或codec，重新绑定和评价。

这些步骤目前是已具体化的后续实施要求。这里没有声称新NN wrapper、失败站点覆盖或实际总定义资格已经完成。
