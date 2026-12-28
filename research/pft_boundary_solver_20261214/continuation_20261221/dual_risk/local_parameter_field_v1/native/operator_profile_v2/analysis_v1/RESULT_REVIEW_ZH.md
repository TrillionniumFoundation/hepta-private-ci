# Operator profile v2：旧轨迹分解与下一性能问题

## 实际结果与边界

固定提交 `3184be8ea62530d2714ddc7ae15d2073c1a740b5` 下的唯一 ROG 复播成功：监督、worker、科学结果和事件观察均通过。原 11 个 NPZ 的 130 个数组逐字节相同，28 项科学结果投影/计数核对全部相同；12 个不含变化计时 JSON 的科学文件，连压缩档案字节 SHA 也与原参考一致。全部 15 类预定调用数一致。

加载边界回调只有 2 次，正常返回 1 次；加载完成前本 observer 的事件数为 0。全局 profile 此后收到 3,442,909 事件，低于不变的 5,000,000 上限。没有开放 Python/C 帧、观察错误、函数替换或模型 hook；全局 profiler 恢复为空，自己的 monitoring slot 已释放。v1 的原事件上限失败和全部成本仍保留，不能用这次 v2 成功改写 v1。

这是原先已经暴露轨迹的性能观测复播，不是新未见质量结论、拟合、HIA 部署或训练速度实验。所有下表都是受观察影响的实测 wall；它们不是自然运行基准。

## observation 内的互斥分解

每个 observation 包含原 backbone、完整 head、F32 到 NumPy view 与输出复制。以父区间扣除已测子区间得到剩余部分，以下五项在整数纳秒上恰好相加为 2.848305029 秒，不重复计入嵌套调用。

| 组成 | 次数 | wall 秒 | observation 内比例 |
|---|---:|---:|---:|
| backbone.forward | 118 | 2.545896789 | 89.382870% |
| 完整 head.forward | 118 | 0.262583935 | 9.218954% |
| F32 Tensor.numpy view | 236 | 0.002521642 | 0.088531% |
| F32 ndarray.copy | 236 | 0.005327609 | 0.187045% |
| observation 剩余部分 | 118 | 0.031975054 | 1.122599% |
| 合计 | 118 个 observation | 2.848305029 | 100% |

剩余部分含输入准备、校验、Python/Torch 路由及未单独注册的工作，不叫“纯计算”。这些调用混合不同 batch 和上下文长度，不能把平均每次耗时当作单 prompt 延迟。

在这次观测下，backbone 是最大的模型调用区间；head 也显著大于 field。复制只有这个严格限定的两处 F32 输出转换，不能外推成所有内存传输成本。由于 observer 的 callback 负担会不均匀地落在各函数区间，不能据此保证未观测时仍有相同百分比或相同倍数。

## field 的互斥分解

| 组成 | 次数 | wall 秒 |
|---|---:|---:|
| coordinates：门距和坐标计算 | 40 | 0.006407139 |
| apply 扣除 coordinates 后的部分 | 40 | 0.007256091 |
| FieldTiming 包装自身剩余部分 | 40 | 0.002821207 |
| 完整 FieldTiming 区间 | 40 | 0.016484437 |

原科学驱动自带 field timer 报 0.016101919813 秒；它与上述 0.016484437 秒的取时边界不同，不应强行相等。两者均覆盖 40 次、370 行，不能把零激活说成零计算。

此前未开启 Python profiler 的原固定科学 run 是 4.173826224869 秒，其中 field 自带计时为 0.012368239230 秒，即 0.296328562%。仅在“同一旧轨迹、其余成本完全不变”的条件下，即使 field 全部免费，总速度因子的上界也仅为 **1.002972093**。这是同轨迹 Amdahl 算术界，不是实测加速，也不外推其他 batch、模型或部署负载。旧 HIA gate33 的合成负结果仍然有效；真实整数批量核没有因此变成 NumPy 的更快替代品。

## 完整 worker 内的不重叠账目

将每个注册函数的 self 时长相加，仅扣除其他已注册的嵌套子区间，再按职责合并：

| 互不重复部分 | wall 秒 |
|---|---:|
| loader 普通边界计时 | 2.014650620 |
| 全部 observation | 2.848305029 |
| 全部 field timer 区间 | 0.016484437 |
| parent_statistics、panel/path metrics、compact_actual | 0.813872757 |
| 加载后的 NPZ 保存 | 0.118092655 |
| save_observation 的其余部分 | 0.008860666 |
| 结果 JSON 写入 | 0.156446500 |
| worker 未被上述区间覆盖的部分 | 0.466555855 |
| worker 合计 | 6.443268519 |

15 类 self 时长合计精确为 3,962,062,044 纳秒；field 和 observation 两张子表也都通过整数纳秒加性检查。worker 未覆盖部分包括 setup、未注册的 Python 工作、观察器和等值复核等，不能归入“模型计算残差”。8 次 save_observation 的 child 区间不能直接等同于全部 9 次 parent_statistics 或 9 次 save_npz；本表使用各自 self 聚合，因此不重复计数。

原驱动报告的 wall 为 6.166647529 秒，而结果 JSON 写入在其计时采样之后；所以不能用原驱动的 wall 再减去全部 self 区间来计算残差。这里选择包住这些区间及结果对照的 worker wall。原驱动 model_load phase 为 2.075655733 秒，比局部 load 边界更宽；差额也不能擅自认作纯导入或纯 observer 开销。

callback 自身累计 1.390010659 秒。它与被测函数区间有重叠，又不是全部 instrumentation 开销，**不得从 wall 相减后宣称无观测速度**。此次原驱动 wall 比原未观测 run 更大，并不代表模型或候选退化；本实验不是同条件随机化性能比较。

## 成本与证据

- 科学启动 1 次，自动重试 0；无新拟合、native 编译、下载或未见数据。
- worker：wall 6.443268519 秒，CPU 7.913723427 秒，峰值 RSS 576,904 KiB。
- supervisor wall 6.976932816 秒；原科学 CPU 7.503975931 秒。
- backbone/head 各 118 次；403 prompts，53,168 input tokens；field 40 次、370 行。
- 本次在既有 ROG CPU 环境执行，未新开云任务；无账单证据，货币费用未知。
- 纯保存数据分析额外执行 64 项身份、计数与加性检查，无模型调用。独立审阅另文件保存，不与这些自检混称。

原始 [PROFILE](../run_v1/PROFILE.json)、[WORKER_RESULTS](../run_v1/WORKER_RESULTS.json) 与 [监督结果](../run_v1/RESULTS.json) 未修改。[分析源码](analyse_saved.py)、[数值账目](ANALYSIS.json)、[科学文件清单](ACTUAL_PUBLIC_ARTIFACTS.json) 可独立复核。科学 RESULTS SHA 为 `a5bfaac27c7a339673ffcb5fda11f9b50e69f062a91f642c2363222963f6eace`。完整平台身份/退出状态在 PROCESS_RECEIPT.json；所有大产物留 ROG，未因 workspace 磁盘不足重写或舍弃它们。

## 具体下一性能问题

本轮关闭了“尚无真实 backbone/head/copy/field 调用边界分解”的缺口。当前证据不支持继续把整数 gate 的 FFI 次数当作端到端首要优化对象：全部 field 在原轨迹只占约 0.3%，而完整 head 即使不做 field 仍是生成、完整词表质量与 top1 所必需。

下一项最小测量目标应落在固定 backbone 的 CPU 算子上：绑定同一模型、形状、已有旧输入和候选，用单独冻结的算子级 trace 区分 GEMM、attention、normalization/activation 与框架调度，并以独立未观测对照评估 instrumentation；不要再次泛化 3,442,909 个 Python 事件为自然算子耗时。目前只有 backbone 总区间，缺少其内部不受全局 Python 事件明显扰动的算子账目，这仍是具体的性能定位 blocker。本报告没有执行该新测量。

另一个可具体审查的工程目标是既有模型的持久调用生命周期，以分摊一次性加载，同时保持父状态、缓存版本与请求隔离；当前独立验收 worker 的加载计时不能直接证明服务态吞吐提升。HIA 新 binary64 研究 profile 确实已支持特定标量 mul/add 原生核，但这里尚无合格的本 backbone 浮点向量/GEMM 实现或覆盖整个训练图的后端。以上边界均不改变已部署候选或本轮科学结果。
