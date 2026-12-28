# 同源 survival-cohort 到生产估值图：最小接口契约（source-only）

本设计依据当前已读 joint_world_model.rs、riccati_graph.rs/validate/solve/episode、riccati_joint_model.rs 与 ledger state。当前47候选和38门均不改；0 H、Rust、参考入口或新拟合。TrustedShapeOwnedV2仍待实际父绑定，本文不把它写成已具备的生产资格。

## 1. 两处确定接口阻断

**完整来源字段缺失。** JointWorldModelV1 的 private Estimate 仅保存每个 (state_id,action_id) 的 (next_state_id, exact outcome, count, sample/evidence IDs)。duration、public mark、completion cost、censor status没有进入原fit及digest；模块头也明确不发明duration/reset。不能从当前模型推回这些字段，或仅将其拼进ID后声称含有已验证语义。

**同一行的共同费用/时长约束。** RiccatiGraphActionV1和JointCountedRequestV1只有一个duration与terminal_fee_q32。riccati_graph_validate::check要求每个child.clock=parent.clock+duration、child.C=parent.C+共同fee；solve::run按此形成请求。因此cohort的每age可展开为一tick，但同tick的随机Done费用不能直接塞进旧row。不能把费用移到flow外再扣，也不能给已含真实cost的child假报旧C。

此外原fit全局拒绝DuplicateSample/DuplicateEvidence。逐age复制样本再fit会违背同源口径；重命名evidence不是修复。

## 2. 新immutable event/cohort来源，旧V1保持

建议独立版本的ImmutableJointEventModel/CohortView，不放宽旧V1验证。原单份记录保留source sample/evidence、初始公共query、committed action、duration tick、public mark、completion cost、next state、原outcome和completion status，全部纳入新模型身份，原证据只准入一次。

若接已有JointWorldModelV1，需完整冻结sidecar，用原(sample_id,evidence_digest)双射连接每个source，核state/action/next_state/outcome均一致；sidecar也有独立digest。缺duration/cost等原字段则MissingCompletionMetadata，不能猜测。第一版更清晰的实现是一次冻结augmented source；旧模型和sidecar方案另有完整join成本。

outcome继续是原[-Q,Q] join key，不自动当净收益或terminal gross。终端assessment和完整累计费用仍沿NDU合同另接。synthetic=true/DENY_ALL及原provenance限定不抬高；hash与来源连接不认证真实物理law。

最小有限profile只允许完成时间属于预声明整数tick、全source complete、等待中仅Done/StillPending、无额外信号或中断动作、held P按已知规则固定。unknown/right-censored返回unresolved，不补零或暗退费用。

## 3. 同源条件view和公开事件

由同一private immutable source生成lifetime-bound cohort view。query绑定模型/source、初始公共信息、committed action、start clock/C/P、age及合法survival history；若存在其他公开事件，不能只按age合并。

view保留原record索引/借用，不再fit。N_k=count(D>k)；Done_b=count(D=k+1,完整公共完成键=b)；survivors=count(D>k+1)。模型内部逐层核N_k=N_(k+1)+ΣDone_b，不接受caller自填counts。N_k=0表示不可达，不做条件除法。

Done key含time、mark、已公开cost、next state及完整公共history。hidden outcome、terminal label和evidence ID不得生成分别可选择的节点。同完整key必须共同选动作，不同已公开费用则不能忽略该信息。各receipt引用原source IDs；跨age重复引用可产生真实复制/扫描费用和retained-sample预算，但不形成新增独立观测。

## 4. V2估值接缝与branch cost

新V2 valuation应以不可伪造cohort view为来源，内部生成pending/Done continuation，而非让caller自填中间value或detached prediction：
- pending每age仅强制一tick，继续等待不是重新选择任务；
- 数值仍复用原Q48指数与条件mean运输，不重写算术核；
- Done后仅完整公共完成键对应的节点可选声明的合法catalog；
- 专用CohortRowReceipt保留原source/age/partition/count/evidence/clock/C/P；
- 不把新来源硬装成JointWorldModelPredictionV1或旧JointCountedReceipt的授权token。

旧solve(model:&JointWorldModelV1,...)硬调用普通joint evaluator，需明确新版本或crate-private sealed provider；旧入口保持旧provider，不开任意外部prediction/value回调。

随机Done费用需要V2逐child校验C_child=C_before+c_b与time/provenance。不能更改V1共同fee验证来容纳它。若先实现只允许共同确定fee的受限profile，必须说明该范围尚未覆盖完整随机cost law。

可以研究零时间settlement辅助节点，但它必须是不可控、不可导出owner菜单的内部边界，并明确费用何时真实发生。实际已经付费的完成状态不得以旧C暴露给owner；不能仅因E=1不改数值就把该节点当真实公开决策点。较清晰的V2是直接保留branch cost，在独立validator中先接好完整terminal-cost continuation，再使用原纯flow算术。

## 5. 现有API具体定位

| 现有文件/接口 | 最小新边界 |
|---|---|
| Bellman joint_world_model.rs 的fit / private Estimate | 旧版原字；新的augmented event model或sidecar owner放独立模块，字段缺失显式拒绝 |
| Bellman lib.rs | 新typed模型/view薄导出，旧API不改 |
| NDU riccati_joint_model.rs | 旧owned预测路径保留；新cohort view/receipt独立，不输入detached预测 |
| NDU riccati_graph.rs / validate | 新pending/Done phase、原source和逐branch cost/time；旧graph约束不放松 |
| NDU riccati_graph_solve.rs | 逐行硬调用普通joint evaluator是当前断口；用显式版本/密封provider内部求continuation |
| NDU riccati_graph_episode.rs / episode_work_meter.rs | 同一private counter，scan/copy/hash前预付；first error/Drop不退款，不造fresh counter |
| NDU modality_portfolio_ledger_state.rs / ledger.rs | 本阶段不改；旧point fee/clock/ACK合同不因新数学估值自动扩大 |

现ledger record_service_payment要求实付fee等于选中row的共同terminal_fee，confirm_service对真实completion/clock作原接合；没有可据此调用的任意StillPending setter。本阶段新V2只是估值源与图接口，不授予pending中重新选任务、更新P、clear unknown或伪造ACK。真正随机completion执行需要单独版本化survival/Done receipt与物理资源结算，不能在本设计中声称已闭合。

## 6. 工作帽与验收出口

新来源原始N、age D、实际公共group数须在allocation/hash前检查。原graph的4096 nodes/rows、16384 edges、262144 retained-source引用帽不因新模型自动扩大。N<=16384也不保证细分duration/mark/cost后仍<=1024 atom或4096 node；超界必须拒绝，不合并影响控制的公开字段。

逐层引用总量ΣN_k以及Done/post额外引用按实记录；真实scan/分组/hash/clone逐项计费。已冻结shape profile可在其正常资格后复用可信view收费思路，但本设计不能把新构造开销记0或推断200m一定成功。结构费也不是业务NDU fee或wallseconds。若构造发生在实际决策过程中，其真实业务费用/延迟仍须在估值前正确纳入成本时钟合同。

有意义的后继回归应覆盖：同源age分割与全原evidence；同公共键hidden样本不得分开选；零mass不除；history/C/time/P错配；unknown/censored首错；branch fee与V1不兼容明确拒绝；同私有账户复制/扫描前预费及cancel/首错保留；旧API/旧拒绝不变。当前不写入这些新生产文件，不冻结或运行新gate。

此方案仅为下一生产gap定位。真实38父→47机械绑定及现normal gate继续第一优先。
