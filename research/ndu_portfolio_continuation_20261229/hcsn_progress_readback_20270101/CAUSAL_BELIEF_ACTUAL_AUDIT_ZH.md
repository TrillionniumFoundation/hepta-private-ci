# HCSN 并行研究最新实际结果：因果 belief 与局部记忆

## 读回对象

本审计只读[已完成 run 53262601137](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53262601137)，固定源码 `9eb9fcdec4849dc40b50d3f82997d7a2f0d91d3e`，没有重跑科学或把其调用计入本轮 NDU 实验。

原 artifact `18450399743` 的 ZIP 为 10,168,373 B，SHA256 `eaca7c71627ccec0eae9562f3ccb353e0e65910f33075da1f072a12486e8f0f3`。20 个 slot 使用 3 个，按 INDEX 拼接得到 10,159,569 B tar.gz，SHA256 `ce662ae15b7c949381bbb657d31186ccb088ce91dc7f5b861f32930d083c33d2`。根代理已核 ZIP CRC、全部 slot 与 26 件科学原件的长度/原 SHA，没有重新评分。`RESULT.json` 为 19,229 B，SHA256 `2cc297c9ff0d3c73d9d4cda17deeb42a3e4d2c314f9abe245208bf5616f304a2`。

另审读本提交 README、PROTOCOL、belief.py、local_memory.py、projection.py、qualification.py、qualify.py。运行 SOURCE_FREEZE 记录 62 项来源；七件代码/说明审读不代表这 62 件全部逐行复核。

## 实际效果

| 面板 | parent 正确 | candidate 正确 | 修复 | 回退 |
| --- | ---: | ---: | ---: | ---: |
| 原 768 条 | 637 | 643 | 6 | 0 |
| 新 pairs512..543 的 192 条 | 153 | 156 | 3 | 0 |
| 新 static 64 条 | 47 | 48 | 1 | 0 |
| 新 markov 64 条 | 50 | 51 | 1 | 0 |
| 新 forced_switch 64 条 | 56 | 57 | 1 | 0 |

新面板含 96 个镜像种子对，不能把 192 条都当成独立随机样本。它相对已审旧面板与已暴露 pairs384..415 隔离；源码未声称全仓从未使用。此次读回后它也成为已观察数据。

前一个投影版本在另一批 192 条上的 150→148 失败保留。输入不同，不能把 148→156 写成同批数据的修复幅度。本次只得到预固定同族面板的 3 条净改善，没有由此推出跨任务或未知总体的收益保证。

## 机制及成本

该候选消费原 F64-state HCSN producer 和原 77 维二词 FP32 读出，增加六状态精确整数 Bayes 权重和两条轨迹的在线距离状态。三族生成律与先验由协议给定，不是在本次运行中学习未知条件律。

消费者逐次接收实际观测、owner cursor/physical_time 和固定模型参数，不接收 family、truth、seed、pair、row ID 或 input hash。64 次单位时间观测后的第 65 步是显式零向量 terminal query；不支持的时钟、阶段与状态在 producer 前拒绝。非终点输出保持原字节，终点只在固定残差预算内修改指定 PRED/CTRL/ACT 槽。

两条原型来自旧面板 0、490，是两个有监督样本记忆。`new_training_calls=0` 表示本次没有新优化求解，不能解释成没有监督信息。新 192 条没有命中两条记忆，其有限改善发生在记忆球外的 Bayes 一致分支；这是实际 query 账支持的结论。

原 639 严格门、637 个旧正确输出及 cold 约束通过。新面板 event margin RMSE 约 0.0003932；它与零回退分别检查，RMSE 小不单独推出分类保持。

实际 62,465 次 producer step、961 次 query；另有一次 769 行组件批次，合计 962 次候选 native kernel 调用、1,730 行。在线 belief 更新 61,504 次，有限面板和独立参考算术另计。STATUS 的 wall 为 28.364228898 秒；分段计时不覆盖全部 IO、参考和日志，不能当作独立吞吐基准。

原结果明确 `live_adopted=false`、`full_model_FP32=false`、`device_or_HIA_qualified=false`。该实现包含 F64 producer、F64 边界算术和 Python 大整数；没有真实设备、HIA 消费路径或多模态输出 portfolio 的全局 NDU 训练资格。

## 对 NDU 主线的作用

实际改善支持把合法历史的 belief、有限记忆、时钟和预算纳入控制状态。它没有证明任意末端压缩状态已充分表示条件转移律；已知二元生成模型的精确 Bayes 也不能替代语音、图像、文本中的未知条件 law。

端到端资格仍须覆盖真实任务质量、完整推理/规划费用、Cell/owner 消费绑定和更新后的输入分布。完整策略集合求解器检验有限已知 law 上的全局选择，rank8 语音候选检验冻结表示下的读出估计，当前 HCSN 结果检验同族判别改进。应按各自数据和目标对接这三项。
