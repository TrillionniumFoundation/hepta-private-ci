# 固定 48 维头的五设计诊断：实际结果与保存件独审

## 判定与证据范围

原唯一科学执行已真实成功；本次保存件独审也通过。科学作业为 `1a2d25f0706-5600-16e5`，Root 留存的权威 H 回复字段显示 succeeded、exit 0、完整输出、持久化与终态发布确认。外部字段在 [ACTUAL_EXTERNAL_OBSERVATION.public.json](external/ACTUAL_EXTERNAL_OBSERVATION.public.json) 原字保留；它是去除 launch_nonce 后的 Root 投影，本审查没有新增 H status 查询。

完整原 ZIP 是 2,618,199 B，SHA256 `2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc`，151 个成员共 7,613,663 B。全部成员 CRC / SHA、58 个冻结源、70 个选定输入均独立核过。原 RESULT 是 72,322 B，SHA256 `96290d203306d1aa669a5f7d18f1a9b2e18845811d31001818db3d6ebf216476`。

本地独审先冻结源码及输入，随后唯一运行成功：外部 exec chunk `7443fc`、exit 0，保存输出后 0.599454369 s。审查只使用 stdlib，未导入模型、NumPy、SciPy、评分器或滤波器，没有 forward、fit、RNG、求解、参数修改或 SDK/native 调用。完整私有独审为 62,221 B，SHA256 `d164b6d0e47ba179563519df0af617afcc598eb0f3777d9fe54db4a71b647ddc`；目前本地工作区离线，62,221 B 原独审全文尚未迁出，不能把摘要重造为原件。本树的 RESULT.public.json 直接投影已核哈希的原 RESULT，并省略逐 pair 向量；INDEPENDENT_AUDIT_OBSERVATION.public.json 另保存真实执行回执和已观察的核验范围，明确不冒充原独审全文。

## 五个设计到底改变什么

六个 F32 字段在整个执行中固定，各为 2×48。前 24 维来自原 HCSN / EWMA 状态特征，后 24 维是 12 假设 × 两个符号的联合质量。所有设计使用同一终点、同一旧 24 维、同一实际 F64 消费算子；没有编辑参数。

| 代号 | 实际设计 |
|---|---|
| OJ | 原离散联合质量 |
| OI | 保留原假设质量和符号边际，移除二者关联 |
| GM | 保留原假设质量，以保存的 Gaussian 符号边际替换原边际，保持独立 |
| GI | 进一步替换为 Gaussian 的假设质量，仍保持独立 |
| GJ | 保存的完整 Gaussian joint 经预定 nearest-grid 固定聚合后接入 |

Gaussian 原状态在此前任务已经生成；本轮只读取 T=64 的完整保存帧，不重跑 Gaussian/filter/direct-DP。历史生成成本没有计入本轮 worker，因此下述时间不能用来证明 Gaussian 路线的端到端算力优势。

## 全部固定头正确数

每格分母均为 32 个流；每族仅 16 个独立 seed-pair，镜像流相互依赖。

| family | 固定字段 | OJ | OI | GM | GI | GJ |
|---|---|---:|---:|---:|---:|---:|
| IID，h=1/8 | HCSN parent | 20 | 20 | 20 | 20 | 20 |
| IID，h=1/8 | HCSN mixed-sign control | 22 | 20 | 20 | 20 | 20 |
| IID，h=1/8 | HCSN nonnegative residual | 22 | 22 | 22 | 20 | 20 |
| IID，h=1/8 | EWMA parent | 20 | 20 | 20 | 20 | 20 |
| IID，h=1/8 | EWMA mixed-sign control | 22 | 20 | 20 | 20 | 20 |
| IID，h=1/8 | EWMA nonnegative residual | 22 | 22 | 22 | 20 | 20 |
| high-hazard，h=1/4 | HCSN parent | 24 | 24 | 24 | 24 | 24 |
| high-hazard，h=1/4 | HCSN mixed-sign control | 24 | 22 | 16 | 14 | 22 |
| high-hazard，h=1/4 | HCSN nonnegative residual | 22 | 26 | 26 | 26 | 26 |
| high-hazard，h=1/4 | EWMA parent | 24 | 24 | 24 | 24 | 24 |
| high-hazard，h=1/4 | EWMA mixed-sign control | 24 | 22 | 14 | 16 | 24 |
| high-hazard，h=1/4 | EWMA nonnegative residual | 22 | 26 | 26 | 26 | 26 |

两个 parent 的五设计分数还逐位相同，符合其 posterior 系数为零的预定负对照；不是仅仅正确数恰好相同。HCSN / EWMA 两个 primary 的分类结果相同，不意味着它们的全部内部状态、参数或分数相同。

对两个 primary，high-hazard 的 OJ→OI 都是 4 次修复、0 次退化，OI→GM、GM→GI、GI→GJ 的动作比较没有额外修复或退化。这里的 +12.5 个百分点已经由“移除原联合关联”取得，不能把全部改善归给 Gaussian 边际或完整 joint。

IID 的 OJ→OI 和 OI→GM 对两个 primary 都没有分类修复或退化；GM→GI 都是 0 修复、2 退化，GI→GJ 没有修回。因此完整固定桥接 OJ→GJ 在 IID 上是 −6.25 个百分点。full joint 不能自动消除与冻结 head 的假设权重失配。

相对各自 parent，high-hazard 的 GJ primary 有 4 修复、2 退化，净 +2/32；IID 的 GJ primary 与 parent 没有修复或退化。不能只报告相对较弱 OJ primary 的收益而省掉 parent 对照。全部 86 个预定比较在 [CONTRASTS_ALL_86.csv](CONTRASTS_ALL_86.csv) 中列明。

## Canonical 边际与固定字段并不等价

| family | 原 joint 符号边际 | Gaussian 符号边际 | last observation |
|---|---:|---:|---:|
| IID | 22/32 | 22/32 | 24/32 |
| high-hazard | 26/32 | 28/32 | 28/32 |

这些是另三个固定 canonical 对照，不能把边际分类器的 28/32 记在 2×48 固定头名下。当前二元 Z 的 Bayes 0–1/proper-score 最优决策只需符号边际；本实验不证明完整 joint 对此任务在原则上必需。固定系数如何使用假设相关信息，是这里被分解的具体问题。

| family | 边际方法 | 终点 Brier | 终点 NLL |
|---|---|---:|---:|
| IID | 原 joint | 0.2573715074194398 | 0.7576743258892498 |
| IID | Gaussian | 0.2462988864839004 | 0.8063837369760984 |
| high-hazard | 原 joint | 0.1871082589637197 | 0.5644891639261983 |
| high-hazard | Gaussian | 0.1422176646380605 | 0.4539452829704566 |

IID 必须保留的结论是：Gaussian 终点 Brier 更好，但 NLL 更差，正确数仍是 22/32。不能用某一个指标替代全部质量维度。本审查逐行以保存的精确概率及标签重算 128 个 Brier；NLL 只检查 128 个保存的有限值并重聚合，没有再次调用 logarithm，也没有宣称独立证明 libm 的误差界。

## 封存、计数与成本

保存了 64 条完整预测，每条含 30 个固定字段分数与 3 个 canonical action；原字 SHA 同时绑定在 seal 和 RESULT。64 条评价行实际保存全部终点标签及 33 个方法的 payoff，共 2,112 个。独审重新逐项比对 action / label / payoff、两个精确边际判据、66 个 family-method 聚合、86 个预定对照的 repairs、regressions 和各 16 个 pair 差分。没有把正确数汇总反推成不存在的原始行。

原 worker 的固定源码在预测逐行 fsync、完整封存并读回后才创建评价 writer。此保存链及成功控制流支持预测先封存；没有独立可信时间戳日志时，不将它写成独立物理时钟证明。原混合 INPUTS 在 role split 时已经解析了 4,096 个旧 latent 值，actor 函数只接收 observations 与无标签保存状态；这是语义接线约束，不是 OS 信息隔离或未知 holdout。

实际科学界面账为 8,320 次 Core step、1,920 次原 C.score、1,920 个逐点评分误差计算、384 个固定头区间、640 个关联恒等式计算、128 个 proper-score 与 logarithm、86 个对照。三字段 NPZ 装载、8 个数组 / 768 个 F32 词与两次 Stem 装载等按原源码成功控制流推定，原报告没有声称穷尽所有内部标量或库调用。参数修改、新样本、算法新 RNG、Gaussian 新步、direct-DP 新步均为 0。

实际 worker CPU 为 3.121658 用户秒 + 0.182518 系统秒；owner 在终态落盘后的外层 stdout 为 4.200663032 s。worker 退出经 WNOWAIT 在 4.111485409 s 观测，先向原 PGID 清理再直接 reap。worker 日志、60 秒界限、owner 界限和最终 11 文件 / 1,760,694 B 上限全部符合冻结合同。实际 NumPy 2.3.5 / SciPy 1.17.0；前后保存的 3,503 个 runtime 文件身份共 239,864,568 B 一致，这不声称是整个操作系统或所有迟加载库的完整身份。

科学只派发一次。封包 v1 因三个已有零字节 H lock 侧文件被 namespace 检查拒绝，修复只生成新 delivery_r2_once；完整失败记录保留。搬运时一个并发读取批次未完整返回，随后仅降低文件读取并发并按同一版本重读；没有再次执行科学。

## 能闭合与仍未闭合的事项

本次闭合的是：完整实际源码/输入/环境/退出链可核、保存评价可独立重计、固定 48 维 head 对各状态接线的实际方向已知。它定位了两个具体问题：原 joint 关联可能损害 high-hazard 的固定 primary；新的假设质量在 IID 上可能与固定系数失配。后续若研究 12 个非负 posterior 系数，应另冻保护约束、原 parent 预算与选择数据；本结果不会自动产生候选，也不能据此重新选择本次五个设计。

尚未闭合的是：新的未暴露 holdout、完整 ACT/ESCALATE 消费、停止/Reset/Continuation Q、实际仓位/成交/费用形成的收益、金融 NDU 以及生产采用。这里 G 是单次终点 Z 判对为 1、判错为 0，其他费用为 0；未选择 β/Δ，未计算数值 NDU。不能把诊断中的改善升级为 HeptaTrader 的实盘收益或已修复端到端价值控制。

完整原 ZIP 在 ROG 原路径保持，全部 40 个传输块也已保留；本地离线使 Library 保存暂未确认。62,221 B 原独审全文当前仅在离线本地路径，不从摘要重构。Git 先保全源、安全投影、原始小件及真实审计观察；原件不被本报告重写。恢复本地文件通道后另追加完整私包的真实 Library 身份。
