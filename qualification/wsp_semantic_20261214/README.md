# Hepta Neuron 权重编程研究 R18

2026-12-14。接续 [R17](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/179744d7162a99509504be3cf490b7bb064a10fb/qualification/wsp_conditional_20261213)。本分支记录本轮逐项完成的验证，后续提交加入实际模型分析、原生实现与消融。生产模型与交易控制未采用本分支产物。

## 新增的独立实跑

### WeightCode 的规则安装

按 [WeightCode 源码](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a) 的 `reproduce scan` 入口，从公开模型、程序与原始 SCAN 文本重新构建。先阅读发布程序，再在独立 Linux 目录执行。使用 NumPy 前向，没有重新调用论文中的语言模型，也没有使用梯度。

程序修改 803,975 个参数中的 257 个。新命令为 2,568 条，原件答对 0 条，改写后答对 2,563 条，即 99.8053%。旧命令为 1,000 条，原件和改写后均答对 996 条，逐项没有新增错误或纠正。重建子模型摘要与作者发布的 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0` 相同。

这项实跑复现了把明确语法规则写入已有组合计算的效果。它没有引入新的市场观察，不能直接作为金融方向预测改善的证据。下一步的分层消融和重新定位检验将单独记录，不混入上述原始复现。

完整汇总见 [weightcode_scan.json](results/weightcode_scan.json)。上游论文仍为预印本，结果级别与本次独立运行分别记录。

### Colab 与 Kaggle 的同源 Qwen 复算

R17 提交的 Kaggle 任务已于本轮完成并收取。它与上一轮完成的 Colab 任务执行相同冻结源文件，校验同一 Qwen3.5-0.8B 模型版本、两张 BF16 修订矩阵与同一 MATH-500 数据。

七组权重包括原件、完整编辑、仅第 15 层、仅第 19 层、反号、平移与恢复。每组 500 条逐题记录的六项统计在两个平台上逐项相同，合计 21,000 个统计值相同。两个环境的 Torch 与 Transformers 版本不同，均使用 T4。恢复后的结果与原件相同。

这里测量给定标准前缀时答案后缀的条件概率，不能替代自由长推理的正确率。本轮新增的长生成任务尚待独立结果，不计为已完成。

数据与执行摘要见 [kaggle.json](results/kaggle.json)、[kaggle.receipt.json](results/kaggle.receipt.json) 和 [cross_provider.json](results/cross_provider.json)。独立核对程序为 [verify_cross.py](cloud/verify_cross.py)，需要两个运行的原始 JSON 输入。

## 本轮源版本

| 对象 | 固定提交 |
|---|---|
| Hepta Neuron / NDU | `03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa` |
| HeptaRuntime | `8da8ca25a59c186c155d9456ae17bd3836e53dd5` |
| HeptaTrader | `ffec655e69c610e0c4af41c00e3565e84edeb940` |
| WeightCode | `297c24db4b63c09a78d3552ac5f90865eaf95c9a` |

正在处理的三个关键问题是状态的时间与信息契约、NDU 即时效用的截断定义，以及实际权重到真实轨迹的验证绑定。完成代码和实验会在本分支后续提交中附上对应结果；尚未解决的收益迁移和独立前向观察不会被列为闭合。
