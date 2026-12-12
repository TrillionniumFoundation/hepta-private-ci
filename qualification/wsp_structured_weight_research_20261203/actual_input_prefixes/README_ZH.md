# 两个真实输入与预测对象已按原内容哈希恢复

唯一固定只读核查完整通过。pocket4 上两份已声明日志前缀共 **946,641字节**，内容与此前奖励副本中的SHA256完全相同，读取期间及结束独立版本检查均通过。两条原REQUEST及两份实际forecast对象已恢复；没有运行模型、训练、价值DP或交易。

完整执行（包括原字私存、ZIP逐成员读回、最终成本收据）为 **0.177596 CPU秒 / 0.180378 wall秒**，原作业成功退出。预备源传输另计0.024281 CPU秒。该成本不包含后续证据传输与报告制作，也不抹去此前研究成本。

## 实际闭合的内容身份

| 检查 | 实际结果 |
|---|---|
| 原前缀长度与完整SHA | 2/2通过 |
| 唯一REQUEST及input canonical digest | 2/2通过 |
| prompt UTF-8 SHA | 2/2通过 |
| request instrument/model与旧奖励声明相符 | 2/2通过 |
| 按forecast_id恢复原预测对象 | 2/2，各一次命中 |
| 对应记录 | 每条4个：REQUEST、RESPONSE、DECISION、COMMAND_BINDING |
| 对应记录内长度768数组/feature命名字段 | 均为0；不推论别处不存在 |

REQUEST包含原prompt、history_snapshot、position_at_request、model_controls、model_id和started_at_ms。预测对象包含action、confidence、expected_move_bps、horizon_sec、input_sha256、issued_at_ms、available_at_ms、model_id、reference_mid、rationale等真实字段。这些完整原对象保留在私有证据，公开仅发布字段名、聚合和哈希。

## 仍需区分的边界

原对象恢复使“没有数据所以无法继续”不再是准确描述；现在可以针对真实输入和实际预测设计后续数值重放。不过，本次核查只认证固定内容与旧声明之间的相等，不认证上游caller/returned-object语义、完整行为checkpoint或经济因果归属。

两条episode均为BTC.USD；原独立价值头定义EUR.USD、固定25,000数量。没有把这些记录改标签或混入那个目标。三个先前输入未绑定episode、旧460计数器、ACT40问答数据均没有被本次偷接。

日志中的input/forecast/command创建时刻真实存在，但它们不是已认证的成交、最终平仓或holding time。原奖励执行项的这类时刻缺口仍在，不能用capture、written或snapshot时钟填补。所观察的8个对应记录没有768数组或feature命名字段；这只限制本次搜索域，不能证明底层未存任何特征，也不能把prompt当作已资格编码器tensor。

下一步可审计原返回对象的producer规则，或在单独固定的模型/数值profile下用这些真实prompt生成可重复的预测输入。必须先明确目标品种和行为身份；现有元数据合同通过、输入恢复和收益总和均不能替代独立theta-dependent heldout预测评价或policy反事实收益证据。

## 可复核身份

完整reader.stdout：211351B，eb0dc99b4f274d7b8e122a1668edb66d9dd4f86b5afa1be88e32ff6d743c63af。完整原件ZIP：187395B，9df92f058fbbcb1931512f21252ffd9a3bdad8910163f230690da1f2a5537649。RESULT：3656B，a27c16ed1e454e10107d78432845afa8c6f89859ed78042f1407ddb3d269aa0a。执行源与冻结协议见本目录manifest及SAFE_SUMMARY；私有CLAIMS和原日志不得被安全摘要替代后重新声称同一执行身份。
