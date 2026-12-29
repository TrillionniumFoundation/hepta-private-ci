# 固定主树 canonical 增量全文审阅：第 03 批

## 覆盖与结论

本批固定 ref `28cb55193e2fb9373c293635dd464d9910f3790b`，新增 12 个全文源码 body，307214 B。另将首批已全文阅读的 Agentd main/runtime/plasticity_runtime/lib 四件从同固定 ref 再取回，与首批归档的 bytes/SHA256 全文一致；仅核对调用关系，不重复计入新增覆盖。累计124件全文，priority137/532（含旧27），395未读；canonical139/4081，3942未读或历史未接合。目录元数据、导出和端口声明不算执行，也不算额外全文阅读。

这一批确认两个实质可复用接合：一是确有可选命令行入口恢复真实 plasticity proposal owner；二是确有冻结 exact policy payload 后经 fenced holdout、独立签署评估和持久化 sink 的 product evaluation runner。两者还不能连成“同一共同输入生成真实四模态、外部质量转全局 NDU 梯度、受限更新、下一请求采用”的已完成生产链。

## 1. Plasticity 并非只有一个导出，但仍是 proposal owner

准确的已有源码调用为：

1. `hepta-agentd/src/main.rs` 同时要求 `--plasticity-bootstrap-descriptor` 及其 digest；两者都没有时不配置该 owner。
2. `load_plasticity_process_bootstrap_v1` 从精确匹配 digest 的有界 descriptor，恢复 artifact snapshot、带独立 anchor 的 ledger/neuron journal、NDU projection journal、dataset receipt、trust/policy、parameter/topology registry。
3. `runtime.rs` 取出可选 bootstrap，compose/attach typed handle，并作为 required task 启动 `plasticity-owner`。
4. owner 对 Parameter/Topology 命令调用对应 host proposal adapter，保留独立 anchor/fence 和 journal。

这是可选生产源码组合，不应再描述成只有测试中的构造器。但这里没有实际部署/运行回执，默认未配置仍没有该器官。这个 owner 明确不授予 selection、model installation、topology application、promotion 或 release；其输出是受治理的持久化 proposal，不是 adopted neural checkpoint。

`plasticity_process_bootstrap.rs` 的 descriptor 上限为1MiB、NDU journal上限为2MiB。它明确区分 BootstrapNew / ResumeUnacknowledged / ReopenAnchored，不在恢复失败后回退到新建；检查可变 owner 文件互异及已有 inode 别名。独立恢复 witness 不能由 suspect store 自己计算。以上是源码行为，不是本批实际打开或修改了那些文件。

## 2. 调制信号的来源与“梯度”之间还有方法边界

`plasticity_owner_evidence.rs` 的 concrete dynamic resolver：

- 从 NDU journal 保留既有完整 prefix 并核当前 selected projection digest；
- 绑定最多8个、每个在[-1,1]的Q32 modulator；
- 从 anchored SparseJournal 读取真实 eligibility checkpoint，并核恢复 anchor；
- 由 immutable Policy artifact 固定每个 parameter 的 eligibility index 和 modulator broadcast 行，行L1≤1；
- 重新计算该参数 eligibility 和加权 modulator，要求 query 数值、LR、bounds 和 evidence digest 完全接合。

这比任意 opaque digest 更具体，适合防止 owner/frontier/数值被偷换。但 modulator 数值本身由 host descriptor 输入，并与 journal 选中的 projection digest 一致。这里没有从真实 decoded artifacts 的固定外部 quality 经过统一 NDU 计算导数的实现；也没有证明 eligibility×modulator 是那个目标的完整梯度。正确的身份、journal 和 trust-region 不能替代这个数学接合。

LR/bounds 在这个 resolver 中来自 query，再由上层 policy/generator约束；不是本文件独立推导出的正确学习规则。host 的7类owner证据、Generator coverage 和 generation递增核对都保留，不宜用放宽 HCSN NduCredit guard 的方式跳过缺口。

## 3. 真实终端与外部 usefulness 已有明确分工

新增三件 `native_terminal_capture{,_protocol,_wire}.rs`：

- observation 固定 operation/run/thread/turn/model/provider/output digest、tokens、physical status 和边界状态。
- prepare 从当前 Replay 源和原 WitnessAcknowledged Decision 形成 owner-local绑定。
- commit 前重新核源、run、ledger identity，并让同一已信任独立 Observer分别认证完整Outcome和Outcome-to-capture关系。
- commit 已发生而后验source改变，仍返回包含 LedgerAcknowledged 的拒绝，不把原效果或已提交记录吞掉。
- pending/censored/terminal usefulness由Observer声明；物理成功不自动转成高质量标签。
- append intent、attempt、ack和lossless wire允许HistoricalOutcome对账；丢回复不能触发模型重跑。

代码清楚区分 before/after source checks 与全局跨store原子锁。wire解码只核shape与规范化字节，不认证signature/current permission或真实观察。本批没有额外执行和没有生成新的Observer标签。

## 4. Product evaluation 的实际实现及未覆盖部分

`artifact_product_runner.rs` 将候选与baseline的真实 immutable borrowed payload、generation、runtime digest、adapter semantics digest按顺序写入冻结estimand，单载荷≤16MiB。冻结后才由既有 fenced holdout owner consume，再交trusted provider执行和释放观测。provider回报实际使用的artifact identities，runner核完全一致。

`product_runner.rs` 再核同cohort、same behavior policy、chosen action、outcome/evidence；计算candidate与baseline的temporal OPE、区间、metric gates，经独立签署qualification后交持久化sink。调用者不能直接提交最终区间替代估计器。

但仍有四个明确边界：

1. runtime/adapter digests是host声明，immutable payload hash本身不证明真的执行该模型。
2. 真实decode/inference、source grants、计算与I/O预算在provider/现有inference owner；同步adapter自己不能中断I/O。
3. exact-plan IdempotentReplay可再次调用provider，接口不承诺exactly-once inference，也不把重复读取当新独立样本。
4. 当前每个metric从同一observed-outcome估计对里选择IPS/SNIPS/DR区间。这不是四模态各自语义质量、全paid compute、preference、law校准或global-NDU梯度的自动实现。

`metric_roles.rs` 至少要求一个primary，所有primary都必须方向一致的保守提升严格超过注册margin；noninferiority允许边界相等，absolute约束必须有bound。i128先拓宽再相减。规则很明确，但局部seal不证明数据第一次被观察的时间，不应把旧已看结果称为新holdout。

## 5. Cell Split 有完整编排，生产端口仍需真实实现

`cell_split_owner.rs` 有CAS、migration、shadow、independent selection、FinalUse、fence、CNS cutover的完整7阶段状态机。有界journal、pending intent、每次 effect 前后原件核验、独立anchor、高水位对账和terminal current revalidation都存在。读取原selection token只做绑定，真正新鲜性/签署授权在实际CNS effect边界必须再次验证并消费。

该源明确写明Agentd启动没有安装production port。trait允许真实owner实现，但不能把编排源码或mock端口当作已完成模型采用。当前审阅未看到把本批plasticity proposal转成新checkpoint、经上述独立evaluation/selection，再让下一次native/model worker使用的完整已实例化链。

## 6. 时间与成本的审计边界

本批重核的plasticity typed handle随请求携带caller给定的 `now`，actor入队后将同值传给proposal验证。它不在出队时自行重新采样时钟。因此不能仅据“current owner”命名宣称queue驻留期间的wall-clock expiry也已重新验证。该范围是proposal，无效果权限；本批未执行延迟用例，未把它扩张成已证实的生产攻击或实际错误采用。若下一步要给current-time接合资格，应固定真实clock来源、单位与允许队列延迟。

同样，64槽typed queue并非整个任务实际内存/CPU/模型MAC成本的计量；各provider和真实worker预算仍须独立核。

## 7. 原件与执行口径

本包保留12新source全文、4首批source原字复用、fixed-ref目录metadata、逐路径语义ledger和源身份核验输出。所有本批source和父件SHA一致。0 candidate import，0模型/求解/native/参考/新数值，0编译/测试/H，0普通ref。

前批strict wrapper准入前排序问题和publication双错误修复原件继续独立保留，本批不偷偷改源或改变旧冻结件。旧647历史范围仍只接49项明确READ_LOG，其余未解决；本批不补写历史完成。
