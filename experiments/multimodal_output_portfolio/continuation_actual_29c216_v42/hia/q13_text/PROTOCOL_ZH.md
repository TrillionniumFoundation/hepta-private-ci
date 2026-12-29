# 源码候选与直接接线协议

状态：SOURCE_ONLY。只做源码生成、原件保存、AST/compile 与静态结构检查。未导入或调用数学候选、Core verifier/VM、native、Rust、模型、H 或 SMT；没有实际 timing/quality/性能结论。

## 原生接口

两个 Core 都是 primitive `hepta.hia.program.v9`；没有 nominal exports。正式 workload 需使用已存在的 `hepta.hia.agent.workload.v2` 与 foreign_buffer_exports `{function,max_buffer_bytes:65536}`。每次调用三个参数，类型 readbuf/readbuf/mutbuf；实际 SysV 边界为三个(pointer,u64length)，共六个机器参数，返回 packed ABI status/一个 u32 Core result。所有整数 wire 为 little-endian signed-i64，跨JSON只用 bytes_hex，不把64位整数经过JS Number。

| 角色 | buffer0 | buffer1 | buffer2 |
|---|---|---|---|
| q13_text_forward | 6016个W Q13，48128 B | X16+b376 Q13，3136 B | R376 Q26，3008 B |
| q13_text_vjp | 同一6016个W Q13，48128 B | 同一X16+U376 Q13，3136 B | xbar16+wbar6016+bbar376 Q26，51264 B |

生成代码用14个真实已见opcode：const、signed checked add/sub/mul/div、int.cast、三种compare、bool.and、select、buffer.len/load.u64.le/store.u64.le。没有虚构F64或SIMD算子。readbuf、mutbuf、循环及signed类型**不在**已通过R7的scalar-calls profile；不能把旧proof附在这两Core上，也不改它的60s/profile/白名单。

## 调用的实际位置

1. 新的独立 actuator profile 调用 `q13_text_profile.forward(base,owner.text_owner,packet,actual_composed,backend,retain=...)`。它复用逐字固定 text_block 的 `_source`，核实际 owner、packet、composed/physical source，不接受外部拼凑features。
2. 将它返回的 complete text_output 作为本新profile的文本candidate。该返回是明确schema的普通dict，保留旧BlockOwner与已有ndarray/bytes类型；不会伪装原 `BlockTape` 或要求新增反序列化类。
3. 新profile的文本candidate reverse 调用 `h2_text_callsite.candidate_raw_pullback`。其接口直接消费原base、packet、source、selected raw seed，并显式给 `feature_coordinate_mode`。separate_coordinates只返回原head与量化feature的两个bar、features=None；只有frozen_offset_local_surrogate才在当前点固定量化偏移后合并。两者都不称quantizer的精确反向。
4. `text_weight_relaxed_q13`、`text_bias_relaxed_q13` 是新参数坐标的梯度，调用方要显式定义该新owner的更新/投影策略。旧 h2_raw/modal_actuators、冻结58b6与旧训练器保持拒绝新schema。此包不猴子补丁旧模块，不改变旧profile/source gate，不自动更新原owner。

这闭合的是新算子的真实输入/输出接线，不是假称已选择新producer。新actuator profile的整体输出/费用登记、原控制器选中它和实际完整保存仍由下一次单独资格完成。本片不把旧生产者静默切到量化模型。

## 正式服务与证据

`RetainedHIA` 使用固定e8e4620c源码的 `HIAAgentService.invoke_lease` 和实际 `store.get`，不装载本地ELF、不调用ctypes、不用Rust替代、不生成expected。root必须先通过正式接口完成新Core/build/资格/adoption，提供两个实际lease。构造器核已保留native/canonical Core/build/context/signature与本地Core原结构一致；官方服务随后仍逐次核自己的实际安装/活动lease。

本源码不调用register/adopt/acquire/release，不提供白名单绕过。原registered scalar-call profile会因buffers/loops拒绝；应保留拒绝，不能自动切profile。现有borrowed-byte ABI有源码与早期Q24有限actual支持，但本片尚无新的whole-input native refinement、资源或producer实际资格。若正式部署还未选中允许这类调用的已审producer，阻断保留。

此调用方使用实际 `HIAAgentService.invoke_lease`，其源码会拒绝托管给 `OwnedSlotLeases` 的 managed lease。本接口只消费正式取得且允许该入口的 lease；不得转用内部 `_invoke_lease_body` 绕过 owner 门。若目标生产者要求 managed runtime session，必须另按真实 `OwnedSlotLeases` API 接线并审阅，不能把普通 lease 视为已经满足 HeptaNeuron 的最终 owner/authority 边界。

每次request先持久ACK；实际response以及三个invocation-buffer原件在使用前完整保留，包括停止/拒绝时已返回的buffer。raw SHA/长度、argument编号、kind、lease/generation/function都关联。immutable input字节要与实际returned readbuf同字。正式service有execution_receipt时保留并核其lease/function/args；没有则明确记录缺项，不伪造native normal或workerpid。未来生产资格仍需root根据实际provider返回验证完整normal。

backend `max_calls` 必须预先给定1..256，任何拒绝、未知或内部保全失败锁存，不能继续该client；没有重试。live forward tape归属同一backend并保留每次native原返回，不能跨owner/源/请求重用或自造旧handle。同一前向允许多列VJP，均真实另调用一次，不把曾做一列的结果当全部五列。

## 下一次最小正式资格建议（未执行）

源审后可固定四项公开有理输入：全零residual；全W=4/交替x=±1/b=1的forward；一个单位row seed的VJP；所有seed=1、W按row和feature交替符号的VJP。它们有独立闭式oracle，覆盖所有行列及非零weight/bias/feature方向。再分别固定一个错误长度和一个超界词，要求实际拒绝并保留mutable prefix。可以沿现有官方emit/evaluate原件格式逐个比较输出buffers，不把expected当actual。

这些仅是下一qualification的输入规范，未生成或执行科学workload。预算须在root正式选中可用profile时一次冻结；不能拿源码op数或静态字节上界承诺时间/性能。正式机器证明若UNKNOWN，不用本地oracle或额外超时替代。没有数据、目标、原F/R、NDU或自然媒体重放。
