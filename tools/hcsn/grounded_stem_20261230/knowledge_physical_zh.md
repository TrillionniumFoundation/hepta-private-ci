# 实体知识子体与两跳回放

[冻结方案](knowledge_design_zh.md)提出了一个待执行的物理接口。这里在新恢复的 CPU 环境实现，并且从第一跳输出构造第二跳事件。0.1B 供体使用 24 层、1,024 宽度。源权重的全部顺序字节与 [三档摘要](scale_results.json) 一致。手填 197 个地区与 607 个实体的词典由宿主提供，HCSN 权重承载关系。没有梯度或外部向量模型。

1. 从已重新生成的母体重建四角色 940 列，保留已有物理行 [77,1017)。分配 77 个输出行，构建新的空白版本，按写时复制分裂。此分支与 988 列进度预测分支均从上游产生，不能把它们的容量相加。
2. 将 1,182 个关系槽的 13,002 个非零符号直接赋给第一层输出。全深度冷事件读回 78,309 个有符号整数，逐项一致。全表最大取整残差约 0.000293。原 955,980 个整数和 129 个 ACT 探针的两种摘要均保留。冷事件最终隐藏层中原表和 ACT 所在的 947 维对重排和编辑均零位漂移。撤回及再写的全模型摘要一致。
3. 对 1,017 个冷事件读逆首都槽，得到 187 个有效单值国家地址。由该结果重新编码事件执行另一次 24 层前向，读取洲、货币、语言 561 个槽。与独立 JS 解码的地址及输出摘要相同。每跳重置，未测在线自然问题下连续热状态。各层变换和查询地址生成的区别见 [实现](knowledge_physical.py)。
4. 用实体读回的文件代替解析投影，再跑三份原始评测，全部计数与[首次留出](knowledge_first.json)相同。World 正式子集 62/536，作答 112。拒绝晋级。该复核使用已知样本，不能作为第二次独立留出。评分中的文本解析和寻址在宿主，外部两跳问答基于扫表缓存，另行验证的 187 次复访只证明实体路径可达。

在本目录运行。按 [接口](interfaces.md)先准备固定 VM 和仓库环境，WEIGHTS 为 scale_replay 导出根，OUT 为新建空目录。G、W、C 分别指向[三个原始 Git 对象](knowledge_sources.json)的本地文件，必须保持原始字节，尤其是 world 的非法 UTF-8 序列。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c knowledge_physical.sha256
node knowledge_cli.cjs export "$OUT/field"
python3 knowledge_physical.py "$WEIGHTS" "$OUT/field" "$OUT/read" > "$OUT/physical"
cmp "$OUT/field" "$OUT/read"
cmp "$OUT/physical" knowledge_physical.json
node knowledge_cli.cjs score "$G" "$W" "$C" "$OUT/read" > "$OUT/score"
node knowledge_physical_check.cjs "$OUT/score"
```

[收据](knowledge_physical.json)来自 Python 3.12、NumPy 2.3.5、单线程 OpenBLAS。其他数值环境需单独验证取整残差和摘要，不能忽略差异。
