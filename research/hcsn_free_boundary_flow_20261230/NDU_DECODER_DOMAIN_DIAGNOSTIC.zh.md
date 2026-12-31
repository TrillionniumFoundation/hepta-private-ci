# NDU 保存输出的目标无关充分凸域诊断

2026-12-30，America/New_York；完成于 03:21:53。此报告记录第一次有限检查，三个核心文件已冻结。后续目标依赖检查单列在 [NDU_DECODER_TARGET_CURVATURE.zh.md](NDU_DECODER_TARGET_CURVATURE.zh.md)，不改写这里的原始结果。

## 结论

读取四个分支保存的 image/speech × validation/test 共 **16 件最终重建文件**后，图像的目标无关充分区间 `[1/3,2/3]` 覆盖各组 **34.1837%–35.9634%** 坐标，八组均为 **0/64 样本全坐标通过**；语音有效 mask 内的保存输出全部落入 `[-1/3,1/3]`，八组均为 **64/64 样本全有效坐标通过**。

**图像未通过的是目标无关的充分条件，不能据此排除依赖真实 target 的更大凸域。语音通过的是已保存 validation/test 浮点输出，不能外推训练样本、精确实数网络预激活或整个编辑预算。** 四分支复用相同开发集样本，不能当作四份新增独立样本；这些 heldout 已暴露过，原记录说它们未参与当轮步长选择，本次又用于域诊断。[原 RESULT][result]

## 实际执行与规则

ROG job `1a2c60a93bb-49c7-1f48e` 已 succeeded / exit 0，stdout 完整 39,085 B、stderr 0，无自动重试、超时或截断。Python 3.12.3 / Torch 2.9.1+cpu；诊断内部 CPU 0.759473 s、wall 0.856941 s。这只是解析/统计耗时，不能作为训练加速比。[执行回执](NDU_DECODER_DOMAIN_RECEIPT.json)

先依据固定 RESULT 对 16 件文件全部逐一核对 bytes/SHA256，然后调用 `torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")`；均成功。共读取 **20,055,024 B** 重建。另四件 CURRENT checkpoint 共 12,879,332 B 只按不透明字节验证 SHA/大小，未加载权重。**0 模型前向、0 编辑、0 训练、0 求解器、0 HIA/native 调用。**

核验还覆盖 schema、CPU FP64 有限值、shape、固定 rows、generation 及语音 lengths SHA。保存的 per_example_mse 和 continuation 逐值等于原公开 RESULT；原 MSE 没有被改变，本阶段也未读取 targets 重算 MSE。[保存接口][evaluate] [输入身份][normalized]

主比较是存储 binary64 数值对精确有理闭区间：用 Fraction 构造端点，再将端点向区间内部舍入到 binary64。因而不会把最近的浮点 1/3 误作数学 1/3。另统计 `1e-12` 端点邻近数，各组均为 0；这个容差不改变主判定。比较不提供真实网络激活的数值误差包络。

## 图像：区间 [1/3,2/3]

每组 [64,28,28]，50,176 坐标，无 padding。完整 below/above/outside 计数和逐样本通过布尔值在 [结果 JSON](NDU_DECODER_DOMAIN_RESULT.json)。

| 分支 | split | 区间内坐标 | 区间内比例 | 全坐标通过样本 | 最小值 | 最大值 |
|---|---|---:|---:|---:|---:|---:|
| original_mean | validation | 17152/50176 | 34.183673% | 0/64 | 0.020280181 | 0.834608826 |
| original_mean | test | 18045/50176 | 35.963409% | 0/64 | 0.020677599 | 0.835874072 |
| original_ndu | validation | 17155/50176 | 34.189652% | 0/64 | 0.020281339 | 0.834591495 |
| original_ndu | test | 18045/50176 | 35.963409% | 0/64 | 0.020679221 | 0.835884472 |
| context_mean | validation | 17853/50176 | 35.580756% | 0/64 | 0.023379384 | 0.814031241 |
| context_mean | test | 17717/50176 | 35.309710% | 0/64 | 0.025442719 | 0.814847219 |
| context_ndu | validation | 17861/50176 | 35.596700% | 0/64 | 0.023395285 | 0.814056006 |
| context_ndu | test | 17720/50176 | 35.315689% | 0/64 | 0.025450045 | 0.814880432 |

## 语音：区间 [-1/3,1/3]

有效 mask 为 `arange(4096) < lengths[:,None]`，与原语音 MSE 相同。validation 有 190,330 个有效坐标，test 有 180,493 个，全部在区间内。

| 分支 | split | 区间内有效坐标 | 全有效坐标通过样本 | 有效最小值 | 有效最大值 |
|---|---|---:|---:|---:|---:|
| original_mean | validation | 190330/190330 | 64/64 | -0.078552421 | 0.081100829 |
| original_mean | test | 180493/180493 | 64/64 | -0.075597291 | 0.079326536 |
| original_ndu | validation | 190330/190330 | 64/64 | -0.078552804 | 0.081101051 |
| original_ndu | test | 180493/180493 | 64/64 | -0.075597676 | 0.079326759 |
| context_mean | validation | 190330/190330 | 64/64 | -0.180603902 | 0.156757836 |
| context_mean | test | 180493/180493 | 64/64 | -0.160396293 | 0.144156215 |
| context_ndu | validation | 190330/190330 | 64/64 | -0.180574378 | 0.156736978 |
| context_ndu | test | 180493/180493 | 64/64 | -0.160394706 | 0.144155938 |

padding 独立记录：validation 有 71,814 坐标、56 个含 padding 的样本；test 有 81,651 坐标、60 个含 padding 的样本。八组 padding 也全部在区间内，逐组 min/max 见 JSON。无 padding 的样本在 padding 判定中为 null，不把空集合计作通过；padding 不加入有效比例。

## 来源、代际与数据可用性

科学产物固定 commit `82655405824dbd8bd56d55fd86ae0d11ae35d849`，scope 为 `research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1`；理论入口是 #8872 在 `c6638a0f5c1438fca7316b7ab20d50e26e0f0961` 的 NDU_DECODER_SOURCE_BINDINGS。[固定来源及别名](NDU_DECODER_DOMAIN_PROVENANCE.json)

每件原重建 SHA/bytes、generation、输入 SHA 和 mask 身份都保留在两个 JSON 中。同一 arm/split 的 image 与 speech 共用 generation；不同 split 可以不同，因为 Fence 摘要包含 label、输入、参数、configuration 和 RNG。**generation 不是单独的权重 SHA。** SOURCE_FREEZE 的 SOURCE_ONLY 是源码冻结阶段状态，不应覆盖后续实际执行的 RESULT。[冻结清单][freeze] [Fence/Checkpoint 定义][models]

| 产物 | 此阶段确认 | 未据此获得的证据 |
|---|---|---|
| 16 件 FINAL 预测 | 每件 image 405,217 B / speech 2,101,661 B；hash 与安全加载通过 | 没有训练 split 重建 |
| 4 件 CURRENT checkpoint | original 每件 2,842,143 B；context 每件 3,597,523 B；hash 相符 | 未反序列化权重，没有隐藏缓存 |
| 私有保留归档 | 58,112,108 B，原 SHA 相符 | 本阶段未解压或重新逐 member 验证 |
| targets 与输入 | loader、manifest、归一化 source/target SHA 有明确绑定 | 本阶段未新读取原 inputs；后续 target 检查单独记录 |
| hidden / preactivation | FINAL schema 没有这两个字段；checkpoint 只含 model/head state_dict | 不能从标量 final_train 汇总或最终权重直接恢复隐藏状态 |

原 RESULT 的私有文件索引是 16 件 FINAL + 12 件 CURRENT/GRADIENT/GRADIENT_POINT，没有训练重建或初始预测 tensor。已知同代目标可由固定 `training_data.load(INPUTS_ROOT, manifest_sha256)["datasets"][split][kind]` 接口读取；source、target、lengths、rows 全部明确。target 为归一化 source 的独立 clone。必须复现 `u8 -> float32 /255 -> float64` 与 `s16le -> float32 /32768 -> float64`，不能用另一种精度替换后仍声称身份相同。[加载器][data]

## 冻结交付

| 文件 | bytes | SHA256 |
|---|---:|---|
| NDU_DECODER_DOMAIN_DIAGNOSTIC.py | 10,487 | `81771176b48536c61fc97c406b37e338ffc0abc0eec8734fa3dede70766f3cb4` |
| NDU_DECODER_DOMAIN_RESULT.json | 39,086 | `529d2a891401ad508e279fb7b65c592658d1d8779fa49f704a6d477153175c25` |
| NDU_DECODER_DOMAIN_PROVENANCE.json | 16,851 | `04ff513dedb320deb225c6e7578d326743496002c13529f215591d9128f385b6` |

结果文件比 stdout 多一个结尾换行，解析对象一致。只发布聚合数值、每样本通过标记/坐标数与身份信息，不发布图像、音频、逐坐标重建、权重或私有绝对路径。复现脚本使用 `--results-root` 接收操作员本地映射，无法凭公开统计还原原 tensor。

[result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/RESULT.json
[normalized]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/NORMALIZED_INPUT_IDENTITIES.json
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/metadata/SOURCE_FREEZE.json
[evaluate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_evaluate.py
[models]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py
[data]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_data.py
