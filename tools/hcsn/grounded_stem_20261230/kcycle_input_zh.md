# 在任务组合与评分前封存感知输出

先在 ai395 用 520ed306 的物理父件运行 `python3 -IB kcycle_routes.py "$PARENT" > kcycle_routes.json`。已核验 3d27fff5 子代的完整摘要，冷读 1,017 行并对每个城市请求注入一处符号损伤。全部 26 个正确修复后才导出四元组。四次时龄从同一写入事件分别查询。没有以原始关系表顶替模型输出。

在 desktop 上使用 Python 3.12、NumPy 2.3.5、SciPy 1.16.3 及 flite，BLAS 单线程。依照 [USPS](morph_eval.py) 和 [AudioMNIST](duet_source.py) 的固定源及原顺序，先复核图像源及全部 600 件音频的内容身份和长度，再运行 [双通道编码器](kcycle_inputs.py)。借用两份原脚本时先锁定摘要再只装配所需定义。目录结构沿用 [原模型](star_stage_zh.md) 的研究树和 V9 依赖。每个输出使用新文件。

```sh
set -eu
python3 -IB kcycle_inputs.py image "$PICTURES" "$O/vis.json"
python3 -IB kcycle_inputs.py audio "$SOUND" "$O/voice.json"
python3 -IB kcycle_inputs.py join kcycle_routes.json "$O/vis.json" "$O/voice.json" "$O/input.json"
sha256sum "$O/input.json"
```

[分片与合并记录](kcycle_input.json)锁定本次输入。图像 2,007 件，数字发音 600 件，另加 8 个非数字合成词。图像和语音都保留两臂。评分时才单独运行 `python3 -IB kcycle_inputs.py truth "$PICTURES" "$SOUND" "$O/truth.json"`，随后按 [Kcycle 协议](kcycle_zh.md) 测试。来源标签在原始数据中可见，旧研究已对相同来源评分。这次封存隔离新执行顺序，不能据此宣称首次见到这些样本。原始媒体、逐条预测、任务与事务收据仅存临时实验区。
