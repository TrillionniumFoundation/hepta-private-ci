# 无损输入与切片核验

训练端只需要 Python、NumPy 和 PyTorch。主机需要同级 [E6 输入和评分器](../e6_protect/README.md)、公开检查点和固定源码，使用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。每一步均可在离线环境运行。禁止用已存在的目录覆盖封存。

## 数据如何装进单个程序

直接压缩源数组需要 573,610 字节。利用公开 E6 的 CTMC，复现过程只需 12 张唯一的自有转移表、初始质量、可见观测的似然与日程索引、阈值掩码、公开特征、目标分数、合法掩码及原始四个头部张量。主机固定行次序，用独立 multiply 和 add 运算按顺序归约，重建 672 行的三个状态版本。与源推理器按原 BLAS 顺序计算的相同特征比较，本轮有 47,047 个 binary64 元素的位表示不同，正数位型作为整数相减后的修正量落在 [−8,8]。

`prepare.py` 把整数修正逐值无损保存。训练解码端重做相同的有序运算并加上相应位型差。阈值版直接交换列，第四组不改变输入。训练前按完整数据集核对每个数组的类型、形状与原始字节，摘要不匹配立即退出。抵达训练程序的数据全部仍为原始精度，只有索引、布尔掩码和整数修正使用窄存储。训练程序不载入独立评价模型或新世界。

- 目标数组集合摘要为 `52e5a145099fe1c055f8f0b0be4f68386ed6219671a160c27f00cd2e3e2a0ee9`。
- LZMA 无损包为 182,000 字节，SHA-256 为 `45767cceedcf3b1e1c374726e27990addea2fa7a968d5fd31af2811f9a434bcc`。以 Base85 嵌入后低于单次 262,144 字节上限。
- [首轮摘要](attempt1.json)记录 236,389 字节的最初程序。T4 在解码成功后，在确定性执行条件下的 `median(dim=1)` 行停止，CUDA 回执确认带索引输出的中位数没有可用的确定性实现，未取得模型输出。错误流摘要为 3c62310f50711aa920b41f3670f7652f6d942327ea45df424ec4e78ef169e8c3。下一次保持 `torch.use_deterministic_algorithms(True)`，用 `sort(dim=1).values[:,(N-1)//2]` 取下中位数。压缩输入逐字节一致，次数、精度与目标不变。这处修改后的单文件为 236,399 字节，SHA-256 为 `369b627539feb1ae98c77de34b80769033d6473ed047dc20a58f7d4390dd990e`。

## 只验证已发布结果

在本目录运行以下命令。`verify` 无需安装 PyTorch。

```bash
python3 -B -m unittest -v test_torch test_replay
python3 -B run.py verify
python3 -B behavior.py | cmp - behavior.json
python3 -B tables.py | cmp - TABLES.md
```

`slices_XX.json` 每个文件是一个 Base85 字符串。按 `seal.json` 的 `parts` 顺序核对各文件 SHA-256、解码并连接，连接后的摘要须等于 `output`。连接的原始内容为仅含两个数组的 NumPy ZIP，`receipt` 是 UTF-8 JSON，`weight_xor` 是比特残差。若需导出原始文件到一个不存在的目标路径，可执行 `python3 -B run.py unpack --npz reconstructed.npz`。解码不允许加载 pickle。切片分片不含上游完整模型、输入行、预测细节或设备路径。

`weight_xor` 的维度为 7×4×48×43，顺序见 `train.METHODS`、`train.GROUPS` 和 `train.COLUMNS`。轴末尾用零补到相同列宽。把公开原始 W1 的每组切片在相同位置补零，将其 binary64 位型解释为小端 uint64，与残差按位 XOR，得到合并后新切片的完整 binary64 位型。它避免了浮点加减抵消的二次误差。核对所有切片拼接字节与 `weight_sha` 相同，空白组和填充区域的每个位都必须不变。

`verify.py` 把这些列写入内存模型副本，压缩编码后重新加载。恢复切片并与原始规范模型字节逐项比较，以确保保护区不变。再用独立 CPU 算子核对四个损失与梯度量、完整动作读出、CPU 双精度直接解，以及 [整数目标差界](CERT.md)。最后才由 `serve.py` 生成固定留出世界并按两律评价。文件指纹、版本或浮点环境改变时，逐字节检查可能拒绝复现。

## 单独重训

在本目录用 `python3 -B prepare.py local_transfer` 新建一次性工作目录。只在具备训练依赖的环境中，从新建目录运行 `python3 -B standalone.py`。程序自动优先 CUDA，也支持显式 `E6_DEVICE=cpu`。另一个入口是指定 `E6_INPUT` 为生成的 `input.npz.xz` 并执行 `train.py`。输出路径默认为当前目录 `result.npz`，可用 `E6_OUTPUT` 指定新路径。训练只创建这一个文件。以打印的 `output` 摘要校验回传，保留另一次运行的时间和环境信息，不得代替原训练回执。

若要单独评估重训件，在主机指定一个独立空目录 `$out`，使用训练程序打印的 SHA-256。

```bash
python3 -B run.py seal --dir "$out" --manifest local_transfer/input.json --npz local_transfer/result.npz --sha "$digest"
python3 -B run.py dev --dir "$out"
python3 -B run.py score --dir "$out"
python3 -B run.py verify --dir "$out"
```

`dev` 仅读旧训练种子的前四个世界进行端到端接口检查。真实评分按固定新种子重新生成世界。任何不同的求解后端、硬件、精度和计时均应以独立记录报告。若原训练程序再次运行，计时信息本身也会改变整包摘要。
