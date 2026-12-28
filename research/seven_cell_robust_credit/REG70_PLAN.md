# 第 70 轮｜在读取解题记录前固定跨域试验

[继承公式与误差界](REG70_SHARE.md) · [题号来源](reg70_frame.py) · [结果文件清单](reg70_inventory.json) · [取数约束](reg70_source.py) · [逐题协议](reg70_trial.py)

**问题限定为用过去的解题标记预测下一项是否有解题记录。** 这是公开软件任务上的离线预测。不能由此估计 Hepta 自己的 SWE-bench 完成率、推理成本、代理的实际修复效果或自我改进。候选和常数沿用第 69 轮的递推各半，未用目标解题标记调参。另一项短序列穷举表明它可能在强对照下失败。

## 样本及可用信息

[公开实验存档](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified) 在所列版本的路径树未截断。182 个提交目录中有 135 个在 results 目录下含标准 results.json。把这 135 条路径、Git 对象标识和长度固定。另 47 个目录不属于本次取样框，不能据此推断其表现。不读取解题补丁、轨迹或评测日志。

题目分母独立来自 [SWE-bench](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified/tree/78f471bf655a3137b2e8a75af1501690ec009ec3) 与 [Princeton NLP](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a) 两份固定版本。以各自官方 LFS 摘要检查下载，DuckDB 1.4.4 仅投影 instance_id。两份均为 500 个唯一题号且集合相等。按仓库名、数值题号、完整题号排序，这是约定的回放顺序，没有把它当作提交发生时间。程序对比[固定列表](reg70_frame.json)。

所有文件必须取齐、核实大小及对象标识。每份只接受 resolved 为互异字符串题号列表且全部落在题目框内的记录。缺少列表、类型错误、重复或越界均单列拒收，不用总分猜测标签。列表内取 1，其他取 0。0 代表没有记录为解决，可能含未尝试、缺测等情况。不同提交可能共用模型、数据、题目与脚手架，统计上不能把 67,500 个位置当独立样本。

## 冻结预测与判定

各提交独立冷启动，同一提交依次回放 4 段，每段 125 题。只暴露同一流的先前标签与位置。不得输入题号、其他提交结果、特征或总解题率。段首仅改变组合权重，各估计器保留历史。每行先写入概率摘要再接收标签。保留第 68 轮的 16 项，即便滞后 48、336 与位置模 48 在本域未必适用。其余对照含等权、指数加权、跟随累计最佳、重置、原样继承、重置与原样输出各半，以及以先前翻转估计下一步的 Jeffreys 预测和最近 32 个标签的 Jeffreys 预测。主方法以第 70 轮 HIA 核递推收缩段首权重。共 25 臂，分母统一为 $2×65536$。每题只收一个结果，所有臂信息预算相等，计算开销未强行相等。

先推逐提交逐段的所有预测摘要，再根据同一份摘要单独计分。按 Brier 总和最小化，所有门都需严格通过，平局不算胜。

1. 全量优于其余 24 臂。
2. 分别删去任一段计分、删去任一提交计分仍优于全部对照。只删除计分项，前序学习不改。
3. 对相同 500 位结果串只保留第一次后仍优于全部对照。
4. 在第 2、3、4 段各自汇总时都优于重置。

未通过继续保留原参考。全部通过也只支持该数据上的预测门，不构成生产采用授权。与相同推理和时间预算的外部执行型代理比较仍须另验。

## 复现

[合成输入检查](reg70_test.json) 包含重复串、全零、全一、交替序列和末位翻转。更改最后一位后全部预测摘要保持不变，计分记录变化。两台主机复算相同。先独立构建第 67、70 轮动态库。题号复核使用 DuckDB 1.4.4，后续步骤不依赖它。

~~~bash
set -eo pipefail
python3 -B reg70_frame.py parquet | cmp - reg70_frame.json
python3 -B reg70_trial.py verify "$NATIVE70" "$NATIVE67" | cmp - reg70_test.json
python3 -B reg70_source.py fetch responses 4
python3 -B reg70_source.py validate responses
python3 -B reg70_trial.py lock "$NATIVE70" "$NATIVE67" responses | cmp - reg70_lock.json
python3 -B reg70_trial.py score "$NATIVE70" "$NATIVE67" responses | cmp - reg70_score.json
~~~
