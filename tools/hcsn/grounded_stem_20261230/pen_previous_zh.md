# 同一份真人笔迹上的旧权重对照

从原仓 [HCSNPD01 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fad954b410ee4e7e320c9e6880d1243e584e5a3a/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md) 指向的 10,664 字节权重读回原 Rust 标量分类器。先检查 8 条原始参考的首选、脉冲数和分数误差，再在同一 PEN8RAW1 的所有 3,498 行前向。旧权重来自仓库既有的 GPU 导出，单独作为历史对照。本轮未训练它，也未将其分数输入新权重。原仓已用过这些测试行。

| 分类器 | 正确 | 准确率 |
|---|---:|---:|
| 旧 HCSNPD01，原仓 Rust 标量前向 | 2,880 | 82.33% |
| 本轮手绘库，用动态时间规整 | 2,811 | 80.36% |
| 本轮手绘库，双状态、θ 和 HIA | 2,763 | 78.99% |

历史模型单独正确 572 条，新手写模型单独正确 455 条。两者在不同样本上各有长处，不能据此假设能够在看不到标签时选对模型。重新生成的手写预测和动态时间规整预测分别与先前冻结的整数输出摘要一致。[数值与混淆矩阵](pen_previous_results.json)。输入归属、引用和复用范围见[手绘权重实验](pen_zh.md)。

在本目录按 [HIA 环境](interfaces.md) 与 [Rust 构建](native_cell_bundle.md) 配置，令 source 指向含上述固定版本 codex-rs 的工作树，运行 `python pen_previous.py "$source" "$data/pendigits.tes"`。无需 GPU。