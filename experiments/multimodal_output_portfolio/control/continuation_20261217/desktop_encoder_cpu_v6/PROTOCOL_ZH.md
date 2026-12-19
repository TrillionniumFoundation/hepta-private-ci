# Desktop encoder 环境 V6：固定 URL 并行下载
## 范围与实际前史
V5 的环境 source f339243012fe0b7375f57d26f5718e371c3d6f5b 保持原样。
V5 原失败 receipt ba800aba5db6373b29471a851e9e05befd18e393：14 包复用已完成；03_download 360 s 超时、清组已确认；没有安装或模型执行。
V5 轮文件诊断原 job 1a28a17147f-774e-5e7f 已由 ROOT 正式 retire_unobserved；历史执行仍 unknown，禁止原请求重放。
V6 的 wheel_reuse_set 明确为 []，不读取 V5 tmp/wheelhouse，不迁移、不声称那些轮文件存在。
V6 是独立新目录的新环境准备，保留原 900 s H 外层、840 s 父命令/检查点、360 s 下载阶段、4 GiB、CPU 100%、nice 5。
作者只写源码和纯 IO 身份闭包；0 候选 AST/import/执行、0 新 H 调用/模型/训练/权重下载、0 ref。
## 冻结依赖
完整 wheel lock 428f7aa039ed5ad9874e94c6322aece579628b19，53917 B，SHA256 c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621，字节不变。
它来自实际 metadata receipt 604b926f698ea01cf91c3df9a8b420cf1a2a66ed：24 个固定新轮和 14 个既有包、38 包完整活动依赖闭包。
24 轮声明正文总量 55,350,765 B，最大 AV 29,627,860 B；正文 SHA、唯一文件名、固定 files.pythonhosted.org URL、内部 METADATA SHA 全部不变。
14 个旧包的精确版本、RECORD 身份、METADATA 身份和每个数据文件 SHA/size/stat 检查沿用 V5。
没有重新下载 Torch；不允许替换已复制的 14 个包，不使用浮动 resolver 或隐式缓存。
脚本与 pyc 原样跳过；SymPy 仅已证明的单个 man 文档四元组跳过，vendor 文件仍逐字核验。
RECORD 复制不等于完整官方 wheel 真实性；bootstrap pip/解释器也不在 24 轮官方锁中。
## 真正变化
父源码通过 9 处精确文本替换从 V5 派生；新 ROOT/schema/selfname/lock 路径，新下载器双层身份绑定，删除未使用 CPU_FILES 常量，并替换第三阶段命令。
copy_existing、read_lock、verify_wheelhouse、INVENTORY、资源观察和全部子进程生命周期代码不变。
父进程先对新 flat 下载器 O_NOFOLLOW/regular/stat/全 SHA 核验，再将同一 bytes 写入自己的 sources/download_wheels_v6.py。
下载器自己再次验证已核副本与冻结 lock，禁止调用其他 source 或复制未经核验候选轮。
六个实际阶段仍为：venv → layout → 一次下载子进程 → 离线 install → pip check → inventory。
03_download 用正常独立进程组执行固定 downloader，父 run() 对整组施加 360 s 与原 2 s TERM/KILL 及实际 group_absent 观察。
其他命令 60/10/360/20/20 s 保持原值，全部还受共同剩余 840 s 限制。
## 四线程下载器
最多 4 个网络线程，恰 24 个已冻结候选；每个 URL 最多发起一次 GET，无 retry、resume、Range、镜像、改 profile 或额外 provider 入口。
URL 限匿名 HTTPS files.pythonhosted.org，固定文件名，无账号/query/fragment；本次不跟随 redirect，拒绝时保留失败。
标准 urllib 使用正常 TLS/网络环境；不读取用户 token、cookie、.netrc、账户数据库、隐藏缓存或浏览器资料。
每个网络 open 使用不超过 20 s 的 socket timeout；360 s 是所有轮的共同窗口，不给每个轮单独 360 s。
本源的单调检查点不保证 DNS/内核 I/O 的严格实时结束；真正的整阶段界与清理由父进程 run() 保证，外层 900 s 仍由 ROOT H 实施。
首个失败设置共享 abort；未开始的候选保留 attempted=false，正在网络 I/O 的线程在下一检查点或父清理时退出。
每个目标使用新 .partial，边流式写入边累计 SHA；超出声明长度时拒绝写入，关闭后完整 size/流 SHA 正确才发布正常 wheel 文件名。
声明 55,350,765 B 是正常完整轮正文总量，不包括 HTTP/TLS header；EOF 检查在异常增长时可能多读取至多每轮 1 B，绝不写入该多余字节。
失败的 streamed_bytes_before_exception/streamed_sha256_before_exception 只是成功 write+hash 更新的累计，不冒充实际 retained partial 全文件身份。
各原部分文件保留；只有 ROOT 后续独立读取才能给失败 partial 真正全文件身份。
## 安装前的独立检查
下载子进程必须 exit0 且组已清；父进程随后重新完整读取 24 wheel，逐 size/SHA 核对。
父进程提取每轮唯一顶层 .dist-info/METADATA，逐字 SHA 与实际 metadata gate 对应原件相同才接受。
Name/version/Requires-Python/Requires-Dist 原声明顺序和内容进一步全等，不凭版本号替代闭包身份。
然后只执行本地路径 --no-index --require-hashes --no-deps install，再 pip check。
最后通过实际 importlib.metadata 和 10 个固定 Transformers Git 源针核安装；不 import torch/transformers/PIL/av/numpy。
只在 39 个安装包精确集合（38+pip）、运行锁、所有实际步骤和资源检查通过后 environment_prepared=true。
## 成本、原件与接收
父 stdout/receipt 保存实际命令、原 stdout/stderr、退出码、timeout、group_absent、来源与资源身份；child 每轮结果逐条 flush。
子进程硬终止可能只有已 flush 日志前缀，没有最终下载 receipt；不得以缺失 summary 猜成功。
单条下载 JSON 最多 131072 UTF-8 B、最多 25 条（24轮+summary）；选择 header 每轮至多4096 B。
源码不把这些日志限额冒充流式总进程输出或 HTTP 网络硬上限。
8 MiB 是最终 receipt 前 evidence 的事后大小门；其后最终 receipt 另有 2 MiB 门，不能合称完整目录硬 cap8 MiB。
逐个复制文件不 fsync，但源全 SHA/stat 与新副本独立全 SHA 保留；不宣称掉电持久性。
最终父/reaped-child CPU 相加；各自 Linux maxrss 单列不相加。网络线程不等于四个 CPU 配额。
环境/下载子进程失败原件全部保留；无自动新任务或扩大预算。
## ROOT 的唯一执行与后继
依序 create-only 写新 parent、downloader、lock 三件，逐回执核固定 SHA；再唯一启动 ENVIRONMENT_PROCESS_REQUEST。
新 ROOT /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6，不写旧 v1..v5。
ROOT 按正常同 job 状态/游标/eof 接收完整 stdout、runtime_lock 和全部小 evidence，再冻结实际成功 predecessor 的两个 SHA。
只有那时才可绑定 V6 asset 请求；未成功前资产和首 12 forward 均不可派发。
首 12 科学 worker addcc972aa8efa5e0e042fc5db1e13fa235c9ec8 保持原字节，本准备不执行它，也不宣称 encoder 数值门已过。
