# 实际 ACT 路由与必要预算：已完成结果

实际原函数对source94四条缓存logits输出的correct probability为0.72583–0.72995，四条全部ESCALATE_RESEARCH_ONLY，OOD0。raw ACT argmax0并不等于实际系统建议ACT；冻结温度T=2688.9150390625与5/6推荐门决定了实际路由。数据为四条旧PRICE训练态，没有新的标签、独立测试或NDU收益。

## 已完成的两项计算

| 计算 | 输入 | 实际执行 |
|---|---|---|
| 原v2 action_inference | 原source及parent捕获logits，source candidate被冻结的T/profile | pocket4原Torch2.13 CPU，job1a28374778f-774e-15ce，1.74149979秒，657555456B峰值，0encoder/0神经头 |
| 必要预算有理下界 | 已发布exact confidence box与已读取实际metadata | 本地纯Fraction，0.000997秒，0forward/0标签/0optimizer |

父logits的结果使用source profile作为固定比较，不代表父原部署输出。source94捕获和预算验证见[source_act_capture](../source_act_capture/README.md)；真正loss、标签与消费者语义见[act_loop_audit](../act_loop_audit/TARGET_CONTRACT.md)。

## 能够排除什么

在固定真实pooled与ACT首层、任意PRICE七类实数概率、原两行前64列ACT有效矩阵范围、附加精确parent球及global预算下，四态margin/T的严格上界均小于4/3。由exp(4/3)<5，原预算中的实数模型不能达到5/6推荐门。

更紧的纯Fraction Taylor证据给出exp(8/5)<5，因而到达门槛所需ACT有效范数半径至少为原ACT允许半径的显示111.24–117.68倍；对应平方预算12374–13848倍。即使将全部global额度交给ACT，仍需其平方额度显示88.30–98.81倍。精确分数、严格比较、来源SHA和所有显示字段都在BUDGET_RESULT.json。

这是对明确可编辑族的不可达性诊断，不说明ESC错误，不把概率微变排除，不代表40行ACT总体或任何新市场状态，也没有证明交易收益。除已实际调用的固定缓存函数外，不宣称完整自由A/B因子族的物理FP32定理。

## 文件与复核

INFERENCE_LOCK.json和infer.py是调用前冻结原件；INFERENCE_RESULT.json是9460字节原输出，SHA5579670d5053c47395b0407953ba92e131a1208ddf70d8d87e534709096ee943。INFERENCE_EXECUTION.json保留正式请求摘要与权威终态。

BUDGET_LOCK.json、required_budget.py、BUDGET_RESULT.json分别保留有理计算前协议、实际源码与12131字节原输出；BUDGET_RESULT SHA b6ce0bb123062f2ad1842bf38b30a0944401ec4b624823a76aaf9ce685a18f7e。DERIVATION.md给出公式、严格不等号与作用范围。此诊断使用已开放结果，明确为posthoc说明，不伪装成预注册的新质量试验。

原始NPZ、模型权重、原请求绝对主机路径未加入公共Git。没有重复运行source capture、旧梯度对照或October/SCAN。
