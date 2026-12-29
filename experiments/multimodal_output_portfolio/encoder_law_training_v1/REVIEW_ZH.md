# 新训练接合稿的审阅与范围

## 本次完成

完整读取固定 9198f5afa9c35bb820e5c515b35ebae1a8277c2a 的六份原件，并继承已读的两个原证明。八份来源逐字核 Git blob、SHA256 与长度；两份新 Python 只解析 AST，没有导入或调用。实际文本/AST 回执在 TEXT_SOURCE_AUDIT.actual.json 与 STATIC_TOOL.original.json。

新的 THEORY_ZH.md 给出：

- law 单纯形切向梯度、softmax 梯度与全部节点直接项。clock 的风险项为 -beta(s-1)^2/(2s)，k=Delta*r 与固定一次费用分开接线。
- 固定两原子真实 law 的严格反例：最大化预测收益将坏事件概率推零，但真实值始终 -sqrt(5)/8；正确评分损失朝真实概率学习。
- 非零初态及真实 alpha 生成曲线的全部联合参数路径，含归一化分母导数与共享参数累加。
- exact argmax 只对同一目标允许 envelope。若 qhat 优化预测模型、外层评价真实目标，Dqhat 项不能自动删去。
- 控制/初态相关 law 的 Dp 路径与现有固定 law 水位全局性范围分开；不把新概率预测器接入后继续沿用旧强凹结论。
- 近似 greedy 每层损失 gamma_t+2C_t epsilon_(t+1)，严格接合为 2E_t+S_t。证明用抽象最优值作共同参照，不额外假定近似策略价值具有最优值的 Lipschitz 常数。
- 自然语音未过静音、新书记忆未过 bigram 的原记录保留。指标/简单 baseline/真实输出与世界模型预测分开。

## 源码接口

moment_partials.py 是 bounded moment 节点的局部 VJP。它消费调用者给出的同一 forward 节点，重新形成均值/方差和根残差诊断，返回后继、law、收益与 driver partial；没有根或控制求解。它与原 Rust 的计数 law API 不同，未被写入 Rust。

proper_scores.py 实现 externally observed event 的 categorical log score 与向量 Brier 接口，返回各自 partial；不会为了提高预测 NDU 而改变 law。预测/事件时序和动作覆盖由外层绑定。

INTERFACE_ZH.md 规定 public state、batch 完整 law、预测与真实角色、共享参数、成本及未来 solver adapter。BINDING_TEMPLATE.json 中 solver_blob 和 candidate_entry 仍为 null，故没有可派发的科学入口。等待实际 multi-target/nonzero-z freeze 后再绑定；不猜未来 SHA、不重复其 solver。

## 不能由本件推出的结论

没有新的 numerical pass、FD、Torch F/B、模型资格、训练更新、自然质量改进、机器误差证书或 H 结果。已有来源报告中的执行和负结果属于其各自阶段，不混成本轮新执行。

统计学习误差没有从自然任务有限样本中推定为统一 W2 界；值误差没有被改称梯度误差；内层全局强凹没有被改称神经参数全局凸。此件可作为下一独立 SOURCE_ONLY 资格设计的明确数学与接口起点，尚不是部署/生产接受。
