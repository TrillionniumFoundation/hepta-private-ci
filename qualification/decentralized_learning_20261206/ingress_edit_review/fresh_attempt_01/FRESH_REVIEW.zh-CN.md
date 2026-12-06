# Ingress 首轮 fresh：独立存储证据审计

## 结果与范围

**3,078 项检查全部通过，192 份 fresh 预测全部 bitwise 重放一致。** 本次覆盖全部 6 个模板、2 种分布、4 个固定方法和 4 个消息步幅；从保存预测独立重算 combined/A/B MSE、144 个保留性结果、144 个 paired differences 与 144 个消息陈旧度比较。没有模型 forward、head solve、refit 或候选重选。

父 fit 已发布 commit：`5b6aec2971b1a75e3132296e32867f23453e79c4`。父 candidate seal SHA256：`69a6526c0616442a11f01ecf8e311919a1c9fc56c58922b65c9a59b2c1a6c0ed`。审计重新核对全部 333 个父 seal 文件、fresh 的六个冻结研究源身份、12 份 fresh 数据的独立随机生成结果、每份预测 NPZ 的 hash、所选 head 与 artifact 身份。

审计脚本与 helper 的 SHA256、每个 fresh 文件 SHA256、执行回执 SHA256 均在完整 JSON 中。fresh 全状态没有保存，因此概率门槛仅核对原记录的有限性和阈值，不声称重新运行并验证物理状态。预测误差包络和 bitwise 重放分别记录；本轮两者均通过。

## 原通信频率下的改善

stride=1 时，三个方法在全部 6 个模板、两种分布上都比各自 frozen combined MSE 低，即 36/36 个固定配对有改善。下面是各模板 MSE 的等权均值，全部结果保留，未按结果剔除模板。

| 分布 | 方法 | stride 1 | stride 2 | stride 4 | stride 8 |
|---|---|---:|---:|---:|---:|
| ID | frozen | 1.515581 | 67.426591 | 851.228555 | 5276.517945 |
| ID | program16 | 0.187313 | 3.845361 | 34.876064 | 183.881916 |
| ID | random16 | 0.056301 | 1.042393 | 8.796902 | 47.864321 |
| ID | adjoint16 | 0.079770 | 2.625455 | 33.567319 | 214.234165 |
| OOD | frozen | 1.388468 | 62.436166 | 795.145518 | 4915.338925 |
| OOD | program16 | 0.182941 | 3.666166 | 33.732527 | 181.435851 |
| OOD | random16 | 0.061861 | 1.034065 | 8.758438 | 47.425154 |
| OOD | adjoint16 | 0.078002 | 2.660109 | 33.985533 | 216.487048 |

这个固定 16-candidate 比较里，random16 的六模板平均误差最低；program16 并未综合超过随机池或 adjoint16。此结果不证明随机搜索普遍优于梯度方法，也不把固定 16 步、固定超参数 Adam 作为充分优化 BP 的性能上限。三个方法的 hidden 生成成本不同，已在 fit 审计中分别列出。

## 消息减频不是无损压缩

对每个固定 template/distribution/method，stride 2、4、8 相对 stride 1 的 144 个比较中，**全部 144 个 combined MSE 都变差**。逻辑负载从每 episode 960 bytes 降到 480、240、120 bytes；当前证据不支持“以这些字节降幅无损获得同等能力”。这些字节也不是实测 WAN 吞吐或并发能力。

最极端单项是 seed 65203、ID、frozen、stride 8，combined MSE 约 26464.799，A MSE 约 52112.255。原概率状态门槛仍通过，其 mass error 约 8.34e-7。概率质量稳定与模型输出/读出稳定是两件事，不能将前者视作后者的证书。

当前所有 head 都在 stride 1 上训练。减频后继续使用相同 head，是已预先约定的通信干预；严重退化是这项干预的真实结果，不能临时重新拟合后覆盖它。未来若研究匹配步幅训练，必须用新的协议、单独计入拟合成本与全新 fresh 数据。

## B 保留性：stride 1 有 2 项失败，全部步幅有 44 项

保留性统一定义为：候选 B MSE 不超过**同一模板、分布和步幅**的 frozen B MSE+0.005。比较 3 个搜索方法、6 个模板、2 种分布、4 个步幅，共 144 项。

| 步幅 | 保留性失败 / 比较数 |
|---|---:|
| 1 | 2 / 36 |
| 2 | 11 / 36 |
| 4 | 16 / 36 |
| 8 | 15 / 36 |
| 合计 | 44 / 144 |

stride 1 两个失败分别为：

| 模板/分布/方法 | 候选 B MSE | frozen B MSE | 差值 |
|---|---:|---:|---:|
| 65203 / ID / adjoint16 | 0.006474 | 0.000813 | 0.005661 |
| 65323 / OOD / program16 | 0.332096 | 0.312740 | 0.019356 |

开发 validation 上通过 B 筛选并不保证 fresh 保留性，更不保证消息减频后仍保留。上述失败全部作为实验结果保留，未被归类成审计错误，也没有触发候选更换。只说“2 个失败”必须明确限定 stride 1，不能概括全部步幅。

## 数值精度边界

第一轮训练用 FP64 物理特征，validation/fresh 用 FP32 物理特征；baseline 冻结尺度很小，读出的 `slope/scale` 敏感性很高。首轮 fit 审计已经在读取这些 fresh 分数前指出此机制并固定了后续 calibration 协议。

因此，以上结果能支持“在指定部署算术下，允许的 hidden 候选与重新拟合 head 改善了表现”，但无法将全部改善归为增加信息容量或更好的记忆动力学。校准算术的后续实验应独立报告，并使用新的 fresh seeds，不能把它和本轮混合择优。

## 成本与统计解释

原 fresh 整体 wall 为 **88.839642847 秒**（含 imports），CPU user+system **88.533059 秒**。192 次 FP32 forward、196608 个 episode；0 backward、0 head solve、0 GPU、0 外部模型调用。全部计数与源代码预期及内外回执一致。

审计保存了所有模板内 episode paired differences 和描述性 normal 95% 区间。这些区间不把六个初始化模板变成大样本跨模型证明；不据此宣称普适 scaling law、自发 Neural Circuit、foundation model 或经济贡献已获验证。

完整表包括 `fresh_scores.csv`、`retention.csv`、`paired_differences.csv`、`staleness.csv`、`group_means.csv`。`group_means.csv` 同时提供先前三个模板、额外三个模板和全部六个模板，便于检查对已知模板的依赖。
