# Q3 affine U/Z Q32：修正工作负载的正常执行

正常x230作业 `1a28fc2d8fe-774e-97cd` 返回 succeeded、exit_code=0。[完整执行回执](evaluation_receipt.json) 的outcome为unchanged，planned_workload_complete、report_complete、termination_confirmed均true，adopted=false。

沿用原Core两个i64 export、四个固定beta/kappa profile及方向舍入/越域trap。新版512案例只在索引452、453补回缺少的profile=0；其余输入、期望、次序和预算保持。旧失败和arity漏检在first_actual与peer完整保留。

candidate与baseline为同一个冻结Core，共享对象均13800字节，SHA256 `8d0fc7d9d68659a2d60d661d7cdf1218df3c98fce19d09d659335a38ad1d4dc0`。unchanged是功能资格结果，不是尺寸/速度优化收益。build使用HIA direct machine code与GNU ld链接，没有LLVM、外部汇编器或C/Rust codegen；全语言后端refinement未证明。

本目录保留九步请求、原响应、完整worker stdout及验证回执。完整逐例measurement服务端SHA `01f04723d327c8077ba541e309ce4df675b9c7540cd2034b1711be465c9e72ea`，26页1,699,312B已完整接收。见 [完整测量](measurements.json)、[ROOT逐例核](ROOT_OBSERVED_DATA_REVIEW.json) 和 [独立审阅](INDEPENDENT_REVIEW.md)。512×四路的每路472返回/40trap均符合冻结工作负载；12个宽i64参数按原整数核算，ROOT7607项全部通过。VM的bounds与原生−6隔离终止明确区分。读取的page transport unknown只观察同一原job，没有重跑evaluate。

完整ELF/object已在first_actual保存，本次build绑定相同SHA。有限整数内核的资格与全模态F32张量/反向传播/GPU/生产模型连接分别验收；没有adopt、部署或净优化收益声明。

完整接收及独审DELIVERY为7d82a22a012f7ac791f5bcb7d84777fbffe63714。原测量顶层参考计时与两个子进程计时之和相差9,823,886ns；未假定两者计时范围相同，不作精确计时归因或速度收益。全局成本账未在本次完整接收，外部费用不填零。
