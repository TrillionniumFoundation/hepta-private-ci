# Pythia-14M Newton 独立安装、校准与最终确认协议 v1

## 范围与执行顺序

Profile 为 pft.pythia14m.natural-readout.newton-confirmation.v1。本协议补充已完成的 Newton 训练，保全原 v5 七源、原 B 失败记录、原四臂协议及原选择。

实验只优化原冻结 Pythia-14M 骨干所得的 128 维特征上的 846 个可写输出行，共 108,288 个系数。完整 CE 包含 50,304 词表，使用固定 49,458 行 complement 的精确 log-sum-exp 压缩。Newton 训练复用原实际前向缓存；其优化耗时不代表整模训练、一般参数恢复或去中心化训练速度。

顺序固定，不能根据最终测试修改方法：

1. 保全原选择及审计、Newton 源冻结、目标环境实际 16 项资格、真实九项训练原件及独立审计。
2. 审查并冻结本协议与三个新可执行源，生成 NEWTON_CONFIRMATION_SOURCE_FREEZE.json，先发布 Git 并回读 SHA。
3. 执行独立 confirm_newton_calibration.py，产生 create-only NEWTON_SELECTION_FROZEN.json，记录实际 SHA。
4. 外围门核验新源码冻结和新选择已经存在，再执行原未改的四臂 natural_evaluate.py。
5. 原四臂完成后，以其 FINAL_RESULTS.json 和 PER_EXAMPLE_RESULTS.npz 的实际 SHA 执行新增 parent、N 两臂。新入口先验证新选择，再创建并同步 NEWTON_EVALUATION_STARTED.json，之后才加载最终 split。

新校准字段 final_test_loaded_in_this_calibration_process=false 与 original_final_results_read_in_this_calibration_process=false 仅陈述该进程事实；全局先冻结后测试由外层有序执行回执、Git 与文件 SHA 支持。新增两臂预测完成后才读取原四臂数值结果，结果不回流校准。

## 固定来源

| 来源 | SHA-256 |
| --- | --- |
| 原 v5 SOURCE_FREEZE | ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91 |
| 原 SELECTION_FROZEN | b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8 |
| 原独立选择审计 | c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007 |
| INPUT_MANIFEST | 793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74 |
| Newton v2 源冻结 | 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba |
| 目标环境 16 项资格 | 2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21 |
| Newton 九项训练 seal | 72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774 |
| 九项独立训练审计 | d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3 |

原协议 Git blob 为 83c79896d3411dfa47125d8ae3e2651ee86d9c48。入口还核验七份原源码、原冻结环境版本、Newton 源码和资格源、九份 JSON 和九份 NPZ；嵌入 seal 的记录必须与原件一致（排除外加 report_sha256）。所有依赖前后核验 SHA；artifact 仅接受 basename。缺项、重复、来源不符或未知工作量不能伪装为通过或零成本。

## 校准与选择

只加载原 TRAINING_OBSERVATIONS.npz、CALIBRATION_OBSERVATIONS.npz，以及原 hash-pinned calibration NPZ 的 labels 数组。校准不读取 contexts 或任何最终 test split。

| 数据 | 固定形状 |
| --- | --- |
| adaptation train hidden | 2048 × 128 |
| protection train hidden | 256 × 128 |
| train writable-class logits | 2048 × 846 |
| parent writable gradient | 128 × 846 |
| adaptation calibration hidden / logits | 512 × 128 / 512 × 50304 |
| protection calibration hidden / logits | 128 × 128 / 128 × 50304 |

重建原 statistics、CrossEntropy，执行原 cached-parent oracle。该共享检查有两次 objective/gradient 工作，单列。固定网格 rho=(1e-6,1e-3,0.1)、beta=(1,16,256)，沿用已完成训练顺序，不重训、不加候选、不重试。

每项复用原 ParentIdentity：FP64 加法后舍入至实际 FP32 head、逐字读回、验证其他行和非 head 参数未变、退出恢复并验证 parent。实际 head 在原缓存 hidden 上用原 readout/measures 校准；逐原 16-row batch 记录 attempted/completed 工作及失败耗时。

安装后调用一次原 natural_fit.diagnostics，使用已预留的 installed CE postcheck；调用前记账。理想诊断直接沿用封存训练结果，不重复理想 CE 计算。独立训练审计额外每候选一次已实际发生的评估纳入总账；目前训练+独立审计+安装最多 36/10000。独立审计共享 zero-update 一次及其 wall/CPU 成本单列。未知、未完成工作保留，不归零。

**不增加 installed gradient ≤ 1e−7 门。** 安装后梯度及误差只报告。原 eligibility 由原 natural_fit.eligible 执行：

- 理想训练收敛；
- adaptation calibration NLL 改善至少 1e−4；
- protection NLL increase ≤ 0.01、mean KL(parent||candidate) ≤ 0.01、top1 changes ≤ 1。

原排序为 (calibration NLL, installed_delta_frobenius, -rho, -beta)，无 eligible 候选时 N 选择 parent。失败或不收敛项保留，原训练记录不改；当前未完成候选、已尝试 oracle、恢复异常及耗时进入失败回执。

九个同 hyperparameter 的 D/N 配对，在 ideal 与 installed 模式各检查一次，共 18 条：

$$r_D=J_D(D)-J_D(N)-b_D(D),\quad r_N=J_B(N)-J_B(D)-b_B(N).$$

$$\tau=10^{-10}\max(1,|J_D(D)|,|J_D(N)|,|J_B(D)|,|J_B(N)|).$$

两残差均须 ≤ tau；缺失或非有限值不通过。界来自原强凸梯度界，属于浮点诊断，不是区间算术证书。

NEWTON_SELECTION_FROZEN.json 包含完整 lineage、九项训练原件及实际安装/校准记录、独立 chosen.N、18 条界、收敛与预算汇总、原 D/B 选择和失败成本、loader/readout/共享重构与审计成本、前后依赖 SHA。它不是原四臂选择 schema 的替代品。

## 新增两臂最终评估

固定 parent、N 两臂，全部重新实际安装和前向。复用原 Observer 的 batch kernel、uniform_indices、trajectory 和 measures：

- adaptation test 512、protection test 128，128-token context，主批次 16。
- protection 上均匀选 32 条，贪心生成最多 12 个 token，遇 EOS 停止；不用 KV cache，完整前缀计量。
- adaptation 上均匀选 16 条，独立 batch1、batch16，并与主批次中的对应行比较；仅审计 immediate next-token。
- 即使 N 选择 parent，仍实际运行两臂，保留 fallback 与成本。
- 全部 512 条进入主 NLL，包括目标不在 846 个可写行的样本。

读取旧四臂结果必须同时提供原 FINAL JSON 与 NPZ 的实际 SHA。验证 profile、原 seal、source/env/model、输入与 chosen，并逐例核对 labels、row_ids。新增两臂自己的 PER_EXAMPLE_RESULTS.npz 先保存，再读取旧结果；旧结果无效不会丢掉已完成的新观测。

parent 重复检查预先固定 atol=1e−6、rtol=0：逐例 NLL、两域摘要 NLL/top1 accuracy、batch 审计数值差；top1 IDs、生成 IDs、生成/审计 indices、main_batch_starts 精确一致。旧 NPZ 没有完整 parent logits，因此不宣称做完整逐元素 logit 对照；现有 logits hashes 相等与否另列诊断。失败保留并关闭 D/N 比较，不调整阈值或选择。

额外报告旧 D 与新 N 在相同 16 条 indices/main_batch_starts 上的 batch1、batch16、main 三种执行的 top1、各自相对 parent 的改变掩码、跨臂改变数及跨 batch 差。来源/索引不对齐关闭比较资格；这些效应数值是诊断，不新增质量阈值。

## 质量、成本门与预算

D/N 的同质量网格成本比较须全部满足：

1. 九个 D 与九个 N 理想训练收敛，九个 N 的确认记录成功，18 条 cross-bound 全通过，候选实际 oracle 账完整且 ≤10000。
2. D 与 N 的 chosen 均不是 parent。
3. D 最终保护指标保持原 retention 门，且 adaptation NLL 比其 parent 改善至少 0.001。
4. N 最终 protection NLL increase、mean KL 均 ≤0.01，top1 changes ≤1。
5. D adaptation NLL ≤ N adaptation NLL +0.01。
6. parent 重复检查通过，跨臂 batch 索引对齐。

原 B 九项不收敛事实和原 D/B 比较资格原样保留。新 N 结果不能把旧 B 改写为收敛。比较资格本身也不是已经证明端到端加速。

| 科学 backbone 工作 | 最大 input-token visits |
| --- | ---: |
| 原 train/cal 特征取得 | 376832 |
| 原四臂最终评估 | 549120 |
| 原 profile 总上限 | 925952 |
| 新增每个完整 arm | 137280 |
| 新增 parent+N 两臂 | 274560 |
| 原 profile + 新两臂累计 | 1200512 |

每新增 arm 的 main=81920、generation≤51264、batch audit=4096。EOS 可减少实际生成，实际 Observer 成功计数与逐 batch attempted 计数分列；失败中的部分硬件工作未知，不能称零。

每次成功 load_model 另有 32-token synthetic parity probe。原 fit+原 eval 共64；新 cal+新 eval 再64；四次成功且全部有回执时累计128。未知/失败 loader 不冒充完整成功探针。新 cal 不新增科学 backbone 前向，但其真实 head/readout、CE、hash/install/restore、序列化、loader 与 wall/CPU 成本都保留。

原 B 失败搜索 701.2246339134872 秒按原 seal 原样保留。原特征/统计、N 训练、独立审计、N 校准、新两臂推理、原四臂推理以及外围环境/传输分项列出。不同 oracle 类型不视作等价成本；不把缓存优化时间与整模训练时间混用。

## 输出与验证范围

新校准输出 STARTED、九份 JSON/NPZ（失败无 artifact 时保留失败 JSON）、NEWTON_SELECTION_FROZEN；失败时保留 NEWTON_CALIBRATION_FAILED。新评估输出 STARTED、parent_RESULT、N_RESULT、PER_EXAMPLE_RESULTS、可用时 D_N_PAIRED_NLL、NEWTON_FINAL_RESULTS；失败时保留未完成 arm、成功及尝试工作和 NEWTON_EVALUATION_FAILED。

create-only 输出防止原目录被重试覆盖。检查最终 SHA 前不得把文件名或草稿 blob 当成已发布冻结；Git ref 更新由根代理统一完成。新增验证只覆盖来源、顺序、计数、固定门、对齐与故障保全；不重复旧模型资格，也不在编码/审查阶段执行真实校准或最终测试。
