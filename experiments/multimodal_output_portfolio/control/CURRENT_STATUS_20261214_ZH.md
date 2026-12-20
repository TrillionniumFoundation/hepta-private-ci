# Hepta 多模态输出组合研究：当前状态

状态快照：2026-12-17，用户时区 America/New_York。沿用原入口文件名，以本文和所链原件为准。

**固定生成核的连续 NDU 策略已经取得严格改进、新的切线上界、独立验证与解析方差扣减；实际 22 列 forward/承诺接线正常完成。全仓语义覆盖已到 544 路径。** T 的44件原始产物已全部接收并独立核验；原始四模态联合训练、实际 F32 候选及全仓审阅继续推进。[本轮详细进展](continuation_20261217/publication_tangent_runtime_audit_v1/PROGRESS_ZH.md)。

## 当前数值结果

研究保持原 677d 生成核、原 32 条质量门 κ、原费用、8 输入等权与原公开信息结构。连续类是 box4 精确实数共享头，encoder/decoder 尚未联合训练。

| 主 implicit NDU 项目 | 近似值 | 实际状态 |
|---|---:|---|
| Hamilton16 固定 law | 0.5935079128068688 | 独立参考 |
| index3 精确实数初值 | 0.6196145336001708 | 已验证可行 |
| v2 mean 训练候选 | 0.6262406213905028 | 强基线保留 |
| v2 NDU 训练候选 | 0.6233118889699965 | 原负排序保留 |
| v3 精确前缀候选 | 0.6269311477944751 | 当前最强已验证可行值 |
| Jensen 上界 | 0.6452427158919136 | 前批正常验证 |
| K16 切线上界 | 0.6442542103922975 | producer/独立 checker 均正常 |
| P21 方差扣减上界 | 0.644242546748229 | 1920 个精确案例及解析联接正常 |
| 完整对偶搬运上界 | 0.6442419571181491 | 全424列、3624非负乘子核验正常 |
| 根层风险加强上界 | 0.6437827347073094 | 全240顶点、3600有理cell正常 |

当前最优性差距区间为 `[0, 0.016851586912834303…]`；不宣称全局最优。K16 使用 1088 条新切线，原 32 κ 未放松；精确有理对偶修复后得到有效全局上界。producer 正常产生 8 件 598,164 B，独立 checker 正常产生 8 件 132,621 B、完成 263,324 项检查。ROOT 已核验完整产物字节和正常终态。[producer](continuation_20261217/continuous_policy_recursive_cubic_tangent_v1/ROOT_NORMAL.json)、[独立实现](continuation_20261217/continuous_policy_recursive_cubic_tangent_independent_v1/ROOT_NORMAL.json)。

mean/MV 的原上界 0.7577288734572907 及三 profile 各候选的区间分别保留。全局界针对上述固定精确实数类，不自动覆盖 Hamilton16、实际 F32/fine64、新 encoder/decoder 或完整大模型类。v3 的 64 步精确前缀二分只给出参数边界精度，不能充当 NDU 最优性误差。此前 v2/v3、独立 checker、Jensen 推导和所有负排序原件均保留。[前批结果](continuation_20261217/publication_ndu_phase2_v1/PROGRESS_ZH.md)、[Jensen 联接](continuation_20261217/publication_gap_link_v1/PROGRESS_ZH.md)。

## 实际执行链

T 原科学 job `1a293377fff-774e-c30e` 正常 exit0，unit 已停止。已完整收到 carrier 和全部44件原始科学记录：22 棵条件树、1,672 次实际生成解码、2,794 条事件，公开视图与私有承诺比较完成；CPU52.2619秒、wall54.0621秒。使用固定权重、既有 encoder embedding 与实际小型 adapter/生成 head/状态推进/codec。固定列控制器决定动作，reference 神经 policy 不等于重新优化后的在线策略；没有权重更新或随机源独立性验证。44件共17,987,471B已逐件核验，22个graph解压58,784,451B身份一致；128项保存root端点quality/κ比较均无负margin。[实际结果](continuation_20261217/recursive_event_promise_real_tree_v1/actual_run_01/RESULT.json)、[科学运行记录](continuation_20261217/recursive_event_promise_real_tree_v1/actual_run_01/process_receipt.json)。

原 index3 Torch `c1b8` 仍为 FAILED exit1，unit 已停止，37,590 检查、0 次 policy 查询、0 科学产物；完整失败证据保留。新的 import-only job 正常返回 Torch 2.14.1+cpu，约6.562秒，但没有确定旧失败原因。observable-v2 提案只新增22个有界阶段标记，保持原候选、科学函数和预算，完整执行包已冻结审阅；唯一stage job 1a2935c966e-774e-c40f返回launch_unknown，原身份状态和文件读取报告对应job及新task目录不存在。未知终态保留，science尚未启动。[原失败](continuation_20261217/continuous_policy_two_stage_torch_v1/ROOT_FAILURE_RECEPTION.json)、[导入诊断](continuation_20261217/torch_import_only_profile_v1/ROOT_NORMAL.json)、[可观察性提案](continuation_20261217/torch_index3_observability_proposal_v2/REVIEW_ZH.md)。

## 源码审计与实际修复

冻结 main `9b849ab60cb26677831b3fcac409317093e9585e` 共12,636文件。全文语义审阅从302增至544路径；原分类中Hepta实现仍余489、测试/支持仍余571。现有 Cell BP/Adam、tabular Bellman、artifact owner、prompt registry、OPE和provider生命周期均有实质代码，但它们尚未形成原始四模态的统一训练链。[最新覆盖](continuation_20261217/main_bbe2_remaining_source_audit_v1/batch_11_request_boundary_eval_training_9b849/CURRENT_COVERAGE.json)。

现有 NDU/Merton resource adapter 实际为含方差/协方差和六维资源限制的静态0/1贪心子集选择。默认 App Server 未注入 Hepta prompt host；显式嵌入 host 的 provider policy 已接物理请求。Core 的编码请求 observer 安装点存在，已审默认链的安装缺口继续追踪。[源码报告](continuation_20261217/main_bbe2_remaining_source_audit_v1/batch_10_prompt_optimizer_provider_consumer_9b849/REPORT.md)。

路由候选筛选修复已推送父提交 `24600500`：原资格门先筛选、再排名，全部不合格则失败，重载决策一致性通过后才发布 selected。三个集成测试通过，encoder/classifier/corpus 使用确定性 doubles，未声称真实 encoder 重训。`just fmt` 因环境没有just未完成，未声称全仓CI通过。另两项Rust一致性提案仍未应用或执行测试。[验证记录](continuation_20261217/router_release_gate_fix_v1/ROOT_VALIDATION.json)。

## 原目标剩余工作

继续收紧固定类最优性间距；取得实际F32/fine64候选与随机源成本证据；把原始文字/声音/图片/视频encoder、共享生成状态、动态控制、decoder、NDU和权重更新/重载接成同一条执行链；继续剩余源码审阅及默认入口集成。HIA应以实际状态推进、采样、合同与机器码执行的对照结果证明价值。原HIA和Colab未知任务仅追踪原身份，未重复提交；本批没有声称取得云GPU结果。

本入口只按正常执行与完整证据更新，不把源码提案、任务已提交或单个flag当作blocker闭合。

## 后续解析方差加强已完成

原可行域P的64个物理child各核30个ratio21顶点，1920个精确案例全部正常；64个方差下界皆正。两层逆函数导数下界和原reach下界给出统一扣减D约0.000011663644068434716，将已证去方差K16界收紧至0.644242546748229。原32κ、费用、三个profile保持。执行d61ac8→44025→214aaa exit0，8件1088114B已全字节核验；没有新增LP或模型调用。[完整本批结果](continuation_20261217/publication_variance_floor_v1/PROGRESS_ZH.md)。

## 最新完整对偶搬运

上界已进一步到0.6442419571181491；固定执行和全部八件原始结果正常，差距上限0.0173108093。实际改善约5.8963e-7，下一步关注根风险及72节点共享参数。[完整进展](continuation_20261217/publication_dual_transport_v1/PROGRESS_ZH.md)。

## Batch11 已全文审阅

新增50个源码文件、18015行、653560B，累计544条路径。默认turn/prewarm调用了policy-aware streaming，但已审调用链仍未安装SharedEncoderOwner/NDU训练。真实tabular TrainBound→持久化Publish→Load/Predict链和研究Torch训练器确有代码；其输入与目标尚未接成原始四模态主链。已有三项prompt_factor测试未接owning module的窄修复提案保留，未应用或运行。[报告](continuation_20261217/main_bbe2_remaining_source_audit_v1/batch_11_request_boundary_eval_training_9b849/REPORT_ZH.md)。

## 根层风险加强已完成

原1920案例给56个真实child NDU区间；原P21根概率的30顶点与每顶点15cell完整枚举，8个context的统一根方差下界均严格正。Droot=(2/75)Σρ=0.00045922241083967143，从已覆盖sup Vν的对偶界扣除，得到上界0.6437827347073094，当前可行下界不变，最优性差距区间[0,0.016851586912834303…]。原32κ、232E/2112F、三个profile全部保留，不重复扣inner风险。286e7b→90156→c291cb exit0，15件2489093B全部完整接收核验。[本批结果](continuation_20261217/publication_root_variance_v1/PROGRESS_ZH.md)。

旧F32 stage c40f通过正式process_retire_unobserved取得future_original_launch_fenced=true、retirement_publication_confirmed=true。历史执行仍unknown、current_process_quiescence_verified=false；原请求不可重放。隔离v3的原stage也返回launch_unknown，随后取得正式future-fence；历史执行仍未知，science从未启动。正在审阅官方binary_upload先完整传入wire、stage再从固定文件读取的运输修复，原科学源和预算保持。[完整原生回执](continuation_20261217/continuous_policy_two_stage_torch_observable_v2/ROOT_STAGE_RECONCILE_AND_FENCE.json)。

## T 全部原件与共享90推导已完成

T 的44件共17,987,471B、22个解压graph共58,784,451B和299段元数据已由ROOT独立核验；完整运输失败记录保留。原115 box4在当前72节点的精确90系数表示、共享梯度与同预算mean对照方案已全文审阅，尚无新训练分数。observable-v3原stage c4cd已正式future-fenced，历史未知，未运行science。[完整进展](continuation_20261217/publication_T_full_reception_v1/PROGRESS_ZH.md)。
