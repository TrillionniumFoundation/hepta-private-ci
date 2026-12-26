# PFT 双风险、完整路径概率与实际模型验收

## 2026-12-21 当前补回与独立验证

最新状态见 [当前审计补充](local_parameter_field_v1/audit_20261221_0bf8/CURRENT_PROGRESS_ADDENDUM_ZH.md)。本轮补回了原执行主机已经完成、此前未纳入入口的结果，并新增独立复算；下面两轮固定矩阵编辑的失败记录按历史保留。

|研究线|当前证据与入口|
|---|---|
|Dense 局部参数场|原 `dense_stored` 主表示的驻点残差失败[继续保留](local_parameter_field_v1/theory/real_dense_v1/run_v1/RESULT_REVIEW_ZH.md)。预先保存的 `dense_mixed` 在另一冻结协议下完成[真实模型验收](local_parameter_field_v1/theory/dense_actual_v1/run_v1/RESULTS.json)，原27项门通过，33步含EOS的自由greedy正确。本轮新增[全保存数组独立复算](local_parameter_field_v1/theory/dense_actual_v1/independent_0bf8/RESULT_REVIEW_ZH.md)，1352项检查通过，其中重新计算18项冻结科学门；没有重跑模型或改写原失败。|
|共享 backbone 批处理|[原有实际结果与成本](local_parameter_field_v1/native/shared_backbone_batch_v1/analysis_v1/RESULT_REVIEW_ZH.md) 已补回：固定CPU、64个已曝光前缀上，B=8/32相对B=1的三轮中位模型吞吐为2.5156/2.7664倍；原1434项独立复核通过。这是CPU前缀批处理结果，尚未证明相对现有B=16路线、HIA或跨节点训练的收益。|
|Matched-diffusion|本轮同一科学源码在Colab完成[13/13数值检查](local_parameter_field_v1/theory/matched_diffusion_v1/cloud_v2/RESULTS.json)，见[执行回执](local_parameter_field_v1/theory/matched_diffusion_v1/cloud_v2/EXECUTION_RECEIPT.json)与[独立数学审阅](local_parameter_field_v1/theory/matched_diffusion_v1/INDEPENDENT_MATH_REVIEW_ZH.md)。这是已有matched-noise推导的独立实现及动态核对；普通浮点求积不是严格误差包围，跨环境墙时不作加速结论。|

**Dense G=18 已完成新注册的5391次前瞻验收及保存数组独立复算。** [原运行](local_parameter_field_v1/theory/dense_population_0bf8_v1/run_v1/RESULTS.json)取得5391次零命中与13项检查通过；[独立读回](local_parameter_field_v1/theory/dense_population_0bf8_v1/independent_0bf8/RESULT_REVIEW_ZH.md)的43387项检查全部通过，覆盖177903个支撑对。其结论为同一冻结有限语料分布和声明算术/IID条件下，单次条件错误率≤1/20的期望绝对NLL变化≤.01；没有合并旧5092或已观察64行。见[设计](local_parameter_field_v1/theory/dense_population_0bf8_v1/DESIGN_ZH.md)与[执行回执](local_parameter_field_v1/theory/dense_population_0bf8_v1/execution_0bf8/EXECUTION_RECEIPT.json)。[端点可辨识性与训练说明](local_parameter_field_v1/audit_20261221_0bf8/INVERSE_IDENTIFIABILITY_AND_TRAINING_ZH.md)给出一般历史权重非唯一的线性反例及规范化场的可解条件。广域学习、联合backbone更新、真实高效去中心化训练和生产采用仍须直接证据。

本目录研究：给定父 checkpoint、固定模型特征、目标输出与保护条件，求原能量最小的参数更新，并把能量度量与质量风险度量分别保留。输入 token、初始参数、目标输出和终端伴随条件是不同对象；目前成果覆盖固定读出层的有限优化与验收，没有完成从单一输入输出恢复历史全模型权重。

**论文源对齐已完成。** [来源一致性审计](local_parameter_field_v1/audit_20261221_0bf8/PFT_PAPER_SOURCE_ALIGNMENT_ZH.md)直接核对了 `hepta-papers/journal/jmlr` 的正文、定理条件及历史实验。main 家族卡仍引用旧稿，不能据其 `concept_only` 标记判断新稿进度。新稿已有完整优化器状态和全 backbone 更新实验；其训练观察场与本地 hidden-dependent 权重场仍需建立变量、动力学和噪声对应。当前局部构造不直接继承论文的强耦合主定理，已知两段文本也不自动确定历史权重。

## 历史第二轮：固定矩阵更新的两臂实际科学验收均失败

直接约束已暴露fresh64平均NLL后，有限缓存中的可行更新已经构造并密封。新主候选 `direct_nll` 在真实 Pythia14M CPU/F32 前向中通过路径概率、greedy EOS、旧96风险和已暴露fresh64平均NLL门，但失败 **保护最大logit漂移门与next64平均NLL门**。固定比较臂 `design951` 失败 **已暴露fresh64与next64平均NLL门**。两臂均执行完整并恢复全部父状态，科学验收均为失败。

|实际指标|原验收门|direct_nll，第二轮主候选|design951，固定比较臂|
|---|---:|---:|---:|
|33步完整路径概率|≥0.95|0.9510009266775188|0.9509999797486712|
|保护16行最大logit漂移|≤0.00001|**0.00001049041748046875**|0.00000858306884765625|
|已暴露fresh64平均ΔNLL|≤0.01|0.008998950624305724|**1.4061762255755008**|
|本轮next64平均ΔNLL|≤0.01|**1.7516293490547312**|**1.362064218189882**|
|保留的失败门|全部通过|protection、next64|exposed64、next64|

新主候选的保护NLL与top1子门均通过；保护失败来自最大logit漂移。[精确F32数组诊断](direct_nll_actual_v1/fp32_protection_diagnostic/RESULT_REVIEW_ZH.md) 将唯一超门定位到零基行4、token 390，实际变化为−11/1048576；精确仿射变化与求值残差差分分别保留。特征同一性仍依赖执行记录，该诊断不推断BLAS内部顺序或统一误差界。其已暴露fresh64平均NLL通过也不等于逐行不变：该面板top1改变25/64，平均前向KL为0.6347684546。next64如今已经暴露，不能作为未来候选的未见验收。

先读 [第二轮独立实际复核](direct_nll_actual_v1/analysis/run_v1/INDEPENDENT_ACTUAL_REVIEW_ZH.md) 和 [实际结果图](direct_nll_actual_v1/figures/ACTUAL_NLL_AND_PROTECTION.svg)。本次 [独立复核记录](direct_nll_actual_v1/analysis/run_v1/REVIEW.json) 的 **1597项检查全部通过**，确认两臂六类面板、安装读回、父状态恢复、计数及上述失败结论；它不把执行完整改记为科学成功。实际成本为8.6411秒墙时、11.4011秒CPU，backbone/head各211次，不能据此比较完整训练速度。

## 历史第一轮：固定矩阵更新的三臂实际科学验收均失败

固定主候选 `design951` 在真实 Pythia14M CPU/F32 前向中通过路径概率、greedy EOS、保护16行、暴露96行和风险门，**只失败 fresh64 质量门**。三个固定候选均完成并恢复父模型，`complete=true`；三个候选的 `scientific_success` 均为 `false`。

|固定候选|实际完整路径概率|fresh64 平均 ΔNLL|保留的失败门|
|---|---:|---:|---|
|design951，主候选|0.9509999797486688|**1.4061762255755008**|fresh64|
|LP，对照|0.9863461447489331|**3.8580648769475925**|protection、fresh64|
|κ10，历史对照|0.9500001262663561|**0.39609460825708037**|exposed96、fresh64、effective_risk96、actual_risk96|

原验收概率为0.95；exposed96/fresh64 平均 ΔNLL 上限均为0.01。主候选的0.951是预先固定的设计裕量。实际运行成本为7.8746秒墙时、10.5543秒CPU，backbone/head各276次；这不是完整训练速度比较。

先读 [实际结果综述](fresh64/ACTUAL_REVIEW_ZH.md)，再看 [结果图](fresh64/figures/FRESH64_ACTUAL_RESULTS.svg)。最终 [V3独立核验](fresh64/INDEPENDENT_ACTUAL_REVIEW_V3.json) 的 **1112项检查全部通过**，确认执行完整、逐面板指标一致以及上述失败结论。科学门没有借比较容差放宽；V1/V2记录也保留。

## 研究文件地图

|主题|主要入口|已经得到的结果及边界|
|---|---|---|
|参数场与边界条件|[端点与参数场推导](PARAMETER_FIELD_ENDPOINT_BRIDGE_ZH.md)、[双二次型](DUAL_QUADRATIC_BOUNDARY_ZH.md)|积分器参数动力学下端点能量与作用量的联系；明确可识别性、约束资格及适用条件。|
|全参数固定J纠正诊断|[非收缩证明](FROZEN_J_NONCONTRACTION_ZH.md)、[独立精确复算](FROZEN_J_NONCONTRACTION_INDEPENDENT_REVIEW_ZH.md)|原36点失败轨迹的保存坐标给出严格欧氏Lipschitz下界q>3、13、2；排除包含展示点对的统一非扩张性，不推出不可达或所有方法失败。|
|固定端点、独立风险预算|[dual_risk.py](dual_risk.py)、[Colab结果与成本](colab_run_v1/PUBLIC_COST_RESULTS_REVIEW_ZH.md)|Colab CPU完成10个案例，9个接受、1个因计算风险下界拒绝；这是已暴露缓存上的有限问题。|
|完整路径概率与零风险可行性|[概率构造](ZERO_RISK_PROBABILITY_REVIEW_ZH.md)、[LP结果](zero_risk_local_v1/RESULTS.json)|28个可写类加冻结词表桶，保留完整词表概率；LP给出旧96零风险空间中的可行构造，不声称原能量最优。|
|零风险最小能量|[推导与V1–V3记录](ZERO_RISK_MINIMUM_ENERGY_REVIEW_ZH.md)、[原0.95 V3](zero_risk_minimum_energy_local_v3/RESULTS.json)、[0.951设计点](zero_risk_design_energy_local_v1/RESULTS.json)|原0.95能量12.1390877431；第一轮主候选能量12.1962494137。保留V1/V2数值拒绝及原坐标残差。|
|第一阶段正风险预算下界|[切面下界推导](POSITIVE_RISK_TANGENT_BOUND_PROOF_ZH.md)、[结果](positive_risk_tangent_bound_local_v1/RESULTS.json)|未加入直接fresh64 NLL门的原等式保护问题，F64下界12.0483508421；第一轮主候选相对下界差约1.22754%。保护容差另有修正；未进行区间误差包围。|
|第一轮实际模型与独立复算|[冻结执行器](fresh64/run_actual.py)、[公共数据清单](fresh64/actual_v1/PUBLIC_ARTIFACTS.json)、[独立复核说明](fresh64/INDEPENDENT_ACTUAL_REVIEW_ZH.md)|实际安装、全词表NLL/KL/top1、父状态恢复与成本已记录；新面板质量未通过。|
|覆盖几何|[覆盖与边界信息](COVERAGE_AND_BOUNDARY_INFORMATION_ZH.md)、[fresh64只读诊断](fresh64/coverage_diagnostic_v1/README_ZH.md)|保存F32矩阵的精确秩由112升到128，旧零风险方向不能得到统一的新面板风险倍数保证；不排除正风险或小NLL编辑。|
|联合低风险预算|[切面下界证明](JOINT_COVERAGE_RISK_BOUND_PROOF_ZH.md)、[数值结果](joint_coverage_risk_bound_local_v1/RESULTS.json)、[独立复算](joint_coverage_risk_bound_local_v1/INDEPENDENT_REVIEW_ZH.md)|原路径门下的联合风险下界F64诊断为7.1136209874；保护容差修正后7.1135902142，高于两个预算之和0.00005。这只限制联合二次风险路线；后续直接NLL有限缓存构造可行，实际验收仍失败。|
|联合风险严格分离|[有理下界证明](EXACT_JOINT_MARGIN_BOUND_PROOF_ZH.md)、[整数验证结果](exact_joint_margin_bound/run_v1/RESULTS_V2.json)、[独立整数复核](EXACT_JOINT_MARGIN_INDEPENDENT_REVIEW_ZH.md)|计入保护容差后，严格证明联合风险大于19/5000=0.0038，超过十进制总预算的76倍。只使用保存F32常量的实数仿射模型、整数和Fraction；未判定完整F32 GEMM可达集或直接NLL门。|
|直接能力约束|[精确NLL／KL表达与下一问题](EXACT_CAPABILITY_RISK_NEXT_PROBLEM_ZH.md)|保留原路径、保护、旧风险与原能量，直接约束已暴露64行mean ΔNLL；给出凸性、KKT及完整共享softmax/HVP。44个冻结真标签行仍有非零损失与导数贡献。|
|直接NLL原拟合失败记录|[唯一SLSQP结果](direct_nll_diagnostic_v1/run_v1/RESULTS.json)、[独立源码审阅](direct_nll_diagnostic_v1/INDEPENDENT_SOURCE_REVIEW_ZH.md)|唯一SLSQP运行143次迭代、外层2.4980秒，严格设计0.951／0.009门有微小超差，admission=false；原F64/F32缓存门通过，失败完整保留。|
|固定单步可行性修复|[原坐标修正推导](direct_nll_feasibility_repair_v1/ONE_STEP_DERIVATION_ZH.md)、[接口复核](direct_nll_feasibility_repair_v1/INTERFACE_INDEPENDENT_REVIEW_ZH.md)、[结果](direct_nll_feasibility_repair_v1/run_v1/RESULTS.json)|使用固定1e-6内余量，仅一次最小原能量范数的代数修正；设计F64、原F64及原F32缓存门全部通过。能量18.1643479230，不声称全局最优。|
|直接NLL与原正风险预算下界|[证明](direct_nll_positive_risk_bound/PROOF_ZH.md)、[结果与归一化范围](direct_nll_positive_risk_bound/run_v1/RESULT_REVIEW_ZH.md)|使用完整112维ker P和原旧风险预算2.5e-5；原0.95／0.01门及保护容差下F64能量下界17.6417528413，修复候选相对下界差约2.96226%。未进行区间误差包围，不是实际F32或全模型最优性证明。|
|第二轮独立实际验收|[冻结执行器](direct_nll_actual_v1/run_actual.py)、[公共数据清单](direct_nll_actual_v1/actual_v1/PUBLIC_ARTIFACTS.json)、[独立实际复核](direct_nll_actual_v1/analysis/run_v1/INDEPENDENT_ACTUAL_REVIEW_ZH.md)|第二64KiB语料及两臂已事前密封并完成模型评测，全部父状态恢复；两臂科学验收均失败，本次1597项独立检查通过。|
|实际F32保护差异定位|[精确分解证明](direct_nll_actual_v1/fp32_protection_diagnostic/PROOF_ZH.md)、[结果](direct_nll_actual_v1/fp32_protection_diagnostic/RESULT_REVIEW_ZH.md)、[独立审阅](direct_nll_actual_v1/fp32_protection_diagnostic/INDEPENDENT_REVIEW_ZH.md)|896个保存F32单元以整数精确分解；主候选唯一超门由仿射变化与求值残差差分构成，独立Fraction单元复算一致。保留特征同一性的执行记录前提，不改实际失败。|
|HIA原生功能|[范围与证明](native/PROOF_AND_SCOPE_ZH.md)、[实际原生调用结果](native/qualification.json)|二维有界整数风险谓词完成27882次原生/oracle一致检查；包含保守量化接入，尚无完整浮点概率求解器或训练器。|
|Hepta Neuron分解接口|[共享softmax分解](DECENTRALIZED_SHARED_SOFTMAX_PROOF_ZH.md)、[接口约束](NATIVE_COUPLED_ADAPTER_CONTRACT.json)、[分片结果](decentralized_coupling_local_v1/RESULTS.json)|18组逻辑分片比较、3次HVP差分检查通过；共享分母、HVP均值和全局风险预算不可省略。尚无此耦合问题的物理去中心化训练收益。|

## 冻结与数据来源

### 第二轮：直接NLL构造与next64实际验收

真实执行源码冻结于 `9dac322a74d92628b16e52efe1cf4bf5f246edde`；唯一原拟合源码冻结于 `282d9799007c698a9235dbcac9ec54f8bc2117e5`；固定单步修复源码冻结于 `49af2f1bfee1ac2fcbad82d3afcc651304ddee7f`。失败的原拟合及其候选归档完整保留，修复是单独授权、固定协议的一次代数操作。

[第二轮SEALED_MANIFEST.json](direct_nll_actual_v1/SEALED_MANIFEST.json) 在实际评测前随提交 `11d323716dfac701a9c6e1e6288187cdac9f2ea9` 发布，SHA256为 `c8cb49225baf23b0f8a58734756fd87d168a0301a8d6f467590639cde46bb414`。其中绑定实际源码、父模型、固定两臂更新及原科学门。修复候选归档SHA256为 `b341c22aa9bbb5fdaaf1b8169365c4a55262e82624bb7e455bba96e8a55bf7c8`，主更新原始数组SHA256为 `18ffb41ad875e0817548ef2aca49c15987927ad0b2e11a488f5e695fed28cea9`；旧design951比较臂字节保留。

[NEXT64数据协议](direct_nll_actual_v1/NEXT64_DATA_PROTOCOL.json) 固定同一TinyShakespeare源的字节区间 `[65536,131072)`，独立分词，64个起点为 `160*i`、上下文长度128。候选与门先密封，随后才读新token、标签、特征与logits；与此前186行及面板内部的精确重复均为0。数据现已暴露。实际 [PUBLIC_ARTIFACTS.json](direct_nll_actual_v1/actual_v1/PUBLIC_ARTIFACTS.json) 的SHA256为 `60c5009aa25808d7c8de3ef6c35dbadd635d5a81e967b8afb693613715e972d5`，绑定5个公共payload文件；私有原始回执不属于发布包。

### 第一轮：原三臂与fresh64实际验收

第一轮实际研究的 **source/data freeze** 是 `ee85c4e1b2ebaaed3767d0fd8ae8e7ff9a083992`，**seal commit** 是 `72b654d35af87e3374f6376c51d6dd3853bbcddb`。后续复核、诊断和说明不改变这次执行身份。六个执行源、五份数据、固定候选次序与全部科学门在 [SEALED_MANIFEST.json](fresh64/SEALED_MANIFEST.json) 中绑定；其SHA256为 `06a2484e613d533c1e82ea7d3dd4f96993f42e58ea70fe30a2e634387e5971eb`。

- 已暴露输入源自提交 `ed2970a1f59e9e55323c51a4b20930cdede86fd9`；[INPUT_MANIFEST.json](INPUT_MANIFEST.json) 绑定 `inputs/INPUTS.npz`（SHA256 `a7b1ef8d1a6ecc1cfe53726ae21a72c85d99c92bf9ae2b9cf6e4317383511e01`）及各数组。它与 `fresh64/data/EXPOSED_CACHE.npz` 字节相同。
- [候选来源](fresh64/data/CANDIDATE_PROVENANCE.json) 绑定候选源提交 `12388229faf0d5510fded62e47b81289f0289eef`：design951与LP分别取既有归档的 `ideal_update`，κ10取旧缓存的 `archived_kappa10_update`。最终候选NPZ的SHA256为 `4e7200a1e4deb65baabfaf6dd53c91608c03a380034257483f2619fc246da5da`。
- [数据协议](fresh64/FRESH64_DATA_PROTOCOL.json) 固定 TinyShakespeare 前65536字节、tokenizer、`9472+160*i`的64个起点和128 token上下文；[旧数据复制记录](fresh64/data/LEGACY_COPY_RECEIPT.json) 保留来源。新面板与原122行无精确重复。数据如今已暴露，不能再次充当未来候选的未见验收。
- 模型revision、checkpoint/tokenizer字节、版本和资源条件在 [RUNTIME_PROFILE.json](fresh64/RUNTIME_PROFILE.json)；公开结果、恢复及成本在 [净化执行回执](fresh64/PUBLIC_EXECUTION_RECEIPT.json)。公共结果只包含白名单文件，原始私有会话信息不属于发布包。

## 重放命令

以下命令均在本 `dual_risk/` 目录执行，参数与对应脚本CLI已逐项核对。数值重放需NumPy/SciPy；最小能量脚本还依赖仓库中既有的 `continuation_20261220/path_probability_floor/v2/`，应保留原目录结构。版本与源码摘要以各运行回执为准。每次使用新的输出路径，保留既有结果和失败。

先复核第二轮已保存的真实模型结果；这里不调用模型，也不拟合：

```bash
mkdir -p replay
python -B direct_nll_actual_v1/analysis/verify_results.py \
  --manifest direct_nll_actual_v1/SEALED_MANIFEST.json \
  --expected-manifest-sha256 c8cb49225baf23b0f8a58734756fd87d168a0301a8d6f467590639cde46bb414 \
  --source direct_nll_actual_v1 --artifacts direct_nll_actual_v1/actual_v1 \
  --expected-public-artifacts-sha256 60c5009aa25808d7c8de3ef6c35dbadd635d5a81e967b8afb693613715e972d5 \
  --output replay/next64_review.json
```

正式独立复核的1597项检查包含私有／公开投影一致核对。上面的公开重放不提供私有原始回执，相应检查会省略，实际生成的检查数可以不同；科学门与完整面板复算不变。下列命令复核第一轮及其只读覆盖诊断：

```bash
mkdir -p replay
python -B fresh64/verify_actual_results.py \
  --manifest fresh64/SEALED_MANIFEST.json \
  --expected-manifest-sha256 06a2484e613d533c1e82ea7d3dd4f96993f42e58ea70fe30a2e634387e5971eb \
  --source fresh64 --artifacts fresh64/actual_v1 \
  --expected-public-artifacts-sha256 3af3baede63192f27785f34910ab2fb9fed121c86c05f5c0106680f435658f1e \
  --output replay/actual_review.json

OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python -B diagnose_fresh_coverage.py \
  --actual fresh64/actual_v1 --seal fresh64/SEALED_MANIFEST.json \
  --candidates fresh64/data/CANDIDATES.npz --output replay/fresh_coverage

python -B exact_joint_margin_bound/verify_witness.py \
  --parent fresh64/actual_v1/PARENT_STATISTICS.npz \
  --seal fresh64/SEALED_MANIFEST.json \
  --witness exact_joint_margin_bound/run_v1/WITNESS.json \
  --output replay/exact_joint_margin.json
```

最后一条命令仅用Python标准库，以整数和有理数验证既有见证；无需NumPy、Torch或模型权重。见证生成、六组精确测试和两种独立整数复核的身份均保存在 [MANIFEST.json](exact_joint_margin_bound/MANIFEST.json)。它不重新选择候选或生成新的数值见证。

再重放已暴露缓存上的数值研究；这些命令不提供新的质量验收：

```bash
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2
python -B verify_archived_results.py --inputs inputs/INPUTS.npz \
  --run-directory colab_run_v1 --output replay/colab_review.json
python -B run_archived_study.py --input-dir inputs \
  --manifest INPUT_MANIFEST.json --output replay/fixed_endpoint
python -B run_zero_risk_study.py --inputs inputs/INPUTS.npz --output replay/zero_risk_lp
python -B run_zero_risk_minimum_energy_v3.py --inputs inputs/INPUTS.npz \
  --initial zero_risk_local_v1/CANDIDATE.npz --output replay/minimum_energy95
python -B run_zero_risk_design_energy.py --inputs inputs/INPUTS.npz \
  --initial zero_risk_local_v1/CANDIDATE.npz --output replay/design951
python -B run_positive_risk_tangent_bound.py --output replay/positive_risk_bound
python -B decentralized_coupling_check.py --output replay/logical_shards
python -B run_joint_coverage_risk_bound.py --output replay/joint_risk_bound
```

正风险下界、联合风险下界与分片脚本读取源码声明的**既有固定归档**，不会自动改用上述新重放输出。联合风险使用已经暴露的fresh64，仅作回顾性几何诊断；其概率核限定于既有高概率锚点，见[实现范围](joint_coverage_risk_bound_local_v1/IMPLEMENTATION_SCOPE_ZH.md)。Colab的原科学提交为 `492e60cd3dc549c70eea94e503880962d247aa55`；上面是本地数值复现与原云端产物复核，不会创建云任务。云端材料化入口为 [prepare_colab_runner.py](cloud/prepare_colab_runner.py)。

HIA重放另需Linux x86-64、Python3.12、GNU ld，以及包含 `hepta/` 包的固定编译器提交 `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`。把 `PFT_HEPTA_CHECKOUT` 指向该检出目录后：

```bash
python -B native/qualify_risk_guard.py \
  --hepta "${PFT_HEPTA_CHECKOUT:?set the pinned compiler checkout}" \
  --output replay/native_risk_guard
```

真实模型重放须另满足冻结 `RUNTIME_PROFILE.json` 的完整运行条件，经过 `run_actual.py` 默认preflight后再显式execute；对已暴露面板的重跑属于复现。`fresh64/README.md`与`direct_nll_actual_v1/README_ZH.md`保留各自冻结源编写时的准备说明，当前状态以本页、实际结果和对应轮次的独立复核为准。

## 仍未闭合的目标

**未见质量保持、全模型逆解与完整训练、真实多参与者去中心化收益、HIA完整训练执行均仍开放。** 直接NLL约束的有限缓存可行构造已经完成，第二轮实际验收仍失败。当前完整词表概率、最小能量和风险下界结果成立于明确的固定特征问题；实际新面板失败不能由旧缓存成功抵消。覆盖诊断解释了有限样本保护缺口，没有给出总体质量保证。逻辑分片等价性尚需物理节点、通信与故障处理、实际安装，以及同质量端到端成本比较；有界HIA风险核尚需扩展为全耦合数值接口。fresh64与next64如今均已暴露，后续候选应使用新的事前冻结协议和独立质量数据，保留两轮全部失败。
