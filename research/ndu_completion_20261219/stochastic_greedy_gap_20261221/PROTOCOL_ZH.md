# 已封存随机／贪心轨迹律的单次 posthoc 核对

1. 固定来源为 eval publication `897d7ff62f206a54ffb616fa532b34701c9eb75c`；export MANIFEST `64d0600714464c38128a040238134c49ec5d8c6779f2e67ed4257b29ef6aaf43`、score MANIFEST `f4bf6be91a52b22de9c535209795475d21dd586a66822357bc3d10e22e628a69`。正式执行须同时绑定两份真实退出回执，并完整验证成员身份。
2. 对三个固定 seed 1103/2207/3301，处理 initial_dynamic/actor_only/generator_only/joint 四种动态策略。读取全部 72 个动态 law 批、4,308 个 seed/policy/input 组合；这些组合不是 4,308 个独立数据样本。所有 359 个输入均保留。
3. 每个输入分别归一化保存的非负随机／贪心质量。原始质量和距 1 不超过 2e-13；总变差/支持公式容差固定为 2e-12。五指标差界容差为 `2e-12×max(1,span)`。不依据结果调整容差。
4. 逐一核对 G、J、MAC、accuracy、foreground MSE 的同版本差界。区间固定为 THEORY 中的五条路线合同：G/accuracy/MSE span=1，J span=1.04208，MAC span=8416。保存所有实际差、界、残差及正负，不能只保留通过数。
5. joint 对 actor_only/generator_only/static_T/initial_dynamic 四对照，完整保存三个 seed 的逐输入随机增益、贪心增益及两侧 TV 给出的区间；pooled 先对同一个输入平均三个 seed，再统计区间与正负。static_T 的固定期望同时充当其两种控制模式，TV=0。
6. 精确反例先用 Fraction 计算唯一 argmax、143/200→3/4 与 1→9/10，以及各自 TV 界。它是预声明的理论反例，不能当成新模型训练结果。
7. 程序不 import 原 evaluator/scorer/model，不打开 validation targets、test 或 external，不调用任何 HIA/FFI。身份先后相同、程序真实退出及所有原始 stdout/stderr 必须保存。首失败停止，不自动重跑或删负结果。
8. 此诊断在 validation 评分后设计，不参与 checkpoint、预算、策略或模式选择；它不能支持独立泛化、显著性、全局最优或速度声明。
