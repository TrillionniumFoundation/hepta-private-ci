# Q4 十六负例静态拒绝门：离线保全正文

状态：STATIC_ONLY。以下表在读取新 actual NEGATIVE_REVIEW.json 之前形成。
旧 producer 只保留 N01—N05，未执行到独立 reader，因此旧失败本身不存在可引用的拒绝 code/path。
新 reader 的总体成功是 root 消息报告；本代理尚未打开其逐例报告。不得把下表说成运行前已注册到 checker 的允许拒绝码。

## 固定来源

MUTATIONS.json：7131 bytes，SHA256 dff4a630f261c35631db7555126ad9eef981a6ae9212edbd94a1d1404236c601。
新 source MF：b6ba37f08d554553628e75f5891822a171c7938b3ca1d504176773fd7af5676e。
旧失败 source MF：687da1ee13f86a1fb9ba6bdadfd80cd4eb3bba846ac6eb35309164c667492504。
17 数值模块与固定输入不变；新 producer/reader 仅对完整变异的构建、解析缓存和生命周期作等价后继。
静态目录：/workspace/library-files/hepta_private_ci_29c21622_work/ndu_theory/four_coordinate_negative_gate_audit_v1。
最后的 manifest/ZIP 冻结工具返回被上下文截断；需恢复后读取确认，不覆盖已有文件。

## 静态预测

所有预测均以对应完整 positive base 正确、先行类型与关系门通过为条件。

| ID | 固定变异 | 首个预期 code | 首个预期 path |
|---|---|---|---|
| N01 | request0 mu: 1/2 -> 3/4 | EXACT_SAVED_JOIN | graph.requests |
| N02 | root/A/e3 Reset raw_after 被 z_after 替换 | EXACT_SAVED_JOIN | x0/root/A/e3.complete_actions |
| N03 | root Reset dz_after 被 draw_after 替换 | EXACT_SAVED_JOIN | x0/root.complete_actions |
| N04 | root Reset n_after: 2 -> 1 | EXACT_SAVED_JOIN | x0/root.complete_actions |
| N05 | root/A atom0 的 dp[theta2] 反号 | EXACT_SAVED_JOIN | x0/root.complete_actions |
| N06 | root/A atom0 physical_output 被 atom3 替换 | EXACT_SAVED_JOIN | x0/root.complete_actions |
| N07 | root/A alpha 被固定 quarter 替换 | EXACT_SAVED_JOIN | x0/root.complete_actions |
| N08 | root actions 删除末个 B | EXACT_SAVED_JOIN | x0/root.complete_actions |
| N09 | OWN 的 root Reset child_value 借用 OPTIMAL 表 | EXACT_SAVED_JOIN | P00_own/x0/root::reset |
| N10 | OWN root/A 第四原子 post_fee: 2P -> P | EXACT_SAVED_JOIN | P00_own/x0/root::A |
| N11 | OWN root Reset discount: 1 -> 4/5 | EXACT_SAVED_JOIN | P00_own/x0/root::reset |
| N12 | moment root_gradient[0] 整个区间加 1/1024 | EXACT_SAVED_JOIN | moment.root_gradient |
| N13 | reverse root/A seeds.q 被 seeds.psi 替换 | EXACT_SAVED_JOIN | x0/root::A.complete_seeds |
| N14 | reverse root flow edge coefficient 去掉 gamma | EXACT_SAVED_JOIN | x0/root.reverse |
| N15 | reverse root/A/e3 Reset edge coefficient 改为 [4/5,4/5] | EXACT_SAVED_JOIN | x0/root/A/e3.reverse |
| N16 | moment root S_root 下根端点加 2^-96 | Q96_CANONICAL_SQUARE | x0/root.root.left |

## 为何这些是对应的门

图读者独立从固定 theta/history 重建动作、子状态及 primitive JVP，并在 complete_actions 做严格整对象比对。
N02—N08 只改父动作记录，未改真实 child 原件，因此更早的子图重建不依赖被改动作；首个相关 full-action 比对捕获它。
N01 的完整 requests 对应检查在完整节点之后，故应落 graph.requests。

own 读者以本表自身 child 重建所有动作。N09 不能把 optimal child 接进 own，N10 保留随机 post_fee 处于 G+ 内，
N11 保留 reset 不折扣。P00_own 是冻结注册 tag，不是根据 actual 临时选择。

N12 的完整节点关系未改，最后 root moment 梯度关系拒绝。
N13 的 q 和 psi 是不同 cotangent，读者独立计算后整 seeds 对象比对。
N14 与 N15 在最终 reverse row 对应处拒绝，分别检验 flow gamma 与 reset 单位边。
N16 的原下/上根端点 wire 已从旧完整原件作元数据读取，确为不同端点。有效 Q96 格宽为 2^-96，
将下端点加一格就变成上端点；格点类型仍合法但平方不再包住原被开方数，故是 Q96_CANONICAL_SQUARE。
若换成另一份恰好折叠的根见证，第一失败门可以是 Q96_GRID；本表没有把此结论推广到任意输入。

## 非 no-op 与旧前缀

旧 N01—N05 的 target before/after 已只读提取并保存，均非 no-op。
N01 原 1/2，新 3/4；N02 原 raw 为 17/32,11/32,17/32,11/32，新全 1/4；
N03 原首方向 (1,-1,1,-1)/32、新全零；N04 原 n=2、新 n=1；
N05 原 dp_theta2=1/128、新 -1/128。
其余变异的非 no-op 条件由冻结完整变异构造与独立 expected-mutation 门核，不能仅依赖本表。

## 后续实际对应审查

读取实际 NEGATIVE_REVIEW.json 后，必须另建 post-actual 审查文件，逐条核 N01—N16 无遗漏/额外、
完整 mutation 身份、base 身份、实际 code/path 与上表。
若不匹配，记录差异并查明是否更早独立门合法拒绝，不能重写本静态表制造一致。
冻结 checker 当前机制是捕获注册 verifier 的任意 asr_exact.Rejected，并保存 code/path；
它未把每例允许 code/path 预登记进程序。后续人工/静态对应审查是附加证据，不是原程序已经做过的检查。

actual_code_paths_read: false
new_candidate_or_verifier_executions: 0
H_calls: 0
Git_calls: 0
