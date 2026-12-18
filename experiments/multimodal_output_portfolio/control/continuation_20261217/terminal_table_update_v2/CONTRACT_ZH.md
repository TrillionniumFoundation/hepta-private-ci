# Terminal-table V2：真实 owner 冻结、父模型与参数范围接线
## 本阶段与前像
本稿及源码是未执行候选；没有 AST、编译、Rust 测试、fmt、H 或 ref 变更。九个逐字前像、十二源、+789/−5 行见 SOURCE_IDENTITIES.json；三新文件为 276/260/162 行，前两件是生产模块。
依赖是 Root 实际提交 8335ae83f0df47fe9f6edd0d4f0995ba6dbae5bf，tree 9aeaa5bc1568044a0e5ec531b4342f98b401ab95；原 process-memory c47663 交付不变。Rust 变更合计 794 行；源码提交只含十二 Rust 文件，合同及审阅文档另提交，勿合成超过 AGENTS 800 行的非机械提交。
## 实际权限与数据
入口 TrainTerminalTableV2 位于既有 native actor，要求已加载的 opaque resident model、DatasetFreezePlanV2、完整 Evaluator signed evidence、真实 Generator source bindings、原 profile/control 和明确 V2 process budget。没有 caller artifact、dataset receipt、frontier 数字、批准位或测得成本输入。
基线来自 owner 持有的 PublishedSharedTerminalModelV1；先重验真实 Memory use、原 ledger source relation、现行 registry/trust/manifest 与 pinned cache。错误沿用已有 fail-closed 语义，take_model 后失败可销毁该 resident，外部 clone 不保存模型字节。
实际 writer.freeze_dataset 在 with_writer 内验 Evaluator 角色、当前信任/有效期、原签名和真实 snapshot 的 payload，然后生成当前 dataset。eligible frontier、watermark、projection cuts 不由 request 声明；Memory await 不跨 writer guard。
旧 revalidate_dataset_snapshot 只复核自描述回执及 active records，不重新验证原 Evaluator 签名。新路径在拟合后再次 freeze，并在发布前/后通过相同 signed evidence 再 freeze，要求完全同一 dataset；即使无关 ledger append 改变 head 也拒绝此严格快照 profile。
## 参数与监督
Memory 的 Replay parameter_scope 必须精确等于 terminal_table_full_mean_scope_v2 派生的名称。纯函数只生成名称，不签名、不授权；旧 native.terminal 不会被提升成全表修改 grant。
范围是一个 sensor、1–128 个不重复 action 的全部 mean_target，按实际 base cell 排序；请求必须完整匹配，不接受任意 caller mask。参数 id 使用有长度前缀的 canonical bytes；source binding 原有签名已绑定该实际 Memory purpose。
请求是相同 producer/objective/run 的不同 artifact id、base generation 加一。拟合后还核同 training_profile_digest、DENY_ALL、source use、cell key 集、非倒退 dataset frontier/watermark、实际完整 sample/cell units 和 artifact/dataset/generation。
changed_means 由真实 FixedQ32 值逐 cell 比较。supervision_digest 只表示既有 owner 观测单位下的条件均值监督及其 evidence/count；不是 NDU advantage、causal credit、全局 net reward 或 CreditAllocator 批准。
这是指定当前可用父模型的下一代候选，不声称它是全局最新 selected generation，不排除另一个合法分叉，也不产生 selection/FinalUse/effect authority。
## 私有候选与发布
TerminalTableUpdateCandidateV2 的 artifact/base/handle/binding 字段全部私有；只有真实 owner flow 生成。公开 getter 返回只读引用或摘要；没有公开构造器或公开转回旧训练候选的入口。
binding 保存完整实际 dataset、freeze plan/evidence、全 mask、changed mask，以及父 artifact/manifest、原 source relation、fit counts/elapsed、两段 process 原观察 digest。binding digest 自身不是签名或权限。
PublishTerminalTableV2 从同一 owner-resident handle 再取真实基线，重验后必须匹配原 base；请求 V2 manifest 还须以该 base 为唯一 predecessor 和 rollback predecessor，并携 binding digest 及 base manifest digest。
随后使用既有 durable artifact owner 发布，原 payload/manifest/source 检查与 current registry/load/use 路径不变。post-ACK revalidation 失败保留真实 ArtifactPublicationReceiptV1，经原 recovery 接口返回。V2 重试先核私有 proposal 的完整 lineage/payload；base/source/freeze 等前置错误若已有精确 operation ACK，则只读历史 owner 收据并连原错误返回，不恢复可用模型或批准。
manifest sidecar 保留新增 lineage digest；完整 proposal/work/evidence 对象是进程内结果，未新增耐久 training-cost ledger 或可独立重建 binding 的文件存储协议，调用方仍须保留该结果。
## 成本与拒绝
fit_work/fit_process_work 原样保留；update_process_work 从本次 native update dispatch 观察开始，覆盖 base 检查、真实 freeze、fit 和 post-check，到第二次 proc observation/control 检查。最后 binding/回复构造、排队以及随后出版不属于该 observation interval。
binding 构造后再次 checkpoint 同一原 WorkControl，保留其取消和单调 deadline；queue 已消耗该 deadline。operation units 仍只表示实际 fit sample+cell loops，不冒称 freeze I/O、散列或所有指令总数。
两个 Linux /proc/self/status 样本保留 PID、原 kB 文本、bytes、raw digest；预算计算整进程既有高水位，不用差分假装本次独占 peak。近似 OS report、共享并发、历史峰值及缺测/回退拒绝语义延续原 V2，不是物理上界或 OS memory limit。
原 working_bytes/require_cell_update_memory 仍为 None/MemoryUnobserved；没有用新观察替换旧预算定义。non-Linux 显式 Unsupported/Unobserved；ordinary failure 保留实际已完成 fit work 与两种观察，早错误优先，独立 memory admission 也保留。
panic、进程死亡、allocator abort、丢失 reply 与累计预算扣额不由本阶段解决；最终 Fleet admission 改变时移除可用候选并保留 attempt 费用，不声称失败成本已耐久清账。
## 必要集成验收（尚未运行）
复用原 native_original_sink_to_bound_training_publication_load_and_current_use 签名 fixture，显式改成实际 canonical Replay grant；其他 Fixture::new 的旧 scope 保持原值。旧证据链、取消、revoke、不同 owner 和 ACK recovery 断言未删除；真实 source revoke 且 resident 已移除后，V2 retry 必须仍返回原 child ACK 的完整相同收据。
新增 helper 要求：真实 resident base → Evaluator freeze → 全 mask/下一代/原签名及 (2,2) work → private proposal → 实际 predecessor/lineage publication → 独立重建 registry 的签名 head → reopen disk payload → 当前 child prediction/DENY_ALL。
同一数据必须 changed_means 为空，不冒称训练提高质量；人工 final-admission refusal 必须留原 work。随后用 child 的合法下一代 profile、错误 Generator 角色签 freeze，要求原 Ledger error 且没有 fit work；原 ledger snapshot 不得被训练重写。
non-Linux helper 只核明确 missing-memory refusal；不能把该分支说成成功运行了 Linux fit/publication。不新增假测试叶计数，native fixture 的完成状态来自未来真实 JUnit。
正式门由 Root 唯一绑定实际提交，保留原 workspace/.cargo/scripts/docs/modules；真实两 crate just test → required just fix → just fmt，后处理若改变字节保全原 diff，不把测试前结果外推为后处理内容已测试。
## 剩余目标
这条候选是 Terminal-table 专用 V2 生产接线；不是把 HEPTTB01 冒充 SparseConfig，也没有实现通用 CellUpdatePortV1 的 NDU credit/独立 working-set 合同。真实测试、全模型训练梯度、自然任务价值改进、全局预算/并发 CAS 和多模态 decoder 仍各自需要证据。
