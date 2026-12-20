# Batch18 全文语义审计：worker 样本、Compact 恢复与 supervisor 生命周期

## 结论与覆盖边界

固定源为 TrillionniumFoundation/hepta-private-ci 的 **9b849ab60cb26677831b3fcac409317093e9585e**，根树 **87bc796d1993c52fb13ebd1a45edd7b0cc446af2**。本批完整审阅 **50 个新增路径、712,143 字节、19,503 行**：20 个 implementation_candidate、29 个 test_or_test_support_source、1 个 other_data_or_unclassified（Compact SQL schema）。分类用于统计，不代替语义判断。

ROOT 已独立验收此前 **843** 个路径，回执 Git **c76fff8397046dc8ae2e3e638bdd58410a04400b**，receiver226f7b / exit0 / 1152检查。本批并集为 **893 个候选已读路径**，新增50件仍待ROOT接收。固定全树12636文件；不宣称全仓或全部blocker已完成。

阅读有106个完整可见段。b18r050整段被截断，信用为零；同文件通过b18r051–052完整补读。50原Git blob均正常全文取得，逐字节核身份。SOURCE_IDENTITIES、READ_SEGMENTS、REJECTED_READ_SEGMENTS、SOURCE_READ_NOTES与SOURCE_FETCH_PROOF保留完整记录，搜索命中没有语义信用。

| 编号 | 判断 | 影响与当前状态 |
|---|---|---|
| F18-01 | 确认的静态功能blocker | production grant借出slot后再次查map，合法请求也返回UnknownAgent；ROOT已指派并行修复 |
| F18-02 | 条件性静态失败语义缺口 | 修通F18-01后，生命周期调用后的intent持久化失败可能被映成普通invalid_transition；不是已观察故障 |
| F18-03 | 确认的静态容量合同不一致 | 合法256-agent roster必然超过64KiB响应；未运行服务 |
| F18-04 | 能力范围澄清 | 固定feature、fresh projection forward、数值head加载分别有正面代码，但不能合并成全模态训练闭环 |
| F18-05 | F17-01新增证据 | schema/profile未关闭全历史payload恢复工作集，不重复计新blocker |
| F18-06 | 正确边界与调用链范围 | 历史回执、终止确认、writer交接、当前资格独立，源码设施不等于运行成功 |

本批没有项目/测试/模型/NDU/H/远端process执行，没有AST/import原项目或Git ref更新。只运行标准库元数据、原字节与覆盖集合检查；其PASS不是项目测试通过。

## F18-01：借出slot与预检查的确定性接线错误

[supervisor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-supervisor/src/supervisor.rs) 原blob **0dfc5b92661dda4cae7b93da34614e66f3b867ef**，全文1280行已读：

1. apply_production_grant第556行进入with_slot。
2. with_slot第1226–1229行先从self.slots移除该agent；1230行执行闭包；1231行才插回。
3. 闭包利用借出的slot完成当前release、签名/资格等检查，在593行调用preflight_upgrade。
4. preflight_upgrade第405行读取registry后，406–409行再次self.slots.get同一agent。该项此时必不存在，因而返回UnknownAgent。
5. 第630行Prepared intent写入、632行revision更新和upgrade_slot都尚未到达。

这是阻断正常生产生命周期的功能错误，不是权限绕过。最小修复应抽取接收当前slot引用的内部preflight helper，外层wrapper才查map；target refresh、pending transaction、current release、Running和generation检查逐项保持。不能删除准入检查或把它移到失去当前状态保证的时间点。ROOT已经将具体补丁交给另一协作者，本批不重复写补丁、不声明已修复。

[daemon.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-supervisor/src/daemon.rs) 563–590行有实际SignedUpgrade/SignedRollback消费者，712行调用上述API。范围受134–139、661–673行的production-authority/test编译门及外部pinned verifier限制；默认daemon不能单纯传verifier激活生产入口。

## F18-02：可能跨过准入边界后的错误必须保留不确定性

本项在固定基准先被F18-01遮住，不能写成已发生的post-admission故障。supervisor.rs617–655行先写Prepared、推进revision、调用upgrade_slot；成功后653–654行写Queued失败却转成Invalid。daemon.rs722–727对所有apply错误传mutation_started=false；1209–1215把Invalid映为invalid_transition。若生命周期操作已排入，该回复不能证明“未开始”。

SignedMutationIndeterminate类型与1236–1240行映射存在，不代表上述持久化错误确实进入它。后续应显式标明准入/effect边界，保留原grant、intent、release transaction身份；一旦效果可能开始，返回indeterminate或recovery-required，不自动重发，不放松资格/lease/代数/撤销条件。

[daemon_client.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-supervisor/src/daemon_client.rs)224–311行没有重发；但远端Error丢弃actual状态、write/read timeout均折叠为通用Invalid，调用者不能把此变体理解为无效果。connect/write/read分别2秒，不能声称整次调用总共2秒。

## F18-03：roster数量与响应字节预算不相容

[daemon_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-supervisor/src/daemon_protocol.rs)19–21行规定frame65536字节、roster最多256；52–57行接受limit256。完整status含外层、control_fence、matrix三个对象，其Option字段没有skip_serializing_if。

仅数固定字段名及JSON结构即可给出下界。n字段、字段名总长度K的对象，其引号、冒号、逗号、大括号加字段名共K+4n+1字节，字段值尚未计入：

| 对象 | 字段数 | 字段名总字节 | 固定结构下界 |
|---|---:|---:|---:|
| AgentStatus外层 | 13 | 166 | 219 |
| ControlFence | 10 | 152 | 193 |
| MatrixStatus | 9 | 107 | 144 |
| 每个完整status | 32 | 425 | **556** |

256×556=142336>65536。所有UUID、digest、数字、布尔、null、release字符串、外层envelope、数组逗号、换行尚未计入，因此该下界保守。ROSTER_FRAME_LOWER_BOUND.json保存确切字段集合与算术；没有生成请求、连接服务或执行项目序列化。

daemon.rs441–460行先取limit个完整status，369–375行随后检查整个响应大小并拒绝超限，因此合法最大roster无法交付。现有frozen-wire测试只覆盖单个status/error/receipt，不能证明最大roster有效。

后续应明确按字节分页与continuation，并处理deny_unknown_fields旧客户端兼容。不要抬高frame门、删除fence字段或静默丢掉剩余agent。只把limit改小却没有续页，也不能保证列全；固定页数还必须核最坏字段尺寸。这与F16-02持久journal reader/terminal reserve是不同问题。

## F18-04：实际forward与数值参数消费证据

本批既不能把正面实现压成“只有digest”，也不能把不同层次拼成全模态模型已训练。以下文件均在固定commit的codex-rs/hepta-infer-worker-host/src/；完整blob/行段见逐文件笔记和矩阵。

| 组件 | 确有代码/断言 | 不能推出 |
|---|---|---|
| model_worker_public_q24_tests | 固定32维Q24 feature共享给多个head、精确logits与bounded cache；4×(32+1)=132固定导入可训练系数 | 当前运行了ModernBERT、重跑AdamW或历史96-vector结果 |
| model_worker_sequence_v3_tests | 调用者提供序列rows/坐标/mask；顺序和坐标影响数值readout | 从raw声音/图片/视频计算了这些特征 |
| model_worker_stem_v4_tests | encode_and_read确实执行fresh固定Q24 projection，计forward/MAC，测试ties-to-even/saturation | 固定projection等于预训练多模态encoder或NDU训练 |
| sequence_reader_artifact_v1_tests | LoadedSequenceHeadV1::load从JSON文件消费真实数值weights；区分文件字节与语义head身份 | 完成训练checkpoint、optimizer状态、重启load和推理一致性闭环 |
| sequence_reader_provider_host_tests | 实际宿主executable identity、coords/mask/expiry/work cap，512 values及causal pair上限 | 宿主身份证明raw输入来源或模型质量 |
| native_app_server_tests | 实际source-built CLI、Agentd/AppServer Unix plumbing、typed capture | mock Responses SSE就是生产模型质量/训练运行 |

V4第29–61行分别接收raw bytes与数值rows；二者联合绑定不等于前者自动算出后者。98–149、198–216行的fresh projection与坐标数值断言是正面证据，不能误写成纯cached初值；但源码没有把它连接到optimizer/NDU loss/encoder gradient。

publicQ24第175–182行描述外部训练与迁移历史，属于注释。这里嵌入的有限feature/head测试没有重新执行历史实验，本批也未替它补成功证据。head artifact测试24–107行确有数值反序列化；run-start receipt、semantic payload或同名checkpoint不能替代此类真实weights消费证据。

native_app_server_tests532–540行使用mock model，而637–683行有真实请求、bound context与capture输出字节合同。845–879行明确capture满时turn仍可成功而不新增样本；journal replay不能制造第二次provider执行或虚构capture。训练消费者必须准确计数“任务完成但没有新样本”，不能把所有完成回执都当训练数据。

原NDU目标仍需独立落实raw modality→表示、可训练参数更新、checkpoint保存/加载、forward/adjoint与真实样本→training batch消费者。host/lifecycle/digest是其中部分边界，不会自动补上计算。

## F18-05：补强既有F17-01，不重复计问题

[compaction_schema.sql](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-compact-engine/src/durable_v2/compaction_schema.sql)24–37行限制每件payload/encoded bytes为64MiB、token为800万，以(owner_id,payload_digest)为主键且WITHOUT ROWID；没有同owner历史总payload字节上限。183–190行不可变约束、外键、manifest、当前lease及trust/revocation都必须保留。

现有测试覆盖当前lease/manifest变更拒绝、rollback、最新链恢复、protected-first、删除不复活、计数守恒和四角色。它们是资源修复前提，但workload不是历史增长后的恢复：

- product_e2e_tests第287行payload是record-ID字符串，347–367行qualification布尔由fixture提供。它是实际semantic bytes消费，不是neural weights或独立模型评估。
- ignored reopen profile每次fresh database/owner、小payload；同进程重开，VmHWM为累计峰值，不等于新进程冷缓存恢复。
- capacity_profile以65536修订/16384heads、单个64MiB重复字节payload、1024retained records构建候选，不执行多历史payload的durable reopen。
- 单件64MiB上限测试也不构成历史总工作集上界。

可利用稳定复合主键，在一致read snapshot内做bounded stream/keyset；不能假设WITHOUT ROWID存在隐含rowid，不能丢历史、削弱资格或跳过digest/外键/当前lease来缩内存。此处只补证据，不把F17-01重复标新。

## F18-06：正确恢复边界与未完成调用链

hepta-learning-ledger/src/historical_append_tests111–200行允许精确历史回执在expiry后读取，当前append仍拒绝；360–440行区分LedgerCommittedUnacknowledged与WitnessAcknowledged；442–561行保留历史事实，同时拒绝撤销后的dataset读取。不能把旧确认变成新资格。

segments_tests包含真实durable V1/V2 port、8200事件跨段恢复及sequential recover_with描述符释放合同。本批没有跑它；有限FD数量也不能推广为全部历史对象内存有界。

supervisor/tick在精确exit后保留观察直到lease/lifecycle清理成功，失败只重试清理。unix_process使用child.try_wait或adopted observation，最多再等待1秒输出drain；已reaped child不再收到signal。process_deadline基础API仅返回KillRequestedAtDeadline，严格API增加有限确认窗口，否则KillUnconfirmed。其HangingChild是内存fixture，不是OS或HeptaRuntime成功终止证据。

module_runtime以verified selection、当前topology baseline、canary、全部per-domain handoff及unknown_effect_count=0做staged registry原子发布。discard明确不等于停止worker。result_fence区分predecessor draining与successor route published；仍需真实product writer在commit前调用，API导出不代表消费者闭合。

restart_journal在一个bounded canonical record中保留main pending claim与独立companion window，避免互相覆盖。restart_state内存清理不能证明canonical main pending已经持久完成。未读recovery/release调用链列入下一批；目前不把这个待核点升级为确认缺陷。

## 回归、剩余覆盖与下一批

REGRESSION_PLAN_ZH.md给出窄普通功能验收，所有项目验证均未执行。遵守ROOT已读AGENTS：Rust使用just test，默认just fmt；如Cargo dependencies变动，需要repo root的just bazel-lock-update及MODULE.bazel.lock同变更。不会用静态补丁或测试源码存在替代正常回执。

NEXT_SCOPE_PLAN固定下一批50个未读路径：memory_cell_lab模型/输入/观察/报告及对应测试，neuron训练预测/head合同，learning-artifacts数值参数分片，infer-core capture消费，以及supervisor本批发现的恢复/持久化/Unix后续链。其pin只有身份准备，阅读信用零。

本批ROOT接收前正式覆盖843。若接收成立，并集893、固定仓库剩余11743文件，其中repository implementation/test为3614/1915，Hepta implementation/test为353/486。文档、配置、数据、vendor、qualification等类别不丢弃、不缩分母。

本地metadata checkpoint曾因exec-server HTTP502未执行；离线期间用正常create/fullfetch的Git86d729d097a6153afc756959ebb3dac42f7d9270保全54段/27笔记。恢复后记录正常写回，最终原50源重新逐字节核验。失败历史与截断历史都保留，不从“文件存在”推断成功。

SOURCE_REVIEW_MATRIX_ZH.md及SOURCE_READ_NOTES.json覆盖全部50件；CROSS_CHAIN_FINDINGS.json把六项结论绑定到准确原blob/行段。DELIVERY只声明本批静态交付及元数据验证，不修改其他研究包的实际运行状态。
