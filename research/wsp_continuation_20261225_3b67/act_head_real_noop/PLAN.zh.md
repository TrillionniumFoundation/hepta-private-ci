# 真实 ACT head：先闭合 NOOP，再决定编辑/BP

## 本次唯一执行候选

阶段 0 只验证既有 child 的真实 ACT2 缓存与原层计算一致，并导出后续数学需要的 base 分支原字。使用原 72 条、原 child 六因子 checkpoint 中的 ACT A/B、原基座 ACT2 weight/bias、原 CPU 数值环境和原 `MaskedActionLinear` 类。调用该最后一层 72 次，每次 batch=1；其 base hook 应返回 72 次。完整 encoder、完整 Laya、梯度和优化器均为 0，不产生新权重候选。

每个输入为固定 `[1,256]` F32LE 的 1024 字节，预期 logits 为固定 `[1,2]` 的 8 字节。必须全部逐字相等；不以容差、相同 argmax 或换后端来替代。遇到不一致保留失败及计数，不继续求编辑或 BP，也不改原缓存。原 72 full forward 的 144 次 parent/child 执行保持历史身份，不与本次 72 次 head-only 调用相加后称为新完整模型实验。

基座只读取有界 safetensors header 和 ACT2 两张量的 1028 字节 F16 payload；分别核对已扫描 checkpoint 的完整张量 SHA，再精确扩展到 F32。没有重新复制、下载、全哈或实例化 643.8 MB 模型。当前 adapter 与旧 72 child 同为 SHA `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。

## 输入、输出和标签

`MATERIAL_INVENTORY.private.json` 保存只读源材料清单，原 UTF-8 SHA 为 `1defaf1e60ee51eedca751be55a0ce9d6ccc50c63a491bb878f78e2db01d922b`。其 144 个 child ACT2/logit 条目来自原 1296 文件 manifest（319222 B，SHA `48ed8b0e51bf77c4890d19077f4d0c728c37175bb93f910d433d37302f4ce3a2`）。该 inventory 不做数值评价或模型调用。

NOOP 后保存 72 行 base logits、replay logits、ACT256、F32 基座 W/b 和原 child A/B。每个 row 记录 index、role、输入/预期/实际 SHA、逐字一致及 mismatch 数。原始字节是后续 Fraction 推导输入，不能从打印的小数重建。

只有原索引 32–71 的 40 条 ACT 行可用作 ACT 质量标签：20 个原 parent_correct=true 对应 ACT=0，20 个 false 对应 ESCALATE=1。索引 0–31 是 PRICE 输入保持区，不参与 ACT 拟合、accuracy、Brier、NLL 或诊断成本。40 条也全部已曝光，仅为固定开发支持上的机制检验。标签不按本次 child/CPU/校准 PRICE 的表现重定义；WATCH226、历史480均不纳入，不冒充新 holdout。

全部 NOOP 原字通过后，调用原 `v2_action_inference` 72 次，保留原冻结 T、`|margin|>10T` OOD、5/6 研究推荐及无交易权限标记。质量只汇总 ACT40：raw accuracy、覆盖/abstain、覆盖集 Brier/NLL、raw 与研究推荐的 parent-correctness 诊断成本（wrong=3、escalate=0.5）。它们不是交易收益/NDU；没有编辑，不能宣称改进。

## 预算中心与后续家族

真实 caller 在 PRICE 前 `restore_parent` 一次，ACT 阶段不重新设 parent_effective。历史该 child 的 reference 是旧 job parent；原 parent 缺 ACT 因子，所以历史 ACT 参考是基座。若下一新 job 明确以当前 child 作 parent，预算才重设为 child。阶段 0 不选择新中心或半径。

后续先分析两个明确家族：固定当前 A、只改反对称 B 的单标量；固定当前非零反对称 B、只改 A 的 64 维方向。原 B 的两字恰为 `9e8123bc9e81233c`，数值为 ±0.00997963361442089；后一家族在实数下覆盖任意 64 维 margin 方向，无需先换 gauge。固定 A 失败不能代表完整 64 维不可分；F32 最终候选必须重新按真实未合并算序核验。

先用阶段 0 的真正 base logits 与实际 ACT256 建立理想/条件机器可达上界，保留整个 ACT 2×256 的预算分母及 global gate。原 norm_report 使用 F64 reduction/division/Python pow，严格覆盖所有原 gate 接受参数还需要其误差合同。附加 Fraction 精确预算只能与原 gate 取交集，不能偷换旧规则。没有完整后端合同，分别报告条件排除、理想预算排除和具体候选验证。

若可证明预算内所有错误目标都无法翻转，停止无意义的固定步数 BP；若仍有可达目标，再独立冻结同一中心/半径/T/ACT40 的直接编辑与 BP。两者必须同家族、同目标、同数据，记录所有提案、舍入、拒绝、验证及冷加载成本。阶段 0 没有授权自动改变目标、放大预算、扩大特征或选择新样本。
