# 追加式受保护 Heat Cell 原型

该原型在固定 Gaussian 参考分母上追加 logits 分子，使用闭式 margin 投影和 Schur 补线性求解修正指定输出，同时保留声明的保护坐标。实现、有限锚点证明、首次 digits 运行协议和输入按版本分别保存。

## 运行

依赖 Python 3、numpy 和 threadpoolctl。科学运行从当前目录读取相邻 `input/`，验证 `FREEZE.json` 中全部源码、协议及输入 SHA256，要求输出目录尚不存在。

```bash
python -B run_once.py --output-dir /tmp/heat_cell_new_run
```

每个运行保留 `result.json`，失败也写入。成功时生成两个实际参数载荷 `candidate_float64.npz`、`candidate_float32.npz` 和 `observations.npz`。Float32 代表参数存储精度，回放使用 Float64 累加。两种载荷都经过保存与读回后计分。

## 固定比较

原强基线的八 gate、十输出 softmax 系数直接复用，拟合次数为零。原始 Q24 gate 读出与平滑 Gaussian gate 读出分别记录。编辑目标由前20个训练错误样本产生，保护集为排除编辑样本后的各类前16个训练样本；测试数据仅在候选构造完成后计分。协议记录设计时已知的旧结果，因此没有把本次称为对整个研究过程未知的最终测试。

一次联合求解与同目标的两段条件更新都保留。六项独立有限约束检查覆盖了 margin 活跃集穷举比较、完整 Gram 与 Schur 求解对照、顺序组合、独立 cell 相加的干扰负例和退化输入拒绝；实测记录见 `UNIT_CHECK_RECEIPT.json`。

证明与数值实现的适用范围见 `APPEND_ONLY_HEAT_CELLS_ZH.md`。这组源码的首次科学运行通过既有 HeptaRuntime Colab 路径单独记录；结果文件和独立保存载荷核验随完成后追加。
