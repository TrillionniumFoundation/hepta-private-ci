# Differentiation 原始源码恢复与验证交付

## 可接入结果

候选提交 **f035a95c962f524574216444b85b03abb1ffec07**，tree **f400544abca2886a3f23bf38b5fc64ab5fd5af3a**，唯一父提交 **647cdf9bc57c8a08c09aaf338ed848998f9c55bf**。已在该父提交的原始完整 Cargo workspace、原始 Cargo.lock 与现有 types/topology owner 上实际通过 **98/98** 包测试，其中包含 **19/19** 原始 donor 测试。

本候选只新增九个 differentiation 文件，并为 lib.rs 添加 40 行模块声明、显式 reexports 与 test support 声明，共 10 路径、2,130 行新增。原 facade 的所有既有字节保持；没有依赖、锁文件、类型定义、topology owner 或已有测试改动。九个源文件共保留 55 个函数定义；五个文件逐字一致，四个为可完整重建的机械适配，无 API 兼容 shim。

本地工作文件最初来自 2f2，但封包明确从 647 的四层树逐层替换这 10 个路径，未使用旧 index；原生实际测试基线也为 647。每一层的其他条目保持相同，既有 infer-core 及 qualification 内容未丢失。此处没有声称 2f2 和 647 全树相同。

## 精确 donor → target 映射

所有原文件位于 codex-rs/hepta-plasticity/src/，donor commit 为 caf06e0d9c78ba2b8e2ab860ec1b37f049e30f1b，目标路径与原路径相同。每个 donor blob 由 Git 对象读取并按 blob header 与原始 bytes 重算 SHA-1；目标 bytes 与实际原生测试前后的哈希一致。

| 文件 | 原始 Git blob | 目标 Git blob | 结论 |
|---|---|---|---|
| differentiation_demand.rs | c7a8f607a74946b69b8b36f1ba8a1dc77c267886 | 2bf930c4731f0a6ffa9b442991e09e29993d2a6e | 机械适配并验证 |
| differentiation_demand_tests.rs | 08334993e443699e59a20d7c96cf3de3ad7b2cdb | 08334993e443699e59a20d7c96cf3de3ad7b2cdb | 逐字一致 |
| differentiation_observations.rs | 87d8968509765221c19df590218ade2edaf0746a | 87d8968509765221c19df590218ade2edaf0746a | 逐字一致 |
| differentiation_plan.rs | 6090ea86556b0a9bb0b480febabf1784f3734be9 | 6090ea86556b0a9bb0b480febabf1784f3734be9 | 逐字一致 |
| differentiation_study.rs | 4ba99d2996a4ada2d993b007046cfef8f6f53e6e | 441486e350246793391647a0c52f317f2a638432 | 机械适配并验证 |
| differentiation_study_tests.rs | cb492c74891e8717402c131860398d9f47104ab9 | 8a132d863f3ea0c6902fbc61574cd2361b1fb0fe | 机械适配并验证 |
| differentiation_test_support.rs | 20718d91dbf4851e9ae741d0b110a89d308c25ae | bf2a1fefdfac94c08570feb62767168abf5a3659 | 机械适配并验证 |
| differentiation_topology.rs | ea16fc2cc401e69e23ac83c83c089bfcd5941838 | ea16fc2cc401e69e23ac83c83c089bfcd5941838 | 逐字一致 |
| differentiation_types.rs | e552de424f1b4d8f5bde13ef721576def26c6f2b | e552de424f1b4d8f5bde13ef721576def26c6f2b | 逐字一致 |

lib.rs 原 blob 为 c59a02a27bc381f5356f4669f3a056577829596e，目标为 8c5a143ab624b79e7f75ca5815238702287c18ae。SOURCE_MAPPING.json 给出全部函数及 donor/target 行号；DONOR_MECHANICAL_DIFF.diff 记录完整机械差异，SOURCE_PATCH.diff 记录相对 647 的完整候选 diff。

四个机械适配文件的全部变更如下：

- demand：为 try_fold 的初始值加精确参数注释；rustfmt 换行并加入闭包块/末尾逗号。
- study：为 try_fold 的初始值和三处 digest number 常量加参数注释；其余为 rustfmt 换行。
- study_tests：两处不再使用原 owner 的 request.clone() 改为移动 request；一处调用按 rustfmt 换行。
- test_support：Generation::new 的数值参数补 value 注释。

原生证明脚本从完整 donor bytes 起步，只应用上述可枚举替换与同版本同配置 rustfmt，九个结果均与已测试 target 全 bytes 一致。此证明不依赖函数同名或祖先可达性。

## 语义和当前 API 对照

恢复模块实现冻结研究计划、需求持久性判断、六组比较、成本/保留/迁移检查及精确 topology 提议绑定。计划、观察与 receipt 的 digest 都是确定性数据绑定，不被表述为认证、可信时钟或真实运行证明。

需求判断限定 2–64 个相邻窗口和最多 4,096 个任务，拒绝重复窗口、任务、源观察及评估泄漏，并检查持续性阈值。六个研究臂是 unchanged parent、continued parent、expanded model、fixed experts、random grouping 与 candidate。比较保留失败请求的分母，pending 产生 hold；每种成本完整计入带溢出检查的预算和净收益计算；保留质量以冻结 parent 为基准。迁移要求旧 writers 静止、effects 明确、checkpoint/rollback 和质量绑定一致。

需求 assessment 与 study receipt 均保持 DENY_ALL；研究结论只推荐 owner review。topology bridge 要求唯一 Split 与精确 parent、candidate、generation、actors、window、policy/evidence 绑定，随后调用当前真实 propose_topology_v2。此次恢复没有运行训练、推理、活体模型或实时 topology mutation。

当前 hepta-types 的 Digest32、StableId、Generation，以及 plasticity 的 AuthorityPosture、TopologyProposalV2 等接口与 donor 兼容；无需重写其算法或创建替代 owner。根 API 增加 31 条显式导出，其中五个入口为 assess_differentiation_demand_v1、freeze_differentiation_plan_v1、evaluate_differentiation_study_v1、validate_differentiation_topology_binding_v1、propose_differentiation_topology_v1，其余 26 个为原类型。六个实现模块保持 private，测试保留独立 sibling 文件，support 仅 cfg(test)。

## 实际验证

执行环境为 desktop Linux x86_64，原生 Rust 1.96.0，独立 worktree 和 target。CARGO_BUILD_JOBS=2、test threads=2、offline/locked；未缩减 workspace members，未人工改写锁依赖闭包。

| 命令或核查 | 实际结果 |
|---|---|
| just fix -p codex-hepta-plasticity --locked --offline -j 2 | exit 0，14.330 秒 |
| just fmt | exit 0，29.691 秒 |
| just test -p codex-hepta-plasticity --locked --offline --test-threads 2 | test command exit 0，178.564 秒 |
| Nextest run 805fd133-b401-4342-877e-03ad36e06ca1 | 98 passed，0 failed，0 skipped；执行时间 7.108 秒 |
| 原始 donor 测试 | 19/19 passed |
| 原始 JUnit 独立解析 | 98 testcase，0 failure/error/skipped；与日志中 98 个 PASS 名称全等 |
| 源码前后哈希 | 10 个路径完全相同，且与交付对象全等 |
| Cargo workspace、Cargo.lock、相关依赖/API bytes | 与 647 原始对象一致 |
| diff --check、15 对象 pack strict index/verify | 均 exit 0 |

首次 nextest 调用同时传了 -j 与 --test-threads，CLI 将它们视为重复参数并在执行任何测试前 exit 2。修正 CLI 后只有上述一次实际测试执行。原生测试 Python wrapper 在 test command 已 exit 0 后，因寻找 JUnit 的目录错误而 exit 1；该错误没有隐去，也没有被称作 outer job 成功。后续只读证据收集 job 1a25b815142-e37d-23a4f exit 0；原有 JUnit 实际位于 worktree/codex-rs/target/nextest/local/junit.xml。该文件已按 SHA256 bc6b2517706e18c71572b8884f6e626f3b4ceb0ebe7b4189ab9eb388f660b078 保存并解析，无测试重跑。

此前“23 个测试”为计数错误：两个测试文件共 23 个函数，其中 19 个带 test 属性、4 个为 helpers。COUNT_ERRATA.json 已记录此更正，原 donor 55 函数计数不变。

## 未知远端封包启动

远端封包 job 1a25b8376aa-e37d-23a70 的启动结果为 launch_unknown；完整请求、原始 receipt、status/read 错误和只读 reconciliation 都保存在 unknown-packaging-launch/。原 key 未重用，未以新 key 重放同一请求，也没有覆盖其远端封包路径。

已按精确 request digest 使用 process_retire_unobserved，返回 retired_unobserved、future_original_launch_fenced=true、retirement_publication_confirmed=true；fence SHA256 为 7ab7d5a1dad455d44d1979400a87054bb62f37088b938b9a6ff6b39de5a84e80。工具明确历史执行结果仍 unknown、current_process_quiescence_verified=false、business_effects_reverted=false。因此只报告未来原启动已封住，不声称历史未执行或当前静止已证实。此次交付由本地读取既有源码与完成的测试证据后构造，未再启动远端 workload。

## 源码保留与历史覆盖

此候选只以 647 为父，不把 donor caf06e0d 作为 ancestry parent；本交付证明的是九个特定 donor blobs 的源码保留和实际验证，不把历史提交可达性记成语义保留，也不声称已覆盖 donor 的全部其他路径或历史。是否把普通 donor 分支列入祖先覆盖，由 parent 的独立历史审计继续记录。HIA refs/历史未被本任务修改。

## 文件与完整性

- differentiation.pack：28,851 字节，SHA256 6a38c33bb31187beb92a1fef0ec6ac4429bce6dd136faeca73aee5487945a880；共 15 个对象，依赖既有 647 基线对象。
- SOURCE_PATCH.diff：85,588 字节，SHA256 aa7a8cbbcc427fb8b4c018ab284f65ce7a184ab751b75e2b0d4b304933b38103。
- DELIVERY.json、SOURCE_MAPPING.json、VALIDATION.json：候选、逐项映射及完整验证结构。
- 原生 raw logs/JUnit/receipts、全部 donor/target bytes、命令脚本和未知启动记录均进入 evidence.tar.gz；EVIDENCE_MANIFEST.json 逐成员列大小、SHA256、Git blob。
- 所有 Git 命令显式 GIT_NO_LAZY_FETCH=1 和 protocol.allow=never；封包只写 Git 对象，未改 refs、HEAD 或 index。

## 19 个原始测试

- persistent_demand_is_order_independent_within_a_window_and_authority_free
- repeated_windows_tasks_or_source_observations_cannot_create_persistence
- a_transient_spike_or_underpowered_window_retains_the_parent
- a_persistent_partition_can_justify_a_study_even_with_low_error
- chronology_parent_partition_and_holdout_leakage_are_checked
- freeze_rejects_posthoc_policy_duplicate_panels_and_time_overflow
- distinct_labels_do_not_hide_shared_identity_key_credential_or_controller
- six_arm_study_recommends_only_owner_review_and_enters_existing_proposal_owner
- every_required_comparator_must_be_present_and_be_beaten
- failed_requests_stay_in_the_denominator_and_pending_is_not_failure_or_success
- retention_is_against_the_frozen_parent_even_if_continued_training_also_forgets
- migration_cannot_erase_newly_learned_old_task_improvements
- every_cost_category_is_required_bounded_and_included_in_checked_arithmetic
- costs_inside_the_budget_can_still_remove_the_candidates_net_benefit
- one_source_record_cannot_impersonate_multiple_costs_outcomes_training_or_demand
- parent_compatibility_isolation_and_chronology_cannot_be_changed_after_freeze
- migration_requires_quiescent_old_writers_known_effects_and_exact_rollback
- topology_bridge_rejects_parent_generation_actor_window_and_evidence_rebinding
- weak_demand_or_regressed_results_cannot_enter_the_topology_bridge
