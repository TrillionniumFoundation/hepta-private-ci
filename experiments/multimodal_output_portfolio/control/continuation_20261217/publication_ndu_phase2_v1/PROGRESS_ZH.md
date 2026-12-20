# 本批研究与审计进展

**固定生成核上的精确实数策略已取得严格NDU改进和全局松弛上界，v2独立核验也已正常完成；Torch原作业现已核清失败，实际T接线、全仓语义审计和原全模态大模型目标仍未闭合。** 原正文、失败与负排序均保留。

## 1. 实际完成的两阶段研究

固定问题仍为原677d生成核、原95899的32条质量门κ、8输入等权、原公开filtration、原Q32净终值及已含费用。策略研究的是原box4精确实数连续共享头上的两阶段子类；没有联合训练encoder或decoder，没有改写原κ。

| 记录 | 正常原进程与产物 | 主implicit NDU，约值 | 含义 |
|---|---|---:|---|
| 原Hamilton16固定law | 作为原保存参考重算 | 0.5935079128068688 | 独立性能参考，不自动属于精确实数连续头类 |
| index3实数初值 | v2精确比较 | 0.6196145336001708 | 原已证可行初值 |
| v2 mean训练候选 | `05dd28 → 50373 → c10094 exit0`；8件325,845B | 0.6262406213905028 | 主NDU优于v2的NDU训练候选 |
| v2 NDU训练候选 | 同一个完整v2结果，选ray1 | 0.6233118889699965 | 保留原负排序，不把训练目标标签当胜出结果 |
| v3精确前缀候选 | `c56aaf → 4668 → 520cab exit0`；7件109,588B | 0.6269311477944751 | 严格超过v2 mean候选；原门和缓冲全部保留 |

约值仅方便阅读；严格改善由保存的精确区间下端超过参考上端判断。原三个profile分别报告，没有将mean、mean-variance和implicit平均成另一目标。v2两次搜索共享25秒CPU工作预算，并分别使用相同maxiter/ftol/有限射线菜单。[v2正常记录](../continuous_policy_ndu_phase2_exact_real_v2/ROOT_NORMAL.json)、[v2全部精确比较](../continuous_policy_ndu_phase2_exact_real_v2/actual_one/EXACT_COMPARISONS.json)、[v3正常记录](../continuous_policy_exact_prefix_v3/ROOT_NORMAL.json)。

### v2的失败机制与v3的方法修复

v2的implicit端点通过原32κ，但完整前缀的追加guard第6行约为−1.0497993309172805×10⁻¹⁴。因此原预声明13点菜单退到λ=1/2，产生低于mean对照的结果。v2的26条射线、失败行、选择和数值原字保持不变。[原候选菜单](../continuous_policy_ndu_phase2_exact_real_v2/actual_one/CANDIDATES.json)。

v3只对冻结的原射线增加固定64步有理前缀二分，没有再次调用SLSQP或模型，没有放松κ、δ64或γ。谓词P(λ)表示56个精确二次式在整个[0,λ]均非负；它按区间包含单调，即使单个二次式并不单调。最终NDU射线取

`λ = 18446744073639209999 / 18446744073709551616`。

保留下端始终可行、上端不可行，边界夹逼宽度2^-64。这个宽度是参数边界误差，不自动成为NDU误差界；最大可行前缀也不等于沿射线NDU最优点。v3重新核全32κ、24缓冲和三profile精确递归区间，随后才报告改善。[边界与全部最小值](../continuous_policy_exact_prefix_v3/actual_one/BOUNDARIES.json)、[v3精确比较](../continuous_policy_exact_prefix_v3/actual_one/EXACT_COMPARISONS.json)、[推导与执行合同](../continuous_policy_exact_prefix_v3/THEORY_AND_CONTRACT_ZH.md)。

## 2. 全局上界已实际取得，最优性间距尚未闭合

global-upper v1的原进程为 `37bfb3 → 48991 → a4b496 exit0`，完整8件691,313B，128,979项检查、2次LP提案、576次原R聚合。implicit的已证全局上界约为 **0.6489738154286343**。它与目前可行候选之间仍有正间距，`exact_global_optimum_closed`保持false。[正常记录](../continuous_policy_ndu_global_upper_v1/ROOT_NORMAL.json)、[精确对偶证书](../continuous_policy_ndu_global_upper_v1/actual_one/CERTIFICATES.json)、[结果与gap](../continuous_policy_ndu_global_upper_v1/actual_one/RESULT.json)。

此上界覆盖**固定原生成核上的box4精确实数连续共享头类**，使用原κ及必要条件的LP外松弛，未将候选搜索的δ64、γ或P15子类限制加进全局LP。数值dual转换为有理数后检查全部原矩阵列，并用原flow的2Σε修复得到真正可行的证书。它不自动覆盖Hamilton16执行类、任意实际F32/fine64 law、改变encoder/decoder后的新生成核或原完整大模型训练问题。[上界理论](../continuous_policy_ndu_global_upper_v1/THEORY_ZH.md)。

upper v1原结果绑定的是index3与两个v2下界，主NDU较强的下界确实选mean训练候选。v3是后续更强候选，原upper文件不被改写；新的上下界联接须有自己的保存证据。基于Jensen的上界加强仍在准备，本批不预填正常结果或最优性闭合。

## 3. v2独立核验已正常完成

独立checker原进程 `416c47 → 25031 → 614499 exit0`，完整4件24,432B，121,064项检查。仅使用标准库，从原catalogue直接展开质量多项式，不导入生产训练源、原R或SLSQP；核全部26射线的1,456个整段最小值、768递归节点、1,536次独立逆像和40,960个二分步，全部精确区间相等。报告保留mean训练候选在v2主NDU上更强及NDU ray0的负guard。没有重新运行SLSQP或复制生产者的成功标志。[正常记录](../continuous_policy_ndu_phase2_independent_v1/ROOT_NORMAL.json)、[完整核验](../continuous_policy_ndu_phase2_independent_v1/actual_one/CHECKS.json)、[独立数学复核与P16引理](../continuous_policy_ndu_phase2_review_v1/REVIEW_ZH.md)。

## 4. Torch失败已核清；实际T仍未执行

Torch纯数据stage `1a292fdbf67-774e-c1af`正常exit0。science原job `1a292ff5bd0-774e-c1b8`首次为running，随后SSH原deadline到期/断连；这些历史观察原样保留。之后从同一原job取得明确失败：**carrier exit1、unit已停止、unknown_lifecycle=false**。完整16件carrier原件38,531B已逐字回收，科学产物0件。[stage准入](../continuous_policy_two_stage_torch_v1/ROOT_STAGE_ADMISSION.json)、[首次观察](../continuous_policy_two_stage_torch_v1/ROOT_SCIENCE_OBSERVATIONS_1.json)、[连接错误](../continuous_policy_two_stage_torch_v1/ROOT_SCIENCE_OBSERVATIONS_2.json)、[最终失败回收](../continuous_policy_two_stage_torch_v1/ROOT_FAILURE_RECEPTION.json)。

原science.stdout明确记录 `Limited: self_alarm85_not_outer_watchdog`，37,590项检查、policy_entered=policy_returned=0，无模型策略查询成功。service日志记录90.128秒、CPU8.600秒和memory peak2.4M；没有阶段日志，不能据此确定卡在Torch import，也不能认定OOM。本批没有Torch验证成功。晚些时点desktop恢复authenticated/healthy仅是连通性观察，不改写原失败。[science原stdout](../continuous_policy_two_stage_torch_v1/actual_carrier/science.stdout)、[stderr](../continuous_policy_two_stage_torch_v1/actual_carrier/science.stderr)、[carrier receipt](../continuous_policy_two_stage_torch_v1/actual_carrier/RECEIPT.json)。

`recursive_event_promise_real_tree_v1`完整准备已冻结，**未上传、未执行**；其目标仍是原full677d的单个hidden_J/unknown_preaction_error_rate视图、22棵实际T，保留完整graph/payload/h/p/count/leaf/law比较与同一起点的原100秒依赖守卫。`continuous_policy_ndu_phase2_v1`仍是等待真实Torch结果的静态版本，独立exact-real v2/v3不替代这条实际执行链。[T交付](../recursive_event_promise_real_tree_v1/DELIVERY.json)、[原Torch依赖Phase II交付](../continuous_policy_ndu_phase2_v1/DELIVERY.json)。

## 5. 全仓盘点与新48件语义审阅

固定main `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`：12,636文件、1,671目录、1,672个tree身份已重构。原254路径覆盖保留；新batch06已交付48个全文文件（44实现、4测试/支持，20,892行/785,875B），**语义覆盖现为302路径**。hepta-neuron、infer-core、infer-worker-host的实现候选已全文覆盖；Hepta范围仍余651实现、592测试/支持未计入覆盖。全仓语义审计没有完成，源码阅读不等于运行测试。[原目录盘点](../main_bbe2_remaining_source_audit_v1/main_9b849_delta/TREE_AND_COVERAGE_MANIFEST.json)、[新增交付](../main_bbe2_remaining_source_audit_v1/batch_06_modal_training_chain_9b849/DELIVERY.json)、[302覆盖](../main_bbe2_remaining_source_audit_v1/batch_06_modal_training_chain_9b849/CURRENT_COVERAGE_V2.json)。

9b849的Cell/Sequence Reader新增库级接线不等于原始四模态Encoder或训练闭环：输入仍为已有Q24序列，readout仍是单标量轴投影。batch06另给出metrics静态修复提案：仅CURRENT策略重验不应计为用户排序已应用。提案尚未编译、测试、合并或部署，PROPOSED目录只作为审阅附件发布。[main增量报告](../main_bbe2_remaining_source_audit_v1/main_9b849_delta/REPORT_ZH.md)、[batch06报告](../main_bbe2_remaining_source_audit_v1/batch_06_modal_training_chain_9b849/REPORT_ZH.md)、[未应用patch](../main_bbe2_remaining_source_audit_v1/batch_06_modal_training_chain_9b849/PROPOSED_METRIC_FIX.patch)。

## 6. 剩余闭合条件与发布范围

下一步具体闭合对象为：依据原Torch失败定位实际执行瓶颈；完成实际T接线；继续收紧已证上下界间距；验证真实F32/fine64实现及随机来源成本；把已有序列接口接到真实多模态encoder、生成器和训练目标；继续未读源码。当前没有自动采用或部署，没有证明全局最优、encoder/decoder联合训练或所有blocker闭合。

QUEUE只准备具体路径、完整本地字节身份和blob复用证据。DEL内明确正常Git全文回读的blob可复用；不根据PUBLICATION_NORMAL文件存在就断言已发布。v3原源/输入/进程/预算/理论、实际7件及ROOT记录作为新对象，原正文不改。Torch全部ROOT观察和actual_carrier显式进入队列。ROOT唯一写tree、commit、ref；队列准备本身不代表分支已更新。
