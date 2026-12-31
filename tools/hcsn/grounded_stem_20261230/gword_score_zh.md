# 真人单词拒答复验，预测前固定的评分规程

## 数据与来源

使用 Pete Warden 的 [Google Speech Commands v0.02](https://arxiv.org/abs/1804.03209)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[MTEB 任务定义](https://github.com/embeddings-benchmark/mteb/blob/e510157c0c248ecb30649b073c585294eddb3a25/mteb/tasks/classification/eng/speech_commands.py)指定子集版本及许可。[上游统计](https://github.com/embeddings-benchmark/mteb/blob/e510157c0c248ecb30649b073c585294eddb3a25/mteb/descriptive_stats/AudioClassification/SpeechCommands.json)列出训练分片 1,755 行，1,754 个唯一音频。它按每个词 50 条抽取，此处全部用于评估，不调整参数。分析仅做重采样、波形比较和汇总，公开证据不含原音、逐条输出、个人分组标识或本机路径。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| [新来源 train](https://huggingface.co/datasets/mteb/speech-commands-mini/resolve/3ac713aa0829eeadda73182f38bbbd788d21254b/data/train-00000-of-00001.parquet) | 61899205 | b77dc8abe5ddea0be6faf149291d4e701162fed78c7da05521e9ca7174f79265 |
| [旧 validation](https://huggingface.co/datasets/google/speech_commands/resolve/a751309c0fd613e8a5d30d77900f30e8b42bc2da/v0.02/validation-00000-of-00001.parquet) | 291783181 | 06683ef0761319a415ee516939c64b9b7a20be0b6bb17ce8d2b6e36abe373a46 |
| [旧 test](https://huggingface.co/datasets/google/speech_commands/resolve/a751309c0fd613e8a5d30d77900f30e8b42bc2da/v0.02/test-00000-of-00001.parquet) | 142673940 | 6446af16af8ef28423c57aac7ec0faf091905e2580afcaca5e7733188b6ee85a |

原验证集和测试集已经在 group_risk_gsc 与 speech_gate 评过，本轮只用它们查重。Google 官方小测试包与既有测试同源，不另算独立结果。新组与既有组属于同一语料，检验未见录音，不检验跨语言或任意场景。

## 隔离与判据

1. 沿用 [openmic](openmic_plan_zh.md) 第 0 折参考波形、阈值和四个候选。以既有 read_audio 的 edited 为原始预测，无再定标、无 BP。预测端只取音频字节，不取标签、路径、分组或录音序号。每条都以原 16 kHz 单声道有符号 PCM16 小端字节和 8 kHz 规范门输入的摘要二元组为键，按键升序写全部行。长噪声不分割。按含末尾 LF 的文件字节封存，之后才允许取标签并比较。须由外部记录封存时点，评分器本身不能证明时间先后、真实执行或签发资格。
2. [评分器](gword_score.py)核验三份源、预测摘要、参考库和四阈值、整数类型及放行布尔值，重算每个分数与阈值的比较。相同输入的决策必须一致，相同 8 kHz 字节的四分数与掩码也须一致。源与预测的键及重数必须全等。证据缺失、长度门被跳过或封存不符直接中止。评分器不重跑 VM，不把自报的 vm 字段作为执行证明。
3. 全量始终含 500 个数字、1,250 个普通非数字和 5 个长噪声，分别统计。按[上游标签顺序](https://huggingface.co/datasets/google/speech_commands/blob/main/speech_commands.py)，10 至 19 对应数字 0 至 9，35 为噪声。is_unknown 合并了多种类别，不作为真值。词目录可识别时才交叉核对标签，另核对文件中的说话人、录音序号与元数据。参照 [TensorFlow 的 which_set](https://github.com/tensorflow/tensorflow/blob/v2.15.0/tensorflow/examples/speech_commands/input_data.py)按无后缀说话人组复算 10% 验证、10% 测试、其余训练。
4. 净表只含通过审查的普通单词。比对新旧 16 kHz 原 PCM、8 kHz 门输入、文件路径和说话人组，另查 AudioMNIST 600 条的 8 kHz PCM。旧分组缺失时尽可能从文件名恢复，计入缺失数。任何重合、不符合训练分组、字段不符、异常长词、同词重复路径或跨类别、跨说话人的相同门输入，剔除所涉新说话人整组。其余同组同类重复门输入只留原 PCM 摘要及路径字典序最小者。异常计数可以重叠，排除后不补样。无法识别改名、变声或重录的同一自然人。原始组和净表均报告，不把净表称作另一批独立数据。
5. 只认 main 为主臂。净表每个词至少 40 条。以旧正确数字及非数字误放 C、U 和新值 c、u 计，相对条件为 C 与 U 均正、2c≥C、每个数字仍有正确且 uC<Uc。后一项要求优于独立随机保留 c/C 时的期望误放。绝对条件为净表数字正确率至少 20%、净表普通词误放率不超过 10%、5 条长噪声全部拒答。覆盖、相对、绝对须同时通过。该准则允许误放，不能据此授权设备操作。三个消融独立列出，不能替代主臂。

输出 full 和 clean 均有每臂 digits、other、noise 三元组，依次为正确数字、错误放行、拒答。clean 只给词项，噪声按 full 检验。none 和 main 的 words 为按标签 0 至 35 排列的三元组。people_correct 和 people_unsafe 各给可分组的人数与对应组内比例的等权平均。一个人可能贡献多条，不能将所有词条当作独立试验计算置信度。

## 本地复核

需要配套 gword_input.py，Python 3.12 及原解码依赖。脚本不回传原始媒体。首条命令只运行自造记录控制，包含倒序、门槛等号、错类型、整组排重、标签目录错误和重复预测矛盾。

```sh
set -e
sha256sum -c gword_score.sha256
python3 -IB gword_score_test.py
python3 -IB gword_score.py "$MINI" "$VALID" "$TEST" "$AUDIO" "$OUT/predictions.json" "$OUT/seal.json" > "$OUT/score.json"
```
