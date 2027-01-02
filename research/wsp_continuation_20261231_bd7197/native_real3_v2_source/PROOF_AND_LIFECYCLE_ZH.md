# 三个固定字段：真实379行与隔离原生owner

## 1. 输入与实验范围

这是独立的新有限资格实验。三个候选是已完成 batch-commit 的 DIRECT、BP，以及有限 F32 修复的 SELECTED，各384字节（2×48个F32字）。身份在 INPUT_BINDINGS.json 预先封存，不能按本次结果替换、排序或选优。

另两个私有输入是原 Stage A ZIP 与已完整保全的旧587 ZIP，共五个文件。前者提供同一份 current、original parent、48个RMS、354个保护行的 features/sign/required/role；后者只提供已关闭参数SDK store的完整快照及既存page/transition资格收据。新guard不能复用过期的旧21 context来adopt。

既存F32字不重新舍入。没有RNE、optimizer、C.score、模型forward、训练、RNG、heldout或新标签。继承的Stage A adapter会解析原TRAIN JSON，其中有旧标签；这些标签不参与guard、候选选择或owner接纳，不能标成未读TRAIN标签。

## 2. 精确判据与机器语义

原packet_original379.py、reference_original379.py及实际585692字节Core逐字不改。F32字解码为整数乘2^-149，F64字解码为整数乘2^-1074；乘积在共同2^-1223格上表示。原gamma=99/(2^53-99)、TINY=196/2^1074完整保留，不在宿主浮点中近似。

binder逐一核379行原形式：12非负、1原parent加权L1预算、354保护、12F32有限字范围。原row_id、TRAIN index、role、sign、required及48输入字均精确相等。独立参考每字段17750 checkpoint，三字段53250。

候选old48须与current逐bit相同；original parent的old48可以不同，其差异继续计入old_cost及原预算4。原generic page owner的active parent是current，与guard成本的original parent明确分开。

status0表示有界算术完整完成；math_pass另报。参考与VM/native的全231296字节结果比较。若固定字段math_pass=false，保留该事实并按固定拒绝策略恢复；工程成功不升级成可行或质量改善。

结论只覆盖实际输入字的精确含义和原保护合同，不是完整NumPy/Torch/BLAS/GPU/金融ACT后端逐次舍入验证，不证明全模型、全参数域或未来收益。新增C.score为0。

## 3. 新鲜正式资格与完整快照

正常Session/HIAAgentService使用固定329f闭包、原GNU路径、原artifact kind=path。profiles和manifest selector均不放宽。一个新隔离guard store、新context、三个packet；同一Core artifact作baseline/candidate，2compile、6VM、6native。

两次原VM返回和两次原native返回先保存；原官方_value_observation投影、candidate value/trap/resources相等、native完整prepared expected均保留。12个原native backing和8份原child stdout/stderr保全；不冒称VM原始内存已保存。

hia_adopt必须经正式service.call/Session.arguments，保持max_total_wall_ms=240000门。无私有_hia_adopt绕过。只adopt一个新私有guard slot，generation/epoch=1/1后acquire新lease；生产code adoption仍0。

旧587 ZIP完整SHA固定；其中parameter子树97文件、2182229字节，逐成员CRC/SHA克隆到新phase。原archive held FD与叶前后相同。克隆SQLite以只读连接先核原十表和六条inactive lease，再构造任一SDK service；原文件不改。

第二个正常HIAAgentService与guard service的安装/profile身份相同，artifact root相同。只从旧page/transition slot acquire两条新lease。既存资格收据、artifact、context和原每调用wall/memory上限重验。retained lease的未来调用不被伪装为旧context的新adopt，不改正式API规则。

原native_owner_integration、paged_owner、owner_metadata_v2、leased_backend、f32_page、word_patch六件原字复用。采用原通用NativeControlledPagedF32Owner和三个新数据库，不把3072词Scorer3A专用包装套到96词字段。每个以current初始化，flat_f32_words、shape=[2,48]、inference_equivalence_attested=false。

新增固定计划及只能发VerifiedRejection的issuer，绑定完整candidate/current/source freeze/tensor plan。固定拒绝理由是工程资格必须恢复，不虚构质量失败或改善。acceptance()明确拒绝，原生正向acceptance调用为0。

## 4. 每字段调用序列

原owner.stage先调用page，再调用transition。完整stage后active仍current，epoch1/generation0。从原owner candidate artifact读取384字节并与固定字段全字比较；以这些实际native字节替换guard packet候选段，要求整个packet与前置资格相同，然后正式invoke_lease一次guard。

finally对已完整确认且native quiescent的stage执行原owner.decide。固定VerifiedRejection使原transition及inverse page恢复；完整恢复字节等于current，不用宿主覆盖伪装rollback。原observe_control再调用transition终态观察。最终active SHA相同，epoch2/gen0，reservation和candidate清空。

每字段guard1+page2+transition3=6native，三字段18，加资格6共24。15parameter primitive全部走原LeasedBackend.invoke→正式service.invoke_lease，无scalar_batch、替代native入口或target replay。

## 5. 异常、原返回与预算

stage若已提交完整原回复，但后续观察或保存异常，只允许公开evidence_binding及inspect/read核该durable reply、head、plan和字节，确认后才原inverse。未知reservation/未确认runner终止不能推断已回滚；保存RECOVERY_REQUIRED，不盲重派，不强release，不改旧SQL，不host写回current。

inverse之后若postcommit或保全失败仍记失败，不能补造成功。该协议保证成功条件有证据，不保证硬截止、机器失联之后一定恢复。隔离快照没有生产影响；unknown克隆留给Root独立恢复决策。

lease observer不调用runner。它绑定原CodeType/module/namespace及直接invoke_lease caller，在原stable_read返回处观察backing。原runner确认child/group终止后才读取；观察器保存held FD/叶身份、完整返回与streams，不重跑target重建输出。

SDK随后会取出captured_buffers/data。观察器此前以明确bytes-base64标记序列化原对象，不改传给SDK的对象。18次lease返回、36streams、18backing，加资格4返回/8streams/12backing，共22返回、44streams、30backing。参数页最多48编辑，输入≤1600字节、输出384；guard每次148864+231296字节。成功要求实际完整计数，不用planned、entry或缺记录替代completed。

stage/guard/restore/postcommit剩余时间门为90/40/35/15秒。科学240秒成功、244清理、Root H245；worker CPU200/241，cgroup1CPU/1GiB/nice≥15，虚拟AS4GiB单列。metadata45秒、CPU30/31、AS256MiB，只字节/AST，无SDK/SQLite/字段构造。源运输预算单列，不扩大科学预算。

继承WNOWAIT持leader→killpg→wait及Popen/登记signal mask。原8MiB单文件、64MiB/4096证据、8MiB journal、64KiB日志门不变。所有保全/fsync计入原成功期限。源资格并不保证未来实际在期限内完成。

## 6. 完成后不变量和许可

parameter clone全部原十表行按PK保存，旧artifact字节不变。允许两条新inactive lease、至多一条新artifact-root profile和调用artifact；不许旧slot/version/context/execution_budget/requests/costs改变。这里只比较列/顺序/PK和逻辑行，不声称完整DDL、sqlite_sequence或SQL文件字节不变。

新guard store只含本研究slot的一次正常adopt，完成后无in-flight lease。三个原parameter owner只在新数据库中stage/reject/restore，active SHA由原readback验证。旧587、原研究数据及生产store不修改。

成功同时需要数学结果、原返回、三owner restored、三lease释放、两个store及owner数据库关闭、源/输入/runtime key后验一致和真实外层exit0。数学可行性另报，backend质量和生产adoption不获授权。

SOURCE_ORIGINS记录原固定21来源；旧已完成21结果不改写，新实验不算它的重跑。本包阶段只有字节、AST和源码推导；未导入任务模块、未调用binder/reference/SDK/VM/native/模型/solver。Root仍须实际metadata、独立review和显式once admission。所有模板默认scientific_execution_admitted=false。

## 7. R2：释放的单次调用与未知状态

R1 已完成的仅是 49 件源的 byte-stage（Root 报告 job 1a2d68e46ed-2493-1f3c exit0，receipt 1148 B / ef60288bab0f13fdcd67834a28d150a0eaf40f06a0e1cc00df8416364b0e68d4）；metadata、input-stage 与科学均未运行。该历史原样保留。R2 使用新的 source/root/keys，不能覆盖 R1。此处记录是 Root 消息提供的身份，不冒称作者独立读取该远端 receipt。

原 SDK release_slot 在事务内调用 _lease，要求 active=1；成功后置 active=0。没有允许不确定首次调用后再次 release 的幂等合同。R1 的 run_transactions.finally 与 worker.finally 都能调用 release_if_safe，因此首次释放异常或返回畸形对象时存在第二次调用窗口。

R2 在屏蔽既有 ALRM/TERM/XCPU 的临界段内，先设置 release_attempted，再写入并 fsync 原 LEASE_RELEASE_INTENT，随后标记 release_api_entered、增加原 release_attempts，才进入正式 release_slot。成功且精确 dict 返回 released is True 时，状态为 RELEASED；异常、非 dict、released 非 True 均为 UNKNOWN 并设置 release_blocked。仅 intent 写入失败时 API 尚未进入，仍保守禁止重复该 attempt，并明确 release_api_entered=False。

下一层 finally 遇到已有未确认 attempt、release_blocked 或原 native/owner unknown 时，只尝试一次 create-only RECOVERY_REQUIRED；不再调用任何 release_slot。记录本身写失败也不覆盖或重试。已有确认 RELEASED 的记录始终跳过。不确定释放会阻断剩余 lease 的自动清理，保留完整状态供独立恢复，不能把“未重试”写成“已经释放”。

原正式 native inverse、负策略、三原始字段、原数学、正式 SDK、源/输入字节门及全部资源预算均不变。正常完成仍恰好三次 acquire 与三次 release；新增控制字段不构成新 target 调用。硬截止仍可能使最后恢复记录缺失，原 durable intent、完整失败前缀与真实外层终态必须保全。
