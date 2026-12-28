# 实际 J-priority TRIAL 到 literal5 的保存值映射

本包的目的只有一个：把已发生的 c555 J-priority 完整端点映射成三角诊断的第二份输入。它不生成候选，不计算 exp/log/cubic，不评分，不重新请求目标。基线是联合82实际生成的12530字节 literal，原字SHA b3c8001c7a548eb4360294384cc88f3747ab8ad943b3c10965cd6facd71d86a0。本包不会把 baseline 的71 callback 改成 TRIAL 的39 callback。

## 1. 同一原档、同一已验证图

入口完整继承3c6d3f7b独立 TRIAL reader 的73个源/控制/来源原件和原manifest。使用相同 Archive、Retained、native、generation、objective、count核，先验证原87,029,385字节 J-priority ZIP的每个成员SHA/CRC/EOF、全CAS、typed图、外部stencil、dense tuple、ACK及已保存因果边。之后在同一 Retained pass调用新mapper，没有第二个假图或重新构造的native handle。

入参固定为原 JPRIORITY_ACTUAL.input.json 12310字节/a5b6b6ff…。其四normal、source/binding、receipt/RESULT、原目录和archive仍由原reader完整核对。新reader身份由新source MF独立记录，不能代替旧生产者source或normal。

完整旧档读取会验证档内已经曝光的三份export内容；这与重新打开目标源文件、调用target loader或评分函数不同。新mapper本身只投影已有硬Fraction、law词和来源边。本包不宣称此前目标未曝光，也不称holdout。

## 2. 每个数学输入都有原字来源

| literal字段 | 原已保存来源 |
|---|---|
| 2行packet/row/state | gc.complete_row_index与8 native conditioning的完整400词 |
| 5个action log词 | gc.visible_policy:return及五列action cell |
| 18×5硬atom | gh.bound_hard_return→provider source join→gc.terminal return |
| C0 q/p、两个increment | native_c0_scalar request中raw_weight_words/increment_words，原BE字转LE字 |
| rho/kappa/A | 同请求实际coefficients，与原step对应 |
| H event log词 | 实际gc.event_log_words返回及四H event cell；不重新从q/p求log |
| Stop/terminal/current/dynamic/critic费用 | 实际fee record与原baseline fee Fraction逐项相等 |
| context log词 | 原完整graph及五context cell，与baseline原词相等 |

BE→LE是字节反序，不是重新计算浮点。硬回报及费用仅读取Fraction的原分子/分母。原native使用的rounded child词及返回primal作为diagnostic完整保留，绝不把exact Fraction减费说成与旧IEEE child词总相同。

## 3. 不同namespace不能硬比opaque定义ID

真实baseline调用gh_terminal.definitions('fresh-F-hard-conditional', provider_sha, target_law)；TRIAL调用同源码的'cached-W-hard-endpoint'。两组ID因此应不同。原seal(domain,())等于SHA256(domain ASCII加一个NUL)。mapper仅用这条元数据定义分别核旧/新ID，验证共同provider源码和实际target_law，不调用seal或评分函数。

这建立相同硬评分语义及不同原事件身份，不伪造两端ID相等。三角origin中的same_original_target_law_and_terminal_definitions指这一语义相同关系；完整旧/新ID、两个namespace及其来源都在map中，不能解释成字符串相等。

## 4. 顺序和费用位置

原bundle来自before_emit_row0/1，硬评分来自before_score_row0/1，seal/release来自before_closed，连续目标来自trial_objective。新mapper逐项核这些原phase，不使用baseline的fresh_f_objective。每个bundle ACK早于完整readback与seal，后者早于旧target release，再早于hard return/provider join/terminal return。

新literal保留原数学位置：Stop减static15；paid terminal费在C0子值内；current/dynamic在C0之后；critic在action CE之后；四H不收这些现金费。a_definition固定rn64_one_plus_rho，保留原f3148定义，J为raw action/context，H为normalized event/action/context。没有把归一J改名成旧raw J。

## 5. 为什么不重算结果也能检查映射

旧reader先核每个request/return和typed原图。mapper再读取这些已确认节点，建立有限有序双射：两行×九节点、每节点五个硬atom、每行四个C0 law及每列context。mapper只做word格式投影、精确结构比较和来源hash，没有求新值。新strict-input的每个标量可沿map回到原entry完整SHA和ACK；另保留actual F64列作为未来定义差诊断。

这不意味着已经执行新strict评价。后续counterfactual三角评估仍是新的数学调用，需独立normal、保全和来源准入。混合V(s1,q0)仅为保存表上的归因量，不是可实现策略或真实新生成端点。

## 6. 失败与结论范围

任何source/normal/phase/tuple/word/费用/target/资源关系不符即失败，不替换字、不放宽gate、不重新请求旧科学。硬截止只能保证此前耐久前缀，不能保证完整receipt。独立源审和AST不是mapper或reader实际PASS。旧三臂的HOLD/HOLD/J-only ACCEPT全部保留。
