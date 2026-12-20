# 分块 adapter 的显式只读 ABI 兼容修复

## 现场问题与最小生产改动

原两块探针只执行一次。首个 archive_put 在进入后抛出 requests.exceptions.ConnectionError，之后刷新才出现 FileNotFoundError；原任务仍为 RECONCILIATION_REQUIRED，远端 PUT 的部分效果未知。正常 stage-inspect 另因 STAGE_REGISTERED_READONLY_ABI_UNSUPPORTED 在 provider 前拒绝。本工作解决后者的可观测性缺口，不宣称已解释或修复网络错误。原执行、阶段回执、第一次只读拒绝全部保留，不重投、不替换任务身份、不解除 unknown。

生产变化只有 stage_registered_runner.py 的封闭 READONLY_ADAPTER_ABI 集合新增完整 SHA：0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417。其他 16 件实际注册源码逐字相同；移除该新增行可逐字还原 8542 字节原解析器。原已资格 adapter 309b2e4011a718a5f93be648963337045bce745121c5d6ecc3227bd9923ef259 与新 adapter 的完整模块 AST 只在 OfficialSDKProvider.upload_private_archive 方法不同，且 observer 不调用此方法。Profile、Ledger.decoded、只读账本、read_bytes/close、异常类型、协议函数和全部导入与常量均保持对应 AST。静态匹配不替代功能资格或真实 SDK 观测。

原始注册表、账号绑定、固定 auth/protocol 源、SDK interpreter、双完整 release 闭包、owner/path/runner 唯一性与前后配置一致性检查保留。未知 adapter SHA 仍拒绝。只读适配视图没有 Engine、可构造 Ledger、submit/run/release。此修改不导入或执行历史 runner，不覆盖旧事件。

## 唯一五项新增离线资格

1. 新 control 对实际注册分块版本的合成原任务：绑定其固定 adapter/runner，完成原 observer 的四次 FakeProvider 读取，任务继续 unknown。
2. 同一新 control 对 retained legacy adapter 的合成任务：保留原 runner，不把当前 runner 替代历史 runner。
3. 同一新 control 对 retained phase-sink adapter 的合成任务：保持 phase_capture 原合同与相同只读观察。
4. 任意变更 retained 原 job adapter 字节并同步其合成 manifest；当前 control/base 保持匹配。观察该 retained job 时应因未知原 ABI 拒绝，且 provider 零调用。
5. 同时变更 control 与 current job adapter 为相同未知字节、同步两份 manifest 和 unsigned control 身份，以保持原 schema-2 绑定约束；观察未变更的已知 retained job 时，应因未知 control ABI 拒绝。

后三个实际 adapter 版本均来自既存完整固定源码；新 helper 只取旧 fixture 支持函数，不导入旧测试模块或旧 case。每例 setup 创建两条纯合成本地任务，调用真实本地 Engine.submit/claim/problem，仅建立可读 fixture；provider_factory 是拒绝执行桩，入口 payload 为抛错哨兵且不会执行。五例最多十条合成 SQLite 任务；这不是十次云提交。三个正例各一次 FakeProvider 构造、四次内存读取，共十二次最多；两个负例零 provider。逐例比较完整 fixture 文件字节与 jobs/events 原始行。SQLite 辅助缓存文件单列排除，业务行完整比较。无真实账号、SDK、网络、注册表或原任务写入。

## 有限执行与原件

一个 child，五个固定方法，failfast。CPU 软 5/硬 6 秒，wall 15 秒，AS 256 MiB，CORE 0，FSIZE 8 MiB；单个继承可用 CPU，nice 至少 15。父进程只核源、发起一次子进程并保留两流与回执，成本另记。开始时 create-only 领取唯一 /tmp 执行目录，存在即拒绝；失败或 unknown 不能重跑。

父与子都在执行前后核本目录全部冻结文件及三个外部固定源码闭包的 48 件源；外部路径仅只读。原已资格 fd/path/SQLite/network/SDK 防护函数、fixture 保留函数 AST 均未改。read_roots 仅加这三个明确已有源目录，write_root 仍只有独占执行目录；HOME、pwd、正常 dispatcher 验证器、账号/SDK 选择不替换。每例 STARTED、终态与可用 fixture 前缀耐久保存；失败 setUp 也先保留再清理。每例最多 128 文件、4 MiB 内容，单文件最多 2 MiB，合计最多 20 MiB 内容，使用 /tmp 避免共享 workspace 紧张。

本次仅五个新方法。旧 15、7、6、11、12、8 及 registered-route 7 项均不再执行。准备阶段只写文件、计算 SHA 和解析 AST，目标 import/test、科学、模型、solver、训练和运行时安装全部为 0。

## 正常发布计划

五项通过后才准备一个新的 create-only control release，复制实际合格 17 源；当前 job_registry 的十个描述符、current 与原 runner 完整保留，不添加同 runner 的重复 job release。新 control descriptor 仍锚定现有 current job 身份，使用原 native 验证器及 fresh 正常元数据 CAS。提交具体源码、候选注册表、expected_version 与请求供 root 核阅后才变更远端。注册成功并核全闭包后，仅恢复本次原 key/job 的正常 stage-inspect/inspect/collect/release 对账；不能从新只读观察推导科学成功或自动释放 unknown。旧 Adam1000 v2 继续 0。

## 执行前 v2 修正记录

v1 源码与完整准备包已保留，原五项一个也没有 import 或执行。纯静读实际 _routing_map 发现：control digest 必须排除 sha256 自身，且 CONTROL_BINDING_FILES 包含 hepta_colab.py；因此 v1 两个负例会在更早的控制描述符资格处拒绝。v2 仅修正新 fixture 的 unsigned 摘要和两种负例构造，使原 native 验证器接受合法合成声明后再检验封闭 ABI 门。没有放宽 dispatcher，生产 17 源、run_once、child_once、fixture helper 均与 v1 逐字相同。两个负例分别隔离 retained original 未知版本与 control 未知版本。唯一执行 namespace 继续沿用从未创建的 v1 路径，科学 key/云任务/账本均未变化。
