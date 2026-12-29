# 第一次独立前瞻冻结

[协议](PLAN.md)公开于 [9a338d19](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9a338d19115f1786814ca8225441afb2ecf79ed0)。[历史面板](../causal_prospect_20261229)公开于 [c66da6d5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c66da6d55343fc409c7c92e2cd4a7ea0f7801403)。[预测与实际权重](predictions)已在 [e1e6b2f4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e1e6b2f40953213c06946c07e15711524e72a64a) 于 2026-12-29 08:20:59 UTC 提交。GitHub 提交时间早于 09:00 UTC 起算点。它记录了预测内容，无第三方公证。历史截止为当日 08:00 UTC，创建窗止于次日 09:00 UTC，首次结论的更新时间必须早于次日 15:00 UTC。

## 历史和模型

32 个公开仓库各核对 24 个默认分支提交。按活跃度选择 26 个工作流，530 个二元观测。以创建时刻和运行号排序，同一行未来评价条件固定。仓库、编号、来源和时间见 [history.json](../causal_prospect_20261229/history.json)。与此前 panel、reserve、风险回放源面板依次有 17、16、6 个仓库，6、6、1 条工作流，35、8、14 个历史运行编号重合。历史只提供输入，未来目标另取。选流倾向高频工作流。并非所有新推送都触发这些任务。

主候选是在既有回放中选出的四模式故障过滤器。每个工作流发布 27 个风险值，含原版、对照及等价计算。26 个来源中只有一个候选达到漏报成本 5 对应的报警阈值。这个计数无法说明预测是否正确。没有执行通知或调用第三方服务采取行动。

四档分别储存包含 26 行的 PRED 改写包。compact、0.1B、0.5B 和 1B 分别写 5,018、26,650、53,274、66,586 个 FP32 系数。每行按仓库独立绑定，只有一个偏置区分来源，不能相加当作一份基础模型。四档 CPU 与 HIA 执行合计 115,098,048 对状态，含右侧批次填充。单流取其最后有效步。权重融合与标量融合最大差 8.27×10⁻⁸ 以内。历史计算、身份和运行记录见 [receipts.json](predictions/receipts.json)。

## 复核和将来评分

```bash
export OPENBLAS_NUM_THREADS=2
sha256sum -c LOCK.sha256
python -B adjudicate.py
python -B -m unittest -v test_adjudicate
PYTHONPATH="$HIA" python -B forecast.py replay
```

重算需要 Python 3.12、NumPy、Linux x86-64、GNU ld 和 [公开 Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)。计时和浮点末位依机器而变。原始预测表 SHA-256 为 `1de9715663498ed766c988cb687770c6bdd2b98c14625ebfab9060bd4e1a4273`。不应根据将来的新结果重跑后替换封存预测。

[窗口检查器](../causal_prospect_20261229/window.py) 判断来源、初次尝试、响应页完整性和二元标签。评分程序只读本地的字段投影，每仓一个条目，键是仓库名，值包含 observed_at、pages、可选 attempts。页只需每次运行的编号、运行序号、尝试号、工作流号、仓库名及编号、事件、提交、分支、创建和更新时间、状态及结论。查询全部页，空页保留，禁止以新工作流补缺。过去一次核验结果用 --prior 传入，检查先前所见运行是否被删除或更改。快照来源需要独立核实，程序不能仅凭本地数据证明其来自第三方。

```bash
python -B adjudicate.py --pages projected.json --out coverage.json
python -B adjudicate.py --pages closing.json --prior coverage.json --out evaluation.json
```

在 2026-12-30 15:00 UTC 之前，或者只要存在早于该时刻的采集快照，程序只给对应状态和覆盖，evaluation 为空。单元测试只使用人工生成的时戳与结果位。离线测试不构成前瞻结果。该方案衡量公开工作流的预测能力，不测真实用户收益、模型自主升级或生产接入。
