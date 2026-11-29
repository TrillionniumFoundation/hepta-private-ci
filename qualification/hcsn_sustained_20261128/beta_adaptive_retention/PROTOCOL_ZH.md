# Beta 六阶段质量缺口：唯一预注册后续方案

## 假设

原固定 Beta gain=0.25 的四个已公开失败都因当前编辑的 held NLL 提升低于原 0.10 门槛；其保护集并未越界。原全三种子、六阶段共用一个部署增益，可能对部分晚期干预幅度不足。测试一个明确假设：每个种子和每个时间阶段，允许开发集在保留约束下选择更大的部署增益，能否补当前编辑收益，而不改变 Beta 写入公式。

这些旧 held 指标已经被研究过。新结果明确称探索性复核，不称新盲测；不以新 held 结果调节规则。

## 冻结规则

唯一候选集合：`0.125, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.625, 0.75, 1.0`。对原始 Beta 第 j 阶段的 raw 权重 W，候选为 `W0 + gain * (W - W0)`。未来 raw 写入仍推进原未缩放 Beta 状态，不把部署增益偷偷写回算法内部。

仅使用该种子该阶段的原开发集，保留满足以下约束的候选：保护集 NLL 增加不超过 0.10；保护集 top-1 下降不超过 0.02；存在历史编辑时，其 NLL 提升至少 0.05。在这些候选中最大化当前编辑 NLL 提升；完全相同时先选择历史编辑 NLL 提升更大者，再选择较小 gain。无可行者部署原父 head、记录无合格更新和质量失败，不用 held 覆盖该决定。

不改变原四项质量门：current NLL gain≥0.10、past gain≥0.05、protected NLL increase≤0.10、protected top-1 loss≤0.02；必须 development 和 held 同时通过。

## 相同输入和对照

保留三个 731,168 参数父模型、96×256 共享 audiovisual/text head、4,984 train / 1,147 dev / 1,311 held 的原 actor 划分、72 text anchors、128 protected train clips、六个句子顺序、固定目标、原 update guard、FP64 求解及每块 FP32 写回。

对照保持原固定 Beta 0.25、RLSEdit μ=32 / gain=1、原 downstream CE Adam / gain=0.25。准备与质量复核阶段可以读取已封存对照 head，明确不把这段读取算作训练；完整时钟阶段则四方法全部实际重新执行六阶段拟合。BP 每阶段对累计干预数据执行 128 Adam 步，总计 768 步。

完整机器协议 `PROTOCOL.json` 钉住 runner、原源码、父选择 seal、原 Beta seal 和原公开 terminal 的 SHA-256。原版本身份与方法主张不因实验成功或失败而修改。

## 预算与揭盲顺序

1. 新策略仅一次，3 seeds×6 stages×9 gains，最多 162 次开发候选评分。
2. 开发阶段不打开任何 held 数组；只读其原 metadata 身份。全部部署 head、增益、开发指标封存为 `prepared/SELECTION.json`，由外层读取 SHA 并显式传给后续 evaluator。
3. 一次新 held 探索性复核；看到新结果后不调整规则、grid 或再尝试第二策略。
4. 预定四方法×三种子共 12 个独立新进程，各最多 60 秒、总预算 600 秒。一种子内循环错开方法顺序，每个方法/种子只一次；失败保留原始输出，不自动重启。

时钟包括进程启动/导入、JSON/hash、模型和数据载入、真实 train/dev/text 特征重提取、六阶段求解或 BP、每个开发候选评分及 gain 选择、head/state 保存、真实 held 特征提取和全部六阶段评分。历史父训练和算法研究发现成本单列，不能与旧 stage-three 1.398×时钟混为同一结果。

全部实际训练使用同一原 CPU 单线程环境，不使用 GPU，不调用外部付费模型。共享主机、OS 文件缓存未清空、每 seed/arm 一次，属于探索时钟；不承诺显著性或严格性能置信区间。

## 冻结身份

- 协议 SHA-256：`d5efe5540af8c57bb97a909f0a5012770b8775d0388a03420d8678ab57dda23c`。
- runner SHA-256：`e9507e6cf77484e4d078273b3391a4ff4e733b15aa3c8b36be51351d279c940b`。
- ai395 新目录：`/home/qq/.local/share/hepta-research/hcsn-beta-adaptive-481716a03823-v1`。
- 实际解释器：`/home/qq/.venvs/rocm10/bin/python`；Python 3.14.4、Torch 2.13.0+rocm10.0.0、NumPy 2.5.2。
- 稳定 PTY：`dpty-6811317b14b07b69bc6e9ec998a3de40fa579bc46da1578b6f2545a145f9f5d5`。

原 process_start locate 的 UNKNOWN 状态继续保留；本次新 PTY 调查和实验是不同的明确任务，没有以新键重启那个不确定请求，也未扫描或清理其巨大 registry。
