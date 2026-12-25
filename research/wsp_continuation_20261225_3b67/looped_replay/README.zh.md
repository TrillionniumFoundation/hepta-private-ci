# LoopedWSP 官方权重的独立机制复现

2026-12-25 通过 Hepta Compute 在 Colab CPU 实际完成并回收工件，资源释放已确认。
上游是 [LoopedWSP](https://github.com/mbzuai-oryx/LoopedWSP)，固定 commit
`ced6af4f31c0d603ac51f739b59ab1c23e9a724b`；[论文](https://arxiv.org/abs/2612.41432)
于 2026-12-24 提交，属于预印本。

`SOURCE.py` 是实际执行的单文件封装，嵌入官方 MIT 源码和权重，解包后执行固定评估。
逐文件来源见 `UPSTREAM_MANIFEST.json`；许可证保存在 `upstream/LICENSE`。
执行源 SHA256：`75e72f33fee90dc3c1ae56ec89161d477ff3a5e5a28e82870e0290e75121ad83`。

| 固定实验 | 结果 |
| --- | --- |
| 边长 7、11、15、30 的迷宫，各两个固定 seed | 官方 grid 8/8 合法且最短，与独立 BFS 相同 |
| 边长 7、11 的完整官方 generic 执行器 | 4/4 与 grid 结果相同 |
| 同八个迷宫，只运行一个循环 | 0/8 完成有效路径 |
| Hanoi 3、6、10 个圆盘 | 3/3 合法最优，分别 7、63、1023 步 |

实际 NumPy 2.4.6、Python 3.13.18；墙钟 6.995700328 秒、CPU 6.759538459 秒。
梯度步骤 0、Agent 新发现轨迹 0；官方源与权重运行前后未变。
本次属于已写权重的机制复现，未重做论文全基准、最大尺寸、Agent 搜索或 BP 对照。

从新的空输出目录用 Python 执行本目录 `SOURCE.py`，需要 NumPy。输入在运行前固定；
`results/INPUTS.json` 保存实际任务，其他结果保持原始 UTF-8 字节。未改变生产 checkpoint。
