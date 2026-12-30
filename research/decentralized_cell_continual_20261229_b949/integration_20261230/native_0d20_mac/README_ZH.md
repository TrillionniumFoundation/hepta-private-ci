# 0d20 剩余原生验证通过

固定源码 `0d20b798efef7537781ee0dc15c8a0557014375a`，tree `90bfd74c52f909db70acfff7bdfda4d7e3c69be9`。相对48a30仅修复三份fixture：两处临时Fleet根canonicalize、复用原writer接口、按现有TrainBound类型装箱dataset。生产逻辑与依赖未改。原始对象恢复见SOURCE.json；同一Mac共享target，Rust1.96.0，构建并发2。

| 源码与范围 | 实际结果 |
| --- | --- |
| 48a30：Neuron全crate | 418/418，7 binaries，0 skipped |
| 48a30：四个CellHead集成 | 12/12 |
| 0d20：terminal_cell_owner + decision_replay_binding | 9/9，1个既有ignored性能profile未运行 |
| 0d20：既定Agentd lib筛选 | 26/26，261项不在本次筛选范围 |

UNCHANGED_48A30_RESULTS.json以完整Git tree/blob核对Neuron源码、四个CellHead测试、manifest及lockfile未变，列出全部3个修改路径。不为次数重复跑未变测试，也不把48a30结果改写成0d20整套执行。e992两次编译失败、48a30的运行/编译失败均保留。

26项lib为native_capture 10、source_expiry 2、pen 10、publication_admission 3、原始Native LearningSink→训练→发布→当前消费1。真实覆盖writer等待期间源许可到期、撤回后旧ACK仍可读取但新消费拒绝、CURRENT或数值使用期间到期关闭缓存、dataset撤回与无关撤回的区分、多artifact前驱不能被兼容格式静默截断。

9项integration包括clean_agent_recall_replay_training_load_and_source_withdrawal和decision_replay_binding::training::bound_training_binds_full_relation_and_retains_ack_after_relation_expiry。完整relation、Decision来源、身份/签名/时窗、重复/缺失/额外/他dataset关系由已有verifier和owner实际执行。

Mac作业1a2c83ccc87-49c7-26246退出0且输出完整durable。两命令分别39.653464083秒和48.441481333999995秒；nextest分别1.841秒和23.137秒。完整argv、UTC起止、源SHA和退出码在阶段JSON，原始日志分别45,233和48,957bytes，摘要见EVIDENCE_MANIFEST.json。

这些是有限能力回归，使用明确synthetic授权/owner fixture；不证明真实用户许可、普通CLI/MCP自动训练、独立任务收益、durable V2正文恢复、跨用户扩展性或foundation model已经闭合。V2正文是下一独立工作。本目录不声明全Agentd通过。最终scoped fix/fmt在语义测试之后另记，不回填为本次测试源码。
