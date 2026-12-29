# 从隐式 NDU 节点到扩散 HJB、STOP 与 encoder 状态

两份顺序正文完整保留原 32,699 字节推导，拼接后逐字节等于原文。ORIGINAL_SOURCE_PACKAGE.json 的 text 字段保存完整不可变源包及其原始字节身份。

- [01_DIFFUSION_AND_STOP_ZH.md](01_DIFFUSION_AND_STOP_ZH.md)：小时间步的均值、完整协方差、风险、隐式逆与 STOP 展开。
- [02_CONVERGENCE_COST_ENCODER_ZH.md](02_CONVERGENCE_COST_ENCODER_ZH.md)：数值收敛前件、费用和时钟、encoder/decoder 状态合同与自报质量反例。
- [ROOT_REVIEW.json](ROOT_REVIEW.json)：全文复核及仍需完成的实际条件。

在给定平滑性、矩条件与动作域下，离散节点的风险率极限是 β(√(1+DVᵀσσᵀDV)−1)。全部跨模态协方差同时进入扩散生成元和风险项。有限步节点的局部一致性不自动给完整受控系统的动态规划、粘性解收敛或真实多模态生成质量。

固定策略 BSDE 的适定性与风险对偶由后继推导接续。当前运行时固定步长、节点上限和容差保持原有定义，本稿不把它们改称 h→0 的合格离散族。
