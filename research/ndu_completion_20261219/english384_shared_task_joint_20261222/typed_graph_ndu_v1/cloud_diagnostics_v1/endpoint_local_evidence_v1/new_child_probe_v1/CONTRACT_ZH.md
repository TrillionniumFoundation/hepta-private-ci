# 正常 Colab private CPU600 新 child：loaded-source origin 定位

## 固定范围

本包仅源码准备，未执行H、云API、plan、allocate、bind、child、编译、模型或拟合；所有actual槽为空。Root报道最新官方inventory为0（原H 1a2b9417be8-49c7-1257），CPU STANDARD eligible。它是历史观察，不预留资源；后续正常Router仍负责当前状态及所有权检查。

这是独立新task ndu-colab-loaded-origin-cpu600-282018-v1，derived provision key hc-06e549192a4c00ca4cd96a15ab2391a7ededec2d。没有旧endpoint/kernel/profile绑定字段。原其他任务endpoint和已released journal保持原状，绝不复活、接管或复用。此包沿 Root 所述 b3fc98…诊断意图，但没有冒写该旧对象的完整SHA或假称新child重现旧v3 offender。

目标是正常private CPU600 child中的现场元数据定位。仅一个195B任务自有probe.json，无模型、原媒体、科学数据或凭据。private manifest原schema与license字段完整；195B内容是新任务生成的诊断标记，声明CC0-1.0。source19790B，低于原262144B源帽。private协议单文件4MiB、总8MiB、16输入、ZIP9MiB全不改。

## 原规则与观察点

新脚本原字复制 task_cpu600_runtime.py 的 allowed(path,source,script) 函数：

- path为本script、本source目录或其子路径；
- 或规范路径以/usr/、/lib/、/lib64/开头；
- 或位于sys.base_prefix的真实规范路径内。

函数全文291B，SHA bba75df9b180f45302afdec17d1be0cd61b47d1aaee561c325f0827ca4888ec4；原runtime全文5524B/SHA dacda84005c524a5542cd5c22744592dbb6939c995986ac11d35e7c95f3824e8 随审阅包保存，不在child内导入或材料化为私有输入。没有修改provider、dispatcher、账号配置、锁或原准入门。

脚本使用原cloud bootstrap同一固定stdlib导入族（sys/hashlib/importlib.util/json/os/pathlib/resource/stat/time/traceback/warnings/zlib）。先记录进入脚本时已有模块名，再观察固定imports后的实际sys.modules。它不会导入旧task_cpu600_entry或任何科学模块；因此不能将此加载集合当作完整旧v3集合。新work/source仅是任务自有空目录，用来给同一规则提供同层级的source参数；不存在把拒绝路径添加到允许集合的行为。

观察最多512模块，以实际sys.modules顺序记录name、spec.origin、__file__、__cached__，规范化路径及allowed布尔值。保留原forbidden-package门、模块数门、filename/cache的类型/长度/绝对路径门、存在与regular-file门，并记录它们顺序上的first failure。门返回false仍为false。为了定位其他元数据，诊断可继续列出后续模块；这不是绕过门继续运行科学入口。

路径resolve与存在性检查仅涉及模块已显式给出的路径；无目录扫描。对allowed=false的目标还保留原short-circuit，不追加is_file检查。任何模块文件（允许或拒绝）的内容均不打开、不hash；不读取maps、凭据、keyring、token或配置文件。不会读取模块全局变量，只取上述固定元数据字段。

保留实际sys.flags、sys.path、prefix/base_prefix、version/executable；不把plain CPU600子进程伪称-I/-S。记录脚本入口dont_write_bytecode和后续有效值；设置True与原cloud bootstrap一致，不改provider flags。环境只读原协议两个HEPTA_PRIVATE_INPUT路径，禁止dump环境。

## 真实provider绑定

脚本要求原布局code.py / work / inputs，与资源回执的job目录一致，位于原/content/hepta_jobs。初始work只含两项保留attestation，inputs只含probe.json。它全文读取且首末核同的仅四件：

1. 本次实际code.py（≤262144B）；
2. 本次probe.json（精确195B）；
3. hepta-input-attestation.json（≤64KiB）；
4. hepta-process-resources.json（≤64KiB）。

核同本次input/resource identity五字段、code SHA、当前PID/interpreter、任务ID、原qiqian canonical account SHA、完整private manifest SHA和唯一input pin。provider的router_binding只允许task_id/intent_sha256/account_identity_sha256三个公开字段，不抄出账号认证对象。future intent不能嵌入构成自身digest的code，所以记录实际attestation并交Root与normal plan/execute原记录作外部join。

只有上述所有权和资源门都通过，才允许在本任务work创建空source目录或诊断输出；前置失败只保留provider stdout/原失败前缀，不向未验证输出目录写文件。四个自有文件首末bytes/SHA及metadata必须全同。provider在child退出后更新最终input attestation，Root仍须读回其中all_file_bytes_unchanged_after_child=true。

normal CPU600原process profile保持：
wall600s，CPU550/560s，AS16GiB，FSIZE4MiB，NOFILE64，CORE0，nice≥15、单CPU affinity；不是cgroup或账户聚合内存/CPU保证。脚本只观察实际限制并与原回执核同，不提高或替换limits。应用自身检查work20s、final30s、CPU15s；阻塞系统调用或外部终止仍以真实provider/H失败为准。

## 最小原流程与请求

先执行本包MATERIALIZE_REQUEST一次，只在ROG新目录
/home/qian-qi/.cache/ndu-colab-loaded-origin-probe-282018-v1
创建8个文件，owner-only0600/root0700，首末完整双读。无compile、候选import或cloud call。材料化H60s/256MiB、内部45/55s；原目录不存在才允许创建，失败不清理覆盖。

材料化H0/full/durable/双EOF且完整MATERIALIZATION_RESULT通过后，Root按PLAN_REQUEST走当前正常 /home/qian-qi/.local/bin/hepta-compute。参数对应缓存原parser与Router.plan：
provider colab、account qiqian、accelerator cpu、timeout600、
private-ml-cpu600-as16g-art96m-v1、
--colab-private-inputs-cpu600-v1、唯一private manifest。

caller只声明LOADED_ORIGIN_DIAGNOSTIC.json和DIAGNOSTIC_SUMMARY.json。正常plan自动加入两个保留attestation；不能自行重复声明。原v1/private-owned-encoder分支均不选择。原normal frontend/state默认不改，无手工create/bind/submit，无账号轮换或手工持锁。

plan返回真实PLANNED记录后，先核source/manifest/protocol/resource/account/task各pin，然后在其原900s lease内执行固定EXECUTE_REQUEST。所有源审和准备必须在plan之前完成，不能拿旧计划刷新lease。若已有同任务记录，只由正常API协调原身份；任何未知效果不得换key、删除journal或再分配runtime。若新inventory变动导致blocked，保留真实阻断。

附INSPECT_REQUEST和COLLECT_REQUEST只用于这一新task的原状态与输出收取，不运行第二child。collect预算8MiB足以覆盖本包四声明产物的约2.2MiB上界，但不放大provider96MiB合同。正常Router原有collect/release逻辑决定其自身owned runtime收尾；本包不发手工release其他任务。

本地控制请求帽：plan180s、execute2400s、inspect180s、collect240s；H MemoryMax1GiB/CPU100/nice15。它们控制ROG前端，不冒充云child的AS/cgroup限额。准备源码与请求已固定，作者没有派发这些入口。

## 输出、失败与接受

正常产物4件：两诊断JSON＋两provider attestation。完整诊断报告≤2MiB，summary≤64KiB，stdout仅短摘要；aggregate诊断写≤2MiB+64KiB，四个自有输入总读取≤1MiB。模块/路径元数据超帽、路径解析失败、模块集合变化或身份门失败都保留具体first_error和实际完成前缀，不通过截断伪装完整。

诊断完整执行可以H0，同时original_first_failure非空。这仅表示定位结果完整；original_module_origin_stage_would_pass仍为false，runtime_admitted始终false。即使本次未发现offender，也不代表旧v3问题关闭或完整runtime资格通过，因为未读加载文件内容、未查DSO、未加载旧科学源。

Root接受需核本次真实plan/execute/H身份、normalowned custody、两attestation、script/manifest/input pins、完整stdout/stderr和两诊断JSON实际bytes/SHA。重点读取original_first_failure、对应observed_modules完整行，以及actual flags/path。没有原始对应字段的旧v3 offender不能由新观测补猜。不得据此自动改allowed、改provider或启动science。
