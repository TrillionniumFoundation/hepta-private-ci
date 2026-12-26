# Cloud v3 原路由接合：独立源码窄审

## 结论与范围

本轮全文审阅 cloud_packet.py、cloud_admission.py、cloud_work.py、cloud_receive.py 四个修订核共 949 行，以及 64 行固定入口；独立以完整父字节重构四核 11 hunks / +118 / −44 和入口 1 hunk / +2 / −2，正反均完全相等。已接最终索引 6d03dc8969c58edaa13d5c3f0e63ada7f0c5fc10 和全部支持元数据；限定范围未见新的确定正常路径阻断。此为源码、固定字节与协议接合审查，不是云资格、实际 submit 或数值通过记录。

原 v2 被保留。v2 将科学阶段 key 直接当作 provider submit key，与已安装原 Router 的派生规则不相等；v3 在保留科学阶段名字的同时明确分列两类身份。原 Owner、32 科学模块、8 byte +16 numeric +16 science 共 40 项资格、全部科学资源上限均未改变。

本轮读取的是作者保存的实际安装源码原字节与固定 Git 候选。九份安装来源/清单全部完整回收核 SHA，但语义范围只覆盖必要 wrapper/bootstrap、原 plan/execute/inspect/collect、private600 与相应资源合同；不声称全安装 23 成员或全仓重新审完。没有读取凭据，没有执行候选 Python/模型/H/云调用，也未写宿主或 refs。

## 1. 阶段、任务、provider key 的精确关系

cloud_packet.provider_key 使用原已安装公式 hc- + SHA256(task UTF8) 的前 40 个十六进制字符。cloud_admission.routing_identity 要求 stage_key = owning_task = 固定 stage_key(stage, group)，provider_request_id = submit_key = provider_key(stage_key)。AUTH 仍只是 Root 的固定期望值，不能代替原 router 的实际 record。

已从固定 SERIES 独立计算 66 个阶段的字符串和派生 key：qualification、g00..g63、fold 均在原 task 64 字符限制内，且 provider key 均不同。此为标识符静态计算，不运行任务。

阶段身份沿以下真实边传递：

| 边 | 实际检查 |
|---|---|
| Root AUTH → 纯 argv | _approved_route 核 freeze SHA、完整 entry pin、全部私有输入 pins 和容量；original_plan_command 只返回 argv |
| 原 plan → actual record | 原 adoption.Router.plan 产生 request_id、hc provider/provision key、完整 intent digest、账户身份、固定 source/manifest 路径 |
| actual record → 原 execute | original_commands 逐项核原身份、全部 intent digest、entry/manifest SHA、全部输入、28 artifact、CPU600 与固定路径；不提供直接 allocate/submit/run |
| 实际 child | authorization 核原 attestation task/account 与全部 AUTH/input pins；RUN_START/RESULT 明列 stage/provider 身份 |
| 完整回收 | receive 核 full inspect-key 的 hc key、唯一 submit_attempts=1、五项 job identity、完整 request/terminal/artifact 原件与 child 记录 |

原入口是 /home/qian-qi/.local/bin/hepta-compute → v22-colab-release-recovery-7372/bootstrap_fixed.py compute → hepta_compute_adoption.Router。其 Colab 路径继承 hepta_compute_base.Router。原固定 bootstrap 仍核 23 成员；本次新源码没有新建 Owner 或绕开其锁、effect journal、unknown reconciliation、终态回收。

## 2. AUTH、manifest 和 actual plan 无未来摘要循环

可执行依赖顺序是：已有独立账户身份观察与 source freeze → approved AUTH 原字节 → 包含 AUTH 本体 pin 的 private manifest → 原 plan 的完整 intent 与实际 record → 原 execute 写 context → 原 child。

AUTH 本体不包含其自身 SHA、未来 intent digest、未来 job ID 或 allocation receipt。manifest 才包含完整 AUTH pin；原 plan 对包含该 manifest 的 intent 产生 digest。执行期 context 使用此实际 digest，因此无需向 AUTH 回填将来值来构造自引用。

original_commands 按原 canonical(intent) 的 UTF8、sort_keys、紧凑分隔符完整核 digest，而不是只核少数投影字段。private_input_files 必须与 AUTH 原输入加 CLOUD_AUTH.json 实际 pin 的排序清单相等；private_input_total_bytes 必须相等。原 source 和 manifest 路径固定到 jobs/SHA256(task)/ 下，不接受 caller 提供的任意 context。

context_from_router 仅作验证投影。其八个字段与原 colab_private_cpu600.router_contract 一致，原 protocol source SHA 固定，且输出无末尾 LF；写入该 context 的仍只有原 Router.execute。账户身份发生变化或旧 key 有未决 effect 时，原 Owner 保留拒绝/观察语义，不能换 key 重派掩盖。

## 3. 原 private600 与完整产物回收

plan 仅接收 24 STREAM + STORAGE_JOURNAL + STORAGE_MANIFEST 共 26 个普通 artifact 名；原 Router 自动加入两份保留 attestation，最终 intent 为 28 名。两份 stdout/stderr 另由原 Owner 返回，receiver 要求合计 30 份原文件全部存在并按完整 SHA 验证。

新 code/private manifest 全部先由原 plan 冻结。原 CPU600 protocol 校验 manifest、完整 archive、逐文件原字节、process profile、task/intent/account identity；child 前后重新核私有文件。child 自身不写原输入或 attestation；原父 Owner 在 child 返回后更新 after attestation。

私有输入最多 16 件；本候选阶段最多 6 件；每件严格小于 4 MiB、总量不超过 8 MiB。source entry 当前 80,517 B，在原 262,144 B 上限内。DATA_INPUTS.zip 固定 1,880,780 B，SCIENCE_SOURCES.json 固定 316,832 B。前缀必须先实际打包核总输入容量；未声称最大阶段一定能在压缩帽内。

原 collect 收回并验证完整 artifacts/logs 后才沿原回收关系关闭资源。新 receiver 仍需要完整 inspect-key JSON，不能消费原 Router 为展示保存的安全摘要；其 status reconstruction 辅助只从原 full ledger 重建精确对象，manifest 还必须与原终态报告的完整 bytes/SHA 完全一致，未假称该状态 JSON 是另外抓取的原字节。

## 4. 前缀恢复、科学计数和失败范围

group g 只接受原 8g 个已完成 context 的完整 COMMIT 原字节及 FACTOR，逐个接回 prior_groups 的 last commit；fold 再加入全部 512 SCORE 原字节。解压门固定完整 prefix header、成员集合/长度/每件 SHA、zlib EOF 与禁止尾随字节。不得用截断摘要恢复，也不重新运行已完成 context。

当前 group 只调用原 run_group 一次并要求恰好再提交 8 个 context；fold 只消费保存值。新 routing 字段不引入模型/exp/随机抽样。最后仍核模型/输入身份、科学源、全部外层源和完整当前云 Epoch 前后相等；ROG 数值身份不被冒称为 Colab 身份。

失败只保留实际 first_error、cleanup_errors、active context/已完成 COMMIT 前缀与工作账。新 receiver 只接受原 Owner 的完整成功终态，未将部分写入或子过程 reported pass 当作可恢复成功。任何容量/时间/最后 Epoch 失败均保留为失败，当前阶段不可自动重放。

## 5. 保持的预算与尚未执行的边界

32 科学模块和 bundle pin 与上一轮完整审阅逐项相等。40 项资格仍为 8 byte /16 numeric /16 science，numeric 原账为 18 个 generate 调用、10 返回、8 指定拒绝、1 个原 full-tree 参考、738,848 linear MAC。未新增或重跑这些调用。

科学 child 原 600 秒 wall、550/560 秒 CPU、16 GiB address-space、4 MiB RLIMIT_FSIZE、单 CPU affinity、无 cgroup aggregate-memory 宣称均保持。内部 work/final 为 480/540 秒。logical 总帽 97,714,176 B；完整接收上界 100,139,008 B，小于 96 MiB 总帽 100,663,296 B，保留 524,288 B。这些是固定有限上限，不是未来耗时、压缩率或成功保证。

原 Router.execute 内部 allocate 150 秒、bind 150 秒、submit_local 90 秒、private600 run 1020 秒为各自原调用上限；科学 child 的 600 秒不覆盖整个串行 Owner 管理过程。旧 proposed support H900 不足以证明整个 execute 一定完成。外层若中断，只能保留原 key/effect 的未知状态并按原 Owner 观察，不能派第二逻辑任务。

尚无本 v3 的实际 plan、账户批准、allocate/submit/qualification/group/fold 证据；本报告不补任何未来真实值。最终 metadata 的字节与接口接合结果见下一节。

## 6. 最终 metadata 独立接合

最终 DELIVERY_INDEX 为 6d03dc8969c58edaa13d5c3f0e63ada7f0c5fc10，MANIFEST 为 c3818603ca40373ced00c00cae24970c71736c2b。29 payload 共 906,884 B 的每份完整 bytes/SHA 与 index/MF 相等；新增 10 metadata 的 24 hunks / +575 / −160 已独立由原 v2 父逐字正反重构。四核和入口维持首批原字节。全范围 55 个唯一原对象、1,370,850 B 另作末次 Git 全文回读，均与首次完全相等；这不是新的宿主或模型观测。

最终 SOURCE_MAP 的 6 个嵌入源与 entry.EMBEDDED / PINS / freeze.outer 逐字相同，32 个原科学文本逐件核 bytes/SHA 与 freeze.science、固定 load_order 相接。每次 materialization 为 73,448 B 外层源 +298,661 B 科学源 =372,109 B；新增的 4,201 B 外层和 4,435 B entry 仍消费原 IO 额度，未改 open/call 帽或宣称免费。

三份 AUTH 精确为 18 字段，approved=false、account identity=null、fresh claim=false、no unresolved=false；qualification 无伪造的 prior numeric/prefix，group/fold 的未来 acceptance/prefix 仍为空。固定数据成员为原 13 份，DATA_INPUTS.zip 的 1,880,780 B / c29ad25be8a8148d15105b302a66519884355b5420990ad0f7ff53606e33f499 由新绑定明确对应已发表 1910699f2e7bc16b74f6cd2344e0a10bdd3de243。未重包或新读模型数组。FIXED_DATA_INPUTS.json 作为未改历史定义仍带 packet 尚未创建的旧槽；当前实际 packet 身份在 SOURCE_BINDINGS/REQUEST/index 中另列，不能拿这个历史字段否认或假造后来的实际包。

REQUESTS.template 的 26 显式 artifact 与原 plan 自动补足的两个保留名逐项相等；最终 28 名排序、30 份接收名、original context 路径和 SHA256(task) 固定目录均独立重算一致。所有当前 source/input 根均为新 v3 proposal，原路径/未知 help 历史保留。原 plan 成功的实际完整 record 来自 stdout.result；重新读取由原 inspect 的 stdout.result 取得。安装源码证实记录持久在原 router.sqlite3 的 jobs.data，不存在需要猜测的 record.json。

新的 ROUTER_OPERATOR_INTERFACE 精确给出原 evaluate 的账户身份观察输入与 envelope；只调用原 inventory/readiness 的 provider 只读路径，但如实保留原 Store/account-lock 的本地效果。原 pre-effect manage account 再次核同一 identity。所列 account90 + allocate150 + bind150 + submit90 + run1020 + status90 =1590 秒只是六个原调用 timeout 的和，尚不包含全部锁、输入校验、恢复和本地工作，不能解释为整个命令的完备上界。

本轮另外完成 70 项独立静态字段/源字节/预算关联核验，未运行作者的 routing helper 或其静态检查程序；也未执行新的资格。SOURCE_FREEZE、AUTH、map、plan、request、budget 和 installed evidence 的完整具体 pins 见 READS/STATIC_JOINS。未发现需要改动当前冻结候选的确定问题。

## 7. 实际执行前仍必须取得的事实

本源码审阅没有替代 Root 的选定账户实际观察、approved AUTH、完整 private manifest、真实原 plan 返回、原 key 的终态 inspect-key 和全部输出。40 项新云资格与完整 Epoch 仍须真实通过后才允许 g00；每个后续组只可消费该同一数值 profile 与完整已接受前缀。云阶段实际耗时、压缩容量、可用磁盘/内存、Root 外层时限和资源回收成功均保持未证，任何失败不能改成已有 ROG 或两个训练上下文的通过。

## 来源

核心索引 a1b59625e54adcd5b664e87da958b849bf5f9d02；四核 patch 0bcb9d81dde97444ddb6bcb4d2dc5cd823ffca86；入口 patch 839a120b861dfd2fe0216b0f95f762f91af67016。逐文件 bytes/SHA/blob、完整读取范围及正反重构见伴随 READS / STATIC_JOINS。

安装来源证据 920565c062a3f7e2709a8afa80b968ff0e4567ab 的 first/read/last 为作者实际只读记录，非原子全树快照。已独立回收九个 immutable 原字节，并核其六个被 bootstrap manifest 列出的 Python SHA。上一轮 v2 审阅 99fab2683bb862a0048b1885f5d19b5192ebfd72 / MF0812dc2924093b0553d9cbb443c1d614efeee4c1 限于原范围继承；本轮不把 v2 未执行状态改写。
