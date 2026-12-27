# CJ04 共享 owner 上的真实 Sequence deferred：下一最小接口

状态：静态可实施设计；0 新 Rust、native、VM、模型或资格执行。源码以 797 调用链加已发布 470 CJ05 owner 差异为依据。下面出现的“新 view/新 profile”均是待实现方案，不是当前 API。精确源身份在 SOURCE_PINS_V1.json。

## 1. 为什么这一片比新增通用 Cell 枚举更有价值

真正 Reader 已能经普通 worker 执行，Sparse/MEM 的真实已提交状态也已能被普通消费者使用；两端中间仍不共用一个 owner。

| 源/位置 | 当前事实 | 下一片的具体处理 |
| --- | --- | --- |
| S04 cell_population.rs::open | 固定完整 Sparse 表并打开 CJ03；表内 agent/run/principal 一致，Cell id 不重复；journal 私有 | 保持原构造器和 version_vector 原义。新 CJ04 view 从原 journal 内部导出，不能接调用者重新拼的“子表” |
| S24 cell_population_staged.rs | 五个 prepare/admit/sample/record/validate 方法绑定 RunV1 的 Sparse-only versions | 抽出纯验证和通用顺序逻辑，增加显式异构身份；旧 token 与路径继续原保证 |
| S25 cell_sequence_bridge_v1.rs:66,158 | dispatch_prepared_cell/recover_cell_step 的 owner 参数均是 RunV1 | 新入口接原 journal 的 opaque view；同时覆盖新鲜 dispatch 与只读原回收，不只改成功路径 |
| S26/J04 cell_journal.rs | 原 CJ04 journal 已实现 CellStateOwnerV1；Sparse 与 MEM 共用锁、frame、witness、capacity | 直接复用 admit/queue/commit/recover，禁止新 journal、新 witness 或在 wrapper 中重写容量算法 |
| S27 cell_mem_journal.rs | CJ04 typed table header 绑定顺序、kind、scope、定义、初始 frontier/epoch；scope 不能跨 kind 重复 | 新 token 绑定原完整 header 及原 owner，不能仅按选中 Sparse 项比较 |
| S06/S23 Agentd binding/stage | completion 读取同一 RunV1 的 exact receipt；当前真实 Reader stage 明确单槽 | 不删除旧 len()==1；新 profile 选择完整表中的一个 Sparse producer，并保留原 canonical/template 绑定 |
| S28–S30 固定 Sparse/MEM 消费 | 调用前固定 read-use 身份；原 owner 全部 snapshot/receipt 与独立 witness 受检查 | 生产结束后才能固定读集；旧 stage 内不能改 query/anchor 来追随新状态 |

这不是“两个 journal 用同一个 digest”问题。header 只是身份，实际 owner 的文件锁、独立 witness、完整内存状态、pending 与原执行材料仍必须相同。

## 2. 第一最小实现：借用原 owner，复用已有执行体

建议把新模块放在 neuron 的 cell_journal.rs 子模块，例如 cell_journal_deferred.rs；它可以借用原私有 specs/header/owner，而无需公开任意 checkpoint 或可替换 journal 字段。名称是建议，不是已存在文件。

最小 view 具有以下合同：

1. 只能由健康的原 CellOwnerJournalV1 创建；首版显式接受 CJ04，拒绝把 CJ03/CJ05 当作异构 profile。旧 CJ03 继续通过 RunV1；CJ05 继续 Sparse-only 生命周期，不能旁路 retired/dormant 检查。
2. 从原 owner 查得选中 Sparse scope/definition。首版运行仍要求完整关联表的 agent/run/principal 与所选普通任务一致，且所选 Sparse/MEM Cell id 不同；原 CJ04 opener 的 unique-scope 检查本身不提供这个运行级群组保证。
3. 保存原完整 header/typed-table 身份、选中定义、source frontier、writer epoch、snapshot/revision、原 semantic request 与 operation。表身份必须包括未选中的 MEM/旁观槽；不允许只比较过滤后的 Sparse vector。
4. view 在执行借用期间持有原 owner 的独占 Rust 借用；prepared/pending/timing 没有公开构造器、不可 clone，不提供从任意字段重新构造的 API。它们必须由该 view/原实例产生；跨实例相同 header 不能被当作原文件身份。通过私有借用关联或等价的 owner-local opaque binding 实现，不能只用可公开复制的 digest 作为权限。
5. 所有修改仍调用原 journal 的 CellStateOwnerV1 / MEM 方法。已有全局 pending reservations 和 shared anchor 继续生效；不需要新表注册、后台调度器或私有缓存 owner。
6. 原 clock epoch 是宿主合同，与 writer epoch 分开。现有 CJ04 header 不编码单调时钟 epoch。冷恢复必须重新提供原已保留、已检查的 clock/source/控制材料；无原材料应拒绝，不能通过重新开始计时或改 frontier 规避。Linux 时间基必须与原 Instant 一致使用 CLOCK_MONOTONIC；一份 m0+B 截止覆盖所有等待，不续期。

新的内存 token 版本不要求新增 journal frame：Sparse admission/queue/commit 已可写在 CJ04，并由相同 replay 检查。不过“顺序宏步骤完成记录”不是旧 frame 已提供的保证；若产品要跨进程自动继续这套宏步骤，则必须另行版本化原宿主任务记录，明确阶段与原 op/material，不能把本片借用对象说成持久 workflow。

## 3. 必须一起保留的七个动作

| 动作 | 必须复用的旧语义 |
| --- | --- |
| prepare | 对选中原定义调用 enter_cell_step；exact completed 返回原 receipt，不编码、不 dispatch。完整表/运行关联提前校验 |
| admit | 先核实际 ordinary Assigned/控制记录/attempt；原 admit_inference 写 pending(queue=None)，占用整个 CJ04 预留 |
| acquisition 等待 | 原 Circuit/issuer/worker host 权限保持独立；取消或未知不回收“重派许可” |
| boundary sample | 仅在 worker/control intent 已写后、真正数值调用前取原 clock；无 await 夹在实际边界和原 sample 的同步传递中 |
| record | 包括数值/控制错误在内，保留实际 queue sample；缺 sample 不补 0，不拿恢复耗时替代 |
| recover/commit | 仅原 control+worker 的实际 receipt；无原结果保持 pending。原 decide/validate_commit/settle_at/persist/witness/checkpoint 全链仍执行 |
| finish/read-use | exact receipt 的历史真实性与完整当前 checkpoint 区分；迟到 commit 保留实际状态和成本但拒绝及时成功；随后 final query 必须来自真正提交后的当前状态 |

S25 的实际顺序为 validate_prepared → freeze_cell_plan → recover_neuron_feature_v2/Assigned 检查 → admit_deferred_step → run_existing_material 中的 sample → record_deferred_dispatch → recover_cell_step。新桥应保持这个顺序，而不是在一层新 trait 中重新估算“相同”的运行流程。

## 4. 现有消费者还存在一个明确的两阶段边界

S28 intelligence_canonical_cell_v3.rs 在调用 complete_in_worker 之前记住 read_use.identity_digest，调用后要求完成结果的 read-use 身份不变。S16 原 stage 又要求生产已完成，整个 scoring 期间持有原 CJ04 owner。因此不能用旧 V3 stage 先运行 PERC/MEM、再替换 query 来消费新 anchor；该做法会违反既有合同。

可实施的首片分成两步：

- **真实宿主生产 API。** 在原已准入 source/Assigned/control 材料、原时钟和同一 CJ04 owner 下，执行一个真正 Reader Sparse step，按预先固定且有版本的合法映射形成原 MEM step，调用原 one-shot admission/native/seal/retain/commit。输入不是 expected action，结果不是预构造 score。
- **完成后固定消费。** 两个生产者均得到确定原 receipt 后，宿主从同一 owner 构造最终精确 query/read-use，并将原 owner 移入现有 AgentdSparseMemReadStageV1。原 query 全部键、完整 receipt、最终全局 anchor、clock epoch/expiry、canonical input/template 均固定；既有普通 consumer 下游 scoring/evaluation 继续使用该输出。

这里的“宿主”必须是实际配置并拥有原 source/控制记录的调用者。不能只新增未被调用的 API，也不能以测试签发器声称默认 daemon 已配置。外部宿主能够使用真实接口的资格，与仓库默认 provider 缺项分别登记。

如果需求明确要求一次 NeuralSignalCollected worker 内生产并消费，则下一片应新增显式两阶段 production profile：外层先固定原 scopes、完整 producer 请求、canonical/template 和预算，内部确认真实生产后再形成不可替换的 read-use，原 expected scopes 仍由外层复制而不是重查可变 trait。此时需要版本化外层 stage/completion 合同，不复用旧 V3 “调用前已固定 final read-use”的语义。这个扩展不包含在最小 shared-owner view 的闭合声明中。

## 5. 完整性和 currentness 的边界

S29 的当前读集检查使用健康内存 owner、完整原 snapshot/receipt 和独立 witness。它没有在每次读时重新扫描磁盘，不是任意外部文件篡改检测器；保留既有 trusted owner/witness 模型。历史读取 J05 才完整扫描到当前 suffix，并与恢复共用 apply_profile_record/容量规则，不能把历史 receipt 说成仍可执行的 current 状态。

同一 CJ04 内 Sparse commit 后再 MEM commit 会自然推进全局 anchor。最终读集必须以两个都已完成之后的同一 head 为准，不能把 Sparse 的旧观察 anchor 和 MEM 的新观察 anchor 拼在一起。任意后续旁观槽 append 也使该 query 失效。

deadline 不用于回滚：IPC/native 已经完成、或者 commit/fsync 后超过 m0+B，都保留真实调用、原结果与状态；仅拒绝及时完成声明。未确定的调用不允许转换成另一动作、另一个 operation 或备用分派。后续调试只能查原请求/日志/材料。

## 6. 准备实现时应冻结的最小验收矩阵

以下是待实施验收，不是已运行结果。冻结 actual source/参数/库/控制记录、候选/scorer 证据 profile 和资源域后，按小片执行；不重复已通过的数值大网格。

| 组 | 必须观察到的真实事实 |
| --- | --- |
| 因果正向 | 两个预声明可见输入触发真正 Reader forward；非预构造输出经过固定映射改变实际 MEM；最终固定读集改变实际下游选择，选中项的原 evaluation 材料与新 context 匹配 |
| 完整目录与 writer fence | 少一个 MEM 项、换旁观项/顺序、换 kind、跨 agent/run/principal、换 frontier/epoch 都在任何新 dispatch 前拒绝；不能从其它 owner 复用 opaque preparation |
| 冷恢复 | 同一 step 完成后 reopening 原 file/witness/全表/clock 材料得到逐字段相同 receipt；新增 Reader/native 次数为 0 |
| pending/unknown | acquisition 中断、缺 queue sample、缺原 result 各自保留原 pending/control；恢复不分派、不补造 sample；原 result 齐备才提交 |
| 当前消费 | 两次生产之间正确推进 shared anchor；最终读集冻结后再旁观 append/原 witness mismatch/过期 read-use，原消费者拒绝，不能重取 latest 续命 |
| 容量与旧 profile | Sparse queue/commit 与 MEM pending 的预留合计保持原边界，cold/history 全 suffix 也检查；旧 CJ03 字节与 V1 单槽义不变，新入口拒绝 CJ05 冒充异构 |

每组原尝试/实际完成/父回复未知、Reader forward、MEM f0、队列/IPC/journal/读集字节分别计量。测试 fixture 的签名只用于明确标注的资格，不进入生产默认设置。通过该矩阵只能证明原真实生产链被同一个 owner 正确连接，不能证明 PRED 准确、H12 目标等于总 NDU、七谱系俱全或 RSI。

## 7. 建议的提交边界

先提交 neuron 内部复用与 CJ04 opaque view；再提交真实 worker bridge 的 fresh/recover 对接；最后提交有实际调用者的宿主生产→固定原 read-use 消费片。每片都有独立可复核的 source/失败/qualification 身份，实际执行前由 root 冻结范围。R1 在途参数 reader 优先合成，避免重复造参数 owner。旧参数 owner 仍是单链，CJ05 的实例分裂不自动解决两个孩子的参数发布/下一代消费。

实现基线应从当时的最终产品头重新固定，至少包含 470 的 owner 变化；本文件的 797 源图不是授权退回旧产品树。现成 797 CLI 构建门不资格任何未来 view、CJ05 CLI 或 R1 代码。
