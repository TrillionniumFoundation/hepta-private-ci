# 194 个历史检查点和 MOSI 开发集的两层去重

本轮增加 194 个不同 Git 对象，16,866,183 字节。从 PyTorch ZIP 容器按编号读取独立存储块，核验 2,754 块共 15,663,608 字节。按各包内有序的「编号、长度、块 SHA-256」计算签名。整个过程不加载模型、不解析 pickle、不执行原程序。两个容器若只有元数据不同，编号存储仍可能完全相同。反过来，存储相同也不能证明它们具有相同布局、运算逻辑或行为。

| 项目 | 外层身份 | 不同有序存储签名 | 编号块数 |
|---|---:|---:|---:|
| SHD，含 [CPU](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d08aeb11e9f1aa7220022be2b212a013734d4e96/qualification/hcsn_shd_cpu_8559/runs)、[融合版](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fd85e43fd154c620d776cf51440f16fd50cad284/qualification/hcsn_shd_cpu_8559/fused-runs) 与 [GPU](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15bc4cc6889bad22aa037eec1c9232e0e58dd366/qualification/hcsn_shd_rtx4060_8559/runs) 历史记录 | 54 | 54 | 714 |
| [MOSI 复现实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/mosi_fresh_raw/models) | 49 | 43 | 738 |
| [历史试运行](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/010069a9574a328c8358e9f1c72dca55289f9641/qualification/hcsn/evidence) | 91 | 46 | 1,302 |
| 合计 | 194 | 143 | 2,754 |

## 找到选择记录对应的实际权重

交叉读取此前已核的 36 个开发记录 R10342 至 R10377，覆盖 12 个实验臂、3 个种子。每个记录有三档选择，共 108 个选择引用。用归档 SHA-256 逐条连接，这些引用正好指向全部 49 份实物。三种原始特征岭回归各有 9 次引用、3 份不同容器、1 个有序存储签名和 1 个开发集视频 MAE。样本量和统计独立性不能从引用次数推断。

下表在各档对三个种子的已存视频 MAE 取等权均值。越低越好。这里没有重算原始预测或观察新的留出标签。

| 方案 | 15 档 | 60 档 | 180 档 | 不同存储签名 |
|---|---:|---:|---:|---:|
| 原始全特征岭回归 | 0.990130 | 0.990130 | 0.990130 | 1 |
| 原始文本岭回归 | 1.006510 | 1.006510 | 1.006510 | 1 |
| 原始声画岭回归 | 1.383150 | 1.383150 | 1.383150 | 1 |
| fp_h | 1.029490 | 1.029490 | 1.029490 | 3 |
| fp_h_text | 0.957458 | 0.957458 | 0.957458 | 3 |
| fp_h_av | 1.353862 | 1.353862 | 1.353862 | 3 |
| fp_h_shuffle | 1.324464 | 1.324464 | 1.324464 | 3 |
| fp_r | 1.037747 | 1.037747 | 1.037747 | 3 |
| random_h | 1.245106 | 1.245106 | 1.245106 | 3 |
| bp_h | 1.029550 | 0.979215 | 0.959501 | 8 |
| transformer | 0.982259 | 0.967454 | 0.951823 | 9 |
| transformer_text | 0.911426 | 0.899351 | 0.899351 | 5 |

fp_h 比打乱隐层监督、随机隐层和只使用声画的对照在三个种子上都更好。全模态 fp_h 同时在三个种子上都落后仅用文本的 fp_h_text 和原始全特征岭回归。改用汇总 MSE 也保持这一方向，三者分别为 1.548460、1.382774 和 1.398215。仅凭前一组优势不能推出跨模态融合有效。若将此架构作为干细胞候选，至少应在相同输入、相同开发选择程序和独立留出上复核相对文本臂及原始特征基线的增益。

[实验范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8df68fd1b14e75b837d37576419e4697482298c/qualification/hcsn_sustained_20261128/mosi_fresh_raw/PROSPECTIVE_REPLICATION.md) 说明这次复现使用已研究过的同一公开群体以及上游提取的文本、声画特征，包含预训练 BERT 的依赖。这里的原始特征指提取后的输入。上述 49 个模型属于这次复现实验，不能替代历史首轮未取回的模型，也不支持从原始音视频直接生成语义的结论。

## 复核方式

默认重读 194 个检查点和 36 份开发报告。附带结果采用回执模式，沿用下载时对每个容器、编号块和字节签名的核验，另用 Python ZIP 读取器复算其中 8 个选择，并重读 36 份开发报告。回执模式需缓存 P330、P333、P336、P347、P350、P353、P356、P362 和上述报告。只检查载荷层的签名不等同于恢复有明确参数形状的网络。

~~~sh
python3 -I -B history_storagepanel_index.py ledger.jsonl history_batches_9366.json --output storage_map.json --inventory storage_gaps.json
python3 -I -B history_storagepanel.py storage_map.json cache
python3 -I -B history_storagepanel.py storage_map.json cache --receipt
~~~
