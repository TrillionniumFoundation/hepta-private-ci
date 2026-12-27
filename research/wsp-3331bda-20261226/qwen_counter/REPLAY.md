# 重算方法与对象边界

输入来自[完整检查点实验](../qwen_full/README.zh.md)的同一批 40 题、同一已封存执行。原件固定于 [Qwen 2fc0636](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17)，稀疏编辑固定于 [p50c 4d09ba6](https://github.com/RikiyaT/lm_understand-logs/tree/4d09ba6d6a7e891dd8063974dfe81b3d78e3494f/exp8_math/runs/p50c)。第 15、19 层分别写 65,260 和 64,928 个 BF16 词，合计 130,188。仅处理已公开的固定模型及合成题集，无新训练、候选搜索或原任务基准复现。

## 三份回执

| 回执 | 所需计算 | 能识别的量 |
|---|---|---|
| [counter.json](counter.json) | 从原件所在主机读取已有 96 个封存批次并重新分词，零次模型前向 | 自然贪心、在线提前结束、等时干预、首次分叉与停止时刻的可识别区间 |
| [forward.json](forward.json) | 48 个无缓存批量前向，核对首步摘要，强制给定真值或固定错误数字 | 规范两词元事件的数字集合、条件内容及答后停止分量 |
| [exit.json](exit.json) | 32 个额外生成批次，每批最多两步，前缀来自已有轨迹 | 在第 64 个思考词元后强制退出、交叉交换前缀与回答权重的探索性结果 |

原始重放入口逐词读取分词器词表大小，同一主机观测到 27 次查询消耗约 1.90 CPU 秒。原运行在产生回执前主动停止，实际回执使用 [fast.py](fast.py) 在开始时记下词表大小并在最后再次核对。原有判定、分片校验和分词器调用保持一致，回执同时绑定封装与原代码。20,800 次逐词调用的等价性在合成夹具中独立测试。

三者只保留统计量和完整性摘要，均不含逐题输出、词元序列、激活或参数。脚本在内存中处理这些材料。第二、三份回执自行加载固定原件，逐项核对两个原始张量和改写后摘要，各权重臂退出时恢复、检查原始字节。额外前向恢复后不再另作前向，原完整实验的跨进程首步校验用其收据核对。

## 只复核统计

在本目录用 Python 标准库运行。每次检查聚合恒等式、内容与停止分量相加、各类合计、八种阶段切换的边际、四个强制退出组合、程序来源和上游总分。没有分片时不能独立核实逐题分类。

```sh
python3 -B audit.py --anchor ../qwen_full/first.json --report ../qwen_full/report-extra.json
python3 -B check_exit.py
python3 -B triangles.py
python3 -B temporal.py
python3 -B response.py
python3 -B summarize.py
python3 -B -m unittest discover -s . -v
```

三份派生结果分别见[单时刻前缀](triangles.json)、[嵌套前缀](temporal.json)和[交叉响应](response.json)。可在研究副本中为相应程序追加 `--generate` 重算这些结果。只有重新搜索嵌套前缀的极值时需要 NumPy 和 SciPy，检验证书只用标准库。

## 从原始输入复算

先按相邻实验说明取得公开原件与补丁，并运行到 `probe.py extra`。以下命令在原先生成 `generation/` 的 qwen_full 工作目录执行，使用同一环境。脚本会拒绝分片缺失或摘要不一致。输出文件采用独占新建模式，每次使用新的临时目录。

```sh
D=$(mktemp -d)
python3 -B ../qwen_counter/fast.py "$D/fast.z"
python3 -B ../qwen_counter/forward.py "$D/forward.z"
python3 -B ../qwen_counter/exit_cross.py "$D/exit.z"
python3 -B ../qwen_counter/audit.py --ingest "$D/fast.z" "$D/forward.z" --folder "$D" \
  --anchor generation/first.json --report generation/report-extra.json
python3 -B ../qwen_counter/check_exit.py --ingest "$D/exit.z" --folder "$D"
```

若只运行过 `probe.py tokens` 而没有额外生成 `generation/first.json`，先在上游工作目录运行 `python3 -B first.py`。不同运行中的用时和收据摘要可能变化，应将新回执与同一次运行的输入绑定。各组结果仅以固定题集为条件。四种权重、多个预算、两种提示及衍生干预都没有增加独立题目数。
