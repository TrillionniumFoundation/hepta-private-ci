# V5：固定 wheel 闭包与一次离线安装

## 当前结论与真实前件

本件是新环境准备源码及请求的静态冻结，尚未执行 V5。模型、首 12 个 encoder forward 及任何训练均未执行。
ROOT 实际元数据任务 `1a289f11e3e-774e-5d0a` 已 exit 0，37.954535 秒；112477 B 原 stdout 的 Git 为 `604b926f698ea01cf91c3df9a8b420cf1a2a66ed`，SHA256 为 `3433c17dcd3227874871c29297f5e015c2eaccb33bf62028024d5b9f84b2653c`。
本作者完整读取此 JSON，按实际字段派生锁：38 包、14 个既有依赖、24 个新 wheel、55350765 B 公布 wheel 总量；metadata_complete/dependency_closure 为 true，failures/dependency_violations 均空。
62 个原元数据/API 文件共 970959 B；它们的公布 wheel SHA 在这一步尚非实际下载 body 的核验，也不证明包间 ABI 或模型运行成功。

## 为什么另开 V5

V4 实际失败 receipt 为 13624 B，SHA256 `7911377d306e8d9b35f0efea6797d73301e648ecdecb36c170c03aac4184c764`，任务 `1a289d4b509-774e-5be4`。
本作者全文读取该 receipt 和原 5531 B resolve stdout；V4 14 个依赖的 16608 个文件、839264166 B 已按 RECORD 完成逐字验证复制，但 resolve 在 360 秒命令期限停止。
完整 stdout 显示已浮动选择 Typer 0.29.5、pydantic 2.14.4 链并拟升级 typing-extensions；实际停于 Transformers 12.6 MB wheel 下载，尚未完成 resolution report、install 或模型步骤。
因此 V5 取消浮动 dry-run 与随后重复下载，改用这次真实 METADATA 闭包锁定 Typer 0.16.0 等 24 个 wheel，并锁住所有 14 个复用版本。
V4 原件与失败事实保留；不重发 V4、不扩大其预算、不把 metadata 成功说成环境成功。

## 固定输入与部署顺序

最终源码为 `prepare_environment_wheelhouse_v5.py`：491 行、27823 B，SHA256 `625a5bd30a70b07deaef756644e3b8b933e3e0f42b7eecfb582a756c969622e4`，Git `f339243012fe0b7375f57d26f5718e371c3d6f5b`。
锁为 `FROZEN_WHEEL_LOCK.json`：53917 B，SHA256 `c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621`，Git `428f7aa039ed5ad9874e94c6322aece579628b19`。
完整 lock SHA 嵌入源码；源码运行入口另核 ROOT 传入的完整 source SHA。锁是从真实 observation 和真实 V4 RECORD 身份派生的声明，实际 wheel body 校验在下载后完成。
正常 H 以 expected_version=absent 分别创建 flat 源与 lock，再用固定 ENVIRONMENT_PROCESS_REQUEST 单次启动；所有写入、执行和实际回执接收均归 ROOT。
新目录为 `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v5`，存在即拒绝，不覆盖任何旧环境。
普通已观测解释器固定为 `/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python`，Python 3.12.3；新 venv bootstrap pip 必须为 24.0。
lock 采用 O_NOFOLLOW、普通文件/262144 B 门、读取前后 dev/ino/size/mtime/ctime 和全 SHA 检查。无新 metadata HTTP 请求。

## 14 个既有依赖的真实性边界

先核每个 distribution 自身两组件顶层 dist-info/RECORD，必须与真实 V4 的各自原始 bytes/SHA 完全相同。
保留逐条 canonical 路径、重复拒绝、普通文件、O_NOFOLLOW、旧源前后 stat、RECORD SHA、独立新副本完整 SHA、临时文件再原子发布；全部 vendor 数据仍走原门。
每包自身 METADATA 的新副本还须与本次 metadata gate 对应的原始 bytes/SHA 相同。
仍跳过原 console scripts 和 pyc。唯一外部 documentation 排除是原实际诊断支持的 SymPy man 文件四元组；不访问该外部文件、不泛放行路径。
仅取消每个复制文件的 fsync；保留 flush/close、独立新副本完整 SHA、每包 ledger fsync。明确不声称掉电持久性。
本门证明当前安装字节符合已冻结 RECORD，不证明旧 wheel 归档的外部真实性，也不声称所有旧 console scripts 均被复制。
14 个版本固定不变，新 wheel 中一旦出现复用包名即拒绝，因此不重新下载 Torch/TorchVision，也不允许浮动升级 typing-extensions。

## 24 个新 wheel 与真实安装链

锁逐项记录实际 wheel URL、filename、version、bytes、SHA256、原 METADATA bytes/SHA、Requires-Python 和完整 Requires-Dist 字串。
源码先以旧已观测 pip 24.0 的 vendored packaging 检查本机 wheel tags、依赖 marker 与整个 38 包版本闭包；无 URL dependency 或额外未满足依赖可进入。
网络输入仅锁内匿名 HTTPS files.pythonhosted.org 原 wheel URL，无索引查询、无 .netrc 或 keyring，保留正常系统路由；不读凭据或隐藏缓存。
`03_download` 用正常 pip download、--no-index、--no-deps、--only-binary=:all:、--require-hashes、--retries 0；仅 24 个缺失依赖各一次完整获取，最大 wheel 29627860 B。
pip 的 download 内部仍有正常解析逻辑；这里消除的是浮动依赖求解及 dry-run 后再下载，未假称 pip 完全不运行其 resolver 代码。
wheelhouse 的文件名集合必须严格等于锁；每个普通非 symlink wheel 先核完整 size/SHA256。
随后打开该已核 wheel，要求唯一顶层两组件 .dist-info/METADATA；其 bytes 和 SHA 必须逐字等于原 metadata gate 声明，再精确核 Name、Version、Requires-Python 和所有 Requires-Dist 字串并留原文。
全部通过后才生成本地路径 hash lock，执行 `04_install --no-index --no-deps --only-binary=:all: --require-hashes`；安装不进行额外网络依赖解析或源码构建。
然后正常 pip check；最终 distribution 集合严格等于新 24 + 旧 14 + bootstrap pip，各版本精确匹配。
保留原 Transformers 5.19.0 固定发布 commit 及十个实际安装源码 Git object ID 检查；inventory 仅读包 metadata/文件，若发现 torch/transformers/av/numpy/PIL 被导入即拒绝。
源码无需安装或导入模型，准备成功也不等同 encoder 成功；原首 12-forward worker `addcc972aa8efa5e0e042fc5db1e13fa235c9ec8` 保持不变。

## 资源、失败与完整接收

ROOT 请求仍为独立业务 900 秒、4 GiB memory cgroup、100% CPU、nice 5；不是 Colab profile 变更，也不继承旧小任务额度。
源码核实际 cgroup v2 叶节点和可见祖先；至少 16 GiB 即时空闲观察，不等于容量预留。已有 RLIMIT_FSIZE 须足以容纳最大新 wheel，未调用 setrlimit。
内部 840 秒是命令入场与循环检查点期限，最终日志 hash/receipt 发布仍受实际 900 秒外层；不能声称严格整个 Python 进程 840 秒结束。
venv 60 秒、layout 10 秒、download 360 秒、offline install 360 秒、pip check 20 秒、inventory 20 秒，且每次命令还受剩余 840 秒期限。没有自动重试、resume 或第二个 resolver。
owned 子进程各自独立 process group；正常与异常均在原 2 秒清理窗核 group_absent，未确认清空则禁止后续命令；保留 timeout、returncode、stdout/stderr 和原错误。
记录 parent 与已 reaped child CPU 分量及合计，Linux maxrss 各自报告且不相加当同时 RSS。
证据目录既有文件在最终 receipt 写入前作 8 MiB 事后观察门；随后 receipt 独立最多 2 MiB。不能把整个目录谎称硬限 8 MiB。
wheelhouse、venv 留在 desktop；不向当前本地容器传输权重或 wheel。阶段小原件按实际 receipt 声明完整接收后再准入下一阶段。
任何失败均保留已有日志、复制 ledger、partial wheel 和 receipt；部分文件没有自动转成成功身份。外层硬取消仍可能没有最终 receipt。
成功必须由真实正常 H 终态、完整环境 receipt/runtime_lock、各证据 size/SHA 与 pip/源码门共同确认，所有实际 acceptance 在执行前保持 false。

## 独立审查和原件范围

本作者仅做静态全文、原数据解析、文本差分与身份哈希；未执行本候选、AST、包安装、模型导入或 H。
原元数据源码 peer 为 `ee59017e7231cb019c26f3b80f44f44dc33bcc09`，V4 narrow peer 为 `79dc97eaabf22d0c939de521de75c29230649535`；二者各自范围保持，不能替代 V5 新源码审查或实际终态。
V5 全文及锁已交 repo_audit_v2 独审。若需修改源，必须冻结新 SHA 并更新请求，不改已经启动的旧身份。
