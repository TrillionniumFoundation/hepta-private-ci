# Terminal attempt V3：明确恢复与有界逻辑段

状态：**源码候选，未 AST/编译/测试/运行；现有 aeea 或 3c00 工程门不覆盖本候选。**
精确基线 3c00c8d63d0bfe1f110ba32570d3d20d2eac9628，tree dd2d59ba4b542fcb2d536c7ef23d179725ddcbc5。
设计来源 ac256d986569218117a556a1d2c95e766c1e5126；下述实际源码/验收边界优先于设计中的预计行数。

## 1. 实际闭合范围

在原 Agentd 的两个独占文件、同一串行 owner、真实 config 与原五训练 envelope 上接 V3。
新逻辑段保留原全链/旧 ID，不改 FileAnchorWitnessStore、学习权限、签名、Evaluator/source/currentness、fit、Memory grant 或 publish。
默认 fresh Unix config 创建 HPTATJ03；既有目录名 terminal-attempt-facts-v1 保留，真实 header 决定版本。
RecoverVersionedV3 读取 V1/V2/V3；只有 V3 可经显式当前 checkpoint 请求恢复写入。V1/V2 仍永久只读。
显式附加的 RecoverReadOnly 不被 config 覆盖，包括 V3；非 Unix 旧初始化仍跳过自动 attachment，明确 durable attachment 不支持。

## 2. 格式、上限与未知状态

每段16个 ID、段0..15：最多256 ID、512 start/final与15 boundary，共527条 witness；全局 sequence 不重置。
单 JSON frame≤1,048,576 B；实际占用另加 u32长度4 B和anchor32 B；journal总≤16,777,216 B。
Start 预留两个完整最大frame和两个witness槽。Boundary 预留本条实际完整frame、下一个start/final的两个最大frame、合计三个witness槽。
真实字节可先用尽；无删除、压缩、清空、覆盖旧ID或自动换文件。此为有界多段，不是无限在线训练。
V1/V2头、scope、8/16容量、原八个存储测试不变；本候选不迁移旧历史部署。
pending、未见证final/boundary、部分尾帧或见证不确定一律不可resume/roll到新历史；原查询仍区别 final_witnessed、final_unacknowledged、started_outcome_unknown、history_unknown。
完整已结算final只表示原结果事实保存；其中未知成本/null、无实际内存数据、训练错误都不补0，不产生退款或全局预算额度。

## 3. 真正请求与失败保全

ReadTerminalAttemptStoreV3 返回当前scope/version/head/sequence/计数及只读状态；checkpoint不是签名或授权，字段不提供任意公开构造入口。
ResumeTerminalAttemptsV3 精确比较 checkpoint、要求无pending及完整见证链，重读并逐帧重哈希保留journal，再核 owned witness.current；成功仅开放当前会话新ID入口。
锁的可信host协作边界不变；witness.current是已打开并独占的原owner状态，不冒称独立外部存储复核或抵抗宿主任意写入。
重读错误使完整性和写状态held；错误expected保持实际历史不改。重启后V3仍held，永不内部调用训练。
RollTerminalAttemptSegmentV3 仅当前完整满段且当前可写时追加boundary：journal写/sync_data→witness CAS→返回。
精确已见证旧boundary可再次返回 already_rolled 历史事实，既不追加也不恢复写许可；恢复会话要另发Resume。
管理动作沿原前置与最终 automation admission/cancel 检查；最终失败后将V3置held，同时保存原错误和当前历史。已见证boundary不倒写为未发生。
原run顺序为 execute→最终admission→management最终处理→原训练settlement→send；没有以execute早期成功替代最终检查。
管理reply丢失不重跑fit；读旧ID只返回原事实，不重建活candidate。全五训练入口的原durable start/final和拒绝裸训练逻辑保持。

## 4. 有意义的待执行回归

新增七个Unix实际文件测试：显式分段/旧ID；V1/V2及强制readonly不升级；三种unknown窗口；原字损坏/stale head；未见证boundary；16段527条总界；字节预留先耗尽。
再新增一个原签名native全链叶：原14次真实attempt后两个真实observed fit填满16，显式roll后第17次；强制readonly原回归照跑。
同一真实owner再以versioned模式打开：验证最终admission错误转held、旧boundary查询不开放写；显式Resume后第18个新ID真实fit且final入原日志。
这一个叶扩展原fixture，不称18份新实验、18个新增测试或自然训练；仅新增四次实际observed fit，原预算4结构units逐次复用。
七个存储测试中observations显式标storage-only，绝不包装为模型训练。字节上限测试实际写有界近1MiB数据。
保留既有所有旧fixture/断言与14个上一门必要叶；新门还须要求本8叶唯一PASS和整个原crate命令成功。
ROOT唯一执行并据实际结果处理；本次没有候选 AST/import、模型、RNG、H或ref操作。

## 5. 交付与未完成项

12 Rust源137,155 B，纯文本增量+512/-30；新非测试模块155+37=192行，新增测试132+103=235行。
8前像已由固定3c00正常读取，4新路径真实404；36处正反替换精确恢复，12件Git原字回读相等。
旧源码/实际结果不改；非机械源码+本合同低于800行增量，实际运行与格式修复仍待新source门。
旧V1/V2跨文件迁移、无限归档/任意旧ID查询、完整训练成本、全局资源结算和长期神经/NDU收益均未由本候选解决。
