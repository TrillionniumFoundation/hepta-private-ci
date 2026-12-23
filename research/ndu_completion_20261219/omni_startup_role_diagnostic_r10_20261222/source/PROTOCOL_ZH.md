# Startup-role V3：有限路径链与独立角色取证
状态：SOURCE ONLY。R9 的真实 failed/1、正常 release/0、原源与全部失败保持不变；本稿不提交或运行 provider。
## 1. 来源与目的
父源是固定发布 64a549e870526c4ee5cad937ce6beb2349357e2a 的 V2，观察器 SHA bf1cd0684c14af82542a9e7c274570701129ba524d19c11a4001285d8ea8ecd0。
R9 只实际读取到 root-owned /usr/bin/python3 → /etc/alternatives/python3，随即 bounded_declared_link_chain 拒绝；未读取后者的 target、sitecustomize 正文或系统包来源。
V3 只增加两个确切读取路径：/etc/alternatives/python3 与 /var/lib/dpkg/alternatives/python3。后者是预声明的可选包管理元数据，不声称 R9 已观察到它存在。
解释器链的全部许可节点固定为 /usr/bin/python3、/etc/alternatives/python3、/usr/bin/python3.13；实际下一链接必须仍属于此集合，否则保存失败，不动态扩大集合。
本稿是依据已重新逐字核验的 V2 原件与 R9 原结果重建的新候选；丢失的早期 V3 临时稿未被冒称恢复同字节。
## 2. 三十个固定角色
4 个必需角色为 sitecustomize、site、os_release、python；另有 dpkg/status、24 个固定 info 文件与 alternatives/python3 数据库，共 26 个可选元数据槽。
顺序为 sitecustomize → site → os_release → status → 排序后的 24 个 info → alternatives 数据库 → python；这是有限固定计划，不遍历目录或任意系统文件。
sitecustomize 只接受 /usr/lib/python3.13/sitecustomize.py 与 /etc/python3.13/sitecustomize.py 两节点，且最终必须是后者。
site 只读 /usr/lib/python3.13/site.py；os_release 只接受 /etc/os-release 与 /usr/lib/os-release 两节点。
24 个 info 路径为四个包 libpython3.13-minimal、libpython3.13-stdlib、python3.13-minimal、python3.13，乘无架构后缀/:amd64，乘 list/md5sums/conffiles。
每槽记录 observed/missing/failed、进入/退出的节点索引和实际文件正文读取字节；任何角色失败永久保留首个错误，不能在后继成功时变成通过。
普通角色错误不阻止后继独立角色的有限读取；deadline 或总读取上限错误立即停止，剩余槽明确 not_attempted，不为凑满数继续。
只有可选文件初始 lstat 的 FileNotFound 可记录 missing；打开后或末次核验消失仍失败。必需角色缺失始终失败。
all_declared_roles_attempted 只表示 30 个槽已进入；collection_complete 还要求没有任何角色失败、总时限检查通过且空 pycache 未变化。missing 可选槽不是来源验证。
若新环境链出现未声明节点，相关角色仍拒绝；不能保证任意环境的所有真实链都可解，但该失败不再阻断其它已声明角色取证。
## 3. 不变身份与资源门
先固定 CPython 3.13.18、/usr/bin/python3 拼写、-I/-B 且启用 site；不加 -S，不删除/替换预载模块。最终解释器必须是 6,536,120 B/SHA dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f。
入口先复制 site/sitecustomize 的已有模块字段，不显式 import/exec 它们；记录其 origin、file、cached 与 loader 类型，不假定它们由本程序创建。
父目录逐层 dir_fd + O_DIRECTORY/O_NOFOLLOW、root-owned 且不可 group/other 写。普通文件要求 root-owned、单硬链接、不可 group/other 写、O_NOFOLLOW/O_NONBLOCK。
链接保留 readlink 原文及 lstat；拒绝越界、循环和特殊文件。读完目标后重新核每个已走链接；普通文件 descriptor/path 首末完整 stat 与正文长度均须一致。
开读前先检查 READ_BYTES + 初始 st_size ≤24 MiB；随后只读该精确初始长度，仍检查首末身份，避免为了探 EOF 先超额读一字节。
单件上限：sitecustomize 64 KiB、site 128 KiB、os-release 16 KiB、解释器 16 MiB、status 8 MiB、每个 info 1 MiB、alternatives 数据库 64 KiB。
status 只留四包最多 8 段原 paragraph；info 只留精确角色相关行、至多 16 行。保存官方包记录不等于其签名、SHA 来源或系统完整性已验证。
总正文读取上限 24 MiB；输出每个 JSON ≤2 MiB；仍保留原 provider 资源合同字段 max_artifact_bytes=134217728、max_output_bytes=8388608，并按 provider 字段定义执行。
35 秒 monotonic 时钟始于观察器首次进入，跨过其同 PID cache exec 共享；观察器进入前的 Python 启动及 payload 构建/解码不计入内部时钟，由外层 provider 的 60 秒 wall 约束。合作检查不构成阻塞 OS 读取的抢占保证；真实超时和进程组关闭由官方 provider 终态另证。
不调用模型、Torch/NumPy、ABI、安装、网络或包管理器；Python 启动本身与预载 sitecustomize 的副作用未被完整计量，不把候选计数当整个进程计数。
## 4. 输出、失败和后继
三个 artifact 固定为 startup_roles.json、startup_summary.json、startup_source_identity.json；provider stdout/stderr、actual exit、fetch 与正常 release 各自保存。
先保存已完成观察/中途节点与首错；写入异常、文件变化、身份差异或超时均非零。受输出上限或 I/O 失败影响时可缺结果，保留真实缺件，不能生成替代成功原件。
provenance_verified、production_admission、official_target_provenance_verified、startup_admission_granted 恒为 false。此稿只取证，不授权 /etc 或任何模型路径。
新运行时样本的观察不得倒填 R7/R8/R9 未保存的内容或原因；其后必须另与精确官方包/源逐字比对，仍不自动授予后继加载准入。
后置文件身份只证明观察时点字节，不自动证明 Python 启动时载入同一字节；实际预载模块和来源合同仍须单独明确。
## 5. 执行门
先根代理完整审阅并发布新观察器/协议/构建器，核实际源和 payload 字节，再确定正常只读 select 与唯一资源请求；当前没有新 allocate、submit 或候选执行。
若后续获准，仍使用原账号、T4 STANDARD、research-3600s-128m-v1；唯一新版本 key 和返回 UUID 另以实际响应绑定，不复用 R9 科学身份。
正常或失败后连续按原身份 status/fetch/release；UNKNOWN 只观察原身份，不换 key/账号或盲重提。
