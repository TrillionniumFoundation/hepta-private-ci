# Bank 模块连续性诊断代：具体绑定与普通六项协议 V1

状态：SOURCE_ONLY。原真实失败保留；本稿没有授权或执行新的科学调用。
本版使用 ROOT 已接受的诊断补丁 c68f5daaaa19f70dd4bc6c88738a53ef2249c97b，
将它接入原 Runtime 七源、原 owner/model/Work 和原传输机制，不改连续性判定。

## 1. 事实与任务边界

原实际 RUN d2a1f76dfd57e06c19b8d0c2a77cc70131cc2551 已执行一次并失败。
四次原模型加载、两轮参数检查及其他前缀费用真实发生；原 Work.used=20470936。
实际错误为 UNDECLARED_NEW_OR_REMOVED_MODULE，forward 为零不等于 model load 为零。
原 R0077 只保留 initial snapshot；不能从它恢复故障时 current−previous，也不能证明某个 Torch 延迟导入是原因。
原失败交付 8bf5039b9d4cea2a00f5d9afc9104130d4a1c245 与 ROOT 接受 03396ddaba92958b3922b461a53c11d1d0e0a526 永久保留。
新诊断仅在原同一拒绝判定后，用已捕获的名称集合记录 added/removed；不增加白名单、不预导入、不改变 guard。
已冻结私有原件 47eca0046efb4afbff876c65172f06ae5cb4d695 仅作为谱系引用；不写入新 source/publication。

## 2. 精确源码闭包

原完整 425 包为 956b482c479743d0f86153743b9eaef4cce1c6c5。
原实际 source 为 425 加 ROOT 接受、原 ordinary launcher 和 supervisor，共 428 件/6374780 B。
本版在全新独立根中只读复制该 428 件，9 个固定 overlay 含 3 个替换与 6 个新增，最终 434 件/6429302 B。
替换仅 continuity.py、sources.py 与 ordinary launcher；新增为普通测试、source profile、ROOT 诊断接受及三个旧源历史件。
所有旧 425 原字均仍可由 immutable 母包和本版 history 还原；旧根、旧 actual、旧 owner DB/WAL 不写。
SOURCE_LAYOUT_V1.json 给完整 434 pin 和精确 overlay；完整原字来自母包加本包，无路径猜测。
最大源码单件 500565 B；最长相对路径 318 字节。源复制单件 2 MiB、相对路径 505 字节门满足。
旧 source map/generation 等继承文档是历史对象；活动 source profile 显式给新 generation，不将旧摘要当新身份。
活动 composition33 为 947e6998b4384e90d594dfb7fbb7c21ec6fdca17bbafcceb91857e04501e9d73。
活动 bank16 为 76d127dc566ca982ca7936c50553cedcaf9cd7a9eb043564d5b25ebd282b8cc8。
本代没有改参数、模型、费用、scope、动作目录或数值求解；字符串身份仍不证明来源或物理校准。

## 3. 原 Runtime 七源与 metadata

七件共 76296 B，generation=0b154bc45548409541b61be30fb2e37adf6f017a0fe763779fbec5a38d0798f9，全部原字不变。
源为 archive/once/retention_io/export/views/supervisor/launch；不新增 scientific runner、exporter 或 oracle。
metadata builder 仅在原190行基础上添加新根、全闭包复制和普通 RUN 物化，最终256行。
metadata input=542321 B，原 1 MiB stdin 门不变；两个 RUN 分别133865 B、126465 B。
input.run_identity 和 ordinary_run_identity 均严格为 bytes/sha256/git_blob 三字段，不重现旧 lines 多键错误。
metadata 仍为 60 s、40 CPU s、512 MiB AS、2 MiB FSIZE、H65 s；只未来解析原七 stdlib transport 的 AST。
本次所有 AST/import/BUILD/H 均为零。builder 不导入科学包、不建 owner、不加载模型。
旧428复制前后完整 snapshot 必须相等；新434 snapshot 必须等于固定 pin；原8私件、14环境件和19 roots 保持原约束。
metadata 会重新逐项核当前私件/环境，不把上一次机器观测当永远有效。
输出512 KiB硬门不变：固定部分338961 B，尚余185327 B供实际 cgroup 等字段；这是固定项计数，不是任意虚拟文件输出都能容纳的证明。
真实输出越界、时间或 I/O 失败仍失败并保留已有原件；不以增门或重试恢复成功状态。
metadata 只写 RUN/ordinary RUN/INVOCATION/receipt，明确要求 scientific AUTH 不存在。
科学 invocation 仍含 REPLACE_AUTH_SHA256；本包不生成正面 AUTH，也不复用旧 AUTH 许可新调用。

## 4. 原费用与完整留存硬门

科学调用仍原一个 Work(limit=100000000, seconds=300)，pre_owner=131072、post_owner=488005，原 Library 计数不重置。
新 bank16 106200 B，旧100800 B；诊断来源读/哈希费仍按原 Meter，新增字节不免费。
普通路径不产生诊断；拒绝诊断最多三个阶段，额外 Work 上界8454144，记录最多4 MiB且沿原原件门。
费用耗尽可在诊断阶段发生；原 guard 首错仍主错误，诊断错误为 secondary，已编码 pending 原字保留。
原 transport 科学限制、物理配额、退出/cleanup/收取时钟完整沿 RUN，不延长原300秒科学窗。
原件固定部分434源+7transport+8私件=449件/7951713 B。
原 Retainer 1000件、120 MiB raw 和末控制24件/8 MiB reserve 不变，owner DB/WAL/SHM 仍在原范围内。
所以 raw 可用件数为551减实际 owner 文件数，可用字节为117877407减实际 owner字节；这是上限计算，不预言产物恰好能装下。
最终 archive 原门仍1024件、单件64 MiB、展开含 manifest 128 MiB、ZIP128 MiB、相对路径512字节。
原件和 ZIP 同时存在时至少分别计其实际字节；纸面双份上界256 MiB，1 GiB free 检查不是资源预留或成功保证。
不得删 failure/pending、owner DB/WAL、真实输出或重复字段来伪装满足原件门。
原 exporter 的 exact dict/list/tuple/str/int/bytes/exception 投影可接本诊断；继续受原遍历/深度/编码硬门约束。
本代不改变原数值/费用/输出布局，不把独立诊断资料或旧 failed 私件塞入本次 source/归档。
唯一允许的进一步科学次数须在 ordinary 实际通过及单独 AUTH 后决定；即使获准，原失败+新请求累计最多2次，均收费不退款。

## 5. 有限普通六项

复用原 MODULE_UNITTEST launcher/supervisor，模块 test_module_continuity，类 ModuleContinuityTests，六个确切方法见 binding。
导入原 bank 包需要真实 CPU Torch/NumPy/SciPy；不 mock、替换或删除该 import closure。
六项仅真实 guard/Meter/Work 单元；不构造 Registry/model/owner，不调用 acquire/compose/h1/renderer/provider。
临时69个 ModuleType fixture 使用独立测试名，不冒充真实 producer 依赖，finally 恢复对应 sys.modules 项。
六个 genuine Work 是六个独立单元；同一 module-level 15秒绝对 deadline，不逐案重置。
计划 guard6=1返回+5拒绝；诊断5=3完整留存+2真实 BudgetStop；take19=17返回+2失败；stat1。
普通 Work reserved 总上界17825792，attempted17956864；这不是生产调用的100M账。
测试保留原异常对象/tb身份、真实 Work prefix、完整诊断 JSON 或 encoded pending 原字，并检查原 caller Work._before() 未变。
每项局部 raw≤65536门，成功stdout上界409784 B，小于原512 KiB；stderr亦沿原512 KiB门。
测试1使用空 files 表，只测名称 guard；不能把这六项升级为完整文件/callable 来源核、真实延迟导入修复或模型实际通过。
测试3的 removed 原历史 path/version 不可从旧 snapshot 推出时保留 unknown；不伪造。
测试4的65差异如实保留 counts/names_complete=false，不把不完整 rows 当完整诊断成功。
两预算失败都是真实 Work 限制，保持原 guard 错误为主；第6项在 record 阶段保留已编码有效 pending 字节。

## 6. 普通运输精确差分

普通 launcher 只改说明行和 pre-manifest 文件帽439→445；原六项解析门、CPU/AS/FSIZE/时钟/完整 ZIP 机制不变。
434源加9个正常控制原件=443 pre/444 total；硬帽445 pre/446 total留原两个失败槽。
保留原每源2 MiB、控制写2 MiB、两日志各512 KiB、20秒科学+5秒cleanup、45秒outer、CPU0、2 GiB cgroup、16 GiB AS。
展开含 manifest 和 ZIP 各32 MiB不变。九个接受控制原件的保守展开上界为
6429302+7×2097152+2×524288+2097152=24255094 B<33554432 B；最后一项为完整 manifest 上界。
该式不保证任意异常额外资料都能装入；真实末门失败不得被改写为 PASS。
同调用源前后、原 child退出/完整 ECHILD、两流、manifest/CRC/SHA及最终 stdout flush 后时钟门全部保留。
metadata 写普通 RUN 但不执行；普通H模板也仍只是来源冻结，Runtime须按 ROOT gate 顺序唯一执行。

## 7. 公开源码和私有证据

PUBLICATION_ALLOWLIST_V1.json 是唯一默认允许的源码发布清单，未列路径默认不公开。
runtime_private 的具体 RUN、H输入/调用、旧 AUTH、原 private8/环境明细、R0077 与实际 DB/Tensor 均不作源码发表。
完整准备 packet/map 可能含具体私有路径的 metadata；它们是交接对象，不得把整个 packet递归展开到公开源码树。
引用 immutable Git身份不授权递归收取或发表被引用私件；allowlist 本身也不扩权。
母包425只按已接受的既有源码规则复用，本版无需再发表全部继承母源。
最新路由观察45af5922536d3c866af9ef20eea4d284ba70c53f仅支持当次6候选 reserved/not-ready，不推断云永久不可用，也不改变冻结 RUN。
当前所有新 ordinary/science/BUILD/AST/import/owner/model/provider/ref 为0；全部结论为源和静态元数据范围。
