# Bank thin caller V1 独立源码审阅
审阅者：/root/restart_ledger。状态：BLOCKED_SOURCE_REVISION_REQUIRED。
对象：a9515eb5582a038a4ff3372ff7cb32e758818983（664545 B，SHA256 00d9d55f8f8d5493fa64b3fc159f8b9c52be121af98a2b5e57c473d364a2e12f），handoff f312969e71c4f63e905a662690eac2afbf124805。
没有执行 AST、import、BUILD、测试、科学候选、模型、owner、H/provider 或 Git refs。原13文件未改；不是此包的实际通过报告。

## 结论
已全文读6运行源1213行、metadata builder190行、协议、全部具体RUN/输入/调用绑定；按需要完整读取原compose、Work、owner连接、表/图/compact/原件writer等冻结依赖。
除下面4组必要修订外，未发现另一个确定的首错、owner数据库收取、同Work、作用域或归档接线错误。不能在修订前启动V1。
R0由ROOT先指出；R1/R2由General先指出，本审阅已用原源独立核实；R3为本审阅的新增静态计数。
未来修订须单独绑定新全文/身份并复核，不能把本报告视为未见源码的预先接受。

## 必须修订
|编号|事实与影响|最小闭合义务|
|---|---|---|
|R0|builder.ident返回bytes/sha256/git_blob三键，METADATA_INPUT.run_identity另有lines。builder精确dict比较必拒。|输入只交相同三键或显式统一合同；更新输入/调用摘要，保留旧包。原builder此前创建目录的副作用不能被失败抹去。|
|R1|V1 bytes分支逐项Retainer.add；2478个不同index的NodeValue.policy_raw是不同原字。固定442文件及实际owner另计后，1024文件帽留不足，完整成功路径必拒。|复用本次point.numeric.bin中的完整policy子范围或有界聚合；不提高文件帽、不删原字。|
|R2|compact_pending.buffer是bytearray，valid_bytes才是有效前缀。V1不处理bytearray，且该label未触发pending_value/pending_original/pending_encoded拒绝，可静默遗漏失败原前缀。|保留真实有效前缀和expected_bytes/current/raw/valid_bytes；不保存零填充尾部为有效输出，不重算。|
|R3|同generic表示至少522799次project访问超过500000；另query_encoding_prefix有45812个66B bytes，即使全部去重，每次add仍追加alias，超过8192。|按实际已有numeric/query/topology原件提供逐字段核过的整组范围表示，重推投影/alias界；失败无完整原件时保留实际typed/byte前缀。|

R3的完整逐项计数、alias反证和原件字段映射已冻结为4302027296f355380e89b93a983bc47d676612da（5709 B，SHA256 89d3261a204d528ae537ca182fd5ec5a1bc5e9938112b8c7577709dd5e40a5d3）。
522799只是假定原科学正常完成后，对V1表示的必要访问计数，绝非执行或性能测量；前八项507520已足以反证。

## 已核的窄接线
1. 只有bank_once在attempts=1后一次调用原compose_bank_arithmetic；返回标志和source provisional对象关系分开核，没有由空trace推断零副作用。
2. AUTH精确绑定RUN SHA、request、两generation、scope和全路线一次；metadata不创建AUTH/owner/actual。UNKNOWN不自动重试的上层约束仍须Runtime兑现。
3. 同一原Work在owner.create前构造，100M/300s，原compose/producer/table/path/renderer均传同一对象。包装和留存不调用check/take、重置或退款；其真实墙钟/CPU另报，不冒充零成本。
4. scope固定离线成功图、slot0/progress零/非TAIL；fee_clock原字及摘要均核。Bank源明确实际acquisition前缀不在该NDU目标内，完整物理联合律/货币费/live gap为null。
5. 原JointOwner及DurableOwner沿BudgetOwner._connect；每次连接mode=rw，事务完成后关闭。新包装不额外close/restore/ack，也不强制checkpoint或迁移数据库。
6. 只有原subreaper确认kernel ECHILD后，外层才读log、mutable owner和构造归档。actual树中的实际owner.sqlite及当时存在的WAL/SHM/其他sidecar全部inventory；不只选主DB。
7. 这保证所声明的已静止进程树原件收取；不证明对同UID恶意并发写者的原子快照。不存在的历史sidecar不称已归档；实际文件大小以末次inventory为准。
8. 新read/write/close路径用FirstError保住已捕获primary及tb；后继close、clock、格式化留secondary。Work.snapshot失败不替代原compose异常。
9. bootstrap及前置准入可在完整CALL_OBSERVATION前失败，真实stderr/退出和实际prefix仍是权威；不能把该情形写成完整成功。旧owner内部异常语义沿旧源，本审阅不宣称重写过它。
10. Export.results持有替换字典；seen同时kept保活，避免临时dict id复用。实际payload原bytes优先复用，缺原序列化时最多16次原codec，明确标为新留存编码并另计时间。
11. 不泛化pickle live model/owner；受控字段与opaque omitted明确区分。R2/R3修订前，当前“完整所需原件”门仍不成立。
12. Retainer先保留文件/字节占用、create-only写、完整后标记；失败partial文件不删除。哈希命中再核原字相等，不以哈希代替相等。
13. source/input/environment前后pin核对与原source set约束存在；动态库身份只覆盖列出的14件，并未声称全环境闭包。
14. archive包含428原源、6transport、8原输入及全部actual；host receipt在ZIP后产生，保持显式外部收据，不制造自包含递归。
15. 所有原件逐字size/SHA及ZIP每成员CRC/size/SHA/EOF读回；1024成员包含manifest，128MiB展开包含manifest，单件64MiB、路径512 UTF8 B，ZIP另128MiB。
16. 子进程日志512KiB是ECHILD后的接受门，真实FSIZE仍64MiB。外层FSIZE128MiB、AS与cgroup2GiB不同；空闲1GiB不等于磁盘硬配额。
17. 外层carrier在末次stdout flush后再查同一END。已写pre-final-clock receipt不能覆盖非零退出；archive/Library差距不授权第二次科学。
18. 所有失败能力均受墙钟/存储/OS故障限制；hard cap和失败保留尝试不保证每种失败都能写完。原件不完整时必须保持失败或TRANSFER_GAP。
19. 协议称metadata AST七件：当前builder循环实为六transport；七件AST是已留存的先前local receipt。建议修文区分两者，不新增AST调用。本审阅自己的AST仍0。

## 身份检查范围
13件均独立fetch blob逐字等于packet.text，UTF8字节、SHA256、行数全匹配。
父425完整packet已读取；425个embedded text的bytes/SHA/lines均匹配，且每个path/git/bytes/SHA均等于RUN source_files。
425个正文未重新逐个fetch Git，也未重审所有科学语义；继承既有ROOT源接受。
RUN源428件6374780B；transport6件57016B；private8件1446115B；固定442件7877911B与手稿一致。
metadata invocation.stdin逐字等于原METADATA_INPUT、builder参数全文等于原builder、输入SHA参数匹配；嵌入RUN相同。R0因此是确切值错误，不是丢字节或猜测。

## 后续范围
保留V1/本finding；Runtime修新transport表示和输入后，复核精确delta/有限容量。本文不要求新增科学案例、第二exporter、替代owner或新runner。
首个真实compose是否返回、真实输出/DB/WAL/Work计量及同次ZIP/Library身份均须由之后唯一实际原件决定。
