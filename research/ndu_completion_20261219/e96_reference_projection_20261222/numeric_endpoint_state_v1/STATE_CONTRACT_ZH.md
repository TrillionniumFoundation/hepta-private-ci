# 原八步搜索的 robust word 与实际启动集合

本包仅源码，沿用原模型 owner、物理函数与父端完整输出核对；未进行 AST、导入、状态例执行、字值形成、NPZ、模型、AD 或 LP。新数值三见证与独立字值阶段不是物理五门成功。本包须与已冻结 `numeric_endpoint_core_review_v1` 及后继真实字值来源准入、最终装配一起审核后才可运行。

## 1. 只启动被准入的实际字值

原三个 seed 与 k-major/seed-ascending 的 24 个槽位顺序保持；r=1/16、t=2^-k、epsilon=1/512、eta=5、96 维 infinity 盒与 uniform-root 目标均不改。来源准入必须已绑定三份实际正参考见证及完整 word stage 的实际 H、完整输出与 form/verify；缺失见证是来源准入未完成，不能伪造为八个拒绝槽位。本搜索本身不求解、不形成或重验数学方向。

每个保存的 word slot 有三类：word_reference_qualified、word_reference_rejected、word_reference_bounds_unresolved；qualified 布尔必须与第一类完全相同，且完整 2048 行检查声明存在。仅 qualified 可以进入 reserved/running；两个非准入状态直接保留原状态。后者不是整数 q+ 端点失败，也不能当全部行已经违反。

每个 seed 仍选首个实际五门都通过的候选。接受后的后继槽位为 not_run_after_first_accept，来源的 word 状态仍完整保存；技术失败或预算未完为 failed_incomplete/not_run_due_failure，原首错锁存、禁止继续规则不变。

完成且未接受时，若有参考未决槽位，状态为 not_accepted_with_word_reference_unresolved；否则有实际试验则 all_attempted_endpoints_rejected，无试验则 all_word_slots_rejected。三者都不声称连续/离散不可行，不保证下一半径、更多计算或共享参数空间无改进。旧五门不增加或放宽；固定 epsilon 的真实 robust 诊断另外保存。

## 2. 没启动的 seed 不产生 origin

仍加载并核同三个 STEP600 模型、11 次原 NPZ 读取与全 21 roles，固定来源和 cleanup 范围不因槽位状况改变。这不等于执行模型 forward。只有实际 trial 的 baseline.begin 会进入 started；每个 started seed 的首个完整、持久、恢复成功 trial 才产生其唯一 origin。

完整阶段要求 origins.keys = started = closed_trials 的 seed 集合，并且 0 <= |started| <=3、|started| <= trial_count <=24。允许所有槽位未准入的零物理调用结果；仍完整读回 source freeze、保存搜索与输入检查、关闭空的父端证据流。失败发生在 begin/预留后不能借此完成：active、failure、cleanup 门仍拒绝。

父端从实际 trials 独立构造 started，核 cache.started_seeds、origins、每个 origin 的全 34 件来源、后继 hit 的完整字节及全部费用。完整 trial 数 n、实际启动种子数 o 时，origin_rows=512o，hit_rows=512(n-o)。没有使用原固定1536或(n-3)费用公式。原 staged_work 已实现动态 o，这个模块保持原字节；本包只修它的消费者和缓存的全三种子完成假设。

## 3. 子端与父端对应

新结果 schema 为 hepta.e96.robust-vertex-backtrack-result.v1；候选计划为 hepta.e96.fixed-robust-word-candidates.v1，方法标记 saved_numeric_direction_exact_actual_word_rows，单一 radius=1/16、box_norm=infinity。父端重建每个槽位状态、首过选择、全部持久预留与 search events，并严格比较。新增输入顺序门在模型读取之前核每 seed word IDs 与真实训练512 IDs相同；已有子端 decision 与父端 rows 继续核同一顺序。

原间隔/数组/叶 MAC/负项及两参数 role 核不变；父端没有新 forward、评分、exp/log。所有上限仍按原最多24 trial设定，零或少于三 origin只减少实际费用，不增加原容量。未发布、未执行的完整来源准入必须另外完成，不能用此源码报告替代未来真实 H 终态。
