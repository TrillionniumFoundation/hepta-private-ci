# 原七行树、alpha / prior / critic / Q 的读取表

下列路径均来自已保存原件与冻结 source，不是按目录习惯猜测。本文只说明现存字段和后续最小只读缺项，不请求或执行新的 H 操作。

## 已完整本地保存的主要原件

以本目录 `new_S_public_originals/originals/` 为前缀：

| 文件 | 字节 | SHA256 | 实际内容 |
|---|---:|---|---|
| `actual/RESULT.json` | 1623267 | `a76e57315e7b9a23967a853726212fbb9b95e9d80eb364a9d3eea1dbba535ef2` | 完整 S public study、全部阶段、数值和 saved-readback |
| `actual/SCORING_RETURN.json` | 1531342 | `4622689348bd6477b0df96b1f96b6a830b1c181b314b2b266940f783fc82a081` | `objectives[episode][joint/direct]`、aggregate、源/阶段/还原证明身份 |
| `actual/PUBLIC_METRICS.json` | 592973 | `d2da9470ae5bcb9d1e375c61a133f7b13e1f66b7511c27daba1a0085efa405e1` | 完整硬质量与静态值的公开摘要，不含所有 C0 内部字段 |
| `exports/NATIVE_CALLBACKS.json` | 970721 | `e99a669e6b691aaefe6f8570ef04701c89905c14782235a981d55120cebe6f0e` | 7 sessions、161 个原请求/返回回调和 capture/ACK |
| `admission/RESULT.json` | 64499 | `5cdf3eebddd82480c3995f77bdeac8aefa997483039a0a28f2be85ca0f2844bd` | 已成功独立 normal 对两完整归档的准入 |

原 ROG 根为 `/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2/first_scoring_v1`。原 `RESULT.json` 在 `science/RESULT.json`；SCORING_RETURN / PUBLIC_METRICS / SAVED_SCORING_READBACK 在 `science/scored/`；原 ARTIFACT_RECEIPT 在根目录。native 小投影位于相邻 `public_export_v1/NATIVE_CALLBACKS.json`，其来源在保留的 EXPORT_SCRIPT 中明确。

派生七行读取表 `SAVED_TREE_AND_LEAF_VALUES.json` 保留原 hard score record、载荷 size/SHA、16 static 精确净值、8 paid 精确净值、root action Q/logpolicy/风险 posterior、4 份原 C0 record 及证书。它是 1384861 字节 / `4bbe0c439796c07d5aee4cce959667e4af13c131a50919cf92307bbee2e31688`。所有派生分数只由原 rational 四则得到。

## 必须区分的六种量

1. **上下文 alpha。** 冻结 `new7_generate.py` 的 `inputs[episode]['alpha']` 是注册的整行 cohort weight 描述符，不是 action 概率。当前 S 的实际 alpha 直接在 `aggregate.cohort_binding`、`aggregate.context_weights_exact`；原 machine context log 在 `aggregate.context_log_mass_F64_words`。四个 P17 是 1/8，三个 P37 是 1/6。原 log 数组为 56 字节 / SHA256 `29290f2226360014cc045ca90263114ea362af434c5566cfd3429f021e70ca7a`，shape 为 `[1,7]`。

2. **推断 action prior pi。** 实际生成时 `visible_modal_critic.soft_policy` 对可见预测作固定温度 softmax，inverse_temperature=4，无旧 routing floor；`policy_return.allowed` 固定可行支持，Stop 必须可行。原 pi 与原 log(pi) 是两组分别保存的 F64 词。S 保留了原 `objective.routing_log_words`（shape5），不是训练时重新算的策略；不要用 `exp(saved_log)` 当成原 pi 的逐字替代，也不要把其精确实数质量默认为 1。

3. **可见 critic 预测 Qhat。** 真正原返回为 G 中 `row['critic_return']`，包含 owner、22 可见特征、raw、sigmoid、values(1×5)、PRE-critic budget。22 特征 = 已付费 root head 的 16 features + 4 missing fractions + 2 budget ratios。`values = -.35 + 1.35*sigmoid(raw)` 是预测，无 target 输入、无 uniform error certificate。S 公开小包含 critic owner identity 但**没有原 Qhat5 数组**；不能用真实 action Q 代替、不能从 weights 重新 forward 当成原返回。

4. **评分后的 actual action Q。** 已完整保存于 `SCORING_RETURN.objectives[e].joint.objective.action_values`，shape5。Q0 是 static15 gross 减 static15 fee，Q1..4 是各原 C0 返回减 current 与 dynamic-root；critic 费在 action CE 后另减。这里还未收该最后的 critic fee。每行 native record 的 child、coefficients、mean/z、原 inverse 返回均保留。

5. **风险 posterior。** `action_posterior`、`external_path_posterior` 和两个 context posterior 是目标风险倾斜的诊断，**不是实际 prior / sampler**。它们不能作为 input-only 已部署控制，也不能反向写入已冻结 G。

6. **event law。** 每 modality 的 raw `(1-p,p)`、native normalized F64 weights 与 exact-raw-normalized rational weights 是三层不同对象。原 native callback 的 `conditioning.raw_weight_words` / `probability_words` / `increment_words` 与 `step` 中的这些字段可全部读取。原证书明确 real reference 为精确归一化 raw F64 weights，不能静默替换为 Gaussian law或将机器输出词当 exact reference。

## alpha / prior / critic 的最小追加只读来源

原 G 完整公开结果的确定定位来自新 S 输入与既有 G/R binding：

`/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1/first_generation_v1/science/RESULT.json`

710257 字节 / `96efded7bc672ed4134ec7ef684cce31d77d92fd730effb2ed0872368b40eb2d`，原 job `1a2b8e286e9-49c7-b3d`，G source MF `1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0`。

冻结 `new7_generate.py` 令 G return 的 `closure.predictions[e].joint.policy_words` 保存 `policy_f64_hex[5]`、`log_policy_f64_hex[5]`、`allowed[5]`、`inverse_temperature_hex`、四份 event raw words。该字段的 path 从 source 确定，但本次只保有原 G RESULT 的身份，**未声称已在本地全读这 710257 字节**。

critic 的完整 Qhat5 需从原 G 的 exact row 读取：按 `closure.predictions[e].joint.phase` 与 `row_receipt` 定位 `new7.complete_candidate_row`；materialize 后取 `critic_return`。可同时读取该 row 的 `policy_return` 和 root/common-static metadata，核 `metadata.critic_return_identity`、`policy_identity` 与 S restore 的 `row_identity`。不得猜 capture 数字，不需要打开目标。已有 R `ROW_00_joint.json` 等 full proof 是身份与验证报告，不应假定含所有 Qhat 数组。后续若只取小投影，须保留原 frame/manifest SHA 与完整 reader 验证来源。

本次不执行这一追加读取。若根已持有同字 G public RESULT，可直接复用；如要导出 Qhat，只需原保存图读取，无需模型/actor/critic/native 新调用。

## 原 source 定位

`source_references/new_G/new7_generate.py:run` 与 `new7_common.py:policy_words` 给输入 alpha 和 prior 原词投影。

`source_references/old_runtime/vendor_b2/core/modal_finite_table.py:generate_row` 给 root + 8 paid endpoint 的生成次序与原完整 row；`visible_modal_critic.py:forward/soft_policy` 给可见预测与固定推断 prior。

`source_references/new_S_v2/new7_score.py:validate_row/score_row` 与 `source_references/old_runtime/vendor_b2/core/modal_finite_objective.py:evaluate_row` 给静态/付费 terminal、4 C0、5-action CE 及另列 external CE。当前树是一个五动作 root 加四个二原子 continuation，不是旧 21-path full Tree，也不表示 16 次控制决策；16 是每个已枚举 physical endpoint 的微步数。
