# HIA 时序算子原转录离线复算

## 结论与范围

`run-v1/REVIEW_RESULT.json` 为 **PASS**。本轮没有生成新实验数据，也没有加载
或调用 HIA 共享库。复核只读取既有 `build-v1`、`one-step-v1`、`trajectory-v1`
及其冷子进程的源码身份、输入计划、调用前后字节与结果。

复核脚本由原内核作者另行实现，未导入原 generator、原 Fraction 消元函数、
原检查脚本或 native caller。因此这里的“独立”指算法与执行路径独立，
**不代表独立调查者、独立第三方实验或新增统计样本**。另一个代理的数学
合同复核位于相邻 `hia_temporal_review/MATH_REVIEW.json`，与本报告分开。

## 已核对的原始记录

| 项目 | 原记录离线复算结果 |
| --- | ---: |
| 原始 native 调用 | 1,524 次全部消费，无漏项、重排或补造 |
| 成功输出坐标 | 40,058 个逐一等于新的 Fraction 参考 |
| 拒绝 | 44 次均由独立 ABI 分类判为非法；所有 buffer 字节不变 |
| 正半舍入点 | 82 个 |
| 负半舍入点 | 79 个 |
| 零时间调用 | 56 次，状态字节全部不变 |
| 多步向量误差界 | 1,536 个精确平方误差比较全部成立 |
| 冷续接 | 159 步所有输入、输出、游标、累计时钟一致 |

新参考直接在物理量单位上构造二维矩阵的 Fraction 逆式。原资格化使用
Fraction 行消元，原 HIA 使用带 64 位范围约束的整数公式和负余数 floor 修正。
新参考不复用它们的执行代码。

单步复核同时检查二维舍入误差平方不超过 `1/(2*S*S)`、输出球范数、输入
保留、成功返回长度与拒绝状态。guard 项仅核对原日志记录的检查值为真；
离线审查没有重新观测当时的进程内存。

## 轨迹误差、时钟与 checkpoint

原 256 步、6 块不均匀时间轨迹的实数 BE 参考被重新逐步计算，不从原结果
读取中间参考状态。误差界使用正时间 `qbar=1/(1+lambda*dt)` 和 `1/S` 余量；
零时间不增加误差。最大实际向量误差重算为 `1.3457158699082317e-7`，最大
递推界为 `6.16672312784144e-7`，与原 JSON 数值相同。

checkpoint 的状态字节、游标 97、累计 ticks、计划哈希和库哈希均与原父
轨迹相应位置一致。冷子进程的每一组原生输入与输出均与父轨迹后缀相等，
且累计时钟最终仍为 31,360 ticks。

## ODE 误差分离的第二种复算

离线复核将 mpmath 精度提高至 90 位，并用实数衰减、正弦、余弦计算连续
ODE；原控制用 80 位复数指数。每一层未舍入 BE 端点则用新的 Fraction
逐步递推计算，未调用原控制的复数幂公式。

十层细化的原生终态、定点误差界、BE 端点、BE 与 ODE 距离、native 与 BE
距离、native 与 ODE 距离，以及最后三项误差比全部与原报告一致；分别核对
原报告的 60、50、40 位十进制表示。

这一结果复核了既有数值与误差区分，没有扩展到任意未量化输入、任意 ODE
或下游学习收益。最细网格中的约 `0.00322936` BE 离散误差仍存在。

## 身份与原始证据保护

复核先检查原 artifact manifest 中 66 个文件，再逐阶段检查当前源文件
与当时源码快照的哈希。还核对生成 HIA、真实对象、库和 B3 输入收据，
以及新机械复制入仓库的 `.hepta` 文件。复核前后整个原证据目录的文件集合
和哈希保持一致。新脚本、脚本快照、命令、输入哈希和结果只写入本审查目录。

机械复制文件为 12,118 bytes，SHA-256 保持：

`a9e74e318b19f5c6c8ee0367184856069dc51935781194e6713c212ac009eba2`

复制没有改变四个冻结构建源，也没有重新构建或执行 native。相应收据在
`MECHANICAL_COPY.json`。

## 复现

```bash
python -B /workspace/scratch/1d6dbe589671/continuation_20261220/hia_temporal_independent_review/review_native_transcripts.py --source /workspace/scratch/1d6dbe589671/hepta-research/research/seven_cell_audit_20261220_continuation/hia_temporal --evidence /workspace/scratch/1d6dbe589671/continuation_20261220/hia_temporal --output /fresh/offline-review
```

`/fresh/offline-review` 必须尚不存在。此命令只重读原转录，不执行原生库。
