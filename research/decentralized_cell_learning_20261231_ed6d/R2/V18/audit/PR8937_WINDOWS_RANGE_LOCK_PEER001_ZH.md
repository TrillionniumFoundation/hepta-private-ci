# PR8937 Windows Os33 四文件候选：独立静态审阅

## 结论与资格边界

未发现必须先修的静态阻断。候选解决的是测试夹具在 owner 持有独占文件锁时，通过第二个路径句柄读取其数据所导致的 Os33；四条修改路径均为测试/测试支持代码，没有改生产文件锁、ACL/owner、签名、恢复或范围检查。

这不是 Windows 测试通过回执。本审阅没有编译、运行测试、运行 formatter、修改项目树或移动 Git ref。完整候选仍需最终格式与真实项目/Windows CI。

必须精确表述生命周期变化：本片**确实引入夹具中的两段 owner 生命周期之间的释放窗口**，用于读取完整文件，再经原生产恢复接口重开；它不是连续持锁的证明，也不是生产中可安全开放窗口的授权。最终文件字节检查从 live owner 存在时移到 cancel→join→drop 后，仍检查完整字节净不变，但不再表示 live 原子快照。这两点是修复的明确语义范围，不能写成“时点完全未变”。

## 原件与独立身份核对

固定基线：b38ef5db4647304d0163ad4d409d0e9b76a8cbdf。

- 完整候选 HANDOFF：abc7d00646ab724b2bd790d4c93dafc0b4191d24，119681B，SHA256 ded3ec260137c7c2a9abc3c4735c4590832bbabbe34a4b5f3ceacab632c31ad3。
- 完整补丁：4e4cead98dc964dc8c7b344a823f214616d7ec29，8736B，SHA256 04b91bdfa15e8d63ffb61e76acd67054e7241b3b0c68d4fba8f5c5103bb27bde。
- 已独立从固定 b38 的四个仓内路径读回全部前像，与包内前像字节和 Git blob 相同。
- 11 个 unified-diff hunk 逐行严格重放，四个后像全部逐字相等，长度/SHA256/Git blob 全匹配。这个检查仅操作内存文本，不应用到工作树。
- 四个候选后像全文已读；全部删除/替换的前像区域和完整补丁已读。原10个测试方法名称完全保留，支持文件本身没有测试方法。另全文读原 authored 五方法，其源未改。
- 已取回并核验12份必要依赖的完整字节；语义阅读范围详列 READSET.json，并不把只取回的其余段落称为全文审阅。

| 修改文件 | 固定前像 Git blob | 候选后像 Git blob |
|---|---|---|
| plasticity_cell_descriptor_tests.rs | 96eec05fd0e10e698e71542c5f72dad710aa5a33 | 976bf625fab05c6f32412860a632b7aa7008192b |
| plasticity_shared_parameter_tests.rs | f5bbc69368aa7a3ea9c1d18440563278bcc9b3b8 | 41458f658ac03743abbd86a6df7a281d64cd0d9d |
| plasticity_shared_parameter_history_tests.rs | eb5a5fd9afbf09ebe564b55e480f646b7cd77eef | 35893ff146d87cd1cf41cb427de43722d00562da |
| hcsn_authored_stopping_test_support.rs | 611d440252068b3b72506169f8be70c1b490497e | 913bf6cd85d017c2037e43a3282f1455f5341419 |

这四条路径都在 codex-rs/hepta-agentd/src/ 下。作者提供的74份HIA current inventory交集为0；本审阅没有重新执行该清单遍历，不把这条作者结果当成新的独立运行结论。

## 逐处语义检查

### 1. Cell descriptor 的两个读取点

新增 drop(recovered) 放在旧 action、query 和实际 owner 再读取结果全部相等之后。recover 返回的 RecoveredCellSourceV1 持有 Arc<Mutex<CellOwnerJournalV1<...>>>；测试没有把这份 owner 克隆到别处。相关 mutex 临时 guard 在该断言语句结束时已退出。drop 后再对 journal/witness 两个完整文件作原字节比较。

第二个方法同样先保留参数信号、owner/head、被替换 eligibility 的拒绝和路径数断言，再 drop(resolver)，随后完整比较。open_cell_history 把恢复的 owner 转入 resolver；这次修改没有让原资格判断绕过恢复、当前 witness 或 action 绑定。

其余 wrong-agent/objective/subject/NDU、wrong-definition/witness/action、未知kernel/外来checkpoint/空文件和Unix hardlink负控没有变动。没有把错误变为成功或 skip。

### 2. 未 ACK 的 parameter fixture

原 bootstrap 写入初始 registry/header 与 anchor fence；候选关闭 writer 和 anchor 后保存两份完整字节，再调用原 resume_agentd_plasticity_writer_v1。

我核对了三层实际入口：

1. plasticity_host.rs 742–762：要求非零 fence 且 anchor 尚为空；直接使用原 fence，没有 issue_next_fence。
2. AnchoredPlasticityWriterV1::resume_unacknowledged_bootstrap：使用原恢复策略，不转成无 anchor 的一般 reopen。
3. DurableProposalRegistry 的 ResumeUnacknowledgedBootstrap：核同一 scope/fence/maximum_records 的完整 header；若已存在完整 proposal frame 则拒绝。不是抹掉已写历史来“修复”测试。

前后均为同一 shared-parameter-scope、同一32记录上限、同一文件路径。此夹具进入运行的 writer 因而来自合法的未确认恢复，不是新 fence 或另一个权限来源。

Writable/ReadOnly 两种分支仍检查真实追加结果、witness poisoned 的原 typed error、artifact owner 错误，以及原 ledger snapshot 相等。Closed queue 与 bounds 的断言保留。最后 cancellation.cancel、task.await 的 join/Result 均 expect 成功，然后 drop(fixture)，才读取 registry/anchor。SharedTerminalRuntimeOwnerV1 独占持有 parameter_plasticity，run 消费 self；Fixture::start 用 take() 转移 owner，state 只持生产者 handle，不复制 writer。静态生命周期没有留下该测试可见的 writer clone。

原 before 快照现在早于 fixture 构造和 Closed 调用，最终比较覆盖更长净区间；不能把它仍描述成恰在同一个 live 时点的快照。

### 3. 已 ACK 的历史 fixture

seeded_history 仍先完成原签名 NoAdmissibleUpdate，并明确断言 disposition。关闭原 writer/anchor 后保存完整字节，再走 reopen_agentd_plasticity_writer_v1：

- anchor 必须存在；
- fence 必须非零且沿用原值；
- registry 用 Require(anchor) 恢复，检查 anchor sequence 对应的实际 frame digest；
- 完整错误历史拒绝，只有原恢复规则允许的不完整尾才可能截断。

这里 seed 的正常文件没有人为 crash tail；即使恢复代码意外改写文件，最后与恢复前的完整快照比较仍会失败。

历史查询继续比较原 proposal、original_append、checked_current_anchor，并检查 !authority.grants_any()，不存在的 proposal 返回 None。wrong-scope 与 same-scope/wrong-fence 两个负控仍经原 HistoricalParameter 入口要求 AnchorScopeMismatch。configure_anchor 只在合法 acknowledged reopen 后施加原负控替换，没有拿替换 anchor 来放行重开。

NoAdmissibleUpdate 或历史读回没有被提升为参数采用/当前授权。

### 4. writer/owner.lock 空文件检查

这是精确单路径特判，不是目录排除：

- 路径条目仍写入返回的 BTreeMap；
- symlink_metadata 要求普通文件、非symlink；
- length 必须严格等于0；
- 条件不符即 assert 失败；其余所有文件仍完整 fs::read。

原 LearningArtifactOwnerHost 在 writer/owner.lock 上仅创建/持有 writer fence，没有写入 payload；原 Drop 才释放锁。故对这个已知无 payload 的文件，长度0蕴含它的完整逻辑字节序列为空，无需再发一个受 Windows range lock 阻止的数据读取。删除该条目会导致前后文件图不等；换成非空或symlink会失败。

这个检查不建立 inode/文件身份连续性，也不证明无对抗并发替换；原 fs::read 字节比较同样没有提供这种证明。若未来锁文件需要持久内容，len==0 会明确失败，必须另审新格式，不能继续把它当空文件。此片不改生产锁的持有时长、try_lock/Busy语义或解锁实现。

原 authored tests 的 missing ACK、wrong ledger、invalid CURRENT、changed after ACK、expired Generator 不得当前提交，以及原历史精确重读与完整 learning 文件图比较均保留。owner.lock 不被从证据图删掉。

## 失败来源与未覆盖范围

HANDOFF 中 ORIGINAL_OS33_CONTEXTS.json 记录六个实际相关方法，另有重复日志展示。其原 job 为164502198472；作者绑定完整日志7248993B、SHA256 9a212c18f5e4120ee7b1f770fcf5f8fda43be5a57a5c85ae73a4e3a1c9661c7c、Git d5621a44636c24612a5b9b283a4de068897ff202。

本审阅全文读的是包内原错误上下文，没有重新下载或声称全文读完该7.2MB日志；六个方法的 panic 都落在夹具 fs::read。这里不是此前 Memory SQLite owner/DACL 拒绝的另一组失败，也不把两者统计混合。

新候选目前编译0、测试0、Windows执行0、格式化0、生产应用0。没有借基线任何旧通过数。静态判断允许进入正常格式/CI；运行是否确实释放所有OS句柄、恢复能否在实际Windows实现上完成、最终测试是否通过，都仍以新的实际门为准。

独立审阅者：/root/chain_audit。仅原件读取、哈希/文本重放与语义审阅；不触碰最终HIA生成器、远端工作树或任何ref。
