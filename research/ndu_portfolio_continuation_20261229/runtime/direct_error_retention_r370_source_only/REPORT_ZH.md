# Direct SSH 首错保留：只读事实与 SOURCE_ONLY 修补

## 结论与执行范围

目前没有证据证明现网 direct owner 已恢复，也没有取得服务进程的 image、revision、可执行文件或构建清单身份。已审来源是 `TrillionniumFoundation/hepta-runtime` 固定提交 `41091c355af0eb91dc3d9eff1bc72ef3944e4ac2`，不是现网身份声明。本包没有运行、编译、格式化或安装候选，没有启动 H 进程，没有重放原 unknown 作业或 R369 写入，也没有改普通 Git ref。标准 `test_stdio_server` 前置保持未派发。

本次新增远端操作仅三个现有只读元数据入口：`effective_config`、一页 `request_history`、一次 `request_archive`。完整响应另存私有 Library，公开部分只保留身份和受限事实。此前源码诊断包 `ecb5ee72a622abb1e2c4445a763298598042765d` 保留；不能把此前的“0 H 调用”扩用于本次三个元数据调用。

源码层确认了三个可修的诊断缺口：

1. `jobs.rs::preserve_launch_outcome` 原来将所有 transport `Err` 和无效 ACK 合并成相同未知响应，未返回 underlying 错误类别；`retain_retirement_outcome` 同样只给通用未知结果。
2. `ssh_direct.rs::Core::capture` 已有主错误时，如果 `stop_and_reap` 或后续 `release` 失败，会返回清理错误，替换主错误。
3. `ssh_direct.rs::Proxy::start` 的线程收口先对 cleanup 使用 `??`，之后才返回 outcome；两者都失败时会丢失原 owner 结果。

这些是固定源码中的真实控制流问题。它们不证明现网故障由其中某一路产生，也不证明 `systemd-cat`、远端 shell、主机目录权限或 admission fence 是当前新启动失败的原因。

## 当前只读证据

| 原件 | 直接观察 | 不能据此得出的结论 |
|---|---|---|
| `effective_config.original.json`，5,853 B，SHA256 `f6b8fec055b3060a1b1b8ef71868bc3fd6af9c68fd4033c3898eddc9c8e0f352` | `schema=hepta-effective-config-v1`；`scope=loaded_runtime_policy_capabilities`；`target_probe_performed=false`；controller 仅两个 workspace 计数字段 | 不能证明 SSH owner 健康、可新建子进程或现网 source/image 身份 |
| `request_history.original.json`，6,972 B，SHA256 `4005d9e3a200970bd8dfbc9b095f1cf36b56c277689846c7e0633b5987ef9592` | 本页 32 项；只有受限时间、request ID、方法和状态；本页时间范围 1798664213334–1798664942210，均晚于原未知作业创建时间 1798662085496 | 不是完整归档搜索；不证明旧请求未执行；无首个异常或构建版本 |
| `request_archive.original.json`，242 B，SHA256 `e0d12c0263637982baf6d0d903ff673248a5d51cfa2ff3449b99123e9fc4b5b2` | 本次返回 `archive index preparing or validation unavailable; repeat only this metadata query` | 未取得原 request 对应元数据；没有据此重放任何动作 |

`READONLY_TOOL_CONTRACTS.json` 保留本次实际可用工具的完整接口描述。`request_result` 只保留经过验证的 host list/health/effective-config 成功 DTO，不能用它恢复 process-start 错误。`operation_result` 可读其已有 operation ID 对应的原 SDK 结果，但原 start/retire 响应没有给出该 ID；本包没有猜测 ID 或将 job ID 代作 operation ID。即使取得固定旧源码生成的完整通用未知响应，它也不能还原已经被该源码丢掉的底层错误。

父任务保存的原 H 控制和未知历史仍以私有归档为准。本包不将 request-history 的共享 credential 范围当成独立 ChatGPT 用户隔离，不公开历史 request IDs、原 nonce、私有目标或命令。

## 为什么 health/status 成功不足以证明 direct owner 可用

此前完整源审表明，普通新启动、retirement 与写入使用 dedicated direct SSH owner；readonly observation 可走独立观察池，host health 也有独立固定探测路径。这种结构允许旧状态/健康读取成功而 direct owner 已停止或某次新请求失败。它只是与已观察现象相容的源码解释，不能替代当前服务进程身份和具体首错证据。

本包既不借观察池派发任意命令，也不重建 owner、重置静态状态、修改锁或 fence。明确观察不到的字段继续为空：`serving_image`、`serving_revision`、`direct_owner_available`、`original_transport_primary_error`。

## 最小候选的具体变化

权威候选是 `after/` 的八个完整文件、`SOURCE_FILES.json` 和最终 `SOURCE_DELTA.patch`。`history/` 保存初稿和静态审计第一次失败；初稿文本生成器不是最终部署入口。

### 安全错误记录

新 `ssh_failure.rs` 的 `hepta.ssh-failure.v1` 只含固定枚举 `phase/category`，受限 `io_kind`，可选整数 `os_error/exit_code`、最多四条 cleanup 摘要以及明确的省略数。它不调用错误的 `Display/Debug`，不输出错误消息、SSH 目标、参数、stdin、stdout、stderr、私有路径或策略值。

真实的 primary `anyhow::Error` 和每个 cleanup 错误对象仍由包装对象持有；四条上限只限制可序列化摘要，不丢真实对象。`Error::source` 指向原 primary。已标注的首个阶段不由外层再次标注覆盖。`Tagged::Display` 在显式调用旧错误展示时仍委托原错误，以保留既有可信错误显示；安全 snapshot 不走该路径。这个包装会改变最外层错误类型，故不承诺任意外部调用者的直接 concrete downcast 行为不变；所审主要调用链按 `Result/Value` 传递，完整正常门仍需实际验证。

`ssh_exit` 的整数是本地 SSH 子进程退出状态，不是远端 workload 的退出证明。收到信号时 `exit_code` 继续为 null。`response_json` 仅表示接收的成功 SSH 输出不能解析，不能据此证明业务完成。

### 请求捕获与线程收口

捕获层维持原 spawn、四个并行 I/O future、select 顺序、原期限、取消、reap、release、registry 和 quarantine 路径。仅改变错误组合：

| 原主结果 | cleanup | 候选结果 |
|---|---|---|
| 成功 | 成功 | 原成功输出 |
| 失败 | 成功 | 原主错误 |
| 失败 | 失败 | 原主错误为 primary；cleanup 独立保留 |
| 成功 | 失败 | cleanup 是本次失败的 primary；不伪报成功 |

线程层的 `finish_owner` 在原 outcome 和 cleanup 都已完成之后应用同一四格规则。它不再执行 future，不增加 cleanup 次数，不改变取消/排空/信号/进程托管。原 panic payload 仍不公开；只保留固定的 owner-loop/owner-cleanup 和 panic 类别。旧源码也没有保留这些任意 payload 的内容，本修补不声称恢复它们。

此修补保留当前请求与当前 owner 收口的首错。它不新增跨请求、跨控制器重启的“历史第一故障”数据库，也不能补回旧事件。进程级 `DIRECT` 初始化失败缓存及 `JoinReceipt` 的既有字符串持久形式仍未改。

### Controller 响应与正常审计

未知 launch/retirement 响应新增 `diagnostic`；`launch_unknown`、`retirement_unknown`、`automatic_retry=false`、不权威状态、历史未知、fence=null 和禁止重放原请求均保留。原成功 ACK 原字值不增加 failure 字段。

诊断随已有 completion audit metadata 传递；没有新日志路径或额外 journal 写入。原 completion audit 写失败仍按原 `audit_recorded=false` / warning 保留响应，不能因此宣称诊断已耐久落盘。JobRecord schema、请求 digest、键、目录、retirement 编译来源哈希和所有 ACK/授权判断不变。

本修补不会使未知结果变为“没有执行”，不会授权新的原键重试，不解决真实传输故障本身。只有后续在完整审阅、正常资格和实际版本绑定后部署，才可使将来失败给出更多安全诊断。

## 验证状态

`STATIC_SOURCE_AUDIT.json` 是本次实际运行的标准库保存字节检查：102 项通过，0 项失败。它核固定 before Git blob/字节、八文件精确 patch 还原、关键门和 helper 原字、效果调用点数量、既有测试名称及新测试菜单。它不是 Rust AST、编译、测试或行为等价证明。

第一次静态检查因双版权行使 `// Copyright 2026` 起点不唯一而停止；原脚本、结果和完整原工具输出保留在 `history/`。随后只将检查器 marker 改为完整版权行，候选 Rust 未改。另一次私有元数据投影辅助读遇到 `structuredContent=null` 的 TypeError，保留其观测，使用已保存 JSON 处理 null 后完成；没有因此重取 H 或执行候选。

新增 25 个纯错误对象/结果保留回归源：18 个诊断模块测试、7 个 jobs 结果测试。原 `ssh_direct_tests.rs` 全 17 个方法名称保留，其中两项添加首错和 cleanup 断言；其已有子进程/fixture 操作次数未增加。上述 25+17 都尚未运行。正常门必须按 `NORMAL_VERIFICATION_PLAN.md` 执行，不能继承其他 runtime 或 drain 的通过记录。

## 下一步的准入边界

Root 可先审本包；执行正常门前须在独立完整 checkout 验证固定 parent 与全部 before 字节。若实际受维护版本不是该 fixed ref，应先读真实完整差异和来源，不把本包直接套到未知二进制。正常 CI、产物绑定、实际服务身份以及明确的维护部署授权仍分别需要完成。本包没有安装请求，也没有 live recovery、provider 或旧键命令。
