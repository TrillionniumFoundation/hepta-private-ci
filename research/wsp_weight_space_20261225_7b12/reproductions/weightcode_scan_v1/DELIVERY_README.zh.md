# WeightCode SCAN 复现包说明

`source/WeightCode_SCAN_Source_20261225_7b12.zip` 包含本轮执行前冻结的完整官方源码、指定公开 checkpoint/session 和 SCAN 数据。`analysis/SOURCE_FREEZE.json` 固定了 585 个文件的 SHA256 和原执行路径。`execution/` 保存完整执行日志、三个修改后参数对象、父模型预测和全部结果；`analysis/` 保存协议、驱动、报告和图表。

本包保留原始执行记录。原驱动中的绝对路径和排他 `RUN_INTENT.json` 属于那次执行身份；不把修改路径后的新运行伪装为原执行。重新进行推理应另建目录、冻结新路径和环境、建立新的运行身份并单独计费。报告中的本轮成本来自已经保存的唯一执行。

只检查交付完整性可执行：

```bash
python verify_delivery.py /path/to/WeightCode_SCAN_Result_20261225_7b12.zip
```

此检查只读取 ZIP、JSON 和 SHA256，不导入模型代码，不执行权重程序，不重跑 forward。它不构成新的模型质量实验。`DELIVERY_MANIFEST.json` 列明包内其余每个文件的大小和 SHA256；该清单不包含自身，整个 ZIP 的 SHA256 在外部交付回执中记录。

所有模型与样本均来自固定版本的公开 WeightCode/SCAN 材料，不含 Pocket4 私有数据。上游许可证随原源码保留。公开 Git 提交只保存驱动、协议、哈希、聚合结果和图表，不再复制模型权重及样本。
