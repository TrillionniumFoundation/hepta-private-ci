# Credit-direction 程序与 TRAIN 结果独立审阅

审阅日期：2026-12-27。只读取 root 指定的源码、TRAIN 诊断结果与 synthetic FP64 资格；未运行新 GPU 实验、未改源文件或权重、未读取旧 worker test。

## 核验结论

程序正确比较了局部 ridge 提案与**全模型输出损失对所选 block 参数的导数**。100M 结果支持：在这 4 组训练输入、3 个层位置上，12 个 isolated body proposals 均为总损失的一阶下降方向，六个预定 alpha 中存在下降，而且 alpha=1 本身也全部下降。这是有价值的局部信用分配实证；不能扩展为所有训练样本、所有层、三规模、BF16 实际更新或长期 retention 的保证。

| 已核验项目 | 结果 |
|---|---|
| 参数规模 | 100,780,041 |
| 原 checkpoint 训练步数 | 64 |
| 本次训练／持久更新 | 0 |
| 采样 | 4 组、每组 observation/terminal TRAIN 各一行 |
| 层 | 0、12、23 |
| 总损失一阶下降 | 12/12 |
| alpha=1 shadow 损失下降 | 12/12 |
| 与负梯度的 cosine 最小／中位／最大 | 0.00676936 / 0.04264130 / 0.07362697 |
| 分 head 一阶下降 | drive 11/12；prediction 12/12；value 11/12 |
| 100M shadow 与 production objective 数值差异 | 被测点最大 0 |
| Shadow 恢复 | 12/12 精确恢复，原 checkpoint 文件 SHA 未变 |

949 参数 FP64 synthetic 资格中，central finite difference 与 autograd directional derivative 的最大绝对差为 **4.960201086673388e-13**，全部恢复检查通过。它验证诊断导数与 perturbation 逻辑，不构成真实任务训练成绩。

## 程序语义

`probe` 先以 no_grad 构建原局部 `_body_proposals`，随后只为这些模块的 weight/bias 打开 requires_grad。后续层仍参与损失对这些参数的链式导数；其他参数不作为求导目标。全局 autograd 只用作诊断 comparator，未用于产生训练提案或训练更新。因此本结果不改变原训练“无全局 BP、但有显式局部导数”的定义。

方向点积只覆盖被编辑列和 bias；梯度范数却包含**所选四个完整矩阵**的全部列。这等价于把未编辑列的方向置零，cosine 定义有效，但既不是“仅 active columns 的 cosine”，也不是“全部网络参数的全局 cosine”。代码的 `gradient_norm_on_selected_full_modules` 命名与这一范围一致。

临时 perturbation 对每个 alpha 都从同一 original_weight/bias 出发，而非在上一次 alpha 结果上累加；finally 恢复原列与 bias，随后逐 tensor 检查。数据集和原 checkpoint SHA、原训练源码 SHA 也有绑定。

## 实践与统计边界

1. 原权重为 BF16；诊断转为 FP32 shadow。曲线和导数属于 FP32 函数，不是 BF16 舍入指令的导数，也不能替代实际 BF16 编辑的接受/回滚/retention gate。
2. 只隔离一层的四矩阵列块与 bias，heads/input 固定；生产 step 还可能同时提出 heads/input 编辑。该诊断不证明联合 step 一定下降。
3. 训练索引是事先按两池等间距选取，只有 8 行、3 个深度、1 个 checkpoint。不能将 12 个相关提案当成独立总体试验或给出泛化成功率。
4. 总目标下降不保证各 head 同时下降；现结果确有 1 个 drive 和 1 个 value 的局部上升方向。全局共享优化与角色 retention 仍须分别验证。
5. 所有实际 loss/gradient 只依赖选定 TRAIN 行。但 `z[array][ids]` 会先解压整个 NPZ 成员再切片；因此代码支持“未使用 dev/test 标签计算”，不支持“其字节／数组从未物化”的更强表述。若下一轮要求存储级隔离，应使用选行读取器；本轮不改冻结诊断。

## 来源

- [credit_assignment_review.py](../../../tools/hcsn/rsi_stem_20261227/credit_assignment_review.py)，SHA256 `0046d9b56f54bcecab880026911fbd34aba2a89361eb68b33d805342faba8d33`。
- [CREDIT_DIRECTION_RESULTS_v1.json](CREDIT_DIRECTION_RESULTS_v1.json)，SHA256 `f02988267a151eb2ec42b72a946010bc1599ba320dfb8fd8b7f21e69289e1ae3`。
- [credit_assignment_qualification_r2.json](credit_assignment_qualification_r2.json)：FP64 synthetic 资格。
- [CREDIT_DIRECTION_INDEPENDENT_SUMMARY.json](CREDIT_DIRECTION_INDEPENDENT_SUMMARY.json)：本次独立聚合，未修改原始实验结果。
