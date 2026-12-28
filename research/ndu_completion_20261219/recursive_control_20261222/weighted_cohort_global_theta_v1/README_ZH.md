# weighted-cohort / 同θ adjoint：独立源稿交付

本包完成 random-Done V2 与 continuous graph pullback 的数学接合及实现边界审计，未改父源、当前52候选或ordinary refs。
全部新增内容为文字/接口设计；没有新Rust执行源、H请求或参考入口。旧585和Root已唯一执行的201没有重跑。

## 核心结果

- 从同一组原子质量导出所有survival/Done质量，证明条件均值形式与全局质量值perspective一致。
- 给出terminal/cost/logE、联合概率、posterior normalizer和raw-weight normalizer的完整adjoint。
- 保留随机停时、公开actor阈值、pointwise child合并及BSDE Z的明确反例。
- 最小下一实现是同EpisodeCohortV2私有valuation上的固定unit-weight坐标反传；weighted primal、真实模型Jacobian与自然资格仍未实现。
- 38项回归只有设计断言，尚未成为Rust测试或执行结果；不增加父包27/7 authored tests的资格。

## 阅读入口

1. WEIGHTED_COHORT_GLOBAL_THETA_ZH.md：完整证明、适用前件、总导数与边界。
2. IMPLEMENTATION_GAP_AUDIT_ZH.md：逐源事实、私有接缝、same-counter最小增量。
3. REGRESSION_DESIGN_ZH.md：C01–C16、W01–W12、B01–B10。
4. NEXT_INCREMENT_CONTRACT.json：设计范围、原帽、失败保全、空执行请求。
5. SOURCE_INPUTS.json：两whole父pin、102父成员pin与15件原字选取。
6. PEER_NOTES.json：两项纯符号窄核，非整稿同行验收。
7. STATIC_REVIEW.json：源审范围及0执行。
8. inputs/保留原代码/证明；retrieval/保留本轮唯一pullback GET请求与工具原件。

下一代码增量必须绑定明确已接受生产父源，再冻结并正常资格。本包没有可派发的工作负载。
