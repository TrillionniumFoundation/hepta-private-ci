# Circuit 采用命题：最终文字修订补记

日期：2026-12-21。审阅者：/root/research_evidence。

已将最终稿与上一轮独立审阅的修订稿逐字比较。唯一差异位于样本量公式的引导句：显式增加正精度 ε>0、右侧取整数上整以及 n 至少为 1。公式本身、证明、假设及其余正文没有改动。该澄清与原独立审阅所述 max(1, ceil(2 B² log(1/δ) / ε²)) 一致，未引入新的数学问题；原审阅结论继续适用于这一最终版本。

| 身份 | 字节数 | SHA256 |
|---|---:|---|
| 前一修订稿 | 12,194 | 0193e76dca28a00ba31ba19646bdffa9a053a5d9d0dd887fe6ef82c459adfcf0 |
| [CIRCUIT_ADMISSION_AND_GROWTH_20261221_ZH.md](CIRCUIT_ADMISSION_AND_GROWTH_20261221_ZH.md) | 12,262 | b92391ab8e4b15d454f872f9df50707e6a57073e264aa26ff59d9d9b26d79244 |
| 原独立审阅 INDEPENDENT_MATH_REVIEW_20261221_ZH.md | 8,006 | b7423b06bdc425395f9e7f7c6f8dce853dfbf8ba0db7a333a050b927a4cffce4 |

本补记只完成文档差异和参数域的一致性核对，没有运行数学数值实验、模型、训练或新评测，也没有改变条件性概率保证的范围。

