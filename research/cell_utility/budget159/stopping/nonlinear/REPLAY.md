# 从原始模拟器轨迹独立重训四个对照

来自同仓 [24506352](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/245063520f22a3cc88028d7f939bec4c9b7a8c09/research/cell_routing_20261226) 的方法，原始公开数据来自 sierra-research/tau2-bench 的 9daa383b5fe51615248e320759c86a9e100ba5fa。两份本地仓库都需含相应版本和对象。用一次性空目录重建，不读取作者的训练张量，不上传原始轨迹或权重。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B replay.py "$HEPTA_REPO" "$TAU2_REPO" "$NEW_PATH"
cmp "$NEW_PATH/replication.json" replication.json
```

用 Python 3.12，NumPy 2.3.5，threadpoolctl 3.6.0。先按 inputs.json 核对八份程序与清单、八份数据的 SHA-256，使用锁定的前缀投影、成功轨迹筛选、任务分组与量化。重新计算两个旧教师的模型、第三位加入后的直接解、逐段递推、仅训练读出层的 Adam 和联合训练隐藏层的反传。每域 39 个数组摘要全部匹配，航空 1,211 → 1,798 行，零售 5,247 → 7,405 行。训练记录与优化器锁文件逐字节一致，两个评分分区各教师分数与原发布相等。不同数学库若有舍入差异，程序会明确报错。

这是同方法的独立运行，检验可复算性。已发布的评分数据在本轮之前就可见，后续对它的比较均属回顾性实验。这里只预测模拟器的下一个动作类别，不执行工具，不表示任务完成、授权、结算或真实用户获益。
