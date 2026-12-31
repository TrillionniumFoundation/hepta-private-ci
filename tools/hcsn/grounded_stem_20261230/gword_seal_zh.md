# 真人单词新来源读出封存

推理仅在 [be1c02e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/be1c02ec5885e8a60e1f5a692d43ebcd58c41255) 后进行。Python 合成评分对照通过，PyArrow 子列检查通过。模型输入来源的 1,755 行都经过推理，V9 执行 61,425 步。运行期间 SciPy 发出 WavFileWarning，跳过不识别的非音频区块。全部音频成员均读出 16 kHz 单声道 PCM16 数据，解码器没有跳过任何一行。支持集重建的权重摘要和四阈值均等于旧第零折。

[封存摘要](gword_seal.json)记录含末尾 LF 的本地预测文件 SHA-256 和 V9 比较轨迹。本阶段未打开新测试的标签列。合并去重需要旧验证和测试两份来源，完成前不能声称独立或通过。计分见 [冻结方案](gword_score_zh.md)。
