# 在三档事件核内部直接写入词证据的动态读出

前一版本只修改 CTRL。此处重写输入投影、每层 drive、time、gate、out 的部分行，以及 PRED、CTRL 读出。使用 2d7c12b 所载的 [Direct Stem V2 来源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/tools/hcsn/direct_stem_20261227)，按当前修正后的稳定衰减积分计算，不恢复旧版 model.py。修改意味着这是新的研究格式，不能向正式加载器声称仍为未编辑的 V2。

给定词证据 q 为 7 类原始词分除以 16，前 14 个输入为 (q, √(1−q²))，按分量求根，其余为零。总平方范数为 7。隐藏维前 7 个坐标用于输出，其余取 D−7 维 DCT 的前 32 列作为正交提升，缩放 √D/8。首层归一化分母为 √(7/64+ε)，故把 DCT 转置按反比例回写前 14 个驱动行可精确读出 ±0.8q。后续非保留坐标仍有残差，分母与投影都可能变化，分别记偏差。奇偶层分别指定时长 0.35、0.90，门预激活零。把成对边界相减累加，七个输出为每层四倍边界差的平均，另记录其平均值作第八检查项。其他五个头保留原系数，因输入改变不得沿用旧语义。

使用 [Snips 700 句既有开发面板](../intent/README_ZH.md)和相同词表。每句独立初态，所有词都做稠密前向。各档 materialize 完整 F32 张量后重读，核对每个张量摘要。外部 θ 读取双极差所得均值和固定中点的低通差，使用 HIA 高位，按 81% 当前与 19% 记忆组合，沿用既有峰值和累计池化、两列保护。另测去掉 θ、只保留两组 14 路且忽略其余残差、时间重置、直接池化、原有手工 Transformer。比较无两列和有两列，分开报告激活方向和输出偏差。辅助单句复算，验证全部角色有限。必须严格胜过紧凑同规则、静态池化和 Transformer，且删去高维残差会降低正确数，才认为看见大骨干的成绩优势。没有资格根据已见面板宣称泛化、生产准入或新的语言模型。

数据出处为 Alice Coucke 等，[Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces](https://arxiv.org/abs/1805.10190)，2018，Privacy in Machine Learning and Artificial Intelligence，ICML 2018 workshop。使用指定公开[CC0 1.0 语料](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines)。不读取官方训练文件，不反传，无 GPU。
