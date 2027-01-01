# 固定 27 项观测 dyadic gate 资格 — V2 SOURCE_ONLY

本菜单尚未运行。原 b6f663f84b4bdbaec395df582d4d83e74b393d12 / 229 行资格全文不变保存在 before；本版仅收紧拒绝断言，gate149、updates104 和三个数学依赖原字不变。原四组各六轮训练及历史 actual 不动。

## 固定菜单与实际入口

唯一调用是 qualify_training_dyadic_gate.qualify(fresh_report)。函数返回 json_evidence(report) 的新 dict；原 journal 与返回对象均为 status=COMPLETE。返回对象不是传入 report。完整 27 行顺序不变：10 个真实正常比较、13 个真实输入拒绝、4 个 document 接口 fixture。最后四行中两行是真实比较，另两行为明确的 mock 主错误。

预声明计数：real_comparison_entries=25，direct_returns=10，expected_refusals=13，wrapper_arithmetic_returns=2，injected_comparison_entries=2。真实成功算术比较 12 次、整数 isqrt 12 次、embedding 24 次；正常 reducer 完成 27 次、输入 reducer 拒绝 10 次。成功比较各 837 次受检 Fraction 操作；另三个候选输入拒绝前各完成旧 law 388 次，合计 11208。参考侧独立有理运算未混入这个 Work 计数。此为静态计数，不是实测 CPU/RSS。

## 13 个独立拒绝 oracle

| label | 准确阶段 | 精确错误文本 | current_index | 已观察 hex 前缀 |
|---|---|---|---|---|
| old_count_127 | old_moments | exact tuple of 128 observed binary64 terminals required | None | 空 |
| candidate_count_129 | candidate_moments | 同上 | None | 空 |
| list_is_not_exact_tuple | old_moments | 同上 | None | 空 |
| integer_is_not_binary64 | old_moments | Python binary64 float required | 0 | 空 |
| old_nan | old_moments | finite observed terminal required | 0 | nan |
| old_infinity | old_moments | finite observed terminal required | 0 | -inf |
| below_support | old_moments | observed terminal outside [-9/4,-1/4] | 0 | 原 nextafter(-2.25,-inf).hex() |
| above_support | old_moments | 同上 | 0 | 原 nextafter(-0.25,0).hex() |
| decimal_fraction_beta | beta | original binary64 beta 0.0 or 0.1 required | 无 reducer | 空 |
| boolean_beta | beta | 同上 | 无 reducer | 空 |
| other_binary64_beta | beta | 同上 | 无 reducer | 空 |
| candidate_boolean | candidate_moments | Python binary64 float required | 0 | 空 |
| candidate_nan | candidate_moments | finite observed terminal required | 0 | nan |

每行在调用前保存 expected_refusal；捕获只包围真实 gate 调用。返回值先保存，错误先保存，再做 oracle 断言。必须是 type(error) is ValueError，str(error) 完整相等，outer journal.first_error 完整等于 {type:ValueError,message:该行精确文本}。进入 reducer 的拒绝还要求该子 journal 同一 first_error、status=REFUSED、mode/current_index/hex 全同、checked_operations=0、prepared_result=None。

β 拒绝时旧/新 reducer 都必须未进入，beta_binary64_hex 尚不存在。旧 law 拒绝时候选 reducer 必须为空。候选 law 拒绝时旧 law 必须 COMPLETE/388、无 first_error、完整 128 个原 hex、prepared_result=(-1,1,0)。所有 13 行的 outer 受检运算均为 0；root/两个 embedding、returned_values、auxiliary_pair 和返回对象都必须尚未产生。这样相同 ValueError、错误阶段或错误前缀均不能误充目标负例通过。

## 10 个正常行与 4 个保留行

正常行保留原相同 law、均值升降、β=0、方差下降、单 ULP、两端点、非恒定逐点改善；每个直接比较均有独立原子级 G/矩/根区间参考，同一个旧 aux_eta/aux_lambda。β=.1 按原 binary64 值，绝不代换十进制 1/10。

4 个保留 fixture 的内容、顺序和错误对象身份断言不变；RecordingEvidence 只是 document 接口 fixture，不声称文件系统、父目录 barrier 或实际训练执行。原 Work 内保存的 Fraction 和返回 JSON 两种完整前缀都交给 owner。原 qualifier 任一后置断言失败时保留原行，不能把失败变成另一例预期拒绝。

## owner 成功与限定

只有完整 native 外层 H0、launcher 已知 child0、双流 EOF、完整 RESULT 与 source before/use/after 全同，且两种资格对象 COMPLETE、固定计数与行状态全同，才可验收该有限菜单。普通 owner 的整体状态用 PASS；这不改变 qualifier 的 COMPLETE 合同。结果不能继承 full133 的同 report/PASS 接口或任何历史 PASS。

候选与资格没有 Torch、真实 forward/backward、provider、H、Rust、预算或生产激活操作。它验证有限观测重建目标的条件 gate 与保留路径，不证明理想实数模型误差、真实净终值、部署质量或生产激活。
