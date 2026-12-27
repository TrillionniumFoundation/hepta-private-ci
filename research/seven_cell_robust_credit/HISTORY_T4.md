# 跨代记忆的独立 Colab 复算

[方案](VISIBLE_HISTORY_PROTOCOL.md) · [封存](HISTORY_LOCK.md) · [CPU 与 HIA 结果](VISIBLE_HISTORY.md) · [云端数值脚本](history_offer.py) · [原始结果](history_device.json) · [回收记录](history_receipt.json)

2026 年 12 月 27 日，HeptaRuntime 对这两份新面板另行安排一次 Colab T4 数值复算。提交次数 1，任务报告成功。脚本在 Tesla T4 上用 PyTorch 2.14.1+cu130 和 CUDA 13.0 计算 52428800 个 Q17 结果的十步递推与舍入。输入生成、累计权重与动作使用 NumPy 2.4.6。脚本两批合计墙钟 4.643948145 秒，峰值显存分配 324043264 字节。时间包含 CPU、传输和同步，未计资源申请和回收。

两批分别对照主机封存和计分产物。训练流、终评流、权重与动作互换流、七种策略各自的 C、R 和退步次数、每批四项互换差的总和与平方和全部相同。原始设备输出 1332 字节，逐字节核对平台清单、回收版本和独立摘要。无缺少的指定产物。停止状态为真，原分配已释放。记录只保留本次核验必要字段，不含凭据或私有路径。

两台主机均用 `python3 -B history_check.py` 核对回收结果，并运行 `python3 -B history_check.py --cpu` 由 NumPy 重新生成整个面板。该检查重算独立选择与交换统计，但共享数据生成模型。HIA 权重与两台主机上的控制轨迹另见 [history_native.py](history_native.py)。本次复现既不撤销 8 项互换失败，也不改变较早的 [lowerflow](lowerflow_provider.json) 申请状态。后者沿原身份核对仍缺分配记录，未重复提交。Kaggle 此次三项资格查询均为 HTTP_ERROR。
