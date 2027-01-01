# 12 个独立 rank-one Cell 的精确软件 Actions 后备入口 V1

状态：SOURCE_ONLY，未创建提交或 ref，未触发 workflow，未下载供应对象，未运行 Python 科学程序、模型或旧资格。本包的 ADMISSION.json 明确 root_admitted=false。Root 必须全文审阅后，绑定一次新的 push 父提交、置 true 并同步该文件的 SHA 到 workflow；这不是原 Colab/Kaggle/H 请求的恢复或重试。

## 1. 固定科学输入与不变部分

原 R1 science tree 为 d5278511c91e0349eec79582ad37341433c20c0d。本包 source/science/ 的 16 件使用相同 Git blob 和 UTF-8 字节，包括原 protocol/freeze、router、driver、outer、七项依赖、config、software lock 和 cleanup。原 freeze 为 2,289 B / 3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46。

原 12 个绝对三行 patch、12 个索引 Cell 的几何和 64 个已暴露输入均不更改。只加载已冻结的 18,432 B patch bundle 和 6,528 B factor body，不做求解、RNE、半径调整或新 tokenizer 调用。一个父模型、每次一个真实 hidden 路由、同完整 50,304 × 128 head。teacher/free 的旧金标仅用于 hidden 与 50,301 个未编辑坐标，不强求新三行等于历史共享 W1。原 margin≥1、保持容差≤1/5000、argmax、真实递归 EOS 以及完整 76 字段父恢复分别保留。

原上限 88 forward / 1,136 reserved positions。早 EOS 等真实负面可以使实际调用为 80–88，不能填充调用来凑正面账本；所有正面门通过必须满足原 driver/outer 的完整判定。新 owner 只读原 outer 的完成记录，不另写弱化科学门。completed_with_failed_scientific_gates 可完整收取；执行错误、无柄 UNKNOWN、恢复失败或不完整归档不能标 completed。

## 2. 为什么是新的 provider 合同

原 Colab 明确 not_dispatched；Kaggle 的唯一 evaluate 保留原 401、not-ready 和 remote_effect_unknown。H 的 mkdir 与单文件 write 仅有未知回执，原环境 A/B 未派发。这里不访问、撤销、重建或复用这些请求。

本入口实际 provider 字段是 github_actions；不伪造正常 hepta-compute profile、控制器或云资源回执。原科学 protocol 中的 normal_profile 标签仍为历史不变字节。新的 owning runner 逐项施加其 CPU/AS/文件/时间边界，不能把该标签当作 Actions 已应用了 hepta 资源 profile。

动作目录在当前 RUNNER_TEMP 下，名称含固定新 namespace 和真实 run_id；所有目录及文件 create-only。没有旧主机路径、账号、认证刷新或用户凭据读取。只复制本包的源码，不复制整个仓库或历史结果目录。

## 3. 官方解释器来源及不能冒称的身份

已只读获取 actions/python-versions 固定 commit 955bee08215d4a64ebeed41119915bb55c1af231 的 versions-manifest.json，blob da5c27bfed40eba9f756f8d76f547dc630820144。它列出 exact 3.13.18、非 freethreaded、Ubuntu 24.04 x64。对应官方 release 为 3.13.18-40336726450，资产 python-3.13.18-linux-24.04-x64.tar.gz 的 API 身份为 102,778,317 B / SHA256 683005a1465d94d40045f6a1a6eb316885b5f08d3360f7922b44ef58a14a9eed。准备阶段没有读取该大包正文。

setup-python 固定 bb5e5575e12eb054fcabfc659449102a2e4d0c9d；mirror 固定到上述 manifest commit，而不是 main。已完整读 action.yml、find-python.ts、install-python.ts：action 可能使用匹配的既有 toolcache；否则从 manifest 下载并执行官方 setup.sh。该函数不比对 release digest。manifest API 与 raw 路线各有至多三次内部尝试，downloadTool 也不是本 wrapper 的无重试 HTTP 工具。不能因此宣称 Python 大包本轮已按 SHA 下载、setup 只有一次 HTTP、setup CPU/RSS 已知，或 Python ELF 与旧 Colab 相同。官方 API digest 只作为来源元数据，不冒充实际校验结果。

新 owner 记录运行时真实 executable、其 before/after SHA、base_prefix、Python/compiler、Ubuntu 的 os-release 身份与 ImageOS/ImageVersion。venv 使用该实际二进制的 copies；metadata helper 核两份 ELF 字节相同、版本为 3.13.18、CPython、x86_64、little-endian、标准 GIL/CP313 ABI。runner image 标签仍是平台维护的 image，不声称整个 OS 已冻结。

原 scientific software_identity 字典严格不变：Python 3.13.18；numpy 2.4.6、torch 2.14.1+cpu、transformers 5.24.1、safetensors 0.8.0、tokenizers 0.23.3；三个官方类文件 SHA 和 requested aliases（包括 Fast 别名解析到 GPTNeoXTokenizer）全部保持。真实类解析仍由原 driver 在模型分配前执行。任何版本、文件、别名或旧 actual software 不等都拒绝，不能把 metadata 安装成功当 native gate 通过。

## 4. 供应 A/B 与离线安装

复用原 env_supply_worker.py 的 29,123 字节，不修改下载、tar、wheel 或 class admission 逻辑。52 对象仍为 39 个 wheel、一个官方 CPython source archive 和 12 个科学资产；总实际正文期望 335,617,260 B，正文 cap 384 MiB，最多 52 body GET、至多 4 个固定模型重定向、最多 56 HTTP opens，串行、无自动 retry/range resume。

A 仍先取 Transformers wheel 并核三个原类文件，再继续其余对象。每个 .part 为独占新文件；全长/SHA/fsync/无覆盖提升后才可用。失败停余下对象，原 prefix 保留。B 重核 52 before/after 身份、39 份真实 wheel metadata/tags/Requires-Dist、三个类文件，按原规则安全提取 source archive。没有科学数组解码、权重访问或第三方包 import。

Actions 不编译 CPython source。该精确 source archive 保留在 52 对象中，同时提供其唯一 Lib/ensurepip/_bundled/pip-*.whl 作为离线安装器。新 venv 用 --copies --without-pip 创建；固定 runpy 片段只在 sys.path 首位加入已通过 B 的该 wheel，分别运行一次 pip install 和一次 pip check。不升级 pip、不安装到系统、不调用下载 resolver、不编译源包，不导入模型。安装命令使用 --no-index、--find-links、--require-hashes、--no-deps、--only-binary=:all:、--no-compile、--no-cache-dir 和固定 requirements。PIP_CONFIG_FILE=/dev/null；仅任务 HOME/TMPDIR、解释器 lib 路径与明确离线/线程环境被传给子进程，其他继承环境和 token 不传。

新的 metadata helper 在 -I -B -S 下只用标准库读取显式 venv site：恰好 39 份发行 metadata 和全部 RECORD 字节/行语法、五原版本、三个原文件 SHA。pip 不被安装到 venv，记录 bootstrap wheel 身份及版本。RECORD 元数据读取不冒充所有 target 文件再次全 hash；真实模型/alias 就绪仍待原科学入口。

## 5. 一次 owning 生命周期与成本

一个 Actions owner，最多七个直接 Popen：A、B、venv、offline install、pip check、installed metadata、原 native outer。原 outer 再拥有原 scientific child，恰一次调用。源码调用没有循环重试；任何阶段失败后停止后续阶段。

新 owner 用 Linux subreaper，开始时必须无任何已有 child；记录每次 Popen attempted/handle、所有实际 wait4 status/usage。清理只针对经父身份和 starttime 复核的直接子代，以 pidfd 发 SIGKILL，并回收后来被收养的本轮子代。没有用无柄异常推断零工作：attempted 无 handle 即保留 UNKNOWN，即使随后看不到 child；不会再派发同阶段。正常 primary 退出后出现未解释活子代也拒绝。没有主机全局扫描或按名称杀进程。

wait4 原记录全留。owner 已收取的原 outer wait4 可含其已等待子代，不能再把内层 scientific wait4 加一次。另列 owner self CPU、原 outer/child 原件、setup action/checkout/upload 时段；whole-tree 完整成本仅在所有已拥有子代终态并清空时给出。RSS 是记录的高水位最大值，不是整个树同时 RSS 之和。setup-python 框架 CPU/RSS/正文尝试未知，正常标 null，GitHub step duration 不是 CPU。

资源分开如下：

| 阶段 | 正常 wall / 清理 | CPU soft:hard | AS |
|---|---:|---:|---:|
| A worker | 600 s / ≤5 s 失败清理；内部585 s | 60:90 s | 512 MiB |
| B worker | 60 s / ≤5 s 失败清理；内部50 s | 30:45 s | 512 MiB |
| 四个离线安装/metadata 子进程共享 | 总180 s，deadline共享 | 各120:150 s | 各2 GiB |
| 原 native outer | 550 s观察；≤5 s失败清理 | 原500:510 s | 原8 GiB |
| 原 scientific child | 原480 s | 原450:460 s | 原8 GiB |

A/B/安装是单独供应成本，不藏进或冒称科学600 s。科学 envelope 仍600 s：准备≤30 s、outer≤550 s、失败清理≤5 s、打包≤10 s、保留末尾5 s收尾；最后 source/输入/receipt 的操作都受剩余 deadline 检查。晚观察终态或晚 receipt 不能预算成功。RUN_RECEIPT 若已写出但最后检查超时，则 FINALIZATION_FAILURE 明确覆盖其终态接受资格，不能忽略这个文件。

所有本轮拥有的 Python 工作进程一核 affinity、nice≥15；原科学还自己设置 Torch intra/inter-op=1 和 deterministic。AS 不是 RSS；本入口没有伪造 cgroup MemoryMax 或 CPUQuota。新 owner CPU1200:1260、AS8 GiB、FSIZE1 GiB、CORE0、NOFILE256；子进程有更小 per-stage 门，原科学 NOFILE128/FSIZE32 MiB 不变。磁盘起始需6 GiB available，任务逻辑字节监控4 GiB/1 s；这是监控门，非预留或硬 quota，越界可有轮询间隔 overshoot并失败留存。

GitHub job 上限36分钟；checkout2、admission1、setup3、owner26、seal1、upload各有限时段。它们不是科学预算的扩展，provider/framework步骤仍单列。没有 CI rerun、schedule、workflow_dispatch 或旧 suite。

## 6. 科学归档和失败收取

原 scientific输出总24 MiB、metadata1.5 MiB、每件上限、outer131,072 B等原门均不变。新归档采用流式 ZIP_STORED，包含全部本轮 native目录、16份原科学源、输入路径清单及原 outer stdout/stderr；不解 NPZ、不重算输出。ZIP cap26 MiB；逐成员完整SHA、长度、相同文件前后stat和整体SHA。成功fsync并无覆盖提升；失败保留 .part。源/供应输入不是通过重算来“恢复”。

本轮七阶段所有 stdout/stderr 合计4 MiB的额外运输门更紧，原科学日志门没有被抬高。owner记录512 KiB；manifest/intent等各64 KiB。后续 metadata-only delivery seal逐字hash有限原文件，要求主artifact总量再加640 KiB（delivery及小receipt副本预留）≤32 MiB，才允许完整上传。若本轮出现超限、未知子代或 seal失败，不能以部分目录称完整科学交付；只尝试保留固定小失败回执，真实缺口明示。

上传使用固定 upload-artifact pin、compression-level=0、保留30天。完整下载/安装工作目录不作为科学artifact重复上传。已核官方输入由原URL/SHA和完整供应回执绑定。A若留下唯一 .part，另有一个独立的 environment-partial artifact，≤200 MiB；这属于供应失败字节，不占用也不抬高原32 MiB科学artifact上限。该额外供应失败留存是新Actions合同的显式项。若Root不接受此额外留存预算，可以在准入前删除这个独立步骤，但必须把大prefix将随runner销毁的事实写入合同，不能仍称完整供应失败字节已保全。

上传动作仍可能失败；seal只证明待上传内容身份/容量，不证明远端artifact已经持久化。Root需实际读取 upload terminal、下载完整artifact并核原ZIP SHA后发布。runner突然终止、文件系统故障、外部取消或无柄 UNKNOWN 都可能留存不全，不能用摘要替换完整原件后给成功。

## 7. 准入、发布与历史

workflow只在固定 research 分支的全新 ADMISSION.json 改变时触发，run_attempt=1、contents:read、persist-credentials:false。先用系统标准Python做有限 admission/hash/event-before 验证，才启动官方setup。精确source freeze含24件（原16科学+新3Python+原worker/lock/requirements/software+来源绑定）；freeze本身另pin。随后再次完整核source及原freeze，不读取另一个分支的新版本。

准备稿 root_admitted=false、expected_before占位，故不可执行科学。Root最终需做唯一具体准入改动：fresh父提交、root_admitted、admission SHA/workflow同步；科学16件与52对象不改。只有Root创建commit/ref并推送。此prepared tree中没有生成实际结果或提前写通过。

本轮保留旧失败：Colab not_dispatched、Kaggle401/unknown auth effect、H source staging UNKNOWN、A/B0派发；C/D源码仍未执行。准备过程中仅源码文本/JSON、官方只读来源、SHA和AST语法元数据，无模型/数组/求解/资格执行。
