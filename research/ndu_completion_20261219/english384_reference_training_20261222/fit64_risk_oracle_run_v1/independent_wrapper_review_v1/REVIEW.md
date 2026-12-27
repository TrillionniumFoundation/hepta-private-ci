# FIT64 risk oracle 执行包装层独立限定审阅

## 结论和范围

在本包明确的输入、运行时、资源上限和收尾前件下，未发现新的确定正常路径源码阻断；本次审阅不要求修改冻结源。该结论是源级审阅，不是材料化、Python 解析、一次 oracle 调用或实际运行通过。

审阅对象为最终 INDEX `c19c9d5dc5aa567933fb4d1e866e551f66761703`，10917 B，SHA256 `a28a04b6bd42cbf992480ad45ad9a1a71c18468b5cb58e6319306ff0a0ef1592`。材料化器、三件新执行包装源码、所有输入／AUTH／freeze／输出／预算／请求模板均已全文读。原 oracle、clock 和 adapter 的完整字节身份得到复核；本轮重新审查 adapter 的调用和结果接口，不把既往数学审阅或资格重算为本轮新的执行。

本轮只有 Root 授予的五次 immutable 全文读取：INDEX、MANIFEST、REVIEW_BUNDLE、两份大模板，共 899694 B。其余原文从这些包中展开并核定；共 29 个不同 Git 对象、1388377 B，最终缓存全文复算 bytes、SHA256、Git blob ID 全同。这里的“首末相同”指缓存全字节复核，不声称第二轮 Git 获取。共 71 项静态关联核对通过，不是 71 个候选测试。完整对象账在 AUDIT_READS.json。

本轮执行次数：H／宿主／Python compile／Python import／oracle／flow／模型／拟合／teacher／旧资格／普通 ref 写入全部为 0。材料化、科学 H、实际运行时身份和 Root 最终接受继续为 null。

## 1. 原文谱系与精确差分

新执行入口和材料化仍沿已读 post 包的边界，没有加入新 Owner、子进程、安装、网络或重试：

| 目标 | 精确父 blob | hunks | 增／删 |
|---|---|---:|---:|
| source/risk_start.py | 2335fa35eb0080d90a647339352bb9f9efbcb58d | 5 | +31 / −109 |
| source/risk_entry.py | f669b92c393c89b23c1f5bbeed9988bae5ca584a | 7 | +192 / −123 |
| materialize_risk_run.py | d501158c2ff1413f696601b4639e1b5a5efb1259 | 11 | +19 / −34 |

三段共 23 hunks、+242 / −266，独立正向和反向应用均与两端完整原字节相同。三个父原文与先前已缓存 post 父件一致。风险运行时观察器是新文件，不冒称对某旧数值 epoch 的完整替换资格。

10 个 native 文件共 150008 B，包含 6 个 Python 文件；SOURCE_FREEZE 绑定另外 9 件，自身由外部完整 pin 绑定。大 CONFIG 中 bundle 字符串与 SOURCE_BUNDLE 原字节完全相同；AUTH 与模板相同；三个 parent evidence 字符串与已读 post CONFIG 中原件完全相同。MATERIALIZE_REQUEST 中的完整脚本和 stdin 分别与独立脚本、CONFIG 全字节相同。两请求尚未填实际 digest 的槽保持 null。

原三核身份不变：

| 文件 | blob | 字节 |
|---|---|---:|
| finite_risk_oracle.py | 188ea6dbcb9191ff0701e3798c4f99128b98b69c | 47205 |
| common_clock_reference.py | bf34e57af52475651c9aeaa2fc2d869c0c061fd4 | 18142 |
| fit64_risk_oracle_adapter.py | 75b18142d6933fc03c0dea9f5fa0c8e0be9c6b10 | 29744 |

旧 4122 检查及其 H 在本包中只是已有资格谱系；本轮未重跑，也不据此断言完整 FIT64 搜索一定在新预算内穷尽。

## 2. 材料化顺序和 AUTH 实际填槽

`materialize_risk_run.py`（c40a9871173d6785753ff5400e30376ab418f96d）全文 1–402 行已读。admit 的次序为：

1. 固定长度／SHA 的完整 bundle、10 个成员、各成员 encoding 后 bytes／SHA、所有 JSON、freeze 精确成员表；
2. AUTH 的精确键集合及仅四个 Root 填槽；
3. 三份旧 H 原始 sidecar 的完整字符串、长度／SHA／JSON；
4. 六件 Python 全部 compile-only，丢弃 code object；
5. 才检查新 root 缺失及容量，创建目录和文件。

因此本材料化不会 import 或 exec 候选定义，也不会调用 adapter／solver。固定根为 `/dev/shm/ndu-fit64-risk-oracle-run-282018167c22-v1`；只创建 source_v1 和 transport_v1，不提前创建 run_v1。既有路径拒绝覆盖，目录和路径组件禁止 symlink，文件使用 O_EXCL／O_NOFOLLOW，核 owner、nlink=1、0600，目录为 0700。

AUTH 只允许替换 approved、source_publication、source_freeze、expires_at_ms；Root 正常发布身份必须为完整 40 位十六进制 commit，freeze 必须为本包 1416 B／c8ce7559… 的原 pin。材料化和科学入口各自在开始检查“剩余大于 600 秒且至多 24 小时”；末尾执行完整 AUTH bytes／metadata 同一性检查，不再假称重新要求 600 秒余量。

14 个 payload 是 10 源＋1 AUTH＋3 原 H sidecars，逐文件 full write、fsync，再两次全量 hash／metadata 读回；另写独立 receipt，并全读两次，共 15 个创建文件。完整目录集合和 run 缺失末检保留。普通失败不删除已创建前缀；关闭失败、receipt 后晚期失败和最终时限失败均使终端失败，不能由较早 receipt 内的 passed 值单独准入。

Root 填槽后必须以实际严格 UTF8 JSON 的完整 SHA 填 MATERIALIZE_REQUEST.request.args[6]；科学 request.args[9] 则取材料化 receipt 所证明的实际 AUTH 原字节 SHA。两者不是模板 SHA，不能互相替代。

## 3. 原输入、旧 H 与数据使用范围

`risk_entry.py`（cf3817dc79a3e6024b0103bf30b86b6a7280bbf8）15–60、91–157 行完整接合固定旧原件：

- 三个科学输入是 COMMON_CLOCK_GRAPH、COMMON_CLOCK_TEACHER、QUANTIZED_FIT_SCORES，总 8512727 B；仅这三件解析成新数学调用的输入。
- 原 OUTPUT_MANIFEST＋RESULT 每轮 1618568 B，首末完整核 pin；RESULT 仅作原件来源，不解析成第四个科学数据域。
- 三份原 H sidecar 共 53453 B，各首末全读并核 9 字段 metadata；它们是新目录内的原字复制，不是本轮新查询的 H 响应。
- status/read/review 的旧 job、digest、H0、完整双 EOF、9640／0 字节、原 44 输出／200 更新／8 typed heads、Root 原 219 项接受及 quality_improved=false 均明确接合。
- 原 MF 43 个成员加 MF 自身为 44；新 wrapper 的 8 个输出属于独立目录，未混计。

来源已固定为原正常 publication 1ad45f5d1c1d8ab9d703e610066c5884c6f02727。上述实际身份来自所提供的完整原 sidecar 和固定 pin；本轮没有重取科学数据、CAL／TEST／UJI 或执行原候选。这里读取固定旧 graph 中已有世界和标签字段用于已授权的有限表 oracle，不将它说成新的样本或独立泛化数据。

source_snapshot 全部通过后才 import 本地 wrapper；三候选模块随后再用已核完整字节 compile／exec 定义，先登记 sys.modules，沿已资格的 dataclass import 约定。单次数学调用之前完成旧 provenance、3 输入、AUTH 和运行时首观察；run_v1 在这些固定输入准入后才创建。

## 4. 一次实际数学调用与共同 meter

`risk_entry.py` 158–211 行只有一次 `adapter.run_fit64_oracle` 调用；不循环、不恢复 frontier、不自动改限额。调用前先真实写入 RUNTIME_BEFORE 和 INVOCATION_INTENT。intent 保存的是“写入时 attempts=0、计划一次”，不会冒充实际开始或已完成回执。内存 attempts 紧邻调用前设为 1，returns 在真实返回后设为 1。

本轮重读原 adapter 424–576 行接点：

- 固定同一 uniform FIT64、EP11、两输出 error mass 上限 (10,11)；
- public key 为 exact800Q24＋legal4；返回的是确定性完整 native-slot 表，不是已训练仿射头；
- queried 程序的 charged-LR 与 free cheap-LR 原输出身份可核同，但 query service／费用没有被删除；
- 先核同图 seed 的风险，不额外调用 flow；然后恰好一个 clock.meter 和一个 solve_single_law；
- flow callback 使用同 law 的 mean 后再进入原 flow；4096 次 flow 与每次 48 项共 196608 项原帽不变；
- 返回后核 kernel flow 数与 oracle work.flow_calls 完全相等，并核 exp_terms=48×flow_calls。

新 wrapper 接受三种原返回状态：work_limit、optimal_value_exact、optimal_value_enclosed。前者可以是技术上成功的一次有界调用，但 oracle_complete 必须 false。没有完成的完整可行 witness 就没有 lower，不补造收益下界；已有 valid scalar upper 与 solver upper 取最小值也不把 scalar teacher 说成满足两风险的可行策略。

严格正 lift 要求 paid lower 大于 cheap upper；相反排除条件用 paid upper 小于 cheap lower。完整同 scope、有向端点及原路径费用保留。production_adopted 和 policy_replaced 始终 false。单纯 H0、较小 gap 或 work_limit 都不变成新候选部署批准。

## 5. 运行时观察与资源边界

`risk_runtime.py`（d3fceaf62c8157304f191b98f83563174f336ba4）1–126 行全文已读。它观察当前 Python 3.14 进程的模块 origin、文件、已有缓存、interpreter、maps 中常规文件；路径限定 /usr/bin、/usr/lib、该 source 根。首末全文件 bytes／SHA 和 9 字段 metadata、模块及映射文件集合必须一致，禁止 NumPy／ORT／tokenizers。

它不是旧 MiniLM 182 文件数值 catalog 的继承资格。模块载入内部 I/O 没有冒记为完全受 explicit reader 计量；maps 地址区间可以因分配变化，而映射文件集合／身份必须相同。当前运行时文件是否全部满足 count、大小、路径和 nlink 门，只能由未来实际观察确定，本审阅不填 ready。

科学 H 为 120 秒，work／final 协作时限为 90／110 秒，内存 512 MiB，CPU100，nice10。入口和收尾边界时钟、solver 有限计数不证明任意不可中断 Python／系统调用在时限内返回。外部 H 才是硬终止边界；没有新取消器或隐藏重试。初始 2 GiB＋完整剩余 32 MiB 写预算和末次 2 GiB 是空间观察，不是 RAM、tmpfs 或 CPU 预留，也不保证完成。

独立复算的显式预算如下：

| 项目 | 已核界 |
|---|---:|
| 科学 requested read cap | 536870912 B |
| 科学 write cap | 33554432 B |
| read／write calls | 各 8192 |
| explicit opens／fsync | 4096／68 |
| 每 runtime snapshot | ≤256 文件、每件≤32 MiB、总≤128 MiB |
| maps／module names | 每次≤1 MiB／512 |
| 八个正常输出逐件 cap 合计 | 28704768 B |
| 相对 32 MiB writer 的余量 | 4849664 B |

材料化 14 payload 最大为 150008＋16384＋53453=219845 B；加 65536 B receipt 为 285381 B。正常路径 49 个显式 open、19 次 fsync；普通 full-progress read 的保守总 requested 上界 1750470 B。此估算不覆盖任意短读模式的重复请求；那由源码独立 8 MiB requested-byte、1024 read-call 硬门控制。扫描数、请求数、逻辑字节与 fsync 次数都不冒充物理 I/O、运行耗时或占用容量证明。

## 6. 输出、失败前缀与实际准入

正常布局恰为：

| 输出 | 作用 |
|---|---|
| RUNTIME_BEFORE.json | 单调用前完整运行时观察 |
| INVOCATION_INTENT.json | 真实持久化的前调用意图 |
| ADAPTER_RESULT.json | 原返回对象、work-limit 及 oracle 数学结果 |
| SUMMARY.json | 固定投影，分别给技术完成／oracle 完成／scope／风险和相对 cheap 界 |
| SCIENCE_STATE.json | 真实 attempt／return，或普通失败 partial adapter |
| RUNTIME_OBSERVATIONS.json | 首末 loaded-file 身份及相等结果 |
| RESULT.json | source／AUTH／原件／I/O／错误的综合证据 |
| OUTPUT_MANIFEST.json | 前七件完整 pin，失败时 incomplete／unobserved 名单 |

科学末尾先做原输入、旧 MF／RESULT、三 sidecar、10 source、AUTH 和 runtime 复核，再保存状态和运行时 pair，复读输出前缀，写 RESULT 与 MF。实际接受继续要求最终 H、stdout、MF 和全部原件；较早 RESULT.passed=true 不掩盖其后的 close／readback／时限／空间失败。

普通异常在可完成收尾时保存 adapter 的已发生前缀及 first error。若 H 强杀或内存终止，只能承认此前已写文件；intent 不能证明在途具体进度，未见返回不能填返回成功。该边界已由冻结源码和协议明确承认，本审阅不附加新的恢复、重跑或资格门。

## 7. 限定结论

完整 freeze／bundle／两大模板／AUTH／请求／输出／预算接合，以及三个父差分双向原字重构均成立；新增三执行源和材料化器在本限定范围内未见新的确定正常路径阻断。旧原科学负结果、same-law／风险／收费语义、work-limit 非穷尽解释、未来实际 null 均得到保留。

本报告不证明新环境可用、搜索一定穷尽、实际内存与时间足够、风险表可由原仿射头实现，或 paid 程序已经胜过 cheap。Root 只能沿既定一次请求，在实际全证据收尾后分别判断技术完成、有限表可行界和可能的正／负收益结论。
