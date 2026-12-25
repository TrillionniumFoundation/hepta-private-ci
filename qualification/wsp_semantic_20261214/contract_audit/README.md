# R18：原始 v8 完整价格输出、标签契约与训练来源审计

**原始 adapter 的 raw scorer 与完整 v8 价格预测必须分开报告。** 在同一批已使用过的历史 F 上，原始 raw scorer 命中 17/426；加上原 artifact 中已冻结的校准器后，完整价格输出命中 **228/426**，全部选择中间类别。因此，不能把 17/426 当成原完整 artifact 的准确率，也不能把后续 raw-head 编辑的改善直接当成完整系统的同幅改善。

本次没有发现标签单位、七个选项顺序或 argmax/argmin 方向翻转。发现的是此前研究表对输出范围的遗漏：绑定的原 candidate 使用 v8 后置校准，而研究表只比较了 raw scorer。该区别已经用原始源码、candidate metadata、训练数据和 935 行完整 scorer 回放核实。代码、聚合和证据见 [result.json](result.json)、[audit.json](audit.json)。

## 1. 原始完整 artifact 的固定输出

原始 adapter SHA 为 `94a8a227…ee0`。其同目录 candidate.json 原始文件 SHA 为 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`，candidate ID 为 `8fe51f35…bf5a`；文件上级目录 `c216bbf8…ab286` 是作业 ID，两者不能混用。

metadata 指定 `LEGACY_RAW_CAUSAL_QUOTES_V1` 输入以及 `FROZEN_SAME_PRICE_TRAIN_ROWS_CENTERED_BRIER_V3` 输出。实际推理路径在 `resident_predict.py` 中先执行 PyTorch F32 softmax，再调用 `resident_price_calibration.py::apply`；后者按 schema 分派到 `resident_price_calibration_v3.py::apply`。校准器没有改动 scorer 参数。

令 $p$ 为归一化后的 raw softmax，$\pi_j=(n_j+1)/(32+7)$ 为原 32 个价格训练样本的 Laplace-1 先验，$\mu$ 为这 32 行最终 raw 概率的均值。实际输出是

$$
q_j=\frac{\pi_j-\lambda\mu_j+\lambda p_j}
{\sum_k(\pi_k-\lambda\mu_k+\lambda p_k)}.
$$

冻结系数 $\lambda=0.0397510467570488$。它来自同一训练集上有界 Brier 二次目标的闭式解；上界确保每个截距 $\pi_j-\lambda\mu_j$ 非负。输入和输出只做总和舍入归一化，**没有 clipping**。这些步骤使用 Python float；raw softmax 来自 PyTorch F32 转 list。

校准源文件 SHA 为 `623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96`。原校准 `profile_id` 为 `8090d993d55edf69e86639f053f02c78325e3f0e01f4351a76ba85ea89a9ec3c`；包含该 ID 的完整对象 canonical SHA 为 `3564934514cf804e67e3dcdc709ff88724cf7fb5a8e7f083103488d0f0aeed39`。私有校准向量没有包含在公开包中。

## 2. 固定比较结果

所有模型和规则在回放前固定。没有用 C/F 选新模型、改类别映射、调校准参数或重训。NLL 按日期先平均再平均，越低越好；C/F 均为已经研究过的旧归档。

| 固定输出 | C NLL | C 命中 / 208 | F NLL | F 命中 / 426 |
|---|---:|---:|---:|---:|
| 原始 raw scorer | 2.305590 | 5 | 2.284818 | 17 |
| **原始完整 v8 价格输出** | **1.578675** | **88** | **1.523954** | **228** |
| 原 artifact 的 32 行训练先验 | 1.577941 | 88 | 1.525972 | 228 |
| 固定 fullprice C 赢家的 raw scorer | 1.494713 | 84 | 1.447846 | 215 |
| 固定 fullprice 赢家 + 同一旧校准器，反事实 | 1.556545 | 88 | 1.498897 | 228 |
| 既定 B200 Jeffreys-0.5 先验 | **1.429856** | **88** | **1.325792** | **228** |

两个校准后输出在所有 C/F 有效标签行上都预测类别 3。原始 v8 相对自己的训练先验，在 C 的日期 NLL 略差约 0.000735，在旧 F 略好约 0.002019。这不足以证明稳定的状态增益。B200 先验仍明显更好，但它利用了比原 artifact 更晚、更多的已知标签；需要单独匹配校准训练人口后，才能公平区分状态信息与先验更新。

后续 [同 B200 校准消融](../calibration_b200/README.md) 已按这个问题完成：四个模型固定、原 v3 数学固定、α=1、同 B200 拟合。原始模型得到 λ=0，输出恰为 B Laplace-1 先验；direct 在旧 F 的 NLL 仅微好于该先验但 Brier 更差，CE 与 fullprice 两项都更差。原 32 行生产 fit 的完整 profile 精确复现，生产 16–32 行约束保持不变，B200 使用独立研究 schema。该补充没有改动本表的原始输出或选择结果。

固定 fullprice 赢家的 SHA 为 `f586be77…1cd7`。旧校准 profile 绑定的是 `94a…`，因此把它用于 `f586…` 是本次明确要求的固定反事实。它没有通过部署时的 adapter 身份绑定，不能叫已准入的新完整 artifact。这里既没有修改绑定，也没有重拟合旧校准器。

完整逐日指标、混淆矩阵、预测频数和缺标签数都在 [result.json](result.json)。仍有 C21、F56 行缺分类标签，未填成任何类别。B 的原始 raw head 在 200 个有效标签上有 119 次预测类别 0，而实际 B 类别 0 计数为零；这个现象被复现，但没有因此翻转输出映射。

## 3. 标签、单位、选项与损失的一致性

| 环节 | 已核对的固定契约 |
|---|---|
| 价格目标 | underlying MID return，不是买卖执行利润 |
| 原始数据目标 | `target_scaled = 10000 * (outcome_mid / anchor_mid - 1) / 100` |
| 训练分箱输入 | `target_scaled * 100`，因此回到 bps 单位 |
| 阈值 | −10、−3、−1、1、3、10 bps |
| 标签边界 | `bisect_right`，对实际 binary64 表达式分箱 |
| 七个候选 | 0 至 6，从最低收益区间到最高收益区间 |
| token/marker 顺序 | `crit.items()` 插入顺序，默认 `range(7)`，每个 marker 对应同序候选 |
| 分数方向 | 较大 raw logit 对应较大 softmax 概率，使用 argmax |
| 原训练损失 | `F.cross_entropy(raw_logits, target_class)`，可加权重 0.1 的已允许 teacher CE |
| 离线标签 | R16 `primary_operational_class` 保留原数据运算顺序；精确有理数标签单独记录 |

七个区间依次为 $(-\infty,-10)$、$[-10,-3)$、$[-3,-1)$、$[-1,1)$、$[1,3)$、$[3,10)$、$[10,+\infty)$。原模块没有以 argmin 作为价格类选择，原生 raw scorer 的 argmax 方向与训练 CE 一致。

[unit_probes.py](unit_probes.py) 直接执行哈希绑定的原 `data.label`、`dataset.rows_for_training`、Laya option renderer 和 R16 label 函数，在 13 个构造输入上核对单位与边界。原训练与离线 operational label **13/13 一致**；七个非边界代表点覆盖类别 0–6。四个精确边界构造点的 binary64 类别与有理数类别不同，已经原样报告，未据此改标签。该检查是算术和接口验证，不是市场实验，也没有重建全部真实 tick 路径。

## 4. 真实训练来源与来源绑定

原 candidate 创建于 **2026-11-04 22:17:07.075 UTC**，训练截止为 **22:15:00.959 UTC**。其 32 个训练锚点位于 **2026-11-03 22:15:59.683 至 2026-11-04 04:54:12.663 UTC**，均早于本轮 B/C/F。目标类别计数为 `[0,5,8,9,5,4,1]`。

原训练数据文件 SHA 为 `3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9`。本次从该文件按原函数重新构建 32 个已选 row ID 和标签，并与原 candidate 的最终前向 receipts 精确核对；训练 raw 概率 receipt digest、均值、类别计数和 cutoff 均匹配。相关七个模块的完整 SHA 也都与原作业记录中的 `runtime_sha256` 匹配。源数据 prefix 声明被纳入哈希记录，但本次没有重新读取并验证所有历史 feed 原字节。

训练方式是从固定 parent `76d6b1bf…b8ff6` 开始的独立候选。每个作业内 4 epoch 连续保留 optimizer；**跨作业重置 optimizer，已完成作业不会累计为同一个持续训练模型**。该候选的价格阶段为 32 个独立样本、64 个 optimizer steps、128 次重复展示，全部 applied、没有 rollback。随后还有单独 ACT 阶段，不能把它的 80 步算作价格训练。

价格训练的 raw CE 从 2.352706 降到 2.350429，raw Brier 从 0.983679 降到 0.982979；最终 raw 命中 1/32。完整校准后和原训练先验都命中 9/32，二者训练 NLL 为 1.683437 与 1.683888。训练诊断本身已显示 raw head 很弱，不能仅凭后来 F 的现象断言存在单位或索引 bug。小样本、固定 parent、有限更新与原表示的影响仍需区分，当前审计没有为它们分配因果责任。

## 5. pocket4 实际当前状态

**2026-12-14 14:28:00.475 UTC** 的只读 scheduler 状态显示 trainer、evaluator、feed 服务都 active；但 RUNNING=0、ADMITTED=0，累计 COMPLETED=114、FAILED=2。最新 candidate 仍是上述 11 月 4 日的 `8fe51f35…`，没有一项正在进行的累计价格模型训练。

状态为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，记录两个 blocker：`HOST_AVAILABLE_MEMORY_BELOW_8GIB` 和 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。当时 MemAvailable 为 7,245,987,840 字节，训练资源门限为 8,589,934,592 字节。旧 MLP learner 为 inactive/disabled。本审计没有修改服务、资源门限、日历规则或生产模型。该状态是带时间戳的观察，不代表之后一直不变。

## 6. 执行与证据边界

本次在原设备重新执行真实完整 price scorer 和原校准模块，935 行起点为来源绑定的 post-LN Z。原 baseline 对缓存最大 logit 误差为 $2.8610\times10^{-6}$，argmax 0/935 分歧；原 scorer 在内存恢复后输出完全一致。935 行 encoder 没有重跑；此前独立 raw-input→tokenizer→encoder→LayerNorm 验证仍只覆盖冻结的 32 例。

主回放耗时 4.066 秒，峰值 Python RSS 776,384,512 字节；任务已确认 exit 0、完整且持久的输出回执。没有 optimizer、没有新候选选择、没有修改源文件或发送订单。原始数据、每行概率/激活和全部权重留在设备，公开包只有程序、协议、聚合及证明范围。

下一项已明确要求的研究是匹配 B200 的校准消融：固定四个已有模型、固定原 v3 闭式公式和 alpha=1，并同时报告 Laplace-1 与 Jeffreys-0.5 先验。它应使用独立研究 profile；生产校准器的 16–32 行人口限制保持原样。
