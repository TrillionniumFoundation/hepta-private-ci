# 12-patch 原软件锁的独立环境供应方案 V1

状态：PREPARED_ONLY。已完成只读解释器/工具链/官方发行元数据调查；未下载任何 wheel、CPython 源码包或本轮 12 资产，未编译、安装、导入模型、执行 forward 或派发科学任务。本包供 Root 审阅后分阶段准入，不是已完成环境。

## 1. 结论与原门

ROG 的 /usr/bin 实际枚举得到 Python 3.12.3 与 3.14.4；python3 是指向 3.14 的链接。这个范围内没有 3.13.18，不能把另一版本解释器用于原科学锁。本观察不声称所有其他磁盘/前缀都已扫描。

原 R1 science tree 为 d5278511c91e0349eec79582ad37341433c20c0d。原 SOFTWARE_LOCK 1399 B / SHA256 834f679c544e2917d9ead0e729446678a81ede6f3f351493e9b9ceab35ef8836，完整原字节随包保留。它要求 CPython 3.13.18、x86_64、numpy 2.4.6、torch 2.14.1+cpu、transformers 5.24.1、safetensors 0.8.0、tokenizers 0.23.3。driver 还要求与旧 actual 的 software 对象完全相等及 little endian；三个实际类文件 SHA 与请求别名解析都属于同一个门，并在 finally 再核 software。仅版本字符串相等不够。

官方 CPython 3.13.18 发布页与目录给出了 source-only 发行，未把第三方可搬运二进制当作官方解释器。本方案从以下固定源码独立编译：

- URL：https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz
- 23,243,936 B。
- SHA256：abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68。

原五个包的精确官方 wheel 元数据均存在。Torch 取官方 CPU index 的 cp313-cp313-manylinux_2_28_x86_64 wheel；其他取固定 PyPI 发行文件。没有改用 CUDA 版、musl 或 free-threaded Python。官方元数据中不存在包/版本的假说在这轮证据下不成立；三个 Transformers 文件的实际字节仍需下载后检查。

## 2. 固定供应集

ENVIRONMENT_SUPPLY_LOCK_V1.json 列出每个文件的完整固定 URL、文件名、精确字节、SHA256、Python 门、依赖声明和元数据来源身份。REQUIREMENTS_LOCK_V1.txt 含 39 条精确版本及 SHA256，安装不得再解析出其他版本。

| 类别 | 对象数 | 精确下载字节 |
|---|---:|---:|
| CPython 3.13.18 源码 xz | 1 | 23,243,936 |
| 完整选定 wheel 闭包 | 39 | 252,711,020 |
| 原冻结科学资产 | 12 | 59,662,304 |
| 合计 | 52 | 335,617,260 |

下载总 body 上限固定 384 MiB，即 402,653,184 B。每对象至多一个 GET；原模型允许至多 4 次 HTTPS 重定向，其余来源无重定向，因此最多 56 次 HTTP open。一次失败立即停止剩余下载，0 自动重试、0 Range 续传、0 认证刷新。重新取得某个已失败对象须保留原失败并另行审阅，不能在同一次请求内隐藏重试。

12 个资产完全沿用原 PUBLIC_INPUTS_V1.json 的版本、SHA 和 URL，包括 6528 B factor、18432 B 独立 patch、原 metadata、六个 NPZ、固定 checkpoint。它们仅作为 opaque bytes 获取和校验，不解码 NPZ/safetensors，不读取任何新模型状态。

39 个 wheel 的声明元数据静态闭包有 49 条适用依赖边；633 条未选 extras 或不适用平台/旧 Python 条件的声明均保留在 DEPENDENCY_CLOSURE_V1.json。目标为无 extras 的 Linux x86_64、CPython 3.13.18。特别按这次实际版本声明保留 huggingface-hub 2.9.0 → httpx2 2.0.0 → httpcore2 2.0.0，以及 typer 0.35.0 → pydantic 2.12.4 → pydantic-core 2.41.5，未凭旧依赖记忆猜包。最终 pip check 与 wheel 内部 METADATA 检查尚未运行，静态闭包不保证全部运行时惰性导入。

五个原锁 wheel：

| 包 | 精确字节 | SHA256 |
|---|---:|---|
| numpy 2.4.6 | 16,633,220 | a7830bab239b79cda9c08c2da014761cafb48da6150e1da17ac06283f43b6089 |
| torch 2.14.1+cpu | 196,253,851 | 331fa474e26e428e2e6af1143b2fdab19cee492d7d21897b8899ce1c14755662 |
| transformers 5.24.1 | 13,556,588 | 505b39d3e45a3715f3acb81b858eb245ce1a462373b7f99e26f0dcd41ed4cd0f |
| safetensors 0.8.0 | 516,040 | fd6f3f93c9a0a7cc2788ee63fb763353d4bd2e89b0751bc78fcf7dda00bea774 |
| tokenizers 0.23.3 | 3,396,193 | 376851d22bcf9d650a5c3090bb83e6cf9e895fbf0595369fa4cd43c1f69b5f87 |

## 3. 已观察的主机条件

主机是 x86_64 / glibc 2.43，符合所选 manylinux tag 的最低 glibc 版本要求。实际发现 gcc、make、ar、ld、pkg-config、dpkg-query。已安装开发包包括 libc、OpenSSL、zlib、bz2、ffi、lzma、sqlite、uuid；具体版本在只读报告。libreadline-dev 缺失、libncursesw5-dev 未安装，因此 dpkg-query 返回 1；没有把它写成全依赖检查通过。本方案不安装系统包，构建是否能完成及所需标准库是否可用仍是后续实门。

statvfs 当时观察到 49,720,401,920 B 可用和 39,797,097 可用 inode。这不是用户 quota 的预留，也不保证开始供应时相同。开始时重新读取目标父目录容量；不足 6 GiB、create-only 失败或 EDQUOT/ENOSPC 都应停止并保留失败。

## 4. Create-only 布局和准入顺序

精确 private 路径已单独交 Root；公开只用 TASK_ROOT，basename 固定 pft971240-rankone-exact-env-v1。顶层必须不存在，mkdir 0700；普通新文件 0600，禁止覆盖/删除已有文件。只在本任务树写入，不修改系统 Python、现有 SDK、任何 cloud guard、owner、account 或 release-map。

STAGE_PLAN_V1.json 给出四个明确阶段、稳定 proposed key、精确 argv 和边界：

A. 单次取得 52 文件。逐文件 create-only .part、只允许 HTTPS 与固定来源、Accept-Encoding identity、计量 returned/written 字节和 prefix SHA；完整 bytes/SHA 通过才 fsync/无覆盖重命名/fsync 目录。失败和未完成前缀不成为成功输入。

B. 静态供给核验。重核完整 hashes，检查 wheel tags/METADATA/依赖闭包，首先从已验证的 Transformers wheel 读取三个 .py 文件核原 SHA。若这三项任一不符，停止，不花编译成本、更不改锁。安全检查源码 tar/wheel 路径、重复成员、类型和展开上限；本计划拒绝 symlink/hardlink/special members，不静默改写或跳过。此阶段不导入第三方模型包。

C. 编译官方 Python。新源码树中的 ./configure --prefix=TASK_ROOT/cpython-3.13.18 --with-ensurepip=install；然后 /usr/bin/make -j1 与 make altinstall。没有 PGO/LTO、free-threading、make test/regen、apt 或系统 prefix。使用来源于固定源码包的 ensurepip，不下载 get-pip。独立 prefix 不替换系统 python3。

D. 用新 python3.13 -I -B -m venv --copies 创建唯一新 venv；用它的 bundled pip 按 requirements 离线安装一次。精确 argv 同时使用 --isolated、--no-cache-dir、--prefix 指向本 venv、--no-index、--find-links 固定 wheelhouse、--require-hashes、--no-deps、--only-binary=:all:、--no-compile。随后仅 pip check、解释器/发行元数据、原三类文件 bytes/SHA 和 RECORD 身份核验。没有 pip 升级、--upgrade-deps、清空/重建 venv、系统包安装或隐式联网。

这些 argv 是供已审 owning supervisor 顺序调用的合同，不是一份已运行的通用安装器；执行前仍须冻结实际 supervisor/request，计完整终态。源包及 wheel bytes 不通过时不会尝试自动兼容。

## 5. 资源和成本

| 阶段 | Whole-tree wall 上限 | CPUQuota | MemoryMax/AS | CPU 限额 |
|---|---:|---:|---:|---|
| A 下载 | 600 秒 | 100% | 512 MiB | 每进程 60/90 秒 |
| B 静态供给核验 | 60 秒 | 100% | 512 MiB | 每进程 30/45 秒 |
| C configure + make + altinstall | 1200 秒 | 100% | 2 GiB | 每进程 900/960 秒 |
| D venv + 单次离线安装 + metadata | 180 秒 | 100% | 2 GiB | 每进程 120/150 秒 |

各阶段 nice15、CORE0；下载单文件最多 200 MiB，build/install FSIZE1GiB；下载并发1、make -j1。RLIMIT_CPU 是每进程限制，不能冒充 descendant 总 CPU 计时。CPUQuota 加 whole-tree wall 给出阶段的资源约束；实际 wait4/rusage 对每个已启动阶段完整保留，不盲加重复累计值。取得 handle 后由 owning supervisor 清理并记录终态；Popen/launch 无 handle 则明确 UNKNOWN，不重启同阶段或重复安装。

源码 tar 展开≤512MiB/20000成员；39 wheels 声明展开总量≤2GiB/100000成员，单成员≤1GiB。任务树 4GiB 是监督器每秒检查的停止阈值，并非已存在的硬 filesystem quota；轮询间允许超额，文档没有把它宣称严格总量保证。每文件限额与下载/解包门另行严格执行。四阶段 stdout/stderr 每个流≤4MiB，总 logs≤32MiB，receipts≤1MiB；超限使阶段失败并保留原有前缀及 truncation，而非删成 success 摘要。

供给成本独立于未来科学 600 秒。原科学仍保持 child450/460CPU、480wall、8GiBAS、outer550、完整88/1136正面验收及所有科学阈值。当前没有正常 hepta-compute local provider；新的 H CPU 运输必须有自己的 source/request/admission，不把它伪称原 Colab 请求或重试该已拒绝请求。本计划本身不调用 scientific driver。

## 6. 成功的确切含义与未完成门

当前是元数据供应方案通过静态闭包，不是环境已 ready。下载后 full hashes、三个 wheel 类文件 hash、官方源码构建、安装、元数据、实际类别名解析与 runtime linkage 都仍有失败可能。原 driver 的 EXACT_OFFICIAL_RUNTIME / SOFTWARE_AFTER 和原 parent/hidden/outside/native gates 保留；CPU/BLAS/平台不同即使包锁相同也不能预称逐位一致。

若后续取得的官方类文件与原 SHA 不同，记录精确不符对象并停止；不得改锁、替换类、接受近似 hash 或用新版本冒充旧实验。若最终只能另立环境，须另行冻结新软件和 parent baseline，而不是沿用本次资格。当前并没有这样的不可能性证据，所以不提前改实验。

## 7. 本轮真实只读成本与失败历史

六个小 metadata 进程（含一个启动后立即 NameError 的失败）没有下载大包或科学输入。五份有 HTTP 的完成记录共45次 HTTP 尝试、6,543,896 B 返回 metadata body、脚本内 elapsed 相加 140.98595192399443 秒；该相加不是整条流水线墙钟或 CPU。CPU/RSS 未从这些正常 metadata receipts 得到，保持 null；网页工具的时间/流量没有混入此数。

保留：首次目录 view SSH255；原进程未终态时一次空 stdout 样本导致本地 JSON 解析错误；最新依赖探索 URLError/RuntimeError/截止；pydantic 元数据一次 TimeoutError；首 closure 脚本 JSON null 被当 Python 名称，在 HTTP 前 NameError；R1 certifi latest TimeoutError；最后 certifi 已完成 job 的16384日志读取 INVALID_ARGUMENT，改4096只读原同job后完整990B EOF。它们均不是科学失败，也没有被后续成功抹去。原 Colab not_dispatched 和 Kaggle 401/not-ready/remote_effect_unknown 原事实继续保留，无新认证尝试。

完整原请求/终态/日志/脚本在 private Library 包；公共只保留无账号/会话信息的观察投影与源身份。文件名含 private 不代表 Git 仓库访问受限，因此原 transport/private 日志没有写入公共 Git。

## 8. 官方来源与可复核入口

- CPython 3.13.18：https://www.python.org/downloads/release/python-31318/
- 精确源码目录：https://www.python.org/ftp/python/3.13.18/
- 官方 Unix 构建说明：https://docs.python.org/3.13/using/unix.html
- 官方 configure 说明：https://docs.python.org/3.13/using/configure.html
- 官方 PyTorch CPU index：https://download.pytorch.org/whl/cpu/torch/
- PyPI 固定发行 JSON：https://pypi.org/pypi/{name}/{version}/json （锁中逐项给实际 URL/SHA）
- pip 哈希安装规则：https://pip.pypa.io/en/stable/topics/secure-installs/

这些官方来源支持发行/构建/安装规则；本任务是否执行及其结果只以原实际 receipts 为准。无性能或泛化结论。
