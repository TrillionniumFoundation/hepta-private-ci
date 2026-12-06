# State probe：封存前独立数学与实现审查

## 可运行结论

已静态审读实际 protocol、state_probe.py、runner，及被引用的原 FP32 backend 与已冻结 query/adaptive helper。**没有发现阻止一次有界 fit→封存→独立 fresh 的设计或实现 blocker。** 本预审发生于新实验执行之前，没有读取任何 state_probe fit/fresh 输出，没有拟合新 head，也没有改变候选或算法。

| 审读文件 | 字节数 | SHA256 |
|---|---:|---|
| state_probe.py | 23,966 | 08eb9a110fb210bef3afeb6fd20fb1edf6ce00de4e95cf9788bacbffd18deef9 |
| PROTOCOL.md | 7,392 | 6ccb01a471e43dbc9f3548c1a4a58cc3cd6d9ca18bf3057bf8b2a44815c04a1f |
| run_bounded.py | 2,436 | e9c9efbd25c501b1b292bd765a102ff640af866376d32855033299d770756991 |

固定依赖为 query_decoder.py 的 94686d58…、adaptive.py 的 a4a277f0…、upstream commit 951e6f06…，以及已发布图 fit 的 CANDIDATES_SEAL.json SHA256 fe806a1de1001d210ebc5fa29f50e71a5c21f1e979c57414a18c27988e3a6a46。当前审查只授权如何解释该实验的技术证据，不扩大任何生产 / PoUW 权限。

## 1. 这项对照回答什么

原 backend 的最后三特征是 final_state 与固定 28×3 特征矩阵相乘。state_probe 只在同一次 forward 完成后读取 sink Cell 7 的 28 维状态；recurrent 消息仍是原 3 维，原转移律、40 步、8 个 Cell、输入归属和固定图不变。

因此，新实验检验的是**同一个本地物理状态被哪个读出接口利用**。state28 成功可以支持暴露更丰富本地状态的设计，不能据此推导所有 Cell 间都要传输 28 维，也不能把读出容量增加说成隐藏参数学会了新动力学。

在实数线性代数中，summary3 是 state28 的固定线性映射，故 state28 affine 读出可以包含 summary3 affine 读出的函数类。实际浮点、normalization 与 L2 penalty 的几何不同，这个包含关系不保证给定 λ、FP32 运算或有限训练集下的任一算法分数单调变好。

四种表示的对照结构正确：

| 表示 | 可访问的信息 | 最终特征 | head 参数 | 学得的 normalization 标量 | 固定 map 系数 |
|---|---|---:|---:|---:|---:|
| summary3 | 原本地 summary | 3 | 8 | 12 | 0 |
| state3 | 本地全状态的固定随机投影 | 3 | 8 | 12 | 84 |
| summary_expand28 | 原 summary 的固定随机非线性变换 | 28 | 58 | 118 | 112 |
| state28 | 本地完整状态 | 28 | 58 | 112 | 0 |

summary_expand28 的 118 包含 112 个分支读出 center/scale，以及 6 个 query-independent 的输入 summary center/scale。

state3 与 summary3 对齐最终参数数量，但随机投影选择了不同状态方向。summary_expand28 与 state28 对齐最终维度 / head 数量，但函数类不同：前者只能处理原 summary 的确定函数，后者直接访问新状态方向。若非线性 summary control 同样改善，则原先的 decoder 限制可能比物理遗忘更关键；若 state28 更好，也只能说明它优于所冻结的这组非线性基函数，不能证明任何更强 summary decoder 都不可能恢复信号。

## 2. 已核对的数据与实现边界

- forward 的外部输入 mask 与旧研究一致：Cell 0 见 A/marker，Cell 1 见 B/marker，Cell 7 见当前 Q，其余无外部输入。
- recurrent mask 按 receiver,sender 施加到原 3 维 message block。state32 明确取 final_state[:,7]，并断言 shape=(batch,28)；没有暴露其他 Cell 状态给 readout。
- summary32 仍是原 features[:,21:24]，没有人为替换原 summary；两种表示来自同一次已经完成的物理 forward。
- 只使用冻结的 no_cross、dense、two_direct2、adaptive_swap16；graph fit 的 seal 及全部文件在 backend import 前校验，没有重新搜索或选择图。
- state3 的 28×3 高斯矩阵由 seed+904000 生成，reduced FP64 QR 后 cast FP32；各图重新以同一 seed 生成相同 map，map 随候选保存。
- summary_expand28 的矩阵、bias 分别由 seed+905000 生成；input center/scale 只取本图 training summary，未按 query 或 label 选择。之后所有表示统一使用 train-only 的分支 center/scale。
- ordered_projection 使用显式 FP32 逐坐标 multiply/add，避免小批次独立重放改变 BLAS reduction order。tanh 及候选 forward 的 dtype/finite 都被检查。
- 读出矩阵是 Q<0 / Q>0 两个不重叠 affine block，penalty 对所有 slope 为 1、两个 intercept 为 0；n=128 是总体样本数，未把每分支目标重新归一到不同强度。
- 所有 head 复用已审 solve_head：gelsd、relative cutoff=eps64×max(augmented_shape)、precast FP64 stationarity gate 1e−7、FP32 deployment scoring。normalizer 不使用 validation / fresh；validation 只取八 λ 的第一个最小值。
- fresh 先验证 source/candidate seal，再生成 ID 171601/171603/171609 与 OOD 181601/181603/181609，所有 mask/map/normalizer/head/λ 冻结。代码没有 fresh fit。
- hidden 数组仍逐 bit 对照 published random initializers；不是继承了旧主实验已经训练的隐藏 encoder。

## 3. 必须保留的数值解释

概率状态在精确物理模型中总和为 1，所以 28 坐标加 affine intercept 存在冗余；“58 个存储的 head 参数”不等于 58 个独立物理自由度。FP32 recurrence 的约 1e−6 mass 误差会把这个理论零方向抬成极小但非零的数值方向。零 λ 或很小 λ 的解可能沿这些方向产生较大系数。

因此，后验除 stationarity 外，须查看已保存的 rank、singular values、weight magnitude，以及同一 FP32 design 上 precast64 与 deployed32 prediction 的差别。小梯度只说明当前求解目标接近一阶驻点，不自动说明权重误差、量化稳定性、跨精度稳定性或物理记忆改善。若某个 head 依赖 mass residual 被放大，应如实报告，不在看到 fresh 后修复候选。

当前协议已保存复算所需的完整 state、summary、map、normalizer、w64/w32、全部 singular/rank 与 validation prediction；这项诊断不需要改变数值合同或重新拟合。normalization 取 floor 1e−6，不能在观察结果后放宽 / 调整 floor。

no_cross 的完整 sink state 对 A/B 独立，故任何仅取其确定投影或非线性变换的 decoder 都不能在总体期望上获得原本不可见的新信息。ID 的总体 Bayes 下界仍为 1/3，OOD 仍为 3/4；有限样本评分不被它们作为硬 gate。

## 4. 预算、失败留痕与统计范围

每 template 有 5 个8-episode信息隔离 forward，以及4图各一次128-row train和64-row validation forward。三模板合计：

- fit：39 forward、2,424 forward episodes、4×4×3×8=384 task head solve。
- fresh：3×2×4=24 forward、24,576 episodes、0 task fit。
- 每进程另一次4×4 warmup SVD；state3 的固定 QR map 构造也真实计入整体CPU/wall，不伪装成免费。

每图物理状态只计算一次，四 readout 复用，计数没有重复隐匿物理工作。8 参数与58参数 head 的求解成本不同，不应只按相同solve次数声称精确总算力相同。

原 ordinary exception 路径复用 preserve_primary；solve失败记录、partial grid、source/运行失败与最终receipt保留原异常，不自动重试。已落盘的 state / 完成 candidate 继续保存。若硬kill或文件系统丢失阻断写入，不能宣称内存前缀必然留存；protocol已正确声明此界限。

结果计划为96个template/graph/representation/distribution评分、72个state28相对其他representation的配对差分。相同template内使用相同episode，配对有效；3个template与单个已知任务不支持跨用户、跨任务或训练规模的总体结论。描述normal区间不构成多重比较后选择性的显著性发现。

## 5. 封存与运行后复核要求

可以封存并进行一次既定 fit，成功后的全部 raw fit / candidate seal 先发布，再做独立 fresh。无需重复旧图搜索，也无需延长物理模拟或修改原生库。

运行后应无 refit 地重新生成固定maps，复算48个normalizer / candidate、384个grid评分及48个λ argmin、96个fresh评分、72个配对差分；验证summary与state来源一致，必要时对全部图做tiny forward和完整state反事实重放。还应复算上述质量约束方向与FP32部署敏感性，而不是单看mean MSE。

本预审只覆盖列明SHA的静态实现。后验结果、任何失败和后续桥接资格另存，不覆盖本文件。

