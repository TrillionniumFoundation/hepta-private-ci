# Raw controller 的原件准入、拟合、决策和评分接口

本组新增 wrapper 不改已经冻结的 PLAN、7/10 维推理、原始 FSA 重放或强凸拟合内核。它对应 constrained96 actor v2：run_cloud SHA `79d4778a64a17a1b66de43ee624c5607f5ea2145bf7e4c3e8883d6a02b9af6ae`、bundle SHA `1c080620bce591baf8fb2cbab135086f2555c0224a481e76e719e84c4c7ec9bb`。实际使用时仍逐项读取并验证提供的冻结 SOURCE_MANIFEST，不能只凭本说明认定一次执行有效。

## 准入和成本边界

`data.load_cohort(originals, actor_bundle, selection_manifest)` 先核验原件清单、五项 actor 源、七项依赖、原始 PLAN/INPUTS 字节、模型权重身份和全部 192 个有序调用。每条 gzip 记录按完整顺序合并分片，验证每片、完整压缩字节和完整解压字节的长度及 SHA；单片 4 MiB、最多八片、解压最多 512 MiB。只在内存保留一条完整 token support 记录，重放后保留初始特征、raw、身份和成本。

tokenizer 原始文件必须符合预先固定的字节身份；完整 ASCII token 表由独立 ByteLevel 重建器推导，再与 live tokenizer admission、CPU processor preflight 和默认配置隔离正控制对照。每个实际生成 token、有限 score 支持集、字节区间、末尾 EOS 与原始输出均重新验证。归一化 score 指标使用冻结 binary64 公式严格重算；跨 libc 若出现不一致则准入失败，不静默引入容差。

v2 在压缩前保存的 token IDs/count、raw SHA、score reduction 与完整输出验证耗时必须与最终记录一致。全批真实费用保留 192 次调用、load、preflight、download、全运行墙钟、score reduction、验证、原件写入费用。score reduction 和验证嵌在 generation_call_wall 内，不能重复相加；output persistence 位于调用之后。provider 分配、回收和 release 由 runtime 回收层绑定，本 parser 不替代该层。

离线策略只选择已经执行过的 initial/refine 前缀；其 `trace_cost` 是这些记录的费用回放，不是一次新策略执行的延迟。`input_copy` 零模型调用不能消去生成整个研究批次已经支付的费用。固定效用中的 eta 乘实际输出 token 数；GPU/CUDA/墙钟另行完整报告，不能把 token 惩罚称为硬件成本的精确货币估值。

## 三个 CLI

从 `generative_controller` 目录使用 Python 模块方式运行。`--out` 必须指向不存在的新目录，成功结果和失败日志均不覆盖旧运行。

```sh
python -m constrained_controller.fit \
  --artifacts ORIGINALS --bundle FROZEN_ACTOR_BUNDLE \
  --selection-manifest SELECTION_MANIFEST.json \
  --train-targets scoring_only/TARGETS_train.json \
  --calibration-targets scoring_only/TARGETS_calibration.json --out NEW_FIT_DIR

python -m constrained_controller.predict \
  --artifacts ORIGINALS --bundle FROZEN_ACTOR_BUNDLE \
  --selection-manifest SELECTION_MANIFEST.json \
  --critics NEW_FIT_DIR/CRITICS.json \
  --critics-fixed NEW_FIT_DIR/CRITICS_FIXED_BEFORE_TEST_SCORING.json --out NEW_DECISION_DIR

python -m constrained_controller.score \
  --artifacts ORIGINALS --bundle FROZEN_ACTOR_BUNDLE \
  --selection-manifest SELECTION_MANIFEST.json \
  --critics NEW_FIT_DIR/CRITICS.json \
  --critics-fixed NEW_FIT_DIR/CRITICS_FIXED_BEFORE_TEST_SCORING.json \
  --decisions NEW_DECISION_DIR/TEST_DECISIONS.json \
  --decisions-fixed NEW_DECISION_DIR/TEST_DECISIONS_FIXED_BEFORE_SCORING.json \
  --targets scoring_only/TARGETS_sealed_test.json --out NEW_SCORE_DIR
```

评分命令只有在所有比较中的生成源、完整原件、拟合权重、offline 决策和独立 online 执行固定后才能实际调用。当前实现验证不授权提前解封。

fit 先完成 target-free 原件准入，然后仅读取 train/cal 两个角色的固定标签文件，按选样清单验证字节身份后才解析。它保存全部 36 个候选、12 个 calibration 选择，以及每个候选的优化和 calibration 明细。predict 没有标签路径参数，生成全部 15×32 个原始输出前缀与费用。score 在首次打开 sealed 标签之前重新准入原件、核对权重 source/marker、全部候选网格和 calibration 选择、重算全部测试决策和前缀成本。质量聚合复用已冻结的纯评分函数，输出 schema 为 `hepta.ndu.raw-constrained-prefix-scores.v1`。

每项策略保留三个 eta 的 CE、全部 32 条结果和 P17/P21/P24/P29 各八条结果。可再对 `SCORES.json` 调用已冻结 `cluster_summary.py`，保留四 cluster 等权描述、固定 primary 与全部 comparator 的配对差值；没有总体显著性或置信区间主张。

## 独立 online 的最小 gate

`ONLINE_GATE.json` 只导出预声明 `ndu/uncertainty10/eta_1_256` 所选的两个十维 head，绑定完整 critic SHA、PLAN SHA、calibration 所选 lambda 与候选、特征顺序和两个纯推理模块的 SHA。schema 为 `hepta.ndu.raw-constrained-online-gate.v1`。cloud 只需 Python 标准库：

```python
x = raw_features(damaged_text, complete_initial_record, "uncertainty10")
choice = decide(x, complete_initial_record["output_token_count"], gate["heads"],
                "uncertainty10", "ndu", 1/256, budget=128)
```

乘积按冻结特征次序逐项形成 binary64，再用 `math.fsum` 求和，固定裁剪，严格比较，相等 stop。初始记录包含实际 scores，不能把 refinement 观测或目标放进特征；在线每个策略重新生成 initial，并保存与离线轨迹可能不同的新原件。

## 验证状态

`PIPELINE_VERIFICATION_V3.json` 对应当前 source，26 项合成检查通过：实际 ArtifactStore 的多分片 gzip 回读和损坏拒绝、固定 actor 输入/模型/生成 header、训练/标签隔离、36 候选/12 选择/10维 gate 序列化、15×32 重决策、四 cluster/三 eta 聚合、刷新 checksum 后的语义费用篡改拒绝、三个真实 CLI 在读标签前拒绝缺失原件。全部标签字符串均为人工构造，模型/GPU 调用为零。

完整真实 tokenizer admission、CPU receipt 和实际 192 条 raw 记录仍须在回收后通过 production gate。本报告不将合成 header 视为真实 runtime/tokenizer 证据。首轮 19 项及其执行记录保留在 `pipeline_validation_v1` 与 `PIPELINE_VERIFICATION.json`；补齐 actor v2 账本和序列化网格验证后的第二轮为 `pipeline_validation_v2`；第三轮 `pipeline_validation_v3` 修复并验证评分失败审计：已经尝试读取标签但 checksum/解析失败时，`sealed_targets_read=null` 表示不确定，不能误记为 False。三轮均成功，源码身份分别保留，当前轮的两个新增检查使用人工构造的错误 checksum 标签。
