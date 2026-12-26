# pocket4 实际权重与 PRICE 联合可达性诊断

## 结论与范围

本轮拿到了真实 checkpoint 身份、32行原训练捕获和完整 scorer.1 权重原字。观察到的 trainer/evaluator 是资源守护进程，未见实际训练 worker；source readiness 与资源 admission 都不允许新训练。实际 Laya 原始 PRICE head 在这32个旧训练行上仍为1/32正确。

本轮新增联合 scorer.1+scorer.3 必要界，保留第一层只能编辑前四行的真实位置约束。在明确的**名义实数 effective 增量、保存 anchor 与显式误差条件**下，31个错误行仍全部被排除。仅逐层预算最小负余量为0.09387097765885356；加入全局预算为0.11993704745720307。**这不是任意F32因子、任意GPU核或全模型的无条件不可达证明。**

旧单层界与旧实际对照是核验和复用；联合两层 PRICE 界是本轮新增工作。本轮未停止训练服务、修改 live checkpoint、创建部署候选或发送交易。新增联合计算没有运行模型前向、GELU、梯度或求解权重，未增加fresh/OOS样本。

## 1. 真实进程、时间与 checkpoint

主要只读观察发生于2026-12-21 05:18–05:28 UTC，即纽约时间00:18–00:28。trainer PID3298和evaluator PID3209属于 `historical_training.resident_resource_guard`；该窗口没有见到实际训练工作进程。原 readiness 为`STALE_HOLD_HEARTBEAT`，24/24 probes为`INPUT_UNAVAILABLE`，原因包括历史跨度不足、权威报价不新鲜和端点/路径覆盖不足。trainer admission 明确`admit_new_worker=false`，理由`HOST_FULL_MEMORY_PSI_PRESSURE`；保存时full PSI avg60=1.19，门限0.1。这些是观察时刻的证据，不能扩展成所有过去时段的进程历史。[live_inventory_20261221.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

在观察到的116个候选目录中，最新完成候选创建于2026-11-04 22:17:07.075 UTC，ID为`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，状态仍为`REQUIRES_INDEPENDENT_FUTURE_EVALUATION`。其历史64个PRICE步与80个ACT-only步不能写成今天的新训练；也未独立确认它已成为live incumbent。[live_tensor_audit_20261221.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

| 原件 | 真实结构 | SHA256 |
|---|---|---|
| 基座model.safetensors | 643,835,514字节；170张量；321,908,998个存储元素，含3个temperature buffer | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 原parent adapter | 9,572字节；4个F32张量；2,313参数字 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| 最新完成candidate adapter | 9,988字节；6个F32张量；2,379参数字 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

基座来自`convaiinnovations/laya-multilingual`固定revision `e4e9ddf21a7b1903b7acffd8814ad4307bf63a67`，encoder为mmBERT/ModernBERT，隐藏维768、22个encoder层，另有两个Transformer head层。这个实际模型不能直接等同于显式命名First-Passage、Reset、Call/Put、Belief、Continuation Q、NDU模块的Hepta Neuron研究模型。[live_model_discovery_20261221.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

## 2. 六个实际参数与前向映射

| 参数 | 形状 | 有效编辑位置 |
|---|---|---|
| model.scorer.1.A | 2×768 | 与B组成4×768增量，仅作用于输出行0..3 |
| model.scorer.1.B | 4×2 | 同上；候选BA秩至多2 |
| model.scorer.3.A | 1×768 | 七个选项共享的一个读出行 |
| model.scorer.3.B | 1×1 | 单标量；单行本来秩至多1 |
| model.act_head.2.A | 1×64 | ACT末层输入列0..63 |
| model.act_head.2.B | 2×1 | ACT/ESCALATE两行，增量2×64 |

最大可变effective coordinates为3072+768+128=3968。原profile采用F32，逐层相对Frobenius门为0.005，全局三层门为0.0025。门比较F32已合并的full_effective_weight，实际前向执行base linear加嵌套BA linear，没有额外alpha/rank缩放。因子距离、精确BA距离和F32合并距离不能互换。[source_copies/model.py](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

PRICE链为：encoder输出加type embedding → 两个Transformer head层 → 按marker gather → LayerNorm(768) → scorer.1 Linear(768,768) → 原GELU(approximate='none') → scorer.3 Linear(768,1) → marker mask。保存的scorer1-input是LayerNorm输出x；parent-scorer3-input是第一层linear经过GELU后的h3。h3不能替代x研究第一层编辑，也没有反演GELU。[FEATURES.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

ACT前768维输入来自Transformer head的`h[:,0]`，不是scorer输出。后四维来自PRICE softmax：最大概率、top1−top2、归一化截断熵、有效选项数/255；再经固定Linear(772,256)和GELU，才到可编辑ACT末层。`logits.detach()`只断开梯度，scorer编辑仍可数值改变前三个统计量。ACT标签是固定父答案正确性；0=ACT、1=ESCALATE，不等于BUY/SELL或NDU全轨迹收益。[source_copies/common.py](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)、[source_copies/resident_model.py](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

## 3. 已保全输入及评价口径

第一包106个原件加1个SOURCE_MANIFEST（共107项）、485,660压缩字节，SHA为`57037a98ba78782371fa5219d4a9617bc8e93b0f9d6ee43070972676d8a318db`，包含32行父h3、父/child logits、父scorer.3 base/A/B/bias、latest adapter和manifest；全部已重新核对字节数及SHA。[minimal_inputs_verification.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/minimal_inputs_verification.json)

最小包没有x，但旧capture已保存32份`row-XX-scorer1-input.f32.bin`，各为[1,7,768]、21,504字节，并在FEATURES逐行绑定SHA。本轮收回第二包43个原件/片段加1个SOURCE_MANIFEST（共44项）：这些x、完整W1 base和parent F32 effective、W1 A/B/bias、W3 effective、原parent adapter、ACT基座末层F16片段等。压缩大小1,689,300字节，SHA为`d3bd1a8f6bbec4e579f20c883d64264111acccf3b21d352dffd729d4c77dda7f`；26个传输块与44个归档项全部核验，无新encoder/LayerNorm捕获。[scorer1_copy_verification.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/scorer1_copy_verification.json)

这些全是已曝光的32个旧训练行，标签数[0,5,8,9,5,4,1]，不代表自然市场总体。父与历史child原始分类均为1/32；按保存F32 logits及统一F64 log-sum-exp汇总，CE分别为2.352706016404088与2.3504294552853304。历史child不是本轮建立的匹配训练对照。[frozen_readout_reachability.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/frozen_readout_reachability.json)

## 4. 单层核验、CPU误差与条件F32界

固定h3的实数共享读出模型中，真类须至少追上原预测竞争类，Cauchy必要条件限制可改善margin为`rho ||h_y-h_c||2`。本轮单头核验取rho为原base读出行范数的0.005，约0.0020821783181809604。以保存F32值作精确有理数比较，31个错误行全部不满足必要条件；最接近的一行也至少需要44.064倍该半径。该诊断把原native logits作为固定截距，不是完整native算术证明。[diagnose_frozen_readout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/diagnose_frozen_readout.py)

NumPy嵌套F32线性重放对原native logits最大误差为6.9141387939453125e-6；原native logits对精确实数父linear最大差为7.19489659327941e-6，二者不是同一个误差量。进一步，在固定B、`0<|B|<=1`、精确有效增量满足该半径、有限基本运算无溢出且遵守所列舍入误差模型的条件下，使用`gamma_1542=771/8387837`构造保守界。31个错误仍分离，最小余量0.14382927764863399。[conditional_fp32_readout_bound.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/conditional_fp32_readout_bound.json)

误差模型包含每步相对项及结果级下溢/FTZ绝对项，不自动包含未经核验的输入DAZ、TF32或其它kernel。归档基线落在界内，只证明这次观察与假设相容，不证明所有候选都遵守它。`kernel_operation_contract_independently_verified=false`与`full_native_candidate_universal_proof=false`均保留。[fp32_readout_error_bound.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/fp32_readout_error_bound.py)

## 5. 新增联合两层 PRICE 必要界

详细证明在[JOINT_SCORER_BOUND_METHOD_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/JOINT_SCORER_BOUND_METHOD_ZH.md)，逐行证书在[joint_scorer_necessary_bound.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/joint_scorer_necessary_bound.json)。方法在数字计算前固定，随后获另一代理独立数学与数值复核；没有调用GELU、模型前向、梯度或权重求解器。

| 原字计算的量 | 值 |
|---|---:|
| W1 base范数 | 19.57854739433936 |
| W1 parent F32 effective范数 | 19.578545841614314 |
| W3 parent F32 effective范数 | 0.4164375755688711 |
| 精确未合并父W3前四分量范数 | 0.005990270720262528 |
| 父W1 BA范数 | 0.0007304054243212536 |
| 父W3 BA范数 | 0.00029004993107274615 |
| W1逐层名义半径 | 0.09789272920807157 |
| W3逐层名义半径 | 0.0020821878778443563 |
| 三层名义全局半径 | 0.04900116063007394 |

本项预算分母是父F32 effective，和上一节早期单头base半径并非完全相同。全局ACT父参考由真实四张量scorer-only parent与ACT wrapper零B初始化推导；FEATURES没有独立捕获parent ACT effective张量，故全局紧化单列此条件。仅逐层结果不依赖这个ACT假设。

第一层只能改变h3前四分量，而父W3在这些分量上的范数仅约0.00599。设第一层effective增量范数为r1，读出增量为r3，令

\[
K^2=\|x_y\|^2+\|x_c\|^2+2|x_y^Tx_c|,\qquad D=\|h_y-h_c\|.
\]

由共享第一层矩阵的Frobenius界及GELU全局导数界5/4，联合可改善margin满足

\[
U=r_3D+\tfrac54r_1K(\|v_{0:4}\|+r_3).
\]

候选rank2 BA减父rank2 BA的差可达rank4，计算没有误用rank2增量假设。它放松低秩因子的可实现性，是更乐观的外界；外界仍排除，才支持必要条件结论。

逐层半径已使31个错误行全部保留负margin上界，最小负余量0.09387097765885356。按预定256个范数区间覆盖全局球后，最小负余量0.11993704745720307。例如第14行：原native真类对竞争类margin为−0.14930272102355957，保存anchor的精确实数margin为−0.14930026177474037；联合逐层最多增加0.055429284115886795，全局最多增加0.029363214317537297。

没有把保存h3当成已证明的理想GELU值。若两选项理想父hidden对捕获hidden误差范数之和为ε，候选native margin额外算术误差为τ，必须再加`(||v||+r3max) ε + τ`。本轮给出逐行误差容忍量，没有证明其通用实际上界。全局最小ε余量约0.2865743931702557，只在τ=0时如此读取。任意极端A/B可能引起F32合并与未合并路径的差异；现有norm gate本身没有完成这个全族算术证明。

工程含义是：在原保存表示、限定前四行和紧名义预算下，反复增加同类优化步数缺少修复原始分类的数学空间。更上游结构、编辑位置或目标变更需新合同，不能把本界概括为所有训练或全部权重编辑无效。

独立复核检查149个已暴露输入条目SHA/长度、3个源码SHA、32行label/row join；用独立Fraction IEEE解码重算范数及所有256区间，结果完全一致。审查耗时2.77秒、0模型调用/候选/梯度。[independent_review/review_joint_bound.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65/independent_review/review_joint_bound.json)

## 6. 与旧实际对照的关系

旧Phase A已完成24臂实际F32 adapter与原未合并重放，全部原始分类仍1/32。无保护direct ridge CE约2.3393383242304133；PGD10/64/1000与direct落盘逐字相同，置换标签对照CE约2.3393384561525075，几乎相同。严格保护40行之后只剩数值量级变化。本轮没有重跑，也没有从旧总时间推出未记录的逐臂速度倍数。参见hepta-runtime原`laya_price_readout_20261220_4e1f/phase_a_r7/REPORT_ZH.md`。

旧scorer1_baseline_r2已完成72行原双层CPU资格，32训练行仍1/32、argmax保持；post-GELU及logits整张量不是逐字相同，仅通过预定经验兼容门。原报告明确未做上游可达性数值计算，本轮补的是这个必要条件缺口。

以上均针对原始head。旧candidate manifest另有train-only校准9/32，训练先验也为9/32；不能用raw1/32覆盖校准记录，也不能将校准当成独立泛化或NDU收益。

## 7. 独立工程复核与剩余边界

新增`weight_cohort_complete_subject`只接受artifact_id，复用既有owner/state绑定、完整member descriptor核验和inverse source hash回读，没有绕过owner或提升质量旗标。初始静态审查与真实执行追加审查分别保留在[runtime_complete_subject_independent_review.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)、[runtime_complete_subject_execution_review.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)。

首轮空hosts fixture与既有配置校验冲突的失败被保留；第二轮仅采用原有disabled-host fixture模式并加入config SHA，同一二进制完成3次完整读取、2次拒绝、正常EOF、原件/副本不变和无cohort journal，终态exit0、输出complete/durable。本代理只审源码与保存回执，未重跑MCP；首轮private stderr未在本地聚合文件内，未冒称亲读该原stderr。原64MiB容量门仍不覆盖643MB完整Laya基座。

本代理另独立复核B49 F32盒内最近格点修复：526次解码/roundtrip、2625个精确dyadic RN32比较、2630个完整局部格点投影问题全部通过。它只认可存储几何与单次预算协议，不能替代实际行为保护。[b49_f32_storage_repair_independent_review.json](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)

| 尚未闭合项 | 现有证据边界 |
|---|---|
| 新鲜训练/独立未来数据 | readiness仍失败；32行已曝光，不能代替未来评价 |
| 全部F32 admission因子的统一质量证明 | 名义有效球、合并存储、嵌套linear、capture误差已分清，尚无全族kernel/因子幅度证明 |
| 全checkpoint原生readback | 小B49接口已资格；完整643MB基座仍超64MiB门 |
| 六个Hepta Neuron机制到Laya的映射 | 已定位真实scorer/ACT路径，没有伪造按研究名称对应的张量 |
| 全轨迹NDU价值和部署资格 | 0新未来样本、0全轨迹价值调用、0部署候选；局部数学和只读接口不能替代 |

两份原件包含真实权重和隐藏向量，保留在完整私有证据包。GitHub研究分支发布方法、代码、哈希、聚合/逐行证书和复核记录；不发布原权重、隐藏向量、原数据集或live配置。联合脚本消费原两包并自动核SHA与row_id/input_id；单层脚本消费第一包。全部本轮新增工作都按实际范围记账。

## 8. 发布索引

完整原件包：[Pocket4_Laya_WeightSpace_Bounds_20261221_4f65.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)。私包内的报告保留打包时相对路径；本独立报告将可公开的证书指向研究分支，其余证据名指向私包，并明确第二包43个原件/片段加1个manifest的计数。解包后各证据位于`pocket4_audit/`下，原始内容由`PRIVATE_PACKAGE_MANIFEST.json`逐项绑定。冻结数学方法、代码、数值结果和独立审查未修改。

GitHub目录：[qualification/wsp_laya_bound_20261221_4f65](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/wsp-laya-bound-20261221-4f65/qualification/wsp_laya_bound_20261221_4f65)。
