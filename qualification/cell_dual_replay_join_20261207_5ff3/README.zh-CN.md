# 两个原始 Replay purpose 的受检组合

新增 bounded pair consumer，把两个实际 Memory 数据库的原许可同时带入一个同步回调；旧 purpose 不改写，新 purpose 必须已有独立真实 grant。同 agent 的不同数据库也可组合，重复路径、相同 inode、symlink 文件和多链接文件被拒绝。

SQLite 写锁按实际 (agent ID, canonical DB path) 排序，回调 entry 按调用者输入顺序返回。共享预算限定最多 16 grants、16 MiB 内容、30 秒 Memory 消费时间；不得 await、重入任一 writer 或让 live entry 逃逸。底层仍调用原 read_evidence / actual policy 与 citation 检查。

当前 HostCurrentCut 适配器要求 consumer.agent_id 等于每个 owner.agent_id，且 workspace 匹配；因此已验证的是同一 authenticated agent/workspace 的两个数据库与不同 purpose，不是两个独立用户的授权组合。

CurrentCut 适配器先以相同顺序锁住两个真实 HostCurrentCutMemoryV1，再绑定各自完整 rows、target、grants 和独立 external frontier / registry / clock 校验。Current mutex 获取有单独的 bounded wait；之后原 Replay budget 覆盖两个 SQLite admission 和 callback，不能把两段当成一个总时限。新增 outcome 独立保留 Memory 后置结果及两边 Current 后置结果，不把已进入的工作伪装为未执行。

## 原生验证

`just test --locked --offline -p codex-hepta-memory --lib -E 'test(paired_replay)' --test-threads 1 --retries 0`：5/5 通过，1.100 秒；Nextest 6bd56f36-36f4-4e51-8980-8fcceab2454b。覆盖反序并发、两个实际写者同时被排除、相同 DB/错误 purpose/consumer、合计内容预算、后一个 owner 撤回时释放锁、callback 超时后保留 outcome。

首次编译失败为新测试 glob 引入 assert_eq 歧义；显式导入已有 pretty_assertions，未增依赖。第二次 5 个测试均在旧 fixture 创建时被原 CognitiveStore 的 canonical-root 策略拒绝，尚未进入 pair；第三次仅将该次进程 TMPDIR 指到本任务的 canonical 私有目录，未放松 owner 策略，全部通过。原失败回执与 SHA 保留。

上层 CurrentCut pair 的真实覆盖位于叠加的 cell_authorized_continuation 集成回归：两种真实 purpose、真实新 ModelUpdate、正式 gen3 发布、反序 Current mutex、实际第二 registry revoke 后保留 [Ok, SourceUseDenied]。这个源头组合不授予 ModelUpdate、Artifact publication、FinalUse、采用或结算权。

`just fix --locked --offline -p codex-hepta-memory -p codex-hepta-agentd`、`just fmt` 返回 0；两个无关旧文件的 clippy 修改已恢复。按 AGENTS 要求格式化后未重跑测试。该阶段先放组合 API 和 Memory 针对回归，后续独立阶段放完整 gen2→gen3 集成回归，减少单个 review 范围。
