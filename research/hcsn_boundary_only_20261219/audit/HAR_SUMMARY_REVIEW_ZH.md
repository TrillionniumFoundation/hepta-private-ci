# HAR 保存记录的独立算术复核

审计源码提交：`3e8e0c934945244de9478d15e0fc1a9b7cca49ef`。

本轮直接读取固定 Git 提交的 `HAR_PAIRED_ANALYSIS.json`、`HAR_COST_SUMMARY.json` 与原审核身份文件，逐种子重算均值、检查训练次数和配对差值。32 项检查全部通过。本轮没有重新训练、反序列化 checkpoint、重测 GPU 或重跑原始预测 bootstrap。

| 方法 | 平均 macro-F1 | 平均 CE | 完整方法秒数 |
| --- | ---: | ---: | ---: |
| hcsn | 0.884890631 | 0.472580218 | 11.258851 |
| gelu | 0.893782910 | 0.448618340 | 5.017637 |
| lif | 0.873960171 | 0.518075462 | 10.439971 |
| transformer | 0.873030089 | 0.696198685 | 24.712839 |
| ridge | 0.664799377 | 1.421902368 | 0.779234 |

HCSN / GELU 完整方法时间比为 2.243855103，HCSN / 本轮 Transformer 时间比为 0.455587138。完整方法时间含 setup、训练、验证、checkpoint、选择和测试；共享环境准备、一次资格、云分配回收另计。

| HCSN 减去 | macro-F1 差值 | 保存的受试者 bootstrap 95% 区间 |
| --- | ---: | --- |
| gelu | -0.008892279 | [-0.02170129235853174, 0.001485439726327052] |
| lif | +0.010930460 | [-0.0009541250720993905, 0.02446141576449872] |
| transformer | +0.011860543 | [-0.022605271810882975, 0.05448697774851496] |
| ridge | +0.220091254 | [0.1858759262353318, 0.2501285703152509] |

## 可成立的研究判断

HCSN 相对 GELU 的准确率点估计略低，完整方法耗时约为其 2.24 倍；这一基准不能支持普遍训练优势。相对本轮 LIF 和单层 Transformer 的 F1 点估计较高，但三种神经比较区间均跨零。区间以三份固定训练种子为条件，九名测试受试者为成组单位，不代表任意新训练或任务总体。

随机冻结 HCSN 加 ridge 的 F1 为 0.664799377，仅拟合 534 个读出系数，低于 BP-HCSN 22.009125393 个百分点。其快速求解不能视作同质量的从头 BP 替代。

当前模型读取完整 128×9 窗口，先预测 22×4 参数，计算 call-like 二次量、C1 risk、renewal count、终端 rate，再用 LayerNorm 与线性读出分类。它没有运行跨层因果移动边界密度网络。LIF 比较重复输入八次，Transformer 强制 SDPA MATH；双方都不是最优架构搜索。

先前 `har_recovered/README_ZH.md` 的未回收状态已被后来的 `har_original_results/HAR_ORIGINAL_RESULTS_AUDIT_ZH.md` 所载三种子完整回收覆盖；引用进度应指向后者。

## 来源

[固定提交原结果审核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3e8e0c934945244de9478d15e0fc1a9b7cca49ef/research/hcsn_audit_20261219/har_original_results/HAR_ORIGINAL_RESULTS_AUDIT_ZH.md)

[固定提交模型定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3e8e0c934945244de9478d15e0fc1a9b7cca49ef/research/hcsn_continuation_20261218/task_benchmark/model.py)
