# observer hex-format 兼容性资格：新身份、原功能门

此合同只为已保存的 pocket4 编译失败作最小修复，原结果仍固定 aa46fcea。运行时源补丁固定 74ab5e97，只有两个字符串表示表达式变化，旧 922 件源不改写。

## 来源与输入

完整 `HEXFIX_QUALIFICATION_INPUTS.json` 包含 922 个精确路径、SHA256、Git blob 和执行位，总25776015字节，其中920件仍为原字节。原RAW6_PREPARATION的SHA eaf45dd8…及原失败标志保持不变；`HEXFIX_REVISION.json` 单独绑定两个 before/after，不改历史收据。

新资格源码为 `qualify_observer_hexfix.py`，SHA a2ddeab4a8de9d3929395338f02fd0e6ec1de8a74bc9284a36919fcf354ac75a。启动器先核它的原字节再执行；新source根 `raw7_hexfix_snapshot`、output根 `qualification_hexfix_v1` 均位于原授权的home-relative自有BASE。新key固定 `hcsn-observer-qualify-a2ddeab4-pocket4-20261231-v1`；旧e2830d13 key不再启动。

## 一次准备

`prepare_observer_hexfix.py` 固定7个输入的SHA，并在准备开始核原RAW6收据、旧922文件精确集合/内容/执行位。它创建独占raw7快照，只替两文件，复核新922源与旧922源不变；7个执行输入只用排他创建，逐字读回。原来已提交的nextest归档复用，资格再次核其精确SHA，不重新上传/解包到旧目录。

准备独立key为 `hcsn-observer-hexfix-inputs-02729704-pocket4-20261231-v1`，pocket4 CPU1，512MiB实际cgroup与AS、60秒默认SIGALRM、70秒独立监督、CPU60/65秒、FSIZE4MiB，源最大文件2105543字节。初始可用磁盘仍须≥6GiB。准备0编译、0功能测试、0live JobRecord、0部署、0HIA重放。若准备失败或UNKNOWN，只保存并恢复原身份，不用另key覆写目录。全922前后哈希与失败收据保存。

## 唯一资格与增加的格式检查

资格仍为4GiB聚合cgroup、CPU1、6GiB初始盘门、1800秒含归档和1860秒独立外限；父256MiB软AS/3840MiB硬AS，命令3840MiB。PDEATHSIG读回、WNOWAIT组锚、先signal再wait、自有组回收、CARGO_PROFILE清理及所有旧功能门均保持。

在两个工具版本门之后增加恰2个明确计费的命令：以Rust1.95编译已冻结的标准库 `hex_format_check.rs`，随后运行该产物一次。穷举256个byte编码、独立半字节参考、逐两字符逆读与两个32字节边界；0摘要调用、0observer调用。它是本次标准格式检查，不计入nextest的18项测试。

随后保持原两个feature配置各自的check、clippy、nextest list18、nextest run18，重试0、线程1。成功时计划为工具版本2、格式编译1/执行1、Cargo check2、Clippy2、nextest list2/run2，共36个固定测试函数执行。任何失败保留已经完成或UNKNOWN的阶段计数，不将计划当实际。所有源、修订输入及资格源码前后身份复核，完整原件含日志归档≤32MiB，所有耗时纳入1800门。

本次是隔离功能资格；即使成功也不是服务部署、发布资格或原HIA请求终态。原source registration UNKNOWN、旧Colab UNKNOWN以及本次失败身份继续分别保留。
