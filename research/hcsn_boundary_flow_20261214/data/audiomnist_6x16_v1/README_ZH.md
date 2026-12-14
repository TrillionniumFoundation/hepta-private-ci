# 已封存的 AudioMNIST 六帧真实声学输入

本目录为新的四态 encoder 实验准备实际输入，尚未执行该实验。三个 NPZ 原字节来自已核验的历史输入归档，保留 `x/y/speaker/record`，不是旧模型预测、隐藏状态或合成 teacher 轨迹。`x` 是真实录音经固定、无标签声学预处理得到的 `float32 [N,6,16]`；原始 WAV/PCM 字节不在本目录，因此新实验应表述为“固定声学前端之后的表示学习”，不能称为从原始波形端到端学习。

## 固定拆分

| 文件 | 新实验用途 | 数量 | 每类数量 | 说话人 |
|---|---|---:|---:|---|
| `new_cal.npz` | 训练 | 480 | 48 | 01、04、07、10 |
| `new_dev.npz` | 训练结束后评价，不选模 | 480 | 48 | 13、16、19、22 |
| `new_test.npz` | 训练结束后评价，不选模 | 1,440 | 144 | 25、28、31、34、37、40、43、46、49、52、55、58 |

标签为数字 0–9。三个集合两两没有说话人、录音文件名或 PCM SHA256 交集；全部 2,400 条原始来源行和 NPZ 记录一一对应，类标签与原录音文件名编码一致。说话人 ID 只用于隔离与分组评价，不进入模型。`record` 文件名直接编码类别，亦禁止作为输入；`y` 仅用于损失或终评。

这些面板在较早研究中已经出现，原历史结果与类别统计也已公开审阅。本次新的训练/留出隔离不使它们成为整个研究过程从未见过的保密测试集。方法、预算和停止合同须在新训练前冻结，训练期间不读取留出性能进行选择。若使用特征标准化，只从 `new_cal.x` 估计统计量；不导入旧 parent 权重、标准化器或 logits，也不使用留出集极值设定缩放。

## 输入与来源身份

原 Hepta 归档位于固定提交 `9db378b9a7d1f6d317eca0ddc2afa2d6abed9aba` 的 `qualification/hcsn_finite_multilayer_edit_20261128/inputs/`。完整归档为 3,844,328 bytes，SHA256 `5af9faa6687077562ef244ca3b89eeced87f105dae5fcfee7873e6f0e343f265`；17 个原成员的本地恢复字节均已核对。本目录只复制所需的三个面板，不重新序列化或改动数值。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| `new_cal.npz` | 171,212 | `a9076ed42c7fddd3726249a5ae06badfb8d566f437cac0c6555333b90a81aae6` |
| `new_dev.npz` | 170,700 | `92b21f06f0eae6024b06968c8d24ed138eef80eedd1da25b894cba84965a9b02` |
| `new_test.npz` | 510,156 | `ba83a9c2ecf5f29460231d517e05166aa28d32473fc71f6c702ee3375b454bc7` |

[SOURCE.json](SOURCE.json)保存全部身份、拆分检查与使用边界。[source_archive_manifest.json](source_archive_manifest.json)是原归档清单的逐字副本。[sources_audiomnist_selected.tsv](sources_audiomnist_selected.tsv)从原 `prior/sources.tsv` 选择三个面板的原行，保留行内原字节与次序；它是有明确选择规则的派生文件，不能冒充完整原清单。每条包含原 WAV 和解码 PCM 的哈希。

## 固定前处理

[feature_extraction_source.py](feature_extraction_source.py)保留历史 `data.py` 原字节，SHA256 `2b9764e40ab0adf2305f92f841058ef213dc7a3657b0fd6bc31f8bf990efc758`。处理顺序为：每条录音独立重采样到 8 kHz、去均值并按该录音 RMS 归一化；256 点 Hann 窗与 64 点 hop；实 FFT 功率；30–4000 Hz 的 16 个三角 mel 频带；`log1p`；六个连续时间箱各取均值，得到 6×16。没有学习前端参数，没有用标签或跨样本统计。

这是整段录音分类的固定预处理，它使用每条录音的全段均值/RMS 和六个时间箱，不是低延迟原始音流前端。准备缓存特征的历史成本不应凭空计作这次新训练测得的成本。

## 公开源与许可

实际录音源为 [soerenab/AudioMNIST](https://github.com/soerenab/AudioMNIST)，冻结数据版本 `630d7dab4c040882834de6fa21baf9a60372accd`。通过 GitHub 官方文件接口取得[该固定版本的 LICENSE](https://github.com/soerenab/AudioMNIST/blob/630d7dab4c040882834de6fa21baf9a60372accd/LICENSE)，其 Git blob SHA1 为 `9c5e4e214101e919a8882135c2d51ce730bf0182`。解码后重新计算 Git blob 身份吻合。

该公开仓库声明 MIT 许可；[LICENSE.AudioMNIST.txt](LICENSE.AudioMNIST.txt)原样保留版权与许可通知，1,065 bytes，SHA256 `35b1c571b8ddbbe2887fecbc7169956f38e36d0da2863b812f8a2fda62d77583`。复用时继续随附该通知并注明声学特征转换。按源仓库的引用要求记录论文：Sören Becker 等，*AudioMNIST: Exploring Explainable Artificial Intelligence for audio analysis on a simple benchmark*，Journal of the Franklin Institute，DOI [10.1016/j.jfranklin.2023.11.038](https://doi.org/10.1016/j.jfranklin.2023.11.038)。

本目录没有复制 FSDD、Speech Commands 或图文语料，不能把这里的 MIT 身份外推到那些数据。旧图文记录目前提供固定输入 SHA 与历史 checkpoint/embedding 归档身份；本次没有取回或验证其实际 `input.npz` 字节，也没有把其旧结果当成可立即使用的新模型输入。
