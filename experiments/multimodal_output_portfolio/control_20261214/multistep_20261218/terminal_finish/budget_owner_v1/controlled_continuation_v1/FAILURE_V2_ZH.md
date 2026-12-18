# controlled_continuation 原科学源的 v2 执行失败记录

科学源仍为 `3f3d8dc54d84d20ca6395e4d7c3d6cd887e95db6`，独立 v2 执行请求固定于 `19cae8d10853597f728bbef9cb93b34ade9050e0`。2026-12-18 12:20:15.657978–12:20:35.634518 UTC，job `1a289187f51-774e-5415` 实际执行一次，原生 request digest 为 `ba8a01cadc1a90336f66f54ba7f708eec1300d6d49b36a8ff31cec2fcc5f7877`。结果为 exit4，未超时；科学 complete=false。按冻结条件，独立 audit 没有启动，不能声称12组通过。

## 失败原因与实际工作

第一步 continue_to_1 完成真实 decoder 两个分支后，run_continuation.py 的验证回调访问了不存在的 `expected[k]["metadata"]["state_sha256"]`。旧 RESULT 的 checkpoint 摘要实际只有 `file/bytes/sha256/step/state_sha256/u`；完整 metadata 位于已校验 NPZ 内。这个错误假设还出现于 FINISH 之后的旧k7状态检查，两个位置都须在后续独立源版本修正。当前冻结源和失败结果未被修改。

这次**已实际支付2 entered/2 completed batch NFE、16 sample NFE、1,097,859,072 Linear MAC**。owner 从 revision0/open 进入一次 continue 事务，在回调 KeyError 后以 revision2/failed 封闭；两次已完成调用不退款，旧状态身份不提交。物理游标已经到k1，最后张量作为 `last_physical_state` 原样保留。失败owner没有被重新打开，也没有从这个状态继续执行。

科学 wall19.043383922秒、CPU16.652056313秒、peak RSS719,601,664 bytes；外层 wall20.028970821秒。原始返回、异常栈、独立meter及owner账本见 [RESULT](results_v2/RESULT.json)、[EXECUTED_LEDGER](results_v2/EXECUTED_LEDGER.json)、[阶段记录](results_v2/STAGE_continue_1.json) 和 [END](execution_v2/END.json)。所有七个新/复用源、六个equal源及五个旧参考的前后身份相同；权重、generation RNG不变，原forward已恢复。

## 原件保全与仅只读的故障定位

12件实际文件已全部按原字节取回，包括空stderr、完整stdout、所有外层回执、失败RESULT、Linear账本、模型绑定及23,010-byte NPZ。NPZ SHA256为 `59e440766fa14acdeb0b2f1fa2940594c30f07e8fdf99fac3b30b405bd903926`；其唯一张量为float32、形状[8,1,768]，数组摘要为 `157901737b50cf33036b89bc5676a0e43ac21b93753a0fdd4809f8c68e6bea4c`。原生start/status/read亦完整保留。[取回审计](execution_v2/RETRIEVAL_AUDIT.json) 只重新读取/hash既有产物，不调用模型。

随后只读检查了原prefix的真实RESULT及12个旧cohort各k1/k7，共24个原NPZ：清单/文件SHA、文件长度、flat字段、NPZ metadata、形状、dtype、state字节、clock、spent/remaining、context/noise身份均一致。[实际schema检查](execution_v2/LEGACY_SCHEMA_INSPECTION.json) 保存每项依据。故障后保存的第一步物理数组确与旧第一cohort的k1数组一致，但这不会把原失败改成科学通过；没有得到完整continue1→continue6→FINISH路径或后续六项拒绝的实际结果。

## 后续独立源的修正边界

修正限于两处旧摘要字段读取，并在模型加载前增加纯数据契约准入，先确认冻结旧清单与24个NPZ的身份、字段和几何。独立audit中正确读取NPZ metadata的逻辑保持原样。owner、decoder gate、failure-no-refund、动作序列、费用、精度和验收容差都不改。

新的冻结修订若获准执行，必须新建路径并从原noise重新支付完整16 NFE；本次失败的2 NFE单独累计，不能恢复失败owner、把旧两次调用折抵为新成功，或丢弃失败成本。原v1 launch已正式未来fence，但其历史执行和business effects仍unknown；这一事实保留在execution_v1/launch_observation_v1，不能用此次v2记录反向断言原v1从未执行。
