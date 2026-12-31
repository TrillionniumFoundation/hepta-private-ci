# 原声学验证集的受限读出封存

按[先验协议](pacoustic_zh.md)，在旧 validation 的 9,982 行、原 AudioMNIST 选定 120 行及 148 条合成行上建立特征缓存。首轮直接导入 duet_eval 时桌面隔离目录缺少视觉依赖 duet_cell，未进入音频流程。重试改用 [最小音频入口](pacoustic_light.py)，仍载入经固定的同一组源码。AST 只提取原 decode、read_audio、gap、audio_one 和 decisions，按原名连接，HIA 只在原 SourceSet 完成绑定后导入。没有重写观察值、标签、阈值或评分规则。已有[缓存回执](pacoustic_cache.json)标明原实现，外层 SHA 清单额外固定入口及 optical_cell.py 的字节。

使用 Python 3.12、NumPy 2.3.5、SciPy、PyArrow、FFmpeg 6.1.1，在 Linux 单线程 CPU 复验。声学源含 WAV 非音频块警告，样本数齐全。先通过 pacoustic_test.py 参数场控制，主仓 PF 固定在 d0b741e4。缓存步骤替换为下列命令，之后用原 pacoustic_run.py。

```sh
python3 -IB pacoustic_light.py "$VM_ROOT" "$AUDIO" "$VALID" "$CACHE" > "$CACHE.seal.json"
python3 -IB pacoustic_run.py "$VM_ROOT" "$PF" "$VALID" "$CACHE" "$CACHE.seal.json" "$TRIAL" > "$TRIAL.seal.json"
```

[推理收据](pacoustic_trial.json)绑定 1,777 个旧验证折、120 个旧数字、148 个合成输入和 2,045 次实际 HIA 调用，共 316,975 步。候选和预测已封存。新 gword 标签不参与此流程。后续数字仅能作为旧数据再分析。
