# 真 crate 隔离编译及八例资格：固定执行合同

## 当前状态

本包仅编写和全文字节核对。没有运行 Python 候选、AST、Git、Cargo、Rust、测试、模型或 H。
实际 owner 候选仍是原 candidate_v1；其已读十个 hunks为 +56/−1，两件新增 Rust 不变。
原 40 个 Python exporter 例不提供 Rust 编译证明。这里的八例也不提供真实 decoder、physical MAC、完整策略或反事实覆盖证明。

## 第一阶段：仅字节物化

唯一仓库为 https://github.com/TrillionniumFoundation/hepta-private-ci.git，
提交固定 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655。
正常 Git 自身可以消费现有认证；脚本不打开、打印或复制凭据、个人 .git/config 或 token。
未经新增安装或授权，认证失败即保存原命令失败；没有后备账号、URL、重键或自动重试。

完整 codex-rs 原子树为 10,450 文件、110,200,197 B；另保留根 .cargo/config.toml 347 B。
本选择因此为 10,451 文件、110,200,544 B。完整 Cargo.toml、Cargo.lock、220 个 Cargo.toml、
所有原 workspace member、third_party 路径补丁均保留。没有删减 workspace 或 mock 依赖。
Git connector 的完整递归 tree 已检查 truncated=false；这只是完整库存，不代表全部源码人工审阅。

先正常 ls-remote 留当前远端观察，再 fetch 固定 commit 的 blob:none 树。
固定 topology 与带尺寸全部 rows 的两个 SHA、完整文件数和字节数必须一致。
随后只对选择中的 10,322 个唯一 blob 作一批明确的 --stdin 请求；
GIT_NO_LAZY_FETCH=1，不启动隐式逐文件拉取；脚本不发出取消过滤的备用请求。
首次 fetch 成功后、任何选定 blob 获取之前，完整读取并核对保留 stderr 的实际长度/SHA/双 EOF，
若含 Git 的明确忽略 filter 警告则拒绝。再由同一 owner 作一次本地
`cat-file --batch-all-objects --batch-check=%(objectname) %(objecttype) %(objectsize)` 枚举，
该 argv 的 format 实际是一个完整参数，不经 shell；不传任何输出过滤选项。
完整 inventory 与该命令 stdout 的长度/SHA/EOF 相等，每条为严格升序且唯一的 SHA1/type/size；
全部已接收对象必须只有 commit/tree，且包含固定 commit。blob/tag/缺 commit/坏记录/不完整流均拒绝。
此门检验接收到的新对象库，不能证明服务端事前接受 capability，也不能追回已发生的网络量。
不支持 filter 的服务器可能先发送未过滤对象；警告或类型门失败时保留原请求、对象库和费用，
不继续选定 blob 获取，不重试。明确 blob 请求本身失败也保留原错误，不换账号或 URL。
原三次允许联网 Git 调用保持；新增一次本地枚举，没有协议 trace、凭据或个人配置读取。
Git 对象库每秒采样及最终上限 1 GiB；这是采样磁盘界，不伪称网络协议的实时字节硬帽。

原已审 BlobSink 整个类逐字复用；校验每个 Git blob header/type/size/hash。
原 LICENSE 链接保留其 Git 内容并核最终 containment；不执行 checkout filters 或仓库脚本。
原源树全字节检查后，三个文件按十个精确 hunk 应用并核整个候选 SHA；两新模块要求原先不存在。
补丁后 10,453 文件、110,221,293 B；整个树在成功收尾再次完整读回。

## 原锁文件与现有依赖

原 Cargo.lock 1,525 package 记录不改。Linux 三真实 crate 正常依赖加被测 crate dev 根的保守锁边闭包，
包含 106 registry archives 及 getrandom 0.2.17 路径补丁；保留 optional/其他 target 边，不伪称 Cargo 实际 feature plan。
已有 filename 观察找到其中 102 archives，显示值的保守大小和约 15.3 MB；没有把显示 KB 当精确 SHA 证明。
四个未见 archive 为 r-efi 5.3.0、wasip2 1.0.2+wasi-0.2.9、windows-sys 0.59.0、wit-bindgen 0.51.0。
它们位于已知 EFI/WASI/Windows 分支，当前不能据此断言 Linux 构建缺件或已齐全。

preflight 从已存在缓存复制并逐个核 Cargo.lock checksum，记录缺件，不下载依赖。
为原 workspace 的离线解析，仅尝试固定锁中 1,155 个 registry 名称的 sparse index 缓存。
原 index 公共 config 须是 crates.io，auth-required 不得为真。其他个人 Cargo config/credentials 不读取。
五个固定 Git 源的 FETCH_HEAD 已与原锁 rev 全文核等；只复制其 objects/refs/HEAD/packed-refs/shallow。
不复制原 Git config、credentials、logs；不允许 alternates；新 config 只含固定公开 origin。
每个固定 commit 的原文由正常本地 git cat-file 返回，再独立核 commit 对象 hash。
未验证存在的 checkout 不被假造：一次有界名称查找触及 10,000 entries，
coverage_complete=false、0 匹配；这不是不存在证明。

依赖复制总界 384 MiB、60,000 regular files、20,000 directories；单 sparse index 8 MiB、
单 registry archive 64 MiB、单 Git pack 256 MiB。缺少 index/archive 的精确名单保留。
Cargo 真正离线 resolution 之前，本阶段不声明可编译；缺项由原 --locked --offline 拒绝，不放宽原锁。

## 工具链及隔离范围

固定 /home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu 的 rustc/cargo；
不用 rustup shim，不下载或切换工具链。两二进制及固定原安装 manifests 已有实际完整 SHA。
preflight 为 manifests 声明的 host compiler/std 文件和列名 native 工具创建实际逐字 profile；
新 profile 的真实原件/H0须由 Root 审完后绑定第二阶段，不能用 null 或未来值通过。
native linker/CC 固定已装 gcc-13；原仓库已定义 ci-test，优化仍 0。
列名 compiler/native 输入首末 hash/自然 metadata 同一。不把该有限列表称完整 OS hermetic 证明。

独立 CARGO_HOME 只含上述缓存复制，原缓存不写；原 workspace/Cargo/BUILD 不改。
Cargo 的所有 checkout 外 ancestor .cargo/config{,.toml} 必须自然不存在，只有已固定仓库配置可用。
新缓存与 target 同在 execution_assets_v1，原 owned_command 对其作 2 GiB 磁盘采样/最终门。
该 helper 原来就拒绝受监视目录中的 symlink；没有为 Cargo 静默放宽。
原源树唯一 symlink 位于 checkout_v1，不在这个工作输出监视范围。
CARGO_HOME 的新 registry/src、Git checkout 和编译结果属于正常 Cargo 工作，不能冒称只读零副作用。

## 第二阶段：一次真编译，八例真执行

BUILD_AUTH 必须绑定本包 SOURCE_FREEZE、第一阶段实际 RESULT bytes/SHA、
精确正常 H 请求、整数 exit0、complete/durable/terminal/bothEOF。
不能只用 passed=true 或 connector 布尔替代真实 H0。未执行前模板字段保持 null。

先以同一实际工具链运行 rustc/cargo --version --verbose，要求 1.96.0 和实际 host。
然后唯一 Cargo 命令为原工作区：
cargo test --locked --offline -p codex-hepta-ndu --lib --no-run --profile ci-test
--target x86_64-unknown-linux-gnu -j 2 --message-format=json。
它会编译真实 target crate 的 lib tests 和依赖，不运行整个 crate 的旧测试，也不编译完整仓库 target。
Cargo JSON 必须只有一件匹配真实 lib.rs、lib kind、test profile 的 test executable。
记录整个实际二进制 SHA，单独执行固定新模块过滤器，--test-threads=1、无颜色。
八个实际测试名字和唯一 8 passed/0 failed/0 ignored/0 measured 终态全文核对。
原 CASE_PLAN 的 10 instances/82 events 是该测试设计的静态范围，不冒充额外运行仪表。
整 source tree、原候选及入口、compiler profile、原缓存输入与复制、auth/result、测试二进制全部末核。
任何编译失败、缓存缺项、测试失败、未运行或晚期检查失败均非成功；不替换模块继续。

## 上限与失败证据

两阶段各程序主体 540 s、收尾 580 s、外层 H 600 s、CPU 200%。
字节阶段 H 2 GiB；编译阶段 H 4 GiB。每阶段开始至少 4 GiB 空闲空间。
固定源码 bootstrap ≤64 次、4 MiB 返回；随后 Python 自有读 ≤8 GiB/200,000 calls，
自有写 ≤1 GiB。BlobSink 流与副本、Git/Cargo 内部 IO 和 stdout/logs单列，不伪装为该 Python 读账。
compiler profile 原件集合 ≤2 GiB；选中 source blob ≤2 MiB；整个源树 ≤128 MiB/12,000 files。
元数据单件 ≤32 MiB。Git source流约110 MB走 sink而不复制一份 stdout。
新增枚举 stdout 沿原单命令 16 MiB、stderr 8 MiB；每条最少48 B，故最多349,525条，逐条检查原deadline。
既有 fetch stderr 的一次完整复读最多8 MiB、9次 block/EOF读，计入原8 GiB/200,000账；不提高该帽。
新增本地枚举的实际流和磁盘采样沿原 owner 记录。filter_admission 保存已检查前缀和未完成状态，
不以未运行/失败的检查伪填通过，不把接收后观察标成事前网络界。
Cargo stdout/stderr各16 MiB；测试各4 MiB；两个version各64 KiB。
原 owned_command 保留首错、cleanup错、实际返回/保留字节、双EOF、leader ECHILD、
新建进程组消失及退出码。超流界时仅保留有界前缀，同时诚实记录实际返回总量；
这种失败不称完整流保存。它不取消、观察或终止任何原科学/provider job。

每阶段保存 PRE_RESULT.json 和 RESULT.json，完整读回后 stdout flush，再检查终态 deadline。
若 late finalization 失败，保留已写 RESULT，另写 FINALIZATION_FAILED 并返回1。
真正成功还必须有实际外层 H0；不能让旧 RESULT passed 掩盖末端非零。
源准入失败可能在创建业务 RESULT 之前退出；其真实 H/双流保留，不伪造完成结果。
所有新目录/稳定 key均 create-only；任何失败没有自动重放或变更旧材料。

## 仍未证明的事项

八例通过时仅说明真实 Rust 编译出的被动 owner 日志接口和八个有限行为。
完整 policy/law 真实性、信息结构 producer、真实物理 MAC、decoder 完成、
数值误差界和反事实覆盖仍是原八项缺口；本入口不会填成功记录。
