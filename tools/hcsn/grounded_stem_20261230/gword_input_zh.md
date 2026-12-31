# 冻结新来源的推理合同

[评分先验](gword_score_zh.md)之外，推理仅使用 AudioMNIST 的第 0 折。按 PCM 摘要固定的 360 个支持样本形成时序参数，120 个单独定标，重建必须逐项符合[旧收据](openmic_seal.json)。原数字分类分支和四种拒答条件保持不变。2018 年 Pete Warden 的 [Google Speech Commands v0.02](https://arxiv.org/abs/1804.03209) 取 [MTEB 子样本](https://huggingface.co/datasets/mteb/speech-commands-mini/tree/3ac713aa0829eeadda73182f38bbbd788d21254b)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。改动包括单声道降采样、特征计算和计分。保留在本地的材料包括支持波形、原始文件、逐条判定及人员标识。

在生成预测前已读取原始文件身份、列结构、元数据说明和第一条音频的格式及长度。未读取具体标签、文件名和说话人列。使用 PyArrow 22.0.0 指定 audio.bytes 子列，丢弃原顺序，按照 16k 原波形与 8k 门输入的 SHA-256 排序。处理 1,755 行，不挑样本。给旧分类器的是未经量化的 8k 浮点，给新增门的是取整并截到 int16 的 8k PCM。长噪声仍由长度条件拒绝。库和模型依赖同[旧发音实验](openmic_seal_zh.md)。仅汇总与整份摘要进 Git。

```sh
set -eu
sha256sum -c gword_input.sha256
python3 -IB gword_score_test.py
python3 -IB gword_eval.py "$VM" "$MINI" "$AUDIO" "$O/predictions.json" > "$O/seal.json"
# Separate only after sealing. VALID and TEST are source exclusion panels.
python3 -IB gword_score.py "$MINI" "$VALID" "$TEST" "$AUDIO" "$O/predictions.json" "$O/seal.json"
```
