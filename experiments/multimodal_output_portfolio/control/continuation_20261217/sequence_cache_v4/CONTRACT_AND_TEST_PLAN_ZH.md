# Sequence cache V4：外借计费与持久 fence 的兼容补丁

## 1. 固定来源与变更范围

本候选以研究分支 commit c3955df63675bcfdb759974d914d585e21980731 为唯一实现基线。
S12 sequence_feature_v3.rs 的原 blob 为 685d53563195dcee0db482c67fbc1c15c4ffc6b2，与先前固定 main 的该文件相同。
研究分支 S04 shared_feature_v2.rs 实为 82617b24b7e136e11ec88c6a68a9efd7f91f475b；它已包含外借 Arc 的退休计费。不得把先前 main 的 962147 版本覆盖到研究分支。
原 S04 仍不保存跨删除的 epoch / generation fence。本次借鉴其 Weak 计费方式，但不改 S04、旧 V3 cache、原 reader 数值算法或原有测试。
共 6 个 Rust 文件、473 新增行 / 0 删除行；新增实现模块 273 行及 wrapper 29 行，独立测试文件 142 行。该行数是冻结候选源码，尚未运行 rustfmt。
三处既有文件只增加 5 行 child module / exports、4 行 reader wrapper exports、20 行既有 reader 集成测试；原文删除这些新增块后逐字恢复原 blob。
完整源码身份在 SOURCE_IDENTITIES.json；PATCH.diff 为同一六文件的文本差异，不是另外的实现。

## 2. 实际 API 与消费链

新增 SequenceFeatureCacheV4 / SequenceCacheErrorV4，作为原 V3 cache 的兼容可选实现；既有 public 方法与返回类型不变。
V4 通过 S12 的私有子模块读取其不可变字段，不新增数组修改入口，也不把 payload Arc 字段改成 public。
新增 evaluate_cached_sequence_heads_v4(cache, fence, heads)，先调用 V4 get 重验 fence / 期限 / 预期内容，再直接调用实际既有 evaluate_sequence_heads_v3。
因此新增路径确实消费原 Q24 sequence reader，保留其完整 observation、attention 工作量、数值和 DENY_ALL；没有新增伪造的模型或占位执行器。
wrapper 把 stale fence 映射为 StaleFeature、封闭容量映射为 BudgetExceeded、内容不一致映射为 ContentMismatch；旧 reader 仍执行其其余原始检查。
新增 wrapper 是明确的可调用集成入口，并未自动替换所有旧直接 reader 调用，也未改实际 worker dispatch / FinalUse 入口。

## 3. 外借 payload 的保守逻辑计费

每个活动 entry 计原 ImmutableFeatureSequenceV3 的 canonical payload_bytes。
删除、过期替换或 fence 退休 entry 时，保存 snapshot、values、mask、coordinates 的 Weak 引用；其中任何强引用仍存活，均保留该 entry 的完整 payload charge。
因此仅借出外层 Arc、把 snapshot clone 成独立对象、或保留构造时传入的单个 mask Arc，都不会使已退休 entry 立即免计费。
两个不同 entry 若共享部分数组，仍按 entry 各自计费；只剩一个小数组也暂保全额 charge。这是有界而保守的逻辑记账，不声称精确去重。
相同活动 identity 且整个不可变对象完全相等时只返回已有 Arc；identity 相同但内容或 expiry 不同则拒绝冲突，直到原 entry 真正过期。
过期替换仍必须为旧外借 payload 与新 payload 同时留出 bytes 和 entry 容量；不能通过换 hash 或删除 map key 绕过上限。
有效 entry 上限计活动 entries 加仍有外借的退休 entries；bytes 上限用 checked_add，越界拒绝。
失去最后强引用后，在后续到达内部清理路径的调用中回收 charge；提前拒绝的调用不承诺清理，只读 getter 可保守显示旧 charge。
这些数值不包括 Arc 控制块、BTreeMap、字符串、Weak 记录或 allocator 开销，不是 RSS / GPU 内存 / cgroup 实测。
本界只适用于该存活 cache 实例已接收的 entry；不能推成所有 cache 实例或外部未接收数组的总内存上限。

## 4. Fence 语义与容量

Fence key 是 (principal, purpose)，覆盖此二者下全部 source scope，沿用原撤销粒度。
revoke_before_epoch 持久保存 minimum_epoch 的最大值；空 cache 也保存，删除全部 entries 或再次传较小值不会回退。
epoch 是下界，不是当前 epoch 身份认证；高于下界的值仍需真实 owner 独立准入。
advance_generation 保存单调提高的“精确选中 generation”；较旧或尚未由 owner 选中的未来 generation 均拒绝，较小更新不能回退。
Fence 只在该实例生命周期内持久；没有序列化、跨进程重启恢复、可信时钟或真实 owner 当前版本发现功能。
新实例必须由 owner 按当前状态重新建立这些限制；空 fence map 本身不是已授权状态。
Fence key 数也限制为 maximum_entries。新 key 超限时永久 sealed，退休全部活动 entries，之后 admission / get 均拒绝；绝不为了腾空间忘记旧 fence。
sealed 后 purge 仍可回收已释放的外借 charge，但不会恢复 admission。metadata 是有界记录数，仍不是物理内存测量。

## 5. 权限与真实生产缺口

这些方法接收 caller 提供的 principal、purpose、epoch、generation、now_ms、内容 digest；类型与摘要验证不等于 owner 证明或签名。
“撤销”表示不再经该 cache 查出，不会抹除外部已持有的不可变 Arc。持有旧 Arc 的旧直接 reader API 仍存在；外部使用必须继续经过真实 owner 的 current-use / FinalUse 重验。
Owner 必须独立验证来源、模型及版本、当前 principal / purpose / scope、授权 epoch、当前 generation、真实时间、源 freshness 和实际使用资格，再选择本 wrapper。
同一个正常 Rust borrow / owner lock 应覆盖 lookup 到 reader 使用；本实现不增加跨线程 owner 撤销协议、硬件隔离或外部效果许可。
AuthorityPosture、grants_any、cfg(test) 边界均未修改；序列 reader 的原始 DENY_ALL 完整保留。
因此本次可闭合的是局部 cache accounting / fence / 数值消费接口；生产授权连接、物理 encoder、四模态 decoder、learner / NDU critic / 控制收益仍不在本补丁的完成范围。

## 6. 必要测试：尚未执行

| 新测试 | 捕捉的行为错误 |
|---|---|
| revoked_borrow_and_owned_clone_keep_capacity_until_payloads_drop | 撤销后只计 map；漏掉独立 snapshot clone 仍持有的数组 |
| expiry_replacement_charges_old_borrow_and_preserves_expected_hash | 用替换清除旧 loan charge；旧 hash 被当作新内容；同 entry 重复计费 |
| empty_cache_fences_persist_and_never_roll_back_or_admit_future_generation | 空 cache 不记 fence；低版本更新回退；未选中的未来 generation 被接受 |
| fence_capacity_seals_reuse_and_keeps_outstanding_loan_charge | eviction 忘记撤销信息；容量封闭时免计外借；清理后自动重新开放 |
| a_separately_borrowed_mask_keeps_the_retired_entry_charged | 只跟踪外层 Arc / values，漏掉单独外借 mask |
| cached_sequence_read_revalidates_epoch_and_preserves_the_whole_observation | wrapper 未调用真实 reader 或改变完整结果；撤销后仍通过新 wrapper 使用 |

这些测试复用原 reader fixtures，比较完整 observation / snapshot，未添加“常量应等于常量”测试，没有环境变量修改或实际模型请求。
core / host 的实际 Cargo.toml 均无 pretty_assertions 直接 dev dependency；本次沿用现有 assert_eq，不为样式额外改变依赖与 lockfile。

## 7. AGENTS 与真实验证入口

适用根 AGENTS.md 为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；在固定 c395 上 codex-rs 及两个 crate / src 的 5 个嵌套 AGENTS 查询均正常 404。
新增实现用私有模块、显式 exports；新增 unit tests 在独立 sibling 文件。没有删除旧 cfg(test)、沙箱分支或修改现有权限逻辑。
受影响真实 crates 是 codex-hepta-infer-core 与 codex-hepta-infer-worker-host；必须使用原完整 workspace / Cargo.lock / .cargo / scripts，host 的真实依赖图不能替换成小型模拟 workspace。
建议根方在一次固定 source gate 中先运行 just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host，再依仓库要求执行对应 just fix 与 just fmt。
具体 source / event SHA、预算、工具链及日志保全由根方正式 gate 冻结；本报告没有虚填尚不存在的运行参数。
fix / fmt 后若有变化必须保留真实 patch、前后身份，不能把原 source 的测试结果冒领到后处理内容，也不能沿用早先 owner / Bellman crate 门的身份。
当前 compile_status、tests_status、fix_status、fmt_status 全部为 NOT_RUN；只完成源码、差分、身份核对与静态推理。
