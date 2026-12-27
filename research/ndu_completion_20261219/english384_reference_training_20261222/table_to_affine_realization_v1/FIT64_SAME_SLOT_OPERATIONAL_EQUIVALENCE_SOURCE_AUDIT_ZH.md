# 同操作状态、路径、service 与 assessment：critic 换权重的源码接合审计

结论：在已经接受的 common-clock nominal-success FIT64 profile 中，新的 action-critic scores/projections 没有独立于 slot 的通道去写 true_P、P_hat、held_P、task 输出、分支概率或 episode 费用。通过原导出/数值域/native 检查后，同一个目标 slot 足以保留后续操作状态、输入、输出/风险及全 EP11 值。

不能说“全部原始 trace 字节相同”：四个 query scores 会暂存于 state["scores"] 并进入 replay 事件；模型 pin、分数误差、selector gap 和 clip 诊断也可不同。准确的等价对象是 score 被消费并清空后的操作状态，以及相同的服务、assessment 与 law。

本审计使用已恢复的原 source bundle 缓存；作者核查没有 Git/H、新输入、新模型、rollout 或 flow 调用。后续 immutable publication 单独计数。本文没有声称已运行新的 Rust/Cell/live inference。

## 1. 组件读写边界

| 组件 | 原函数 | 新 action-critic 权重影响 | 对后续状态的边界 |
|---|---|---|---|
| 八个 critic heads | english_pair_fit.critic_projections；english_pair_math.head | 临时 projection/score 数组与算术诊断 | 不写 features、task_scores、P 或 episode ledger |
| control/bias 与 clip | english_pair_fit.critic_scores | 四个 Q32 分数、critic_value_clips 诊断 | 不调用 preference_step，不写 task 输出 |
| selector | common_clock_reference.selected_action | legal 唯一最大或 any-top-tie→3 的 slot | score 幅度与 tie 类型不成为额外控制量 |
| query return | common_clock_reference.finish_success | 暂存 scores、设置 root/child scope 与 select status | 不把 score 写入 P、output 或下一控制输入 |
| commit | common_clock_reference.commit_selection | 清 scores/scope，按 slot 设置 queue/status/reason | 不保留 confidence/margin/projection/tie 标志 |
| task return | PhaseGraph.node；common_clock_policy.replay_policy | 读取冻结 saved task score 并取 score>0 | 此处 task score 与新 critic 的四个 scores 来源不同 |
| P service | common_clock_reference.finish_success | 付费揭示冻结 true_P 给 P_hat | 本 profile 不执行旧 learned P estimator |

无效参数/输入仍可触发原 guards；继承的是通过原 C、导出与 native 检查的成功 witness。这是原接口的必要前件，不是新增资格要求。

## 2. score 的动态消费者：暂存、选 slot、清空

finish_success 对 router/critic 验证“4 个整数、绝对值≤4Q32”，完成预定结算和一单位 clock 更新后，只将 result 存入 scores，按服务 kind 设置 select_scope="root"/"child"，并置 status="select"。

selected_action 只读取这些分数、scope 与 history，构造原 legal mask，取唯一最高；最高分并列就返回 3。它不把最高分、margin 或 tie 列表写回操作状态。

commit_selection 先调用 selected_action，立即清空 scores/select_scope，置 ready，再完全按 slot 与 scope 处理：

- slot3：terminal、reason=abstain、queue=[]。
- root slot0：refine L、refine R、task head L、task head R。
- child slot0：task head L、task head R。
- slot1/2：refine 对应侧、preference、critic。

因此相同 pre-choice 操作状态下，两套不同 scores 若返回同一 slot，commit 后全部构造器操作字段重新一致。unique3 与“其他两个最高分并列后返回3”也给出相同的 terminal/fee/risk 语义。当前 π 的 50 个可达 slot0 均在 child，确为 EmitPair。

state_view 刻意不包含 scores/projections。graph 的 query_return_function 事件记录 kind 与 query_input，而不记录具体 critic 分数。PhaseGraph.node 在 choice 处给每个合法 action 填符号 one-hot scores，再调用同一个 commit_selection，正是在利用这一只经 slot 影响后继的性质。

## 3. P 的真实来源：冻结 table 与 paid revelation

PhaseGraph.__init__ 由已准入 FIT_P_STATES 构造 p_table[h]，检查所有 64 个 episode 对同 history 给相同两个 Q32 数，且 p_table[()]=(0,0)。check_state 持续要求 true_p==p_table[history]。

true_p 的写点是 finish_success 的 refine 分支：history 追加所选 side，然后取 p_table[new_history]。它不读取 critic scores、projections 或 confidence。

P_hat 的写点是同函数的 preference 分支：p_hat=true_p，p_hat_at=t。源码明确注释这是新的有限世界假设——paid service 揭示当前 P，不是在执行旧 learned preference implementation。start_next 把当前 true_p 复制到 pending["held_p"]，并要求本次服务期间 true_p 保持相同。

run_common_clock_fit 保存旧 PREFERENCE_Q32 receipt 作为 provenance，并明确记录 P_service_is_declared_finite_state_revelation_not_old_estimator_execution=true、old_P_estimator_steps=0。所以“冻结 P head”应准确说成“冻结 p_table 与这条付费揭示规则”；当前收益继承不能被描述为已经验证任意真实 learned-P 动态。

## 4. Task head 和 encoder 与新 critic 分离

load_saved_inputs 从原 cache 取 prefix/full 的 384-Q24 features，从 FIT_TASK_SCORES.json 取每个 world/side/level 的 task score，并保留 TASK_HEAD_left/right 的原 receipts；还核两侧共享 task model 的 value_q24/bias_q24。PhaseGraph.__init__ 检查同一 public text 的 saved encoder words 相同、同一 feature tuple 的 saved task score 相同。

PhaseGraph.node 与 replay_policy 的 head 分支都只做：
score=graph.scores[e][side][int(side in history)]；
result=int(score>0)。
此处 graph.scores 是冻结 task_scores，不是 readout.rows[].scores_q32。finish_success 的 head 分支只把这个二元 result 写入 outputs[side]，设置 completed_mask。

english_pair_reference.critic_fit 只拟合 critic W/B，并导出 CRITIC_{action}_{side}_MASTER/HEAD/EXPORT 和 CRITIC_Q24；没有写 TASK_HEAD_*。其 preference_states 仅被读取来构造原 controls。critic_projections/head/critic_scores 只读取输入与参数，写自己的 reader work/局部结果，不反写 encoder features 或 task score cache。

在当前调用链中实际 task-head/encoder 调用为 0，使用的是冻结潜在返回。这不等于已经跑过一次新的 live 生成；它足以支持本有限图上相同 history 选择相同 packet level、task score 和 output bit 的结论。

## 5. 时间、费用、held P 与 NDU 的依赖

start_next 只依赖 queue[0] 的 kind/side 和当前 ledger。COST 是常量表：refine 消耗一个 encoder，head 一个 task_reader，router/critic 固定消耗8 critic_reader＋4 control，preference 一个 preference；每项服务 duration=1。资源先 reserve，counts 按 kind 增加；head 同时更新 paid_mask。没有按分数/幅度/tie/clip 数量收费的分支。

finish_success 不论合法返回值具体数值如何，都按 pending.cost settle，t+=1，pop queue，再作该 kind 的固定状态更新。nominal query 时长也不是模型权重的函数。

terminal_reference 只使用 completed outputs 对原 labels 的错误；缺失输出固定算错1。其费用是 encoder_count/32＋head_count/1024＋(router_count＋critic_count＋preference_count)/4096，utility=−两错误之和−费用。它没有 critic score、训练 loss、selector gap 或 calibration 奖惩项。

common_clock_dp.evaluate 的 choice 分支仅沿 row.actions[str(policy[gid])]；service 分支用 row.held_p、row.duration 与原 child counts 调 late_backup。风险用普通 count 加权。两层 prefix 各用原 P0=(0,0)、duration1 和原 I0 条件组。既然同 slot 后 history/true_p/queue/资源轨迹相同，所有 held_p、service 时长、费用、terminal assessment 和条件支权重相同，非线性 EP11 值也保持。

reader 的 critic_value_clips、score error、alpha/standard_local_envelope 等记录可以改变；它们是独立的离线算术/诊断，未进入上述 nominal 费用和 NDU。driver 明确写出 nominal_fees_are_separate_from_actual_offline_counts=true、service_unit_is_measured_seconds=false。因此本结论不承诺不同权重的真实 wall-clock、能耗或故障分布相同。

## 6. Readout／replay 接合与 Belief 边界

common_clock_readout.read_scores 用 graph.features 和 graph.states[gid]["p_hat"] 构造原800输入，检查它等于 design.feature_rows_q24。它把新 model 交给纯整数 critic_projections/critic_scores，得到 selected 和 policy[gid]；其他计算是误差、clip、selector gap 与 representation diagnostics。没有将结果写回 graph 的 features、states、scores 或 P table。

common_clock_policy.replay_policy 在 query 服务从 readout row 取 tuple(scores_q32) 交 finish_success；在 select 边界交 commit_selection，并沿 graph.actions[slot]；它逐步检查 state_view(state)==node.state。task/P/refine 返回来自上一节的冻结对象。该函数明确标记 mode="offline cached-table nominal program, not Rust/Cell/live inference"。

run_common_clock_fit 的连接是：新 critic fit/export → read_scores → replay_policy → evaluate(graph, policy) → witness/compare。candidate DP 只收 policy，不接 critic 模型、scores 或 projections。driver 的 task_fits、preference_fits、old_P_estimator_steps、actual_task_readouts 均为0。

该调用链没有 Belief 对象或更新函数；操作字段中也没有由 critic confidence 更新的 posterior。对已恢复 bundle 的 Python 源作 Belief/belief 检索亦无该符号，但主要证据是上述读写关系。分支 probabilities 来自冻结支持集的 count/mass，不是对 critic scores 作 softmax 或贝叶斯更新。不能外推为全仓其他 live Hepta/Cell 模式也没有 Belief 更新。

## 7. 修正后的首次分歧证明

令两个运行共享原 world、两段 prefix、encoder/task 潜在返回、p_table、service/fee/terminal 核，只有 action-critic 合法参数不同。

1. 原 new_state 和两个 prefix 服务相同，初始化 ledger/P/outputs/queue 相同。
2. 非 query 强制服务前若状态相同，queue 给相同 kind/side，start_next 给相同 cost/duration/held_P；同 world/history 的冻结返回相同，finish_success 后状态相同。
3. query 前状态相同，原输入函数给相同800输入，reserve/settle/clock相同。四个 scores 可不同，其他字段相同。目标 Rπ key 的 native slot 若已核相同，commit_selection 清空 scores 并给相同 queue/状态，完整操作状态重新相同。
4. 对全部64个正质量 world 作有限归纳，终端 completed outputs、risk bits、费用及所有 history/P/service 一致；相同条件分支和 terminal assessment 经原两层 prefix 与 suffix late-flow 得到相同 EP11 值。

归纳只需要目标 π 的全部可达 keys。新参数在未访问 counterfactual key 可有不同合法选择；这些不是首次分歧点。不应为复用 π 的值伪造“已验证全部240个native输出”：应明确是 Rπ 动作等价及同 law 值继承。

“同路径”指操作/服务/assessment 路径；raw scores、模型 pin、完整 replay score 事件与训练/读出诊断不属于逐字相等结论。本审计通过原清空和写入关系，证明该特定 profile 的相同slot足以给出后续等价。

## 8. 已核源码身份

共同父 REVIEW_BUNDLE：
blob 434146d277f608f560193d239c66c2b6f1ca2114；
1270175 bytes；
SHA256 2b17fb092dc1b486e9a2a00ef568b2d5a17e01b634d37a8056b1b890450f9976。

以下是该 bundle 中实际核查的源文件；本次在缓存重算 bytes/SHA，未读取新对象。

| Source | Bytes | SHA256 |
|---|---:|---|
| common_clock_reference.py | 18142 | 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed |
| common_clock_graph.py | 15474 | 6f46367f0fbd8bf16b400dd514e427b93f53e1b9d88ecf3794c07f88518ed8df |
| common_clock_readout.py | 8458 | d07f1fcd6391b775075f7a49cc3ec207d270b4f603ad33b2347b0c14856a4200 |
| common_clock_policy.py | 7797 | 1dfdf85d7a5f1ab5c77ccc947c065ee7ca4070a6c71c6ae7b07aab3f8b9d2792 |
| common_clock_dp.py | 10921 | b0e1619ae5f277364d5eafb36b8cf88da4043cd40209ebe88b97041884adfb6d |
| common_clock_inputs.py | 9350 | 5ae30656f348bfdfa31c7fefc89cfb87f4eb090d75255945f961aaa732924794 |
| run_common_clock_fit.py | 14637 | 0f54d6082a2dd854907937f14f8a1a7d96f70992cc5e4531645e734d7794932b |
| english_pair_reference.py | 22467 | 26f0547bfcde1e753eaedac0296bc41064e480233918f0049734b923ee04810b |
| english_pair_fit.py | 10797 | 6daad6bb2cff740ec70d4383c770e07ec0cc4a2e24c282e6c7bc4f39549a25b4 |
| english_pair_math.py | 7124 | 487f9f55e20cfb862b43979eed0df9f044b7ace49026e71005a34adda735f90c |

本次源码语义核查已完成；未运行新的 candidate、replay、oracle、flow 或模型。未来权重若通过原 native Rπ 匹配，在上述固定语义下可直接继承 π 的风险/NDU，无需新增一轮同图求值来证明相同事实。
