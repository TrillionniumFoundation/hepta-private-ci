# 真实 worker-host 借用视图验证与独立离线依赖副本（SOURCE ONLY）
## 1. 本包完成与未完成
本包新增真实 worker-host 构建、四路径和四 rustc 借用检查的有限入口；不采用 hepta-ndu 的旧测试二进制替代。
既有 wrapper 13 件保持逐字不变，生产变化仍只有 observed_path(&self) 对 control.observed_path() 的转发。
当前仅 source / 只读检查 / immutable Git blob 保存；没有执行 Python 候选、AST、Cargo、rustc、测试、H、模型或安装。
当前也没有新的依赖物化成功回执。因此 build 请求必须等待真实依赖 H 及其 RESULT/MANIFEST，模板中的空值不能通过。
## 2. 精确父源与借用边界
父源为实际 v5 已构建的 10453 文件 / 110221293 B 完整树，不以干净 Git HEAD 代替原 owner overlay。
父 RESULT 是 6025693 B / fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd。
新 checkout 独占复制整树，按原两个 literal patch 替换两个文件，并新增一个 tests 子模块；结果 10454 文件 / 110228477 B。
原 Cargo.toml、Cargo.lock、BUILD、owner 执行体及 native return 都不修改。旧 checkout / target / 错误回执不覆盖。
共享 view 和 slice 的生命期绑定 &self。只要共享借用的后续使用仍存活，不允许可变借用；NLL 可在最后使用后结束借用，不声称整个词法作用域都被锁住。
读取观察轨迹不认证物理 MAC、decoder 完成、完整策略 law、真实神经后端或 Native 的完整生产准入。
## 3. 先前缓存事实及新缓存范围
旧实际 v5 只证明 codex-hepta-ndu 的八例。原 1278 输入由 102 archive、1156 index 文件、20 Git 对象文件组成；另有五个固定 Git config。
原副本缺 tokio 1.53.3、tokio-util 0.7.20、insta 1.46.3 的 archive，不代表这些依赖在整机均不存在。
新只读查到个人常规 cache 的前两 archive：933090 B / ce3335fa71841cda333a58d7615b03901380ecf09d59b3296d21f8bbac0dde4e；
149783 B / e464cf451ba96ebfc6f9b6542f17ee8b8956e33f1e40d9690624e59d7a7f8a4b；完整 SHA 与原锁一致。
指定 insta archive 和指定 src/Cargo.toml 均报 FileNotFoundError；不扩大到其他配置路径。
常规 archive 目录完整文件名列表含 1196 项；仅文件名存在不能代替完整 checksum。src 大目录读取遇 SSH 会话拒绝，未据此推断源目录缺失。
新 LOCK_GRAPH 从固定 Cargo.lock 的 worker-host 根逐边遍历 1262 个包，无歧义：170 本地、1087 registry、5 Git。
这是包括可选、开发和其他目标分支的保守锁图上集，不是 Cargo 的精确 feature/target 解析输出；未改变实际 build 的默认 features。
全部 967 个 registry 名称已有原 index；全部五个 Git 包有原固定对象来源。实际 offline Cargo 仍可能拒绝环境/构建脚本/其他工具缺口，不能预填成功。
新 2268 文件输入 = 原1278 + 原五config + 985 archive。后者中837按只读文件名观察选择本地原archive，148按固定官方 URL 选择单次 GET。
15 个本机列表未列出的 archive 可直接复用原 owned cache，已经从 GET 列表扣除。
所有 archive 必须完整匹配原锁 SHA。不会临时换版本、换源、回退到个人凭据、从 registry/src 执行未认证文件或自动重试。
## 4. 依赖物化合同
dependencies 是独立的一次 Root 派发；不与 build 自动串联，不缩短旧失败历史。原缓存只读，新 CARGO_HOME 在 dependency_run_v1/cargo_home。
复制原1278与五config并核原回执来源；个人837只读所列 archive，完整 checksum 和首末 metadata 都要一致。
148 个 URL 全由固定公开 crates.io config 和锁定 name/version 导出。仅 HTTPS static.crates.io；无代理；拒绝 redirect 时以含原 fp 的 HTTPError 交 finally 关闭。
每 URL 至多一 GET，非200/内容编码/内容长度/字节帽/校验和/关闭失败均停止；完整原前缀与费用保留，不重复获取。
GET 上限148；每个阻塞 timeout<=15s；全部数据最多256MiB，EOF额外探测总至多148B；网络调用只允许在全局540s work门内。
复制/获取输入合计最多384MiB，单件64MiB；不解压，不编译，不安装，不跑包代码。
输入完整清单2268件、完整owned回读、所有本地输入首末回读、原cache两遍及原source首末全过才写 passed=true。
RESULT/H 仍需真实闭合；producer 的字段不能自证 H 完整终态。build 的 Root authority 另绑定真实 H 和两文件实际 pins。
此上集方案可能下载本目标最终不使用的平台包。它是明确有限的保守方案；Root 可先审查，不能把它称作最小 Linux 解析集或已下载。
## 5. 实际 build / 四加四
命令保持原 -p codex-hepta-infer-worker-host --test generation_execution --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j 2 --locked --offline。
唯一新 test artifact 必须来自本次完整成功 Cargo JSON，其 manifest/src/kind/profile 路径均精确绑定。
两份 extern rlib 同样来自本次真实 worker-host 和 hepta-ndu 的 lib artifact，要求唯一且同一 dependency 目录。没有猜文件名或复用旧二进制。
只有真实 crate 已构建成功，才执行 C01；只有 C01 正常成功，才依次接受 C02/C03/C04 的 E0502/E0515/E0594。
每个负例要求实际 exit1、原 owner 的完整 EOF / ECHILD / group gone、无 cleanup error、唯一相应代码及 frozen 第6行 primary span。
原 owner receipt 的 passed=false 和 child_exit_nonzero 保持原文；另行记录 finite expected rejection。依赖/类型/API/超时错误都不能冒称 borrow 拒绝通过。
运行过滤器为 observed_path_tests::，不加 --exact；必须四个完整预定名称各真实 ok，并有4/0/0/0完整 test summary；0 tests 必拒绝。
四 Rust case 只覆盖固定三状态/horizon1/预算3的原 driver fixture。静态总 driver4/validator3、owner events8和modeled units不改称物理测量。
任一步失败后不继续后续算法；已完成案例、实际命令与原 stderr/stdout/首错/费用全部保留。
## 6. 复用与资源
原 owned_command.py 7994 B / 37e918b99e0f92c78f813115a9936824f50ac8abe7b846b08204fe4bb1e4ec1d 逐字复用，不另造进程 owner。
原 prepare_cache / build_profile / cargo_disk / owned_cache 及四计划逐字复用；prepare_cache.prepare 不调用。
byte_inputs 仅改 SOURCE；run_stage 仅改新根、两阶段分派和受检模块列表。精确两文件5hunk补丁附后。
每个 H 固定600s/4GiB/CPU200；work540s、最终stdout后580s。build compile<=450s；四rustc各<=10s；runtime<=30s；最多六个子命令，不另加版本探针。
每次命令仍受到同一 work deadline，450+40+30 的名义520s不是另加到540s之后；所有准备和读取也占540s。
compile每流16MiB，其他五命令每流1MiB；原流上界44040192B；累计JSON metadata最多8MiB，完整输出<=1GiB。
原 owner 内部只在成功时会额外 read_bytes stdout：每次预扣该流完整cap，从原8GiB reader余量中保留；实际成功返回长度另列，失败未返回不猜实际内部读字节。
旧assets与整个新root按路径合计<=2GiB。原 CargoDisk 不改；新扫描把新增源、依赖、checkout、target、日志与metadata全部加入，最多600样本、每根100000件/30000目录/64深度。
仅准许原固定的复制树 LICENSE link 和新 Cargo 正常创建的 nucleo LICENSE link；后者第一次出现须核原16725B完整SHA，随后 metadata 不变。其余link拒绝。
新cache全部输入逐字前后不变；只有固定Git pack可从新副本nlink1变为精确两owned名字的nlink2，两个名字都完整核字节。原v5 cache仍走原严格身份合同。
预算是失败即止的上限，不能据本源码保证完整worker-host编译必在450s/2GiB内完成。
Cargo --offline约束其正常依赖访问；本报告不额外宣称任意build script的OS行为已被网络sandbox形式化证明。
## 7. 输出与最终判定
新完整树清单单独保存；SOURCE前后、原树前后、新树前后、原installed compiler身份、新旧cache、actual authority及三个实际artifact都做末检。
所有末检各自尝试，cleanup错误不能覆盖已有首错。失败的partial原文件不清理或补成成功。
RESULT写入后全文读回；OUTPUT_MANIFEST覆盖此前全部输出；写入两个metadata之后再完整扫描<=256件/1GiB/8MiB JSON，stdout后再核580s。
晚期失败写 FINALIZATION_FAILED 并非零；仅 RESULT.passed 或 stdout.passed 不足以替代 Root 对真实 H0/完整终态/双EOF及所有原件的核收。
本轮没有任何实际构建/借用/四路径通过结论。原13 wrapper源、旧v5与外部155冻结包均保留。
