# Stage11 R0 独立源码审查

## 审查结论

**本次静态审查未发现必须阻断编译的新增类型、可见性或绑定缺陷。** 这只表示冻结候选可以进入原 Linux 工程门禁；不表示 Rust、Bazel、格式或任何新增测试已经通过。

固定输入为 TYPED_READER_STAGE11_TRANSPORT_R0.json：406,072 bytes，SHA-256 `508664ebd71b14941e1fbe7d5c0f7e5f777f13a77157e7bd7005b0e25b72cac0`，Git blob `da90baaf23c72b7e38b132db4fb7fca24e263c6c`，base commit `b648eab6a6f50d3cd557733480c1595c17cb6bdb`。独立从 Git 回读全部 **23 个候选 blob，23/23 与 transport 文本相同**。其中 19 个为 Rust/Bazel，4 个为文档。未改作者源码，未写运行工作区。

已逐读三个新增生产模块、10 个父补丁、测试辅助模块及全部 8 项测试，并核对原 generic getter、原 owner/host、fixture 模块链和 Bazel 宏。另对固定 hepta-neuron/src 下 **141 个直接 Rust 文件**完成精确 blob 身份核对与构造符号扫描，共 1,470,284 字符，0 获取错误；不把这项扫描称为每个文件的全面语义审计。独立 src/bin 可执行子树未纳入该私有库类型扫描。

Rust、rustfmt、Bazel、Linux 测试、科学执行、live owner 写入均为 **0**。完整静态证据见 [STAGE11_R0_INDEPENDENT_REVIEW_COVERAGE.json](STAGE11_R0_INDEPENDENT_REVIEW_COVERAGE.json)。

## 一、原 global head 与 local projection 的绑定完整

CellSequenceProjectedProfileV1 先建立原 global V1 readout，因此继续保留其 5..=256 全局宽度和 axis 校验。局部 ordered indices 非空、长度不超过全局宽度，每个索引在界内且无重复。它没有先排序索引，因而 [2,0,4,1,3] 与 [0,2,4,1,3] 是不同的真实局部布局。

原 head_digest 保持表示 global scalar-axis head；新的 projection_digest 绑定全局宽度、axis、局部长度、每个索引的精确顺序、原 global head，以及两个新增计算源码文件。局部 model_manifest_digest、runtime_digest 和 source_binding 均纳入 projection。不能只换 output_width 而声称原 runtime 身份相同。

check_runtime 检查原 model/runtime tuple、head、encoder、normalizer、generation、完整输入维数和局部状态宽度。validate_prepared 使用原 opaque prepared 的 runtime/request/input/encoded input，按完整 canonical observation 重算 stateless encoding 并比较；没有改写 K 的 checkpoint。

ProjectedBackend 在原控制/worker/Unix FinalUse 路径之后执行已有 scalar backend，再按原 ordered indices 生成真实局部 drive，缺少 global axis 的 child 得到零。它保留零 prediction 的 scalar 特例，并将观察 runtime/head 改为预先选定的 projected 身份，之后才由原 worker 保存这个实际输出。没有把旧 scalar receipt 改装成新的已执行 receipt。

这段代码没有实现一般预测器、cohort error aggregator 或组织级收益证明；它验证的是原 scalar Reader 的明确坐标投影。

## 二、split owner 来源检查及冷重开

新 check_split_projection 在原 journal 上比较：

- 原完整 target spec，包括 scope、definition、frontier 和 writer epoch；
- 原 source model 和 global width；
- 原 genesis 验证得到的该 child 完整 ordered indices；
- 原当前独立 witness 对应的 genesis 观察。

bind_split_owner 还核对 profile 与 target 的 source frontier/runtime，随后保存原 genesis digest 和 child scope。每次 split dispatch/recover 再调用 require_split，拒绝换 child 或换 genesis。即使两个原 target definitions 相同，另一 migration operation 形成的不同 genesis 也不能替代。

三个新增 JournalGenesis 字段只缓存已经验证的原 payload 信息，不改变 header、payload、frame codec 或已有 genesis identity。固定源码的实际构造函数名为 **JournalGenesis<TemporalTraceConfigV2>::validated**，不是 from_temporal。全库符号扫描与该构造体逐读确认：只有此一个 Self 初始化点，三字段全部赋值；writer fresh open、writer reopen 和 shared readback 都调用它。DecodedGenesis 的唯一 literal 初始化点在 CellTemporalSplitGenesisV1::validate，新增 target_projections 同样完整赋值。未发现遗漏旧构造点导致新增字段缺失的问题。

原 generic getter 文件为 cell_population_staged.rs，blob `511b3a587dc8d174bc5bcf2b85f5ad2b85fe4b4d`。feature_request、input、runtime、encoded_input 四项均已在 impl<K: CellKernelV1> 中，不依赖未发布 Stage1 API。

**边界必须保留：**check_split_projection 是 lineage 观察，允许 child 已继续推进，不单独签发当前使用权，也不负责把 pending 变成可写。当前 pending/epoch/frontier/版本向量检查仍由原 prepare/admit/sample/recover 路径承担。不能把这个只读 helper 的成功写成“cohort 当前可执行”。

## 三、global reader 与 split reader 不可互换

split 入口首先要求 ReaderBinding::Split，并核原 scope/genesis。普通 global 入口要求 Global，再由 validate_prepared 核对完整 runtime 和 width。

真实 split 至少两个非空 child，且无重叠完整覆盖，因此每个 child 严格窄于原 global width。保持同一个原 global head 的 Global reader 无法通过 child 的 state_width/runtime 检查；把 global width 改成 child width 又会改变原 V1 head。新增负例验证此拒绝发生在 Cell pending 与 control/worker 新写入之前。另有运行 tuple 本身与索引声明相符、但和 genesis 实际坐标相反的负例，专门检测“只验证 runtime、未验证原 mapping”的错误。

这些条件依赖原定义验证和既有身份绑定合同，不把任意 caller-provided profile 当作可信 genesis。

## 四、trait 可见性与跨 await 借用

BoundProjectedMaterialV1 和返回它的 bind_request 都是 pub(crate)。backend 子模块自身私有不妨碍 crate 内通过可访问方法返回值的类型推断使用该类型；没有要求公共导出 backend 路径。它实现的 SequenceHostMaterialV1 也为 pub(crate)。公共 Reader/Encoder/Dispatch 类型经 provider、host、microbatch、crate root 的显式 re-export 接线，未发现向外暴露私有返回类型的新增公共签名。

profile/backend 的私有字段访问位于其声明模块的后代。typed bridge 不直接访问这些私有字段，只使用已经公开到 crate 的方法。测试 use super::* 继承既有父 fixture，所用私有 helper 在后代测试模块可见；WorkerHost 新测试使用标准 assert_eq，没有引入未声明 pretty_assertions。Neuron 新测试使用其原 Cargo dev-dependency 中已有的 pretty_assertions。

dispatch_typed_inner 的闭包借用 run、pending、clock、timing 和 cell_error；这些借用随 material 保持到 run_existing_material 的 await 完成。material 的块结束后才再次使用 run/timing/clock，借用顺序与原 Sparse bridge 一致。原 SequenceHostMaterialV1 无新增 Send 或静态生命周期约束，新增类型没有强行把这个借用塞进 tokio::spawn。测试仅 spawn 独立 issuer future。静态层面未发现借用冲突，最终仍以 Rust 编译器为准。

## 五、pending、取消和冷恢复语义

fresh dispatch 先核 prepared/context、冻结原 plan，读取原 control/worker/metrics 事实并要求 Assigned；已有结果、已有 intent、attempt 或不合法 owner 状态都进入 reconcile-only。随后通过原 run.admit_deferred_step 持久记录 pending(queue=None)，保留未知测量语义。

issuer await 之前使用既有 acquisition fence。真正 backend 边界同步调用 sample_deferred_dispatch，返回后记录原 queue sample；这两者之间没有额外 await。样本存在而数值/WAL 返回错误时也保留原测量；Cell 不确定写优先返回。取消 issuer wait 不生成虚假 zero queue，不解除 pending，也不授权第二次数值执行。

recover 使用现有 read-only control/worker 事实和原 run.recover_step。原 Cell 已完成的 exact retry 可直接回原 receipt，不调用 issuer/backend/clock；split 外层仍检查原 genesis observation。未完成且 queue 缺失保持 UnmeasuredQueueCost，不通过恢复时钟补样本。迟到的已执行数值结果可按原 Cell 规则提交 abstain，不据此重获额度或写成及时执行。

## 六、测试实际覆盖与平台门

| 新测试 | 平台及主要断言 |
| --- | --- |
| original_projection_checks_full_target_and_order_without_writes_before_and_after_reopen | portable；完整 target、source model/width、顺序错误拒绝；cold reopen；原 Q61 与文件不变 |
| projection_observation_keeps_original_genesis_after_child_progress | portable；child 推进后仍观察同一原 genesis；helper 不额外写 journal |
| real_temporal_split_reader_preserves_q61_projection_and_cold_original_receipt | Linux；真实 scalar arithmetic、低于 Q24 的 Q61 余量、非 identity 索引、缺 axis child、cold exact retry 无 issuer/WAL/clock |
| cold_typed_pending_reads_original_projected_numerical_fact_and_late_abstains | Linux；数值已执行但 Cell 未提交，cold readback 原输出/latency/queue，迟到 abstain，exact retry |
| projection_bounds_preserve_the_global_head_and_bind_order_to_the_actual_profile | Linux 测试模块内；索引边界、head 不变而 runtime/order 改变、完整 canonical bytes |
| changed_projection_child_generation_and_original_genesis_are_rejected_before_writes | Linux；重排、换 child、generation、原 genesis、global/split 替换以及 runtime/mapping 不一致拒绝 |
| seven_role_families_use_the_real_typed_reader_and_keep_original_partition_retry | Linux；七族各一个原 role binding，共用真实机制，其他 partition 推进后原 receipt 冷重试 |
| cancelled_typed_issuer_wait_keeps_original_unmeasured_pending_after_cold_open | Linux；真实 Unix await 取消、acquisition fence、queue=None、reset/reprepare/recover 拒绝、不重派发 |

原模块链是 cfg(test) → provider tests → **cfg(target_os = "linux")** host_tests → integration → async_host → cell_bridge → typed → 四个测试子模块。因此 WorkerHost 六项，包括普通 #[test] 的 bounds 用例，都只会在 Linux 编译。不能把 Mac pass 或非 Linux filtered/skipped 当作这六项通过。Neuron 两项经原 journal → temporal → v2 → split → projection 模块链，无新增 Linux 限制。

七族测试使用一个 Sparse kernel 机制的七个真实 role 绑定，不是七种已学习算法、17 项绑定全测试、角色指标资格或 Agentd 默认生产入口。新 fixture 保留明确的模型/校准/issuer 选择，不能将它们写成已部署的输入。

## 七、Bazel、格式与尚未验证项

新增两个 include_bytes! 路径均在 WorkerHost BUILD.bazel 的 compile_data 明确添加。原 defs.bzl（blob `2192bc6d945bf42bf02393d4d196ab0817760226`）使用 src/**/*.rs glob 建立 library/unit-test source，新增 Rust 模块自动纳入；相同 compile_data 传入 library 和相关 test target。未发现缺失的新增数据依赖。Cargo.toml、lock、workspace 依赖未改。

新源码有明显尚待标准 rustfmt 处理的 use 顺序和长行，应由真实门禁日志指导格式修正；本独审没有执行格式化。最终须保留 format 前冻结输入、实际 fmt/fix diff、真实测试的源身份，以及八项实际测试计数和任何平台跳过。

原 V1 cell_sequence_reader_v1.rs、cell_sequence_input_v1.rs、cell_sequence_bridge_v1.rs 没有修改，因此不覆盖未发布 Stage3 ACK carrier。新增源与 include_bytes 会改变依照原 pinning 合同选择的 executable/runtime 身份；没有跨二进制 receipt 字节兼容承诺。

没有新的 mandatory source finding；仍未验证编译、Bazel、八项测试、既有回归、Linux recovery 的实际结果。应继续原 Linux 工作区门禁，而不是把本报告或补丁可应用结果当作通过。
