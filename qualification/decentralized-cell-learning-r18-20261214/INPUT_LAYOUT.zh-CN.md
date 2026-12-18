# R18 冻结输入目录的准备

R17 发布树复用 R13/R15/R16 的历史输入。R18 最初已冻结的源代码逐项核对完整
离线 manifest，并直接读取 `fast/inputs/cases.npz`。因此先把相同输入字节准备
成它要求的离线目录，再执行 R18；这个步骤不更改任何算法或旧结果。

在 R18 根目录执行：

```bash
python prepare_inputs.py \
  --fast ../decentralized-cell-learning-r17-20261214/fast \
  --direct ../decentralized-cell-learning-r17-20261214/direct \
  --output /tmp/hepta-r18-inputs
```

输出目录必须尚不存在。准备器先检查原 Fast/Direct manifest 的固定 SHA，
解析已发布的历史路径或已有离线镜像，读取并核对每个原始字节，然后创建独立
目录。它将相同 Direct manifest 另放到 `direct/FROZEN_DIRECT.json`，供 R18
冻结入口检查；不会重写源 manifest 或恢复源文件中的换行。

准备成功后，R18 稀疏状态资格命令为：

```bash
python sparse/run.py --mode verify \
  --fast /tmp/hepta-r18-inputs/fast \
  --direct /tmp/hepta-r18-inputs/direct \
  --output /tmp/hepta-r18-sparse-verify-new

python sparse/vector_v2/run_vector.py --mode verify \
  --fast /tmp/hepta-r18-inputs/fast \
  --direct /tmp/hepta-r18-inputs/direct \
  --output /tmp/hepta-r18-vector-verify-new
```

prepare 阶段不运行状态内核、模型、计时或云任务；实验数为0。
`PREPARATION.json` 是全部文件写入并回读成功后才写出的成功记录。文件系统
故障仍可能留下部分输出目录，应保留该失败并改用新的输出名，不能将部分目录
当作成功输入。原始运行的结果保持原样，复现使用独立输出路径。

`direct_inputs.zip` 仅含原 Direct manifest 声明的文件及根 manifest，采用
固定 ZIP 时间戳。容器 SHA 可与旧 archive 不同，每个执行输入的原 SHA 不变。
R18 专用的 manifest 镜像只放在解包目录，不篡改原 archive 成员集合。
