# 四种子 quadratic：新独立执行对象的前置审查

## 当前结论

**本包没有执行四种子科学，也没有执行原 18 项数值资格控制。** 已完整核验原两份输入包及其 43 个成员；ROG 两个系统解释器在正式 Runtime 作业中成功设置并回读原 OS 限额，但没有所需 Torch、threadpoolctl。共享主执行器也缺 Torch。正式 Colab 路由可表达原 CPU600 契约；本次同一 `qiqian` 账户的只读评估在账户锁处返回 `ACCOUNT_OR_REQUEST_BUSY`，未到达云端账户、容量或软件环境读取。现在没有可以如实标为 READY 的新执行对象。

此结论是所列解释器与一次明确时间点的路由观察，不是“所有机器都没有依赖”，也不是“云端资源永远不可用”。不安装依赖、不改旧配置、不释放其他任务、不绕过账户锁。

原恢复证据已经单独封存于 `7dad06ae6234dbc2b11886707b04c6a5831b3fdf`，并按原 Git blob 合入 `05f447ce97dd80c04e65daa54cbeed2ea39ef860`。原对象的 `fixed_cloud_runtime_no_longer_exists`、第二个上传块的连接失败、56 条阶段链及先记 intent 的语义以那组原件为准；本包不会覆盖它们。旧 `submit_attempts=1` 不是一次成功训练的记录，缺少科学产物也不能改写成模型训练失败。

## 1. 已完成的输入与环境读取

原输入目录：

`/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1`

| 冻结材料 | 字节数 | SHA-256 |
|---|---:|---|
| cloud_entry.py | 5235 | 9249d347012d2a13a6cea0a94344ed1ecdc1836331ef8c11da87d27ca63cf88a |
| original_whitelist.tar.gz | 1098016 | 50bf6b6b8ef7161bf80dae32786bd80b0b2b6d4fe31f75cca3551f4f43ed8b24 |
| quadratic_executor.tar.gz | 35463 | 0ab552a2c3216c8aef1c2fb9cb81543e6ab71400ee0dd61a4d83a4e80346b534 |
| 内部 EXECUTOR_MANIFEST.json | 3383 | 1b2d357e736aea103dc08115e708a7b5c70700636390198cceefac2e5880928e |

实际 Runtime 作业 `1a2c9e8f84c-13a23-446` 退出 0，完整 stdout 为 9177 字节、stderr 为空，回读核对了 29 个白名单成员和 14 个执行器包成员。这里的 43 个是包成员，包含数据、源文件和元数据；不能称作 43 次数值测试。该读取没有导入 Torch、运行模型前向或重算隐藏缓存。

| 观察对象 | Python | 软件元数据 | 实际执行范围 |
|---|---|---|---|
| 原四 seed RESULTS.json | 3.13.18 | Torch 2.14.1+cpu；NumPy 2.4.6 | 历史原件，不是本轮新运行 |
| ROG SDK venv | 3.14.4 | NumPy、Torch、threadpoolctl 均未找到 | stdlib 输入与 metadata 读取 |
| ROG /usr/bin/python3.12 | 3.12.3 | NumPy 2.3.5；Torch、threadpoolctl 未找到 | metadata + 实际限额设置/回读 |
| ROG /usr/bin/python3.14 | 3.14.4 | NumPy 2.3.5；Torch、threadpoolctl 未找到 | metadata + 实际限额设置/回读 |
| 共享 primary runtime | 3.12.16 | NumPy 2.3.5；threadpoolctl 3.6.0；Torch 未找到 | stdlib metadata 与资源现状读取；未改限额 |

所有“找到”均来自 `find_spec` 与发行元数据，不是成功导入证明；本轮没有导入这三个数值包。ROG NumPy 的发现也不能证明其扩展模块与两种 Python 均能加载。原 RESULTS 的平台是 `Linux-6.6.159+-x86_64-with-glibc2.39`。原 RESULTS/MANIFEST 没有记录 `sys.executable` 或 venv 的绝对路径，不能由 cpython-313 字节码名反推它。

原 RESULTS.json 在固定 `56d6dd015981a7cd8b6dc2c55d5ddce32e25646d` 下为 150766 字节、SHA-256 `ac6d74d2495af39cc131191e8f87ce48470a4251c3c59e3cf79dd2ed9f04ebdb`；MANIFEST.json 为 14898 字节、SHA-256 `134108c711dd531068975748672d11d06264934a8df0ba3798e686475c35758e`。本轮已再次从共享的精确原件读取并核这些值。原 MANIFEST 记录训练进程 exit 0、97.41534322599995 秒、timed_out=false；这不是新 quadratic 的运行时预测。

已做的路径调查限于已知 SDK、原仓库 .venv、已存在的系统解释器、已观察的 .local/bin python 别名及明确的环境配置路径。两个 .local/bin 别名经一次正式 readlink 作业未解析出目标；不能把它们当可用 Python。没有全盘或全 home 搜索，也没有通过修改 PYTHONPATH、用户 site 或 release 配置拼装环境。

## 2. 冻结科学条件：全部保留

本包附有从原执行器包逐字取出的 `reference/FROZEN_PROTOCOL.json`、`FROZEN_INPUT_REQUIREMENTS.json`、`FROZEN_EXECUTION_PLAN.json` 与原入口。它们的内容没有因迁移计划而改变。

- 四个 seed 固定为 2941、2942、2943、2944；原 32 维 frozen HCSN 不更新。
- 原训练 51200 target exposures、验证 26149 targets；训练章 1–8、验证章 9–10。不得生成或读取新的测试批、测试隐藏或测试分数。
- 原窗口、checkpoint、来源文件、隐藏缓存、统计数组 dtype/shape/bytes、验证 loss digest 均精确匹配；四个 seed 的所有原身份 preflight 必须先于第一次新 quadratic solve。
- 每 seed 原前向调用最多训练 100、验证 53；全四 seed 最多 612 次。现在本轮是 0。
- 固定 32 个线性特征与全部 528 个二次项，固定排序、仅训练统计归一化、scale floor 1e-6，无剪枝或额外投影。
- 每 seed 只有一次 NumPy solve、lambda 1e-6、float64、未惩罚的 label mean；原 affine head 只加载，不重拟合。无 inverse、jitter、pinv、失败后换 lambda 或换 seed。
- 一次严格正定特征值检查及原 1e-8 残差、直接/矩统计一致性、嵌套目标检查均保留。相同软件版本不是这些身份检查的替代；不同版本也不能成为放宽原精确检查的理由。
- 保留原 simplex projection、1e-6 uniform mix、256 类和完整四 seed 配对验证报告。结论只允许同书、冻结 encoder 的探索性 readout 诊断；不计为原生部署、普适泛化、BP 全面替代或 foundation model 证据。
- `full_attempts=1`、不拆 seed、不 resume、不自动账户轮换、`dependency_installation=false`。任何失败保留首错与 partial artifacts，不更改设计后再跑。

## 3. 资源条件与实际证据的边界

原一般协议的 840/900 秒已被原 EXECUTION_PLAN 收紧；新计划仍使用收紧后的条件，不恢复较宽窗口。

| 条件 | 原执行计划 | 本轮已观察 | 新执行前剩余工作 |
|---|---|---|---|
| 科学 wall | provider 600 秒；内部 work 570 秒 | 读取原源码；未运行科学 | 新对象必须真实受控，完整计入原资格、解包与科学调用 |
| CPU | RLIMIT_CPU soft 550 / hard 560 秒 | 两个 ROG probe 设置/回读相符 | 保留继承；不能把每进程 CPU 限额说成整个树的累计 CPU 上界 |
| 地址空间 | RLIMIT_AS 17179869184 字节 | 两个 ROG probe 相符 | 对科学树正确继承、原件回读 |
| 文件 | RLIMIT_FSIZE 4194304 字节 | 两个 ROG probe 相符 | 完整保留原每文件与总量检查 |
| NOFILE / CORE | 64 / 0 | 两个 ROG probe 相符 | 对新实际对象回读 |
| 调度 | nice 15；一个 CPU affinity | 两个 ROG probe 相符 | 不保证该核独占，也不保证 600 秒内完成 |
| Runtime 外层 | 未把工具配置冒充硬杀 | 两 probe cgroup memory.max=16GiB、cpu.max=100000 100000 | 只证明此两 job 的实际 envelope，不自动证明未来 job |
| 科学 RSS | 每个 child 与 supervisor 分别最多 1GiB | 原代码读取 | 原轮询及 reap 后检查必须执行；不称整个树 RSS 1GiB |
| 数值、工作、结果 | 128MiB / 128MiB / 32MiB | 原代码读取、输入字节核对 | 保留实际计量与缺失 artifact 拒绝 |
| 线程 | Torch 2、interop 1、BLAS 2，共享单 CPU affinity；deterministic | 原代码读取 | 实际 imports/BLAS pool 与原数值身份尚未验证 |

两个成功 limit job 分别为 `1a2c9eb7672-13a23-483` 与 `1a2c9eb6fe6-13a23-482`，各完整 stdout 1209 字节、stderr 0、exit 0。它们只设置自身进程的限额，没有做耗尽 CPU、OOM、超时杀树或数值测试。不能把“setrlimit 成功”表述为“完整监督资格已通过”。

共享执行器当前只读发现 AS/CPU/FSIZE 无限、nice 0、9 个可用 affinity CPU，cgroup 控制文件未显示；它不是已具备上述 envelope 的科学运行环境。本轮未修改它。

### 若选择 ROG：独立监督器的最小要求

目前没有完成或执行新的 ROG 600 秒监督器。可审设计必须让监督器留在科学进程组外，先记录原包、入口、实际解释器、真实 start identity 与新 RUN 绑定，再启动新会话内的原入口。600 秒计时必须从启动边界开始，570 秒仍由原入口内部保留；超时要终止该科学会话的全部后代，并对 PID/start_ticks/boot_id 与退出后存活状态给出证据，不能仅看父进程 exit。

标准 Runtime 的 timeout 可以作为外层回收后备，但已知后备含终止宽限，不能单靠 `timeout_seconds=600` 宣称严格 600 秒杀树。若为了保留失败原件而拟给运输/归档独立余量，必须将其与 600 秒科学 budget 分开写入待审对象，不能默默加到科学窗口。原资格、前向、求解及输出形成不得落在额外窗口内。新监督器需要零科学的退出、超时、后代回收控制；此前 finite-belief 的控制不是这一新实现的通过证据。

ROG 输入 attestation 必须自称真实 ROG 新执行的材料，不能制造 Colab receipt。原 cloud_entry 只读取新真实 attestation 的字节摘要；其原代码和内部 REQUEST_ID 不变。先解决依赖与解释器身份，才有理由实现并资格这一执行路径。

## 4. 正式 Colab 新对象路线：存在接口，尚未准入

使用已经观察并实际执行过 help 的入口：

`/home/qian-qi/.local/bin/hepta-compute`

它固定进入 `v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py`，通过原运行文件 manifest 校验源闭包。没有调用者可选的 release 路径或账户身份覆盖。

本次只读命令为：

`evaluate --provider colab --account qiqian --accelerator cpu --timeout 20 --json`

job `1a2c9efb84f-13a23-4fc` exit 0、stdout 470 字节。服务观察时间是 **2026-12-31 02:31:01 UTC**；其业务结果为 ready=false、blockers=[ACCOUNT_OR_REQUEST_BUSY]。读取实际 router 源确认：probe 先尝试 `account_lock(timeout=0)`；该 flock 未取得就返回，随后 inventory/auth/readiness 尚未调用。因此：

- 不能据 authenticated=false 断言凭据失效。
- 不能据此断言云端无 quota 或无可用 runtime。
- 不知道锁由哪个具体任务持有，也不抢占它。
- 不删除锁、不编辑 ledger、不走直接 SDK 或直接 manage create 来绕过它。

正式 plan 支持 **原** `private-ml-cpu600-as16g-art96m-v1` 与 **原** `--colab-private-inputs-cpu600-v1`；实际 resource_profiles 要求 cpu 与 timeout=600 严格匹配。既有 `private-owned-encoder-cpu1560-as16g-art96m-v1` 是另一个契约，不是本任务可自动切换的更长预算。

已准备精确而未执行的 `COLAB_PLAN_ARGV_DRAFT.json`。它固定账户 qiqian、原入口 SHA、两份原包与原 27 个科学 artifact 名。两项 provider attestation 由正式服务生成，不能由调用方伪造。不存在已创建的 plan、provision、profile、kernel、job，也没有新的 execute。

正常路线的行为是：plan 重新取得真实 readiness、冻结新输入及新请求；经 root 末审后，execute 在同账户锁下依次 create、bind、submit、run，并核各返回的所有权与资源契约。readiness 不是 allocation 保证。当前不能把这一静态调用链称作“新 Colab 已有全部原依赖”；新 runtime 的实际解释器与数值包尚无任何观察。

### 新请求的运输身份必须显式独立

原请求 `b949-quadratic-frozen-four-seed-20261230-v1`、旧 provider key、旧 job/profile 和旧失败 claim 全部保留。草案新名字为 `b949-quadratic-independent-colab-20261230-r1`；它只是未准入的候选标识，不是对旧请求换 key 重试的自动许可。

原 private-input-manifest 的 owning_task 是旧名字。正式 `read_private_manifest` 会拒绝 owning_task 与新 request_id 不一致。本包因此只准备一份**新的** `COLAB_PRIVATE_INPUT_MANIFEST_DRAFT.json`：语义上仅修改 owning_task，两个 archive 的原路径、名字、字节数、SHA 与许可说明均保留。此文件尚未写到 ROG 的新目录；旧 manifest 一字未改。

冻结 `cloud_entry.py` 和包内 EXECUTOR_MANIFEST 仍携带旧源任务 ID，保持原字节；未来若准入新对象，外层新 RUN 必须明确将其绑定为“原冻结科学源的身份”，并同时绑定真正的新运输 request/attestation。不得把新 output 伪装成旧 Colab 执行的历史产物，也不能编辑原 bootstrap 原件以让所有 request_id 看起来相同。

## 5. 需要 root 选择和补齐的具体门

1. **解释器与依赖**：在所选合法执行对象上获得实际已有 Torch、NumPy、threadpoolctl 的路径/版本及有限 import 证据。元数据不能代替 import；import 不能代替原 18 项控制或隐藏缓存身份。原历史环境没有可复用的已证实绝对路径。
2. **正式所有权与可用性**：若选 Colab，等待真实账户锁可用后从同一正式入口重新作带准确600秒要求的 readiness/plan，保留失败；不预占、释放或修改其他任务。任何新 provisioning 都先作为具体对象给 root 审查。
3. **若仍需安装或更换资源契约**：原 `dependency_installation=false` 明确不允许本冻结对象内安装。准备单独的、列明来源/版本/预算/变更范围的提案，由 root 判定是否需要版本化新方案；没有这种明确决定时不得安装，也不能把安装叫作“恢复原环境”来隐藏规则变化。
4. **执行前末审**：只有真实 interpreter、输入、源、allowlist、owner、实际资源门、单次 key 与完整失败保留方案齐全，才能建立 run_admitted=true 的新 RUN。当前为 false。
5. **唯一完整科学执行**：若末审通过，只按原入口完成一次目标端 18 控制、全部四 seed identity preflight 和最多四次新 solve。错误/超时/未知即保存，不换 key、版本、seed 或容差继续尝试。
6. **完整接收**：要求正式 Runtime/provider 终态、原 qualification、原 supervisor、四 seed status、结果、artifact inventory、所有原始字节联合一致；exit 0 或四个数值摘要不足以接收。运输失败与科学失败分开记录。

## 6. 本包的可复核范围

`evidence/ROG_PROCESS_OBSERVATIONS.json`、`CLI_PROCESS_OBSERVATIONS.json` 保存原 request、launch、status 与包含 text/hex 的完整 process_read；独立 stdout/stderr 文件保持原字节。`PREFLIGHT_VERIFICATION.json` 只记录这些六个观察 job 的退出、完整性和字节一致性，不把它们计入科学测试数量。`SHARED_EXECUTOR_READONLY.json` 保留这次被 root 指定的共享执行器读操作。installed source views 是实际工具读出的带行号原文，不假称完整安装目录的 Git 提交。

本包没有重跑旧基线、旧 finite 28/8、任何旧数学控制、旧 Colab scientific request 或新 quadratic 科学。没有更改旧 account/profile/ledger、没有 dependency installation，没有新 schedule。

