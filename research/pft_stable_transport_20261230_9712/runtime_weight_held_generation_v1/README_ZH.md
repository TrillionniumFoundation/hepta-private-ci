# Runtime weight worker：单进程 held-generation 集成候选 V1

状态：**SOURCE_ONLY**。本包没有导入、AST 编译或执行新增模块；没有运行控制、helper、ELF、模型或旧 saved88 基准；没有提交或更新任何 ref。它把已保存的 persistent helper 机制接到真实 `weight_runtime.Session` 与 `Dispatcher`，不是新的抽象 owner mock。控制中的 model/helper doubles 单独标明。

## 1. 固定来源和变更范围

生产兼容基线是 `TrillionniumFoundation/hepta-runtime@837d0b1b78c1230b6953dcc6a35a738799961df7`。该提交 `workers/weight/weight_runtime` 有 12 个 Python 模块；没有 Pythia、indexed12 或 held provider。`aa477e92` 只是历史 WSP publisher 引入点，不能替代本基线。

已有研究实现来自公开 `hepta-private-ci` 子树 `9da317155b91390b8876e03d7b81a359630e1929`。其中 `pythia_indexed12_hia.py` 必须使用已实际通过 R1 的 **edb0f36eed76e4bb3589626163ead6b821b9b3c7 / 15129 B / SHA256 4fa286fd8ed54caca24b4fafd994dea991d9193d9c885017ef495cf849c2a4a1**。原 14748 B 版本的 339 roster 拒绝错误只保留为历史，不用于新候选。

`candidate/` 是可审的 worker 文件覆盖集。现存 12 模块中仅 `artifacts.py`、`providers.py`、`session.py`、`transport.py` 需要集成差异；另外 8 个模块以及 `worker.py` 保持原 blob。WSP publisher、mechanism、patches、Qwen、Current100k、Rust coordinator、现有生产 owner 与 refs 不改。旧 boolean profile、旧 per-query indexed12 HIA 源和 engine 保留原字节。新增名称是 `pythia14m_indexed12_held_v1`，不能把新模式作为旧模式的无声替换。

`CURRENT_MAIN_COMPATIBILITY.json` 给逐路径基线；`PATCH_CURRENT_MAIN.diff` 给完整文本差异；`RESEARCH_TO_HELD.diff` 把在旧研究实现上新增的部分单列。全量原件和冻结身份见 `SOURCE_FREEZE_V1.json`。

## 2. 实际调用链

真实入口仍是 `workers/weight/worker.py` 的 `--stdio` 或已有 Rust coordinator 管理的 daemon。`load_provider` 选择新 provider 后，原固定 loader 校验 7 资产、软件字典、3 官方类来源、339 Hepta source closure、原 checkpoint、untied full head、76 字段和 13 个完整 head 身份；几何 pack 仍重新计费。只有 router/provider factory 切到新 held 类。

实际 `HeadTransaction` 保持一次 body、当次最后 hidden、真实完整 `50304×128` head。它把新的 512 B hidden 提交给一个活的 helper；helper 不读 saved88、金标 route 或未来 token。它复用同一 sealed ELF 映射，每次独立映射并关闭 query/body readbuf，返回完整 u64、读缓冲身份和实际 ctypes 时间。高 32 位错误不截断；仅域错误 `0x80000000` 选父，另外错误拒绝。route 0..12 按原实际 12 patch 选择，真实递归须收到本次输出才构造下一 prefix。

每个回复都是 provisional。provider 每次仍恢复完整 head，观察全部 76 字段并保留完整输出；局部 thread lock 只保护这次 probe。另一个 owned output-directory flock 从 bind 到 close 一直持有，它是本地防并发措施，**不是外部 Rust 权威 generation lease、跨 host CAS 或 promotion authority**。

## 3. 接受点和故障窗口

单次 probe 的生命周期为：原 Dispatcher 新建 pending → held delivery fence 登记 → 原 Session `_probe` → 输出 safetensors/原始 F32 → 退出 probe_context → Session evidence → held provisional receipt → 响应编码 → 原 done 原子写入 → 登记本 probe 的 durable done 身份。新外层 `request_context` 包住整个 `_probe`，所以 Session evidence 即使在内部 ExitStack 退出后失败，仍会 poison。响应编码和 done 落盘的后续失败由实际 Dispatcher callback poison。

held pending **尝试前**就加入内存 unresolved 集合。这样即使 `atomic_create` 已 link 文件后才在目录 fsync 或清理失败，也不能换 request id 继续计算。仅确认 done 持久后才能清除；同一 id 不重执行。当前进程内未确认的 done 即使文件已出现，也只报 UNKNOWN；不得把存在性推断成已完成的提交。进程重启后 consumed held 目录不允许重新载入 helper/model 来“恢复执行”，只能通过原 owner 的文件读取接口核对已有证据。

显式 `seal` 先验证所有模型 probe 的 durable done、Session evidence、provisional receipt 和完整 artifact 递归引用。它既核 field，也核 parent counterfactual；152-probe 验收不能只拿 88 native 回复代替另外 64 份输出。之后才 finish helper、等待真实 wait4、确认 EOF/零退出/owned-empty、核所有 readbuf postexit 快照、重新核 source/runtime/assets/parent state，并产生 **eligible candidate**。该 artifact 的 accepted_queries=0、generation_finalized=false。

最终接受点是 **Dispatcher 同一个 seal 请求的 durable done**。响应在写之前仅是 prospective 内容；只有原子写成功返回才把 provider 内存置为 sealed。目录锁保留到 close，close/finally 绝不自动 seal。seal 后发送失败不会允许新计算；原 done 可读回同一个结果。外层 Rust admission/job 记录失败也不授予再次执行本 generation 的权限，其 authority 仍未由本包实现。

helper 已退出不代表请求发布成功，probe ACK 不代表 helper 已终态。UNKNOWN、late、错误 ABI、输出丢失、证据缺失、未确认 done、硬进程终止均不能产生新的 accepted generation。无柄 Popen UNKNOWN 不换 key 重启。可得失败 raw 会保留；硬终止、存储故障或活进程仍可追加时不承诺完整终态原件。

## 4. 资源和费用口径

新 held profile 保持原模型 152 次上限、field 88/1136 positions、parent 64/896 positions、总 2032 positions。新限额只对显式 held 模式生效：最多 160 个新请求（常规 open+152probe+seal+close=155）、request 8192 B、pending 12288 B、response 49152 B、done 65536 B。原模型 artifact store 总上限仍 128 MiB、单件 1 MiB；直接 held raw 上限 16 MiB。160 组 pending+done 至多 12 MiB，故这三部分上限合计 156 MiB，另预留 4 MiB 作外层回执/清单，完整输出门 160 MiB。临时文件、失败前缀和运行时文件仍由 owning outer 的磁盘门约束，不能用该静态合计豁免真实盘检查。

helper 为同一已准入 CPython 3.13.18、Linux x86_64、`-I -B -S`、1 CPU、nice≥15、AS256MiB、CPU25s、FSIZE8MiB。它不是把已实跑的 3.14 saved88 profile 自动迁移为已通过。held validation deadline 从 bind 起 600s，含 idle、模型、每次 durable preparation、回复存储、source/asset/state 验证；通信分别 bootstrap5s、query1s、finish5s，cleanup最多5s。query 的 1s 从首次实际管道写前开始，接收/解码/返回均核 late，所有 durable preparation 在其外、600s门内计费。

最终 done 发布必须经过原 Runtime 请求 hard deadline 和外层 whole-process 门。600s 是完成验证及 candidate 留存的门；最后 done fsync/发送不是可遗漏的费用，由外层 wall/CPU/I/O完整记录。若发布未确认，结果保持 UNKNOWN。预算不保证内核中的任意阻塞 I/O可被 Python 精确计时中断；硬 kill 后不合成 receipt。

父 worker 当前保留 **每 query 前**一次完整 closure.check、首次启动与最终检查；helper 在启动、映射后与末尾核同一 closure，并每 query 核关键 callable 绑定。没有把 339 文件验证悄悄删成零。相对旧 per-query before+after 检查，末端检查的时间点改变；加载后的函数对象、源码 pin、ELF/body、进程终态和 held 生命周期共同构成新合同，需新准入。本包记录 closure 原 I/O、model state 工作计数、helper whole wait4 和每条通信/retention 时间。每条 query 的独立 CPU/RSS 仍 null。不得把减少检查称无成本等价或根据保存的 fixed-order 基准预写新模型加速。

原 Session cost 是 `Session.dispatch` 前缀，独立 helper CPU、响应编码、done写和 owning外层成本另列；不能重复相加或把前缀称 whole worker。

## 5. 预执行控制和真实验收

先独立审 source/差异和 24 个固定控制，再由 Root 单独准入控制进程。14 例检查 wire、u64/代际、读缓冲、预算 fence 和 consumed output；新增 10 例使用真实临时文件、真实 ArtifactStore/Dispatcher、明确的 model/helper doubles，检查 pending/done 写前或写后异常、响应编码失败、真实 Session evidence 失败窗口、eligible 不等于 accepted、seal 后发送失败、缺少 parent done 和缺少完整 raw。它们没有 Torch、helper、ELF、geometry 或模型调用。完整错误、返回、原 journal 文件和被删除的合成 raw 副本保留；不是仅 pass marker。

控制尚未执行。建议一次 owning Linux 进程：CPU10/15s、wall20s、AS256MiB、FSIZE4MiB、1 CPU/nice15，完整输出≤8MiB；运行参数和授权 false 模板见 `PROTOCOL_V1.json`。这些新控制不重跑原16 wire或saved88。

真实组合验收仍须另行固定输入 roster、所有实际部署路径/解释器/软件来源、外部 owner 与唯一 request。建议使用已发布 Indexed152 的相同固定 fixture：64父counterfactual、76已知field prefix（12 teacher+64保护）和最多12次依赖真实上一步输出的递归field。正面必须152/2032、field88、parent64；提前EOS或负面不会补调用。完整 raw、所有152 done/evidence、88 readbuf/uint32、76字段每次恢复、helper最终终态及seal.done都须独立核。科学阈值沿原margin≥1、保持1/5000、argmax/EOS；历史跨环境差异独立报告，不能为了新模式丢掉不利门。

## 6. 尚未闭合

没有新实际控制或模型观测，没有已部署 production commit，没有外部 Rust 权威 store/fencing/held lease，没有跨运营商网络实验或端到端速度结论。Rust 当前 close 仍是 close_requested+取消 worker；若绕过显式 seal，仅能取消/UNKNOWN/abort，不能 accepted。本包只实现 Python worker 内实际临时模型和 helper 的完整结果交付边界，后续由 Root 审查真正外部 owner 接线与唯一执行。
