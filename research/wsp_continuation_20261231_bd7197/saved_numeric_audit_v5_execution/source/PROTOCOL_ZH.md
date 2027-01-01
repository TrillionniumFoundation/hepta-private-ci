# 保存数据全量数值审查 v5：独立协议

## 身份与现状

本协议只重新审查已保存的 1,536 行面板，不重新运行模型、Core、cold、训练、LP、候选选择或新样本。执行身份固定为 `bd719729-saved-numeric-audit-v5-LOCAL-once`。

当前源码是待解析、待冻结、待独审的草稿。执行环境第二次离线后，没有 v5 科学派发、运行 session 或声称成功的 v5 结果。缺少派生规则、真实输入冻结或独审收据时，owner 必须拒绝运行。原 v4 owner 永远不重放。

## 1. 为什么需要独立的新审查

原主执行、v2 与 v3 的 360 秒方案保持 CLOSED_FAILED。v4 外部真实 exit 0 的工具返回对象仍可恢复，其完整输出包含成功 owner terminal 与实际证据 ZIP SHA。但旧 NUMERIC_COMPLETION、ACTUAL_EXECUTION 与 128 份数值证书的原字未恢复。源码、文件哈希索引和历史摘要不能代替这些证书。

本次不复用任何丢失的数值、逐行机械或家族统计证书。完整 1,536 行从头通过原校验规则，新增算术、重放与时间单独记账。历史成本仍保留；不能把 v5 的执行归入原 360 秒预算，或把它写成旧 v4 的补发结果。

`PRIOR_OBSERVATIONS.json` 是新索引，其中 v4 两个工具返回按保留的原结构重新序列化；它不是丢失的原 EXTERNAL_TERMINAL 文件。历史耗时与计数界标为历史观察，不能冒充恢复了原始逐阶段收据。

## 2. 固定输入

面板来自 private-ci 已发布 commit `d371643423998fd9af535b2d93c2138e2346c016`，恢复路径为 `fresh_validation_resume_v2/unique_panel/`。

| 对象 | 固定身份 |
| --- | --- |
| EPISODES.jsonl.gz | 1,366,475 B；SHA-256 `0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44` |
| 解压 JSONL | 6,836,165 B、1,536 行；SHA-256 `2aa75fc5305f33a7f99ddfa67d92d0ee107488ac8df5a46ee9b5955e1b5fc55f` |
| 原 1,472 行前缀 | 6,549,448 B；SHA-256 `a8295272853f7eb65e5e97c36f4485f9e4d6a09279ccd8c0321a2da7bcbc2cfd` |
| RESULTS.json | SHA-256 `85124da93e9c8bfd39df765a8d5e6a2bc37c8f5afc273e5a060f5aa38b576b70` |
| 原 source freeze | SHA-256 `e96353ebd4d1bfd0827a2dd044996b892b168192393637ba0f8b74d5b9d4491a` |
| 原 verify.py | SHA-256 `78318298de8ba51b706ff36e775aeb1afea5341b33a514be11796f6e4d38c33a` |
| 固定 dyadic 核 | 4,011 B；SHA-256 `a1bbb53311da250d1554293d4d3f6fea7bba21460a0d0923441551b994559720` |

RESULTS 保留 `LOGICAL_UNIQUE_PANEL_PROJECTION_NOT_PHYSICAL_EXECUTION_RECEIPT` 类型。它的 completed 和 252,034 Core 计数属于唯一逻辑面板；不能代表原主执行成功或累计实际成本。原 cold 的输入、期望、结果与真实 v2 main/cold/checker 阶段收据均保持原字。v5 只检查这些保存结果，不重新执行 cold。

原 source freeze 声明的 30 个源对象及 freeze 本身、六个角色的 F32 字段、admission 和原 qualification、六个场景、固定种子顺序与 12 道收益门全部绑定。准备阶段仅做文件、JSON/ZIP、固定身份和源码 AST 检查，不导入 NumPy 或模型，不调用数值参考。

实际消费路径不依赖 panel 是否位于 v2_root 内。准备阶段逐项加入实际 panel 的 13 个文件：RESULTS、EPISODES、SOURCE_FREEZE、COLD_INPUTS/EXPECTED/RESULT、ADMISSION、3 个 NPZ 中的 6 个角色字段及 3 份 qualification。原 30 源、原 freeze、存在时实际 Python 包父初始化文件、全部 adapter 源与两个根索引也显式加入；按 resolved path 去重并合并角色，路径别名的 byte/SHA 必须一致。最终 freeze 保存 required_consumer_paths，执行入口每次核验其均被绑定；实际 V/A/C 的 __file__ 必须指向固定父源。

为避免实际读取未绑定的 .pyc，prepare/owner/worker 在任何任务 helper import 前禁写 bytecode 并拒绝已有任务缓存；父源缓存也在准入和执行入口拒绝。这不删除缓存或改动原文件。owner 与 leaf 安装针对 frozen task roots 的 Python open-event 检查：未绑定的任务输入读取、对已绑定源或输入的写入都会拒绝并计数。仅允许新输出、独立 hash 参数校验的 freeze/review 元数据，以及目录 fsync；路径判断同时考虑原路径与 resolved path。它不是全系统 syscall 追踪，不把解释器/库/OS 文件、已继承整数 fd 或 native 内部 I/O 冒称全部观测。原 V/C/A 项目文件读取入口已逐源核对，均落在显式绑定集合；报告分别保存拒绝计数和已绑定 open 次数。

## 3. 保留全部原科学规则

`extract_rules5.py` 从原 verify 函数生成独立副本。只插入四种钩子：字段绑定、每对开始、每行完成、每家族完成。删除这些独立表达式后，完整函数 AST 必须与原函数精确相等，涵盖所有输入前提、六家族循环、最终断言、异常处理和 finally。派生规则与 AST 证明在执行前写入并冻结。

新函数在原模块 globals 的独立字典中运行，不改写原 V、C、A 模块或文件。唯一数学核替换是 `stored_readout`，在原 C.load_fields 得到六个真实只读对象后，绑定原字 dyadic 工厂。原 exact_joint、PCG64 重构、known-process 参考、特征/消融、bootstrap、修复/回退计数、12 门和最终 source/admission 复查均保留。

每个有限二进制浮点数的精确分数分母为 2 的幂。固定字段缓存共同分母整数系数；设计向量也仅作精确整数移位。score、48 个差权重、原 gamma99*双行绝对尺度+TINY，以及 observed 误差断言，与原 Fraction 核在有效域逐项相等。每次调用仍检查字段对象、shape、dtype 和完整字节。没有放宽误差界、舍入权重差或选择候选。

原合成夹具的 36 例、1,800 项精确等式和真实外部 exit 0 作为已保留的组件证据，具体来源在 DYADIC_PROVENANCE.json；本次没有重跑夹具。此核只用于固定保存字段，不能替代 native shadow 中真实 target 的 parent/staged/restored 读出。

## 4. 明确的新工作量

| 操作 | 新增实际目标计数 |
| --- | ---: |
| exact_joint 完整参考历史 | 1,536 |
| 整数参考事件更新 | 122,880 |
| 整数参考 hypothesis 更新 | 1,474,560 |
| 固定 PCG64 历史重构 | 1,536 |
| 固定 bootstrap 重放 | 6 |
| 原读出包络检查 | 24,576 |
| 完成的镜像对证书 | 768 |
| 完成的家族统计证书 | 6 |
| 新独立种子、新科学样本、模型/Core/cold/训练/LP/拟合 | 0 |

本次没有镜像参考省略：两条历史均运行原 exact_joint。所谓新样本为 0，不表示 RNG 构造或确定性重放为 0。校验器读取已有合成标签与原数据，真实业务标签访问为 0。

成功全量运行的显式 RNG API 分账可从原控制流精确推出：1,536 次历史重构各调用两次 random 和一次 uniform，共 4,608 次方法调用，返回 33 × 122,880 = 4,055,040 个浮点随机值。六次 bootstrap integers 返回 6 × 2,000 × 128 = 1,536,000 个整数值。显式 Generator 与 PCG64 构造各 1,542 次，三种方法合计 4,614 次；原报告另调用一次 uuid4 生成元数据身份。底层 raw PCG64 word 消耗、库初始化与 OS 熵请求未插桩，记为未知，不能写 0。这些是已完成原控制流的 API/返回值计数，不冒充底层 bit-generator trace。失败时只用已保存 pair/family 进度给已知下界和未结算范围，不套用成功全量计数。

q 阈值仍为原 binary64 1e-12 的精确分数。观测到的全局 q 最大误差和实际遍历得到的最大 readout 包络单独保存；后者不是重新宣称存在旧 v4 的全局 observed max，也不是旧前缀的保守上界。

## 5. 中断后的可恢复证据

每对开始前独占创建 intent，完成两条原规则后独占创建 pair certificate。证书包含实际累计参考/读出计数、q 最大误差的精确十六进制分子分母、实际 readout 包络最大值、decision ambiguity 与输入身份。每个文件 flush、fsync，目录也 fsync，并读回核验。

每家族全部原统计验证完成后另写 family certificate，保留完整配对进度和已完成的 bootstrap 数。pair 完成不表示家族统计已完成；q 容差与全局收益门在原最终规则中判定。任何失败只能保留真实进度和末对尚未结算的工作范围，不能自动重试。

原规则新执行报告仍含其 legacy schema 与新生成 UUID，文件明确命名 ORIGINAL_RULES_NEW_EXECUTION_REPORT。对外资格由 v5 typed NUMERIC_COMPLETION 和真实物理 owner/external 收据表达，不伪装旧 checker 成功。

## 6. 资源、时限与 ownership

正常 HeptaRuntime Colab/Kaggle 资源优先。22:47:20 UTC 的正常 host_list/effective_config 只读调用仍返回 tunnel_client_not_seen。没有改 profile、创建 cloud job 或上传私有数据。LOCAL 后备必须在执行前重新通过可用内存和 CPU 元数据准入；旧主机时点不代替新准入。

新科学预算 120 秒。叶子绝对期限为 117 秒，预留 3 秒清理；包含 Popen、所有 leaf imports、数值运算、证书 fsync 和 reap。CPU soft/hard 110/115 秒，单 CPU affinity，nice 15。timeout helper 与 owner 各 64 MiB soft AS，leaf 384 MiB hard AS；三进程地址空间上界合计 512 MiB。leaf 禁止额外进程和网络。

独立 outer 成功预算 180 秒，从 launcher entry 计，先写独占意图并 fsync，再按同一绝对期限重新计算 GNU timeout 的剩余秒数。失败可使用最多 2 秒 kill grace，超出成功期限必须失败并记录实际耗时。叶子继承 owner PGID；Popen 注册前屏蔽停止信号，句柄归属建立后再解屏蔽，finally 终止并 reap。三个管理函数 AST 与已审核 v2 原函数相同，v5 在已 reap 后重置停止标志，恢复外层截止保护。

source/data/env freeze 和独审 SHA 必须在唯一派发前核对。已存在 output 或 archive 会拒绝。真实外部工具退出码仍是必要证据；仅有 OWNER_TERMINAL 文件不构成进程正常退出证明。

## 7. 结果与保全

数值审查完成与模型收益通过分开记录。即使数值规则全部通过，原 high-hazard 两门若仍为 false，就继续保持两候选未通过全门，生产采用为 0。审查不调门槛、不改变样本、不重选候选，不从数学正确推断真实交易收益。

输出保存新实际计数、全部逐对/家族证书、原规则报告、物理阶段结果、源/输入冻结和独审身份。stage archive 与 owner terminal/外部工具返回分开保全，避免自引用哈希。成功或失败后及时上传完整证据 Library，并将可公开的源与小型计账提交原研究分支；不依赖临时盘作为唯一副本。
