# 固定 gate 的凸 Logit 热场求解

本目录实现一个受界的 multinomial logit 目标、解析 Newton 求解器及同 parent 的原始分片统计协议。模型和成本说明见 `MODEL_AND_COST_ZH.md`；源码独审见 `ROOT_SOURCE_REVIEW_ZH.md`。

首次 digits 协议、原输入与历史强基线系数均已冻结。`run.py` 在新目录中先核对完整 manifest，再执行中央与两逻辑分片各一次，并保存每次回溯及消息。测试集只用于最终评价，历史 sklearn 拟合次数为零。

```bash
python -B test_correctness.py
python -B run.py
```

第二条命令要求当前拷贝尚无 `SCIENCE_STARTED.json` 和 `first_run/`。正式首次科学运行通过 HeptaRuntime Colab 单独执行，原始产物随回收后归档。实验计数、物理多机执行与算法数学可加性分别报告。

该包使用普通 Float64 和明确的解析梯度/Hessian。它提供固定特征模型的可复现求解，后续 HIA 数值核与实际模型消费具有各自的执行记录。
