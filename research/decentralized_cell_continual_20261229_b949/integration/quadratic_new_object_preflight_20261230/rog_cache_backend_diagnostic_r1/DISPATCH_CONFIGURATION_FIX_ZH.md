# 有效 dispatch 行的最小前置修复

07539fd465070b1d20607d2dc1ee3a79b8b12617 没有在 ROG 派发。静态复核官方 [Version.cpp](https://github.com/pytorch/pytorch/blob/main/aten/src/ATen/Version.cpp) 发现 show_config 包含有效 CPU capability 的动态行；原两臂全文相等会将要求的有效 A/B 差异本身误拒绝。官方 main 仅解释机制，不代替实际安装 wheel 的格式和能力检查。

只改 cache_contract 与相应标准库控制：严格要求全文中唯一 CPU capability usage 行，行值等于该臂 get_cpu_capability 的实际结果；保留原全文，比较时仅将这个已核值替换为同一占位，其余前后缀、换行与全部配置逐字相同。缺失、重复、假报或任何其他配置差异仍拒绝。同臂 probe→capture 继续要求完整原始 torch_config 文本相同。A/B 的不同能力门、A 必须复现 r3、原源码／数据／状态／100+100上限／预算均未改变。

新增两个测试函数覆盖真实格式的正例、原文本不修改、不同编译器、缺失／重复／值不符拒绝。controls_dispatch_fix 保存本后继一次实际16/16控制：exit0、0.69297912s、0Torch/NumPy导入、0模型前向／拟合。原13与14控制仍按各自源码身份完整保留，不相加为科学测试数。本次没有真实环境probe、模型或旧请求重试。

新 RUN_DRAFT 与 staging stdin 仅随两个源SHA刷新，run_admitted=false；科学最终批准仍待根。实际已装 wheel 格式由后续零模型资格观测，若不符则拒绝，不静默接受另一格式。
