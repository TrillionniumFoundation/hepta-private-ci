# Original donor test acceptance — 数值 head 移植

状态：清单已冻结；本 agent 未运行 Rust 测试、Cargo 或 Rustfmt。以下 30 项均为固定 donor `0cc431a7592f3a6c322dce02d26cbe3b7a8ff785` 的原测试，其中 29 项是 unit test、1 项是 integration test；不是 30 项新的实测通过记录。

## 构建 owner 与资格边界

唯一执行 owner：`/root/cell_implementation`。先完成已有 phase2 / phase3，再于同一 ROG 原 workspace、原 Cargo.lock、原依赖环境安装此目录清单中的 15 路径。每个修改文件先核对 before SHA，每个新增文件先核对不存在；遇到不匹配先报告真实差异，不覆盖不明变更。

根 AGENTS.md 的现行入口是 `just test`，它经 scripts/run-nextest.py 使用本仓库默认执行配置；从 codex-rs 目录调用父级 justfile。建议按两个受影响 crate 分别保存原始日志、exit 状态和源身份：

```sh
just test -p codex-hepta-neuron
just test -p codex-hepta-intelligence
```

锁定选项、target/cache 和持续环境沿用 build owner 已建立的原锁资格流程。这里没有另行授权替换 workspace、锁文件、profile 或过滤掉失败项。按现行 AGENTS 同步完成 just fmt / scoped just fix；若格式或 lint 修复改写冻结 bytes，记录最终差异与身份，不把原 donor 字节等价声明挪用到修复后的文件。不要为格式变化重复运行本来已满足要求的测试。

Neuron 的 crate 验收应包含原有 population/Q61/fence/update 测试，以及新增 codec、analysis、digest 回归和 allocation integration target。Intelligence 的 crate 验收应包含原 canonical/admission/evaluator 路径及新增 candidate/coordinate tests。这里新增的是 additive exports，不要求改外部调用的既有函数签名；编译仍由真实 crate 验收确认。

如果标准 crate 测试确实没有执行 allocation target，应显式补验 `cell_head_codec_allocation_probe`，不要仅凭 unit test 总数推断它已经执行。若需要保留 `HEPTA_HEAD_CODEC_ALLOCATION` JSON 的成功 stdout，应由 owner 使用其现有 nextest 输出选项采集；计数必须来自真实探针输出，不能从源码推算后冒充执行结果。

## 逐文件原测试清单
### cell_head_codec_tests.rs — 6 项

源路径：`codex-rs/hepta-neuron/src/cell_head_codec_tests.rs`。

验收对象：规范 roundtrip、外部 pin、最小/最大形状和身份、每个截断前缀、尾字节、声明长度/溢出、版本与 generation、encoder/threshold/parameter 界。

- `canonical_roundtrip_owns_values_and_requires_the_external_pin`
- `min_and_max_shapes_ids_generations_and_signed_parameters_roundtrip`
- `all_truncated_prefixes_and_trailing_bytes_are_rejected`
- `declared_lengths_shape_bounds_and_overflow_are_checked`
- `version_identity_and_generation_do_not_gain_fallbacks`
- `original_encoder_threshold_and_parameter_bounds_remain_mandatory`

### cell_head_analysis_tests.rs — 7 项

源路径：`codex-rs/hepta-neuron/src/cell_head_analysis_tests.rs`。

验收对象：有符号极值在真实 head.evaluate 中达到；generation/batch fence 保留；三种语义输出拒绝；bias 纳入一次最终 trunc0；身份/encoder/shape 不强制转换；最大 shape 的宽中间量；score 零差不保证 abstain 位。

- `mixed_signed_rows_attain_exact_ranges_and_pair_difference_in_actual_evaluation`
- `zero_numerical_delta_keeps_distinct_generations_and_batch_fences`
- `legal_parameter_edits_can_fail_each_output_role_on_legal_endpoints`
- `truncation_includes_bias_before_one_final_division_and_handles_both_signs`
- `cell_encoder_and_shape_mismatches_are_not_coerced`
- `maximum_shape_and_signed_parameters_use_wide_intermediates`
- `zero_score_difference_does_not_guarantee_the_abstention_bit`

### cell_head_candidate_tests.rs — 8 项

源路径：`codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs`。

验收对象：精确正负增量生成现有 evaluate 可消费的下一代 head；原 delta 的每一字段和 typed address 绑定；base/generation/耗尽拒绝；ID 与地址别名分别拒绝；索引边界；Q32→Q24 精确性；increment 界不等于 parameter clamp；所有语义行定位。

- `exact_signed_edits_produce_a_new_head_consumed_by_existing_evaluation`
- `each_original_delta_field_and_typed_address_changes_the_request_digest`
- `wrong_base_wrong_generation_and_exhausted_generation_fail_closed`
- `duplicate_global_id_and_duplicate_address_are_independently_rejected`
- `count_and_typed_coordinates_are_bounded_before_indexing`
- `delta_constraints_and_exact_conversion_are_required`
- `delta_bounds_do_not_clamp_the_parameter_and_head_range_still_applies`
- `every_semantic_row_and_parameter_kind_uses_its_declared_coordinate`

### cell_head_coordinate_tests.rs — 7 项

源路径：`codex-rs/hepta-intelligence/src/cell_head_coordinate_tests.rs`。

验收对象：相同 moments 不能替代原 rows 或实际整数 loss；直接分子枚举核对有符号优化；NoSignal/NoChange/SurrogateNotImproved/不可行区分；bias/weight 与一次 trunc0、全 box 界；batch 不重标；action 选正确 RHS 且其他行不变；最大 row count 的 checked i128。

- `identical_moments_cannot_replace_original_rows_or_actual_integer_losses`
- `exact_optimizer_matches_direct_numerator_enumeration_with_signed_bounds`
- `zero_signal_zero_step_forced_worsening_and_empty_intersection_are_distinct`
- `bias_and_weight_proposals_use_actual_single_truncation_and_full_box_limits`
- `binding_rejects_substitution_and_never_relabels_old_batches`
- `action_identity_selects_the_correct_rhs_and_keeps_other_rows_unchanged`
- `maximum_row_count_and_both_coordinate_kinds_fit_checked_i128`

### cell_head_codec_allocation_probe.rs — 1 项

源路径：`codex-rs/hepta-neuron/tests/cell_head_codec_allocation_probe.rs`。

验收对象：独立 integration-test allocator 观察畸形 extent 解码为零 allocation；有效解码必须有分配，排除失效的观察探针。fixture、畸形 bytes 和 pin 都在测量外生成。

- `head_codec_rejects_malformed_extents_without_allocating`

### cell_head_tests.rs — 1 项

源路径：`codex-rs/hepta-neuron/src/cell_head_tests.rs`。

验收对象：原 V1 digest preimage 保持 247 bytes，且 canonical_bytes 重新 hash 等于原固定 digest。

- `canonical_head_bytes_preserve_the_existing_v1_digest_preimage`

## 接受结果需保留的内容

- 此阶段安装前/后源码身份、目标 manifest 身份及原 Cargo.lock 身份；区分 phase2、phase3、phase4，不能借用上一阶段结果。
- 原命令与环境、crate/target、退出码、实际 passed/failed/skipped 计数、原始日志与任何真实失败。若不能执行，明确 pending/blocked。
- fixture 数值成功仅证明该数值闭包在测试条件下的行为；不证明真实宿主 target、credit、artifact publication、runtime bundle adoption 或成本已接通。

这里没有添加直接赋权的项目能力 benchmark，也没有新造多代训练成功记录。原测试中的 synthetic fixture 是局部可验证性质的测试输入，不是生产模型或七族任务的实证。
