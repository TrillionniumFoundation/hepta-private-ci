# 固定 decoder 的规模与泛化边界
仅源码静读和整数计数，未运行模型、codec 或候选。本次重读 M281650 的 SHAPES、完整 NeuralMedia/from_checkpoint/soft_quality；codec1e6 的格式、UTF8输出、feedback、quality、fee；Tmemory沿既有全文审阅。

| 部件 | 参数词数 | 固定输出范围 |
|---|---:|---|
| 四模态 adapter | 12,304 | 每模态768→4，合16维 |
| flow | 1,968 | 44→32→16，两层tanh |
| policy | 115 | 22→5，沿原分母16整数菜单 |
| text head | 279,616 | 64×257 logits，最多63 UTF8 payload字节 |
| image head | 52,224 | 32×32 RGB PNG |
| audio head | 272,000 | 16kHz单声道16,000样本，1秒WAV |
| video head | 208,896 | 4帧32×32 RGB，4fps，1秒AVI |
| 合计 | 827,123 | checkpoint为3,308,492 F32字节 |

四个head合812,736词，占98.2606%，但各头仍是16维private state的单仿射，非文字再逐坐标tanh。实数preactivation变化空间维度至多16；不把实际F32舍入后的观测矩阵宣称为同样的精确有理秩。文字64位置一次产生，UTF8前缀约束不是逐token更新的学习语言状态；合法非空Unicode仅保证结构。

memory路由使文字始终使用初始encoder-derived c，其他模态及actor继续使用h。它能改变特定反馈路径的输出，不能增加头深度、输出时长或分辨率。当前实验只读冻结4×768 bank，不执行或更新上游encoder。

质量是文字字节Levenshtein相似度，其他模态逐像素/样本归一化SSE。它们不直接测量语义、语音可懂度或感知时序质量。反馈仅保留15分段均值及有效位，很多不同波形共享反馈；零bin音频残差改善保存目标SSE，不自动给出感知或未见数据保证。

152条训练音频发生位置是8个context各19条路径，不是152个独立样本。实际partial-caption报告1d705f6a确认16输入与target原字不同并符合隔位损坏规则；应称四模态partial-caption恢复，不称video-only生成。已反复诊断的8个dev也不是未触碰的final test。

同seed旧/新路由消融显示路由dev效果为正、seed权重效果更负；不能把总体dev下降单归因memory路由。本次恢复COMMIT、全部原件接收与这些模型边界分别报告。本页不提出新seed、阈值、split、预算或实验。

## 精确来源
- M: 281650ab9c84f747bf87d44b771c5837e12ae51b，SHA256 4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8。
- Codec: 1e6ede5207f0a41ab642e5d551460e025e1b5f97，SHA256 628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36。
- Tmemory: ae8ae423f7811f6b896e9da2039fe07a426b9b0f，SHA256 d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d。
- Partial-caption实际32原字审计: 1d705f6ab6fbd98f9f5c62ec08fb5b5827921214。
- 路由消融实际comparison: 28d568d4bcdcb586193d2a141552145fc835f817；route checks f6d61a8c44bafe0278de11e04c2dcb59d3d7753b。数学解释沿此前独立2683项保存数据核；没有新forward。
