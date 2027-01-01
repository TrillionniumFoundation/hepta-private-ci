# 已知目标复制与规划净收益：V3 理论及层数纠错

阅读入口为 [KNOWN_TARGET_COPY_DOMINANCE_V3_ZH.md](KNOWN_TARGET_COPY_DOMINANCE_V3_ZH.md)。这是固定共享 capture 像素任务的条件推导，保留原四个完整净效用负结果，没有增加或重跑科学实验。

## 当前采用的层数

当前冻结实现经过 **8 次 generation 反演，加 1 次独立 setup 反演**，每个完整值共 9 层；estimated 与 ex-post 两条完整路径合计 18 次标量根。最后一槽把终端随机 law 与本槽费用合在同一次备份中，不额外增加一次 generation 反演。

原 V1 同行审阅及随后 V2 稿、ROOT V1 门曾误记当前 generation 为 9 层。原件保留在历史目录，不能作为当前事实入口。更正链是：

- [独立源码层数核对](review/SOURCE_CROSSCHECK_V1.json)；
- [作者层数纠错记录](LAYER_COUNT_CORRECTION_V1.json)和 [V3 精确补丁](REVISION_V3.patch)；
- [ROOT V2 更正门](review/ROOT_THEORY_GATE_V2.json)，明确撤回 [旧 ROOT 门](source_history/root/ROOT_THEORY_GATE_V1.json)中的错误。

这次纠错没有改动科学源、原价格、原结果或四个负优势，也没有重新计算新的数值改善下界。

## 支配与费用的条件

已知第 3 帧的无损重建允许合法 copy 时，其像素 MSE 为 0；未来帧预测或条件生成不自动具备这一性质。支路替换的支配结论要求相同随机耦合、信息、时域和偏好，且不改变其他支路状态或未来可行动作。风险系数非负、负 continuation 域、单调门和逐层闭域都必须成立。

原十计划集合没有 copy 动作，因此在该集合内的数值最优性，与输给集合外 copy+video 基线可以同时成立。扩充动作集合需要新的 catalog 与 target 身份，不能把新集合摘要冒充旧任务绑定。

完整 setup 后的改进必须覆盖额外规划成本：同一外层单调反演下，generation 改善要严格大于 setup 增量。预测值不是可信上下界；目前独立真实条件误差界仍为 null，选择封存后的 Decimal 审计不能倒流到 policy。

## 原件与限制

[历史 V1/V2](source_history/)保留非负风险前提修订、原反例、原同行发现及错误层数；[原费用逐行核对](review/COST_ROW_CROSSLINK_V1.json)只绑定既有结果。原 [selector 实际包](../natural_inputs/shared_capture_conditional_selector_v1/README_ZH.md)仍保留四个完整净优势为负的事实。

本包无模型、native、标量求根、provider 或训练执行。它没有实现新的 copy owner、扩充 catalog、规划跳过策略或新的内容生成基准。
