# 第七批主线补读与模型选型

范围为 ea65d299f50bd84cd75d0a80c7385edaaef4072e 至 91a97a6da6c117432035baf10b6a0a8ffdcd7e55。[清单与核验结果](main_delta_finite.json)记录 19 次提交的净新增 122 个文件，118 个不同 Git 对象，去重 12469752 字节。逐个对照 Git 标识并解码，核查 75 个 JSON、12 个 JSONL 共 5429 行和 19 个 Python 语法树，无格式或身份失败。相同内容只计一次体积。复核可在本目录执行 `python3 -I -B main_delta_finite.py "$REPO"`，需要两次提交在本地可读。计数按补充区间，不能与跨历史库存直接相加。

- [均值流论文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91a97a6da6c117432035baf10b6a0a8ffdcd7e55/research/ndu_portfolio_continuation_20261229/hcsn_mean_generator_theory_v1/HCSN_MEAN_GENERATOR_THEOREM_V1_ZH.md)将固定外部输入的单通道仿射演化与随机生成元分开。K=2 与 K=4 可有相同均值而不同平方场。我们的手填脉冲与物理读出相符，仍无法从平均分或相同输出恢复唯一跳跃噪声。实际反馈、更换策略和非线性读出都须另核。此处不改变输入条件化双状态主干的选择。
- [固定有限样本协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/91a97a6da6c117432035baf10b6a0a8ffdcd7e55/research/ndu_portfolio_continuation_20261229/finite_benchmark_census_ndu_v1)只冻结了 30 项均匀权重。八个 generation slots 和一次 setup 分开计费。计算应保留未观察项的原权重与支撑，合并不同细胞时还要加入细胞间方差。未执行的新调用上限不能算模型成绩，未知主机成本不能记成零。
- [有限跳跃资格](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/91a97a6da6c117432035baf10b6a0a8ffdcd7e55/research/ndu_portfolio_continuation_20261229/finite_state_jump_ndu_qualification_v1)有八个小模型、48 个全局比较和另外 60 个案例。原 4218 项读回检查未增加案例数。原始 96 位 Decimal 的 3725 次动作反求都在固定试验内，原始记录仍保留 roundoff_bound=null。归档残差小不能单独推出严格数值界，更不识别真实干细胞的收益过程。

两项理论、一次小模型计算以及这些正式材料的身份、评论和发布记录构成本次净差。没有新三档主干模型、外部授权任务或持续改进的验收记录。新增主线内容未改写本研究分支的基线。
