# Original379 fixed21：完整资格 owner 独立源码审查

## 结论与固定身份

结论为 **PASS，限源码与 metadata 准备资格**。本审不发出实际科学准入。Root 仍须取得新 metadata 的真实外部成功终态，绑定完整 source review、配置与独立 admission，然后按原 240 / 244 / 245 秒边界唯一派发。

审查固定于 CI 树 `9f7af159b7a3df8d5d909ca14a5da96e87923fd7`。50 个文件共 1,183,590 B 均已取回完整字节并逐一验证 SHA256。SOURCE_FREEZE 为 blob `e7913df75e705138d15454fd3a9c15940ee2b931`，9,145 B，SHA256 `ecb75da9bcb91e372aefa3644b914a1b5a03c0a4361ab8db3c43afc181994ce7`；其中 48 项绑定共 1,162,981 B。完整清单另排除其自身。11 个活动 Python 源与已完整读过的 3017 草稿逐字相同；最后变化是具体绑定、历史与文档，不是另一个未读控制实现。

本次仅作 Git 原字读取、字节哈希、既有 JSON 元数据与源码审查。没有调用 Python AST / compile、导入任务模块、构造 fixture、调用整数参考、生成 Core、调用 SDK / VM / native，亦无 H 调用和 Git ref 变动。作者保存的 11 AST 记录作为原件保留，不算本审另一次执行。

## 一、数学对象与旧历史保持

待资格对象是已经单独实际生成的 585,692 B Core，SHA256 `08b38cda3be5ed105db70e87a699a9030a3362ca0f29617d1a56cb711daadafe`。它的独立完整字节及语义审查为树 `883ac81eb89496da7336161fb833d6ebf11f9764`、主 blob `67a0bd8de99f4ce19e4e6d99bf448e6f2aa2b0e8`。本包不重生成、不替换这个 Core。元数据从原生成目录读取固定 Core、原 generation result 与 static shape；同时绑定新包内的独立 review 副本。

17 个旧函数对象完全保留、3 个函数替换、4 个新增、总 24 函数以及无 document exports 的身份，已由前述实际派生 Core 审查确认。机械保守成本 8,396,239、源上界 9,218,350、声明 9,250,000 均低于官方每例 10,000,000 fuel；这不是实际 VM 步数测量，也不能推得 42 例在 240 秒内完成。

原 449,248 B Core 及旧阻断历史保留于本包。旧固定21初稿也原字保留。最终 fixture `fc2979a205837d2eff2426ef43d5fbeca2e3e4a5` 的旧48负零修订、exact-int 与 lowercase-hex 门已独立审查于树 `7d1a4f64c5a197e29e73ee3ff122139554c75895`。原计划、原 6,375 B 完整参考、ABI 字节保持。这里没有真实 TRAIN 行、真实候选权重或新的模型输出。

## 二、固定21例及完整账目

| 项目 | 固定计划 / 成功所需 |
|---|---:|
| 返回 status 0 的完整 field 例 | 10 |
| status 2 不支持例 | 6 |
| status 1 格式拒绝例 | 2 |
| status 3 原 overflow helper 例 | 3 |
| 合计及顺序 | 原 21，顺序不变 |
| 完整独立参考调用 | 10 |
| 参考 checkpoint 调用 | 177,500 |
| 完整独立输出 oracle | 15 例 |
| 目标编译 | 2 |
| reference batch / VM case | 2 / 42 |
| native batch / native call | 2 / 42 |
| warmup / repetitions | 0 / 1 |
| 纯观察 official projector 调用 | 42 |
| status 检查 | 84 |
| 不可变输入哈希比较 | 72 |
| 独立完整输出哈希比较 | 60 |
| VM/native buffer parity | 78 |
| 不支持输出 discard 观察 | 24 |

“完整 field”指 status 0 正常返回并完成全部约束计算，不等于其守卫布尔结果必为通过。十例含原计划中的算术通过及拒绝情况。六个 status 2 的完整 scratch 没有独立数学 oracle；保存原字与检查 VM/native parity 都不能把它们升级为独立算术正确性。

fixture 先将 packet、expected 输出与 case 记录 create-only 保存，再形成一次 workload。输出使用原 fill_byte=165，格式拒绝例保留整个初始输出；helper 具有手写完整字节预期。参考计数与目标计数分别记录。成功路径最终逐项核定上述数量，失败计数只作观测下界，缺项不写成零。

## 三、正常 SDK 与两条 path artifact

`qualification_phase.py` 使用原 Session、原 HIAAgentService 和正式 `source.kind=path`，仅捕获新 artifact_inputs 中的 Core 与 workload。Core 大于 inline 上限，因此这里没有将其塞回 inline 文本。workload 源硬门 6 MiB，小于原 artifact profile 的 8 MiB；实际大小仍须资格现场检查。

官方固定源码是 Hepta `329f2fa161091262ae6f24bff91256a66047e4f5`。service、runner、store、buffers、byte ABI 的完整原字已核。本包要求 direct profile、GNU ld、原 borrowed-buffer 限制、原 10M reference fuel；继承的 HEPTA selector 必须为空，程序拒绝不匹配环境，未静默清空或切换另一提供者。

调用链为新独立 store → 原 Session/context → import 已生成 Core → verify → emit → encoding → 同一个 native artifact 对 baseline / candidate 两角色 evaluate。emit 与 encoding 的两个实际编译入口独立计数。允许的工具集合不含 adopt、lease 或参数 owner；新 store 不复用旧 SQL。服务构造、目标编译、VM 与 native 分开记账；不声称所有内部解析或普通 Python 编译都为零。

`task_open_guard.py` 直接继承旧 `BoundOpenGuard.audit`，不包装 audit 入口，不改变真实 caller 深度。仅覆盖固定的两个 path artifact 元数据初始化；原 CodeType / module / namespace、真实祖先 fd、flags、叶身份与冻结文件写拒绝规则保持。没有增加任意相对路径白名单。

## 四、完整 runner 返回与 prepared 语义

四个 runner 固定顺序为 reference baseline、reference candidate、native baseline、native candidate。入口 attempt 先于病例接纳，accepted 与完成计数分开。每一批必须对应唯一冻结21病例，无 warmup、无重复测量、无第五批。

两份 VM 原始 Python 返回对象先保存，再调用原 `_value_observation`。15 例已有独立 expected 必须匹配；6 例不支持状态由 baseline 原投影补成 prepared，不能从 oracle 中伪造未知 scratch。candidate VM 对原 value、trap_code、ledger.resources 三项逐例一致。两 native 批必须完整等于这份 prepared 病例集合，不能删除 expected 字段后放行。

四份完整返回还必须与最终 SDK measurements 逐对象对应，case index / role 同一。四份 prevalidation 副本与四份验证后副本是同四次真实调用的不同保存点，不是八次目标调用。所有 trap 批须为空；任何额外或未返回入口都会阻止成功。

相关原官方函数已对读：runner 的 run_native_batch / run_reference_batch、service 的 _value_observation / evaluation，以及 store 的 stable_read。原 SDK 本体不修改。

## 五、78 份 native 原始 backing 的被动保存

新增 `RawRunnerCustody` 不调用 run_native_batch，也不追加 backing 文件读取。它以 Python profile 的原 call / return 事件观察官方 stable_read 已经返回的 bytes，并验证：

- runner 与 reader 的固定源码长度 / SHA、实际模块 namespace、函数对象、CodeType、co_filename，以及 runner 所引用的 reader 对象；
- 直接 caller 是已接纳的原 native batch；不向任意祖先栈搜索；
- mode=native、capture_buffers=False、_execution_inputs=None；
- 原 snapshot_files 中的 record 对象、case / argument / kind / byte_length；
- 原 child 终态已确定，group_absent 为真，returncode 为 exact int；
- 固定目录中的实际 path、原 size / limit / dir_fd=None；
- 原 stable_read 持有的同一 fd 的 before / after 普通文件身份与大小相等，返回 bytes 长度精确。

官方 runner 先确认其独占进程组停止，再执行这些 stable_read；只有随后才离开 TemporaryDirectory。被动观察保存的是原函数返回的 bytes，因此原临时文件被删除后仍可持久化，不会再打开它们。相应函数调用来源与时序已对原 runner/store 全文核实。

每 native 角色 39 backing，共 6,847,880 B；两角色 78 backing，共 13,695,760 B。内存 pending 与已完成 create/fsync/readback 的 durable 文件分别计数。每个 raw artifact 的字节哈希最终须同时等于官方父进程 snapshot 和 child report。长度、数量、身份或返回不符均失败，不使用截短输出伪装全量。

四个 child 的 stdout / stderr 共八原件亦保存。stdout 原上限 2 MiB，stderr 64 KiB；越限时可保留前缀并标明不完整，绝不能走成功路径。reference child 的 stdout 是原 VM JSON 报告，不能称为 VM 原始内存。完整 native 原字、完整独立 expected 字节和 VM/native 哈希比较是不同证据层。

## 六、资源与时间边界

| 层 | 原有边界 |
|---|---|
| 成功绝对期限 | supervisor 启动基点后 240 s |
| owner 清理期限 | 同一基点后 244 s |
| Root H 外层 | 245 s |
| worker CPU soft / hard | 200 / 241 s |
| supervisor CPU soft / hard | 5 / 241 s |
| 实际 cgroup | 至多 1 CPU、1 GiB、nice 至少 15 |
| SDK total wall | 240,000 ms |
| SDK native wall | 两角色共享 10,000 ms |
| 单例官方 VM fuel | 10,000,000 |
| 成功完整输出目录 | 64 MiB、4096 文件、每文件 8 MiB |
| owner 子 stdout / stderr | 各 64 KiB |

worker 的 4 GiB 虚拟 AS 与实际 1 GiB cgroup 物理限制明确分列。CPU soft/hard 是所声明进程限制，不冒称为额外测得的整树累计 CPU 门；父子 CPU 前缀与 wall 起点不同，不加总成同一耗时。

病例构造、十次参考、原 SDK、被动观察、raw 写入/readback、关闭 store、源后核与最终目录 manifest 全部占同一个 240 秒成功窗口。没有为观察或失败重新起计时。SDK runner 自己的 wall_ns 在原返回前产生，故不含 return profile 后的额外 fsync；整 owner 墙钟才包含它。

metadata 单独为 45 s 内层、50 s H、CPU 30 / 31、AS 256 MiB。只导入边界定义、检查已绑定字节、解析11 Python AST 和两个 Core JSON 元数据，不导入 fixture / reference / phase / SDK，也不运行 verifier、compile、VM 或 native。新 metadata 的实际成功仍未发生，不能用本审替代。

## 七、生命周期与失败保留

supervisor 在 Popen 到 pid / pgid 登记完成前屏蔽 SIGALRM、SIGXCPU、SIGTERM；child preexec 恢复原 mask 并设置父死亡 SIGKILL。进程 leader 先以 WNOWAIT 观察且尚未 reap，随后只对这个持有的原 PGID 清理，再在原244秒截止内 wait。不在 reaped 后对可能复用的 pid 再杀一次，也不回收无关 runtime。

worker 用 __new__ 先保留 Boundary 引用，部分初始化失败也进入分层 close；profile 停止、服务 store、journal 分别处理。清理失败或超时可以留下 UNKNOWN；代码没有据 missing log、未返回 frame、absent terminal 推断无工作。

成功 RESULT 还需 closed store、完整源/输入后核、固定目标/原字计数。manifest 后写 terminal，最后只读 stat 全目录，连 manifest 与 terminal 自身一起受 64 MiB / 4096 / 8 MiB 限制，真实外部 exit 0 才能确认成功。内部 terminal 仅记录写入前前缀。此最终门不保证失败时所有物理尾部都低于成功目录上限；失败前缀必须完整保留并另核，不能删文件来冒成功。

资格根、metadata 根与 SDK store 均新建且 create-only。既有原件不覆盖、失败不自动重试、UNKNOWN 不重放或退役。Root 必须收整个执行前缀、SQL/artifact/journal/全部控制文件与真实外层原件。

## 八、准入与解释边界

新配置把原生成 freeze、Core、result、shape、外层成功与派生 review 绑定起来；metadata 又绑定精确编译源、资源补充、92 runtime key 与 linker。资格 worker 重新验证这些字节并核新 metadata 的外部真实成功。92 runtime key 是明确范围，不能称全 OS / stdlib 闭包。

本审通过所需 source-review schema 与 SHA 字段，但不签 actual metadata、SDK 或科学准入。50件 source 树之外的 staging transport 需由 Root 单独读审；不得把未读运输附件算进这份结论。

若未来全21成功，准确结论是：在固定 SDK / ABI / Core / 运行环境下，这21个合成算术病例的观测和完整保存符合合同。不能外推成真实354行及候选字段已验收、全域机器 refinement、任务能力改善、金融 NDU 已验证或允许生产采用。六个 unsupported 的弃用范围仍然成立。

## 九、审查附件

SOURCE_REVIEW.json 给机器可绑定结论；SOURCE_READBACK.json 给50叶完整 bytes/SHA/blob；STATIC_BINDING_VALIDATION.json 给冻结总量与活动源同一性；本报告给完整控制与证据范围。MANIFEST 和 Git readback 另列审查文件自己的原字身份。私有 Library 包保留本审与全部50源原件，公开审查只含身份与聚合，不复制原 provider capability 字段。
