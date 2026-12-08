# 跨进程 Gen3：新的来源会话追加 revision 3

状态：源码 PRETEST；本阶段没有新签名、Replay 写入、数值步骤、程序或模型执行。它补上 source-session 准备接口，尚未把普通 CONTINUE3 命令称为完成。

## 为什么还需要这条独立路径

原实际运行映像哈希耗时 58.629 秒。即使它已被前置到新 Dataset 签名前，另一个训练进程仍可能在完成这项准备时耗尽 NEXT 原 source-session 的普通签名窗口。只读恢复入口必须继续拒绝过期会话，不能为完成续训而恢复旧 token。

新入口 `prepare_readout_source_successor_v3` 要求独立新 session ID，以及原 V2 会话的独立保留 PREPARED/ORIGINAL-RETURN pins。它不走旧 revision 1 的首次后继路径。

## 原件真实性与新授权的分离

原 current-reuse 入口仍在读取正文之前使用真实当前时间验证原普通 Evaluator 签名，之后原样 admit，并从实际 SQLite 回读原返回的 revision 2。其过期拒绝语义没有变化。

新的 successor-history 入口使用相同完整原件重建，但只把原签名作为历史事实：先按原 issued 时点核验原签名原字节，随后以真正当前 writer 验原 native Dataset 的 `VerifiedRecordedDatasetFreezeV1`、全部原 Observer 当前性和撤回/更正。历史源会话的完整 Evaluator principal 与 controller 必须等于这份实际当前 native freeze 的原 Evaluator；不是字符串角色等同。还验证原 issued/prepared/expiry 对整个旧会话窗口的覆盖。不向调用方返回旧 `VerifiedLearningEvidenceV1` 或可用旧 Issued 会话，不新增通用历史 Evaluator API。

完整原会话的每项返回必须对应其原签名绑定的 operation、policy、revision 1+1、owner、consumer、workspace、purpose、原 expires、真实原 Memory revision/content/metadata。原 native 来源仍由当前 owner 回读，并与完整 gen2 Artifact、原 signed freeze、原 ACK、完整源字节逐项吻合。

## 新签名与真实 owner 事务

新的 intent 使用独立 `hepta.fresh-readout.Replay-successor-intent.v3` 域。它包括原 session ID、完整旧原件逐文件长度与 SHA、独立外部 pins、精确原返回 revision 2 的全部描述、新当前 Artifact/Memory 观察以及新窗口。旧原件原字节在新 journal 的 PREDECESSOR 文件中 create-only 保存；原目录完全不改。

新窗口只从这次实际 protected time 与显式 lifetime 计算，仍受原 namespace、Artifact、Memory authority 的截止时间以及 120 秒接口上限约束。新 expires 必须严格晚于旧 expires。新普通签名通过原封闭 Evaluator 授权器产生；准备本身没有 Replay 权限。

新签名通过后仍复用原 `append_readout_source_successor_v2` host 边界和 `append_shared_replay_successor_v1` owner SQL 事务。当前 MAX 必须恰为签名承诺的 revision 2，原每个字段必须匹配，任何历史 tombstone 均拒绝。只有真实返回 revision 3、CurrentCut/authority/归档全部成功后，才能构造新 Issued 会话并进入标准 live Replay。已有 revision 3 不会被当成新成功自动重放；原失败或未知 Pending 不会被重试。

这里只陈述原 returned predecessor；新签名前不把过期策略的描述称为当前 SharedExperienceUse。实际 SQLite 的最新版本检查发生在不可分的写事务内。后续 ModelUse 与 ModelUpdate 仍是不同的当前权限。

## 当前范围及验证

这一小阶段只接受原完整 V2 会话及同一完整 gen2 parent，用于确切的 revision 2→3。原 current-reuse 与新的 V3 intent 明确区分；尚无 V3 原件的通用冷恢复解码，不接受它伪装成 V2。后续 gen3 材料/全来源合并和普通续训入口继续单独接线。

新增实际 SQLite 机制测试 `cold_second_successor_requires_exact_revision_two_and_keeps_both_expired_originals`：实际产生 revision 2，等待其原真实截止、冷打开原库，再拒绝 stale revision 1 和篡改的 revision 2 expiry；仅精确原 revision 2 能追加 3。完整旧两行 expires 保持不变，旧使用仍拒绝，重复后继也拒绝。该测试尚未执行。
