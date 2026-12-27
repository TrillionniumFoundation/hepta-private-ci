# BBEH 两个完整任务的原权重解码

按[追加方案](PROTOCOL.md)使用 [LoopedWSP 指定版本](https://github.com/mbzuai-oryx/LoopedWSP/tree/faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd/weights)，两组各 200 题。**400/400 逐字匹配，官方任务评分也为 400/400。** 没有因运行超时、最大生成长度、上下文上限、解析失败或非有限运算丢弃题目。[记录](results.json)包含覆盖位、编码长度、循环次数、原始输出与目标的比较摘要。

| 任务 | 全集 | 此前已见及重放 | 新增严格匹配 | 单题 CPU 中位数 | 最慢题 | CPU 总计 |
|---|---:|---:|---:|---:|---:|---:|
| Web of Lies | 200/200 | 16 | 184/184 | 10.846 秒 | 29.933 秒 | 2,320.696 秒 |
| Shuffled Objects | 200/200 | 8 | 192/192 | 36.723 秒 | 54.329 秒 | 7,419.446 秒 |

四个工作进程按题号除以四的余数切分，单进程单线程 BLAS，时间列是进程 CPU，不能相加当作研究耗时。先前已见的 24 题，逐条合并后的摘要与[原前缀](../loop_logic/results.json)相同。共新增 376 题。连同此前两个完整 BBH 任务，四组共 900 个不同题位。没有覆盖整套 BBEH 或 BBH。

两个模型分别存了 44,550 和 40,317 个元素。前缀注意力含生成阶段，实际公式计出的分数元素分别约 695 亿和 3,508 亿。这些是工作量计数。它们不等于浮点乘加量、内存流量或成本报价。这里复核的是原始 FP64 权重网络与作者的推理路径。没有重新生成权重的 Agent 对话，也没有在本实验中加入训练对照。

## 复核

按[原输入清单](../loop_logic/sources.json)准备数据目录 DATA，原作者仓库根目录 UP 及新的本地 OUT。使用 Python 3.12.16 与 NumPy 2.3.5，保留断言。单个进程可在相同参数和版本下复用已完成题号，汇总时重新检查完整题号及前缀摘要。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for i in 0 1 2 3
do
    python3 -B run_full.py "$i" "$UP" "$DATA" "$OUT" &
done
wait
python3 -B run_full.py report "$UP" "$DATA" "$OUT" > /tmp/bbeh-verified.json
python3 -B test_complete.py
```

四个测试在无题库条件下检查版本、分片、前缀和全集一致性、未完成样本识别。重新生成的 CPU 时间会有差别，比较逐题结果使用排除计时字段的 rows_sha256。
