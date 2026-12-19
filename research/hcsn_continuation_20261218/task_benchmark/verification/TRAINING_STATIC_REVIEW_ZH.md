# HAR 训练保存结果验证器：独立静态补充审阅

日期：2026-12-18（America/New_York）。本次补充审阅 `verify_saved.py`、
`dataset_receipts.py`、`record_checks.py`、`neural_records.py` 和
`ridge_records.py`，结合已经审阅的 `audit_common.py` 与冻结科学协议。
源字节和 AST 解析见同目录 `TRAINING_STATIC_REVIEW_SNAPSHOT.json`。
本次未导入 Torch，未运行训练、拟合、解析算子或保存结果验证器。

**训练原始记录验证器静态就绪。** 此结论表示可用于随后保留的科学结果，
不表示训练已经完成、某模型获胜或原始结果已经通过。之前资格验证器的
独立审阅与冻结字节保持不变。

## 计数、选模与测试边界

神经模型验证器按完整 epoch 和已做的部分 batch 分别核对 update、forward、
backward、validation 与 examples 计数；允许异常发生于 forward、backward、
update 之间，不能据此把已做步骤抹去。每 epoch 排列哈希与固定 seed/epoch
规则对应。验证集选模顺序是宏 F1、交叉熵、最早 epoch，与科学 runner 一致。
五项首次阈值费用由保留的 epoch 历史重算，未达到的阈值保持缺失。

测试只允许完整训练和选模之后启动一次。存在完整测试指标时，启动次数须
恰好为一；保存的 logits、labels、subject 和 window index 用于重新计算
交叉熵、混淆矩阵、宏 F1 和准确率。部分完成和未启动模型保留独立状态，
不混入完整 seed 的比较。完整面板顺序与冻结的 seed 轮换相符。

空 epoch history 现在也核对实际存在的 rolling 或 best checkpoint 的哈希。
这只是文件身份检查；不加载 pickle/Torch checkpoint，也不重新运行网络来
证明这些权重生成了已存 logits。

## 数据与 ridge

数据审阅按冻结 package 哈希、subject 划分及窗口数量核验；仅用训练集合
重新计算 FP64 均值、总体标准差和标准差下限。测试标签可在实验结束后的
离线审计中使用，不能回流到选模或训练。此验证器没有训练或更新入口。

ridge 检查 lambda 顺序、验证集选择、训练 Gram/RHS 形状、截距不正则化、
归一化矩信息，以及各保存解的正规方程相对残差。保存的候选 logits 用于
重算验证指标，测试解须等于已选解。若候选尚为空但 `fit_arrays.npz` 已存在，
现在仍读取并审计已完成的矩阵阶段。没有重新解线性系统。

V1 未保存逐样本随机特征，因此无法由这些原始文件独立重建 Gram/RHS；
残差通过说明保存的矩阵与保存的解相容，不证明上游特征来自声称的权重。
训练中在线损失、计时和未保留的中间张量也只核对收据一致性。

## 身份、费用与中断

协议、科学 manifest、已通过资格 summary、实际环境和源前后身份均有绑定。
准备阶段的恢复、导入和数据处理费用计入同一 480 秒预算；阶段费用非负、
elapsed 包含关系和超时报告分别检查。过去耗时无法由保存数组重新测量。

`preparation_receipt` 缺失现在明确造成 protocol-compliance 检查失败；
不会因为费用记为零而把必需准备记录的缺失视为合法。完整记录与科学成败
仍分别报告，不能把完整失败记录的审计通过解释为训练成功。预算是已冻结
阶段边界上的软检查，provider 的 600 秒上限另外记录；本审阅没有扩大它。

## 结论范围

三项此前发现的边界遗漏已闭合：必需准备记录缺失、零完整 epoch 的已存
checkpoint、零候选时已存 ridge 矩阵。没有剩余阻断该固定协议记录审计的
静态问题。随后必须针对真实保留结果执行此验证器，并保留负面或未完成
科学状态；静态审阅不能替代那一步。
