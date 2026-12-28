# 概率分案例续跑：流式指标独立审阅

2026-12-20，America/New_York。执行前定向审阅，未加载模型，未导入 torch，真实前向次数为零。

## 结论

10 条定向记录全部通过。对完整 50,304 词表的 33 步目标指标（含非可写坐标扰动）、64 行概率观察面板，以及 128 行协方差参考面板，原向量化与逐行实现的所有返回字段均完全一致：最大绝对字段差为 0，哈希/整数/列表字段也一致。大共同 logit 偏移例同时通过。该结论是这些固定有限数组上的实际比较，不是所有浮点输入域的形式证明。

按审阅意见，将新 bounded_metrics 的路径概率标量恢复为与旧源码相同的 math.exp(float(logp.sum()))，避免 NumPy exp 与 math.exp 的潜在末位差异。没有改原冻结源码。

## 科学对象与恢复范围

实际冻结旧版与续跑版的科学协议、概率/保护/预算门完全相同；数值模块逐字节相同。新选择是原 case_01/02/03，case_00 不在可执行参数选择内；方法顺序使用原 case 编号奇偶，维持 case01 预算先、case02 精确先、case03 预算先。ActualModel 的真实前缀/greedy 逻辑保持原路径，逐行化仅发生于完整词表指标计算。

旧运行 receipt 为 returncode=-9、timed_out=false、379.747402932 秒，没有 RESULTS.json。两份 case_00 臂记录均已 evaluated 且 parent_restored，文件摘要保留在检查结果中；没有重跑或重写它们。SIGKILL 的根本原因仍未确定。

监督器在创建新 Python 进程之前设置 MALLOC_ARENA_MAX=2；每个未完成案例使用独立进程，由主任务顺序执行。原失败尝试和三个新进程的启动、加载、评价成本都应计入，不作速度收益声明。

## 内存与证据边界

逐行实现计算同一完整词表公式，没有缩词表或近似 KL。它降低 F64 指标临时矩阵的峰值，但原 F32 logits 矩阵和其他模型/边界对象仍被保留；不能称整个流程仅需 O(V) 内存，也不能据此保证不会再被终止。本次同时运行向量化参照的检查进程峰值为 608316 KiB，这不是新模型运行峰值，也不是单独流式实现的内存测量。

新模型运行尚未执行。最终冻结映射须绑定新 bounded_metrics、runner、数值模块、protocol/selection/shared inputs，以及动态加载的 ../probability_boundary/run_model_experiment.py 实际字节。所有本次记录绑定的源哈希已在生成报告前再次核对。

机器记录：STREAM_EQUIVALENCE_INDEPENDENT.json。检查程序：check_stream_equivalence_independent.py。

## 最终源码 SHA-256

- `bounded_metrics.py`：`79dd1af85d312fb7d7ff0b56107d097a3d156883ed467357dbd69fe8fe271493`
- `run_model_experiment.py`：`f046c17796d2ac665434d728392bf20da56dd7b91e5b8a37b7b6e1229877f61a`
- `execute_registered.py`：`f7071482385ad3af57aec3eb4f8793d2486138eaabded108fafe7e91b5281b21`
