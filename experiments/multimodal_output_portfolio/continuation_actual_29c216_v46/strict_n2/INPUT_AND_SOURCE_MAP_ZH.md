# 原字输入、生产者映射与root接口

## 1. 输入不是新的生成实验

入口只接受UTF8 JSON原字和纯标准库数学。所有数字原子明确为 `{"f64_le":"16个小端hex"}` 或 `{"fraction":["约分分子","正分母"]}`。禁止JSON浮点token、NaN/Inf、字符串float/float.hex自动转换、重复字段及未知字段。u64不经JS Number。

`schema=ndu.finite-n2.saved-digital-real-interval.v1`。顶层完整字段：

| 字段 | 意义 |
|---|---|
| candidate_id | 当前完整生成/状态/owner端点身份，64hex |
| comparison_family_sha256 | 预先冻结的同任务、支持与解释族 |
| a_definition | exact_one_plus_rho 或 rn64_one_plus_rho |
| terminal_mode / support_size | literal5/1，law5/2，law5/94 |
| payoff_semantics | retained_numeric_atoms 或 original_hard_fractions；literal仅前者 |
| context_log_f64_le | 原两行context两个little-endian log词 |
| rows | 按原序两个不同packet/row |
| binding | 以下12个完整引用，无自动true flag |

binding必须有 producer_manifest_sha256、producer_archive_sha256、producer_normal_sha256、saved_reader_result_sha256、root_origin_admission_sha256、source_mapping_sha256、complete_endpoint_sha256、utility_definition_sha256、data_definition_sha256、fee_definition_sha256、cohort_sha256、target_release_sha256。

这些哈希不代替原件。实际outer必须保存原normal、完整源MF和既有完整reader准入，逐字段核输入所指的capture/typed/CAS/ACK/owner/outcome/payoff；本值库不访问媒体或巨型上游归档，也不会声称已经替root完成该审计。

## 2. 行、费用和事件

每行字段为 row_id、packet_id、state_sha256、policy_log_f64_le[5]、fees、events[4]、terminals[9]。行顺序固定，不排序/重新择样。

fees包含source_sha256、stop、terminal[4]、current[4]、dynamic_root、critic。每个值按实际词或Fraction标签精确解读，范围[0,1/4]；没有根据实测耗时重新计价。stop对应原static_total[15]，terminal共同扣在C0输入，current与dynamic_root扣在inverse之后，critic扣在action CE后。

这里减费是新实数表达式中的精确减法。原native request内已舍入的child word应保留为来源/浮点对照，但不能静默覆盖此处的 `terminal_exact − fee_exact`；若另研究“把native child word也作为叶子”的问题，须明确另立输入定义，不能声称已闭合全部浮点算术误差。

第m个event包含mode=m、source_sha256、raw_weight_f64_le[2]、increment_f64_le[2]、quality_log_f64_le[2]、rho_f64_le、kappa_f64_le、amplitude_f64_le。C0 raw q/p分别在[1/16,15/16]，随后精确归一；xm<0<xp、1≤xp−xm≤8、|x|≤8。rho∈[0,1]、κ/A∈[0,1/4]；rho、κ必须精确落在2^-192网格。q+p不强行当1；H的event log与C0原权两个表示都必须保存，互不代替。

policy log词位于[-16,0]且最大≥−2；context在[-2,0]且最大≥−1；event quality log词用同route域。终端logit词在[-256,256]。这些是本片新明确工况，原数据不满足就拒绝，不能改值或门来追认原实验。

## 3. 完整terminal

固定key顺序为stop、paid:0:-、paid:0:+、…、paid:3:+。

literal5每个节点字段为key、source_sha256、values[5]。每值在[0,1]。如果原B在非等值分支保存F64 CE、等值分支保存Fraction，可逐字保留这些原子；该模式不重新证明内部terminal CE的实数值。

law5每节点字段为key、source_sha256、support_sha256、support_ascii、logit_f64_le、payoffs、outcome_source_sha256。支持为固定两个不同33..126编码，或按33..126完整有序94编码；禁止因新结果重新top2。payoffs是k×5完整表，每值在[0,1]。original_hard_fractions模式仅接受Fraction，必须绑定原media.exact_reward；retained_numeric_atoms可用显式word/Fraction，必须说明它是否经过原payoff float转换。不能拿一个scalar joint推断四个H。

18×94情况下必须真的有1692个已生成、封存并评分的outcome来源，不能用tail上界、未生成标签、缺失payoff补齐。没有这些原件时full94模式只是未获输入准入的源码能力，不是已执行结果。

## 4. 对现存GC/B字段的实际接线

| 输入 | 已读源中的来源 | caller仍须核的关系 |
|---|---|---|
| policy log | gc_forward→visible_modal_critic.soft_policy→log_policy | 同owner、同row、原policy返回与identity |
| C0 q/p、xm/xp | modal_native_adapter.forward的native_c0_scalar request.conditioning | 两真实child、同packet/state/fees，原request/return保存 |
| rho/κ/A | 同request.coefficients与原step.coefficients | 同state feature/ψ source，不用新ψ重算替原字 |
| H event logs | gc_objective的gc.event_log_words.i.m | 精确原np.log(1−p,p)返回，与C0权分开 |
| context logs | gc.context_log_words | 原两行顺序、精确原词，不重算log2 |
| literal5 terminal | gc_terminal或text-law.terminal.complete_return | 真正原values，不拿probe称hard |
| law5 table | text-law.complete_hard_return + complete_sample + support | 全输出先seal，再原target release，再完整hard；原94尚无完整输入 |
| fees | gc.fixed_fee_contract、gc.J.row.fees | 原规范价及重复扣费检查；不改为硬件免费 |

原gc_objective保存完整scalar graph，其现有source/return结构足以定位上述字段，但本片没有运行新extractor或声称所有生产者都已具备同一receipt ABI。旧cf764 hook与旧paired extractor不能冒作GC/B新来源准入。

## 5. 结果与失败

evaluate返回J_raw、J_normalized、四H的dyadic区间及完整计数；records按原输入→请求→完整返回或失败前缀顺序流式ACK。caller负责绝对硬期限、完整stdout/stderr/exit、最终source与ZIP读回；硬终止只保证已ACK前缀。

compare要求相同定义族、a规则、terminal/payoff解释、ordered packet、context词及固定支持。返回每列严格增加/不增/区间未分开。它没有自动H floor或adoption，尤其不能把移动current参照当原initial floor。

未来执行参数、实际输入SHA、原件normal、完整区间、运行时间和成功门均为null。本片只给可审函数接口，不提供空flags后自动pass的发起器。
