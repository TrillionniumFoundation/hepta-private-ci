# 实际资格、完整训练与归档验收

本目录保存真实执行结果及独立完整归档验收，训练与评估 source manifest 字节均未修改。

| 项目 | 实际结果 |
| --- | --- |
| 训练组件 | 63 tests，0 failures/errors/skips |
| 训练资格 | 16 runs、160 requests、640 个四模态文件；16 个 checkpoint/Adam/history roundtrip |
| 梯度资格 | 24 个共同标量分组梯度比较通过，32 个 batch 的 generator ← actor live-state 路径非零 |
| 独立评估资格 | 196 fixed + 32 dispatch + 20 gradient = 248 requests；992 媒体文件；实际 raw core Gram 重建通过 |
| 正式训练 | 完整 32 runs × 32 updates × 5 requests = 5,120 requests，20,480 媒体文件，0 失败 trajectory |
| 端点 registry | 4 个原始 sampled import + 全部 32 个正式最终端点 |

全部科学执行固定在同一个 ROG CPU float64 单线程 profile：Python 3.12.3、Torch 2.10.0+cpu、NumPy 2.2.6。Colab provider 的 bootstrap/observation 未恢复后使用了明确记录的 CPU fallback；没有把云回执失败计为科学成功，也没有重新选择正式 seed 或输出端点。

`ACCEPTED_RUN_SUMMARY.json` 汇总源身份、真实资格、32-run 归档 SHA 与体积；原始 worker `RESULTS.json` 与各 shard 的 `PLAN.json` 保留完整。`MODEL_REGISTRY.json` 绑定每个模型的实际 tensor/packet、完整训练 checkpoint、history 和原始祖先。`TRAINING_COLLECTION.json` 将八个 shard 按原冻结 `all_runs()` 顺序排列；并发任务的结束先后不改变科学顺序。

原训练资格验包器的文件扩展名计数漏掉 PNG/GIF，曾显示 320；`TRAINING_FOUR_MODAL_VERIFICATION.json` 随后根据每条实际 trajectory 的 artifact 映射重新核验，确认 160 × 4 = 640 个文件和全部 SHA。原始计数报告保留为 `TRAINING_ARCHIVE_VERIFICATION_ORIGINAL_COUNTER.json`。这次修正没有重跑或修改科学请求。

本提交不包含正式 SELECTION、DEV 或完整 GRADIENT 诊断的结果；它们的冻结人口和分片计划已保留。训练完成以及资格通过只证明此小型研究流程确实执行，不证明优于 STOP/selected-static、不构成自然语义或大模型质量资格，也不证明全局最优。


后续完整 SELECTION/DEV/GRADIENT 已完成并独立复算，见
[完整研究证据](../complete_study_v1/README.md)。以上“本提交不包含”保留原阶段说明，
不代表后续阶段仍在等待；两份封存源字节及原阶段回执未更改。
