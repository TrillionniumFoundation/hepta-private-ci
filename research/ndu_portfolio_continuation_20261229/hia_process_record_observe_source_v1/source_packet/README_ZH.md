# 单条 controller JobRecord 观测源码 V1

状态：**SOURCE_ONLY，待 ROOT 独立审阅与 Runtime 资格执行。** 本目录没有部署代码，没有调用新接口，也没有改变任何原作业状态。原 HIA artifact 作业继续保持 **UNKNOWN**。

## 已完成的源码范围

新增 MCP `process_record_observe(host, job_id)`，使用现有 `ProcessRefParams` 的两个必填字段及 `deny_unknown_fields`。接口只在已安装 runtime 的既有工具门内可见；使用原有 session owner 解析、request audit 和 controller owner 校验。没有增加权限开关、审批豁免、扫描上限或远端能力。

实现位于私有 `jobs::inventory_source::record_observe` 子模块，复用该 owner 已有的 descriptor、根目录身份和 named inode 验证。`jobs.rs` 仅增加一个显式公开包装函数，`server.rs` 仅增加工具注册与 blocking worker 调度。新增 sibling 测试文件分别覆盖 reader 和 MCP 交付。

它解决的源码缺口是：已有 inventory 在全量行数门处失败后，无法单独读取一个已知 job 的 controller 原记录。此实现不调用 `load_record → record_path → jobs_dir`，因此不会通过原 helper 的 `create_dir_all` 创建目录；也不调用 inventory enumeration/cache/capture。

## 返回语义

成功返回经过白名单投影的原 host/job_id、创建时间、记录执行模式、原 request_digest（缺失时保持 null）、记录内 launch 状态、错误是否存在及固定分类、原字节 SHA256 与原 metadata stamp 摘要。内部仍按既有完整 JobRecord 类型检查字段；命令、参数、stdin、环境项、SSH 目标、目录、幂等 key 和原始错误文本都不进入响应。

所有成功响应固定 `status_authoritative=false`、`historical_execution_outcome="unknown"`、`remote_observation_performed=false`、`registry_scan_performed=false`。记录中的 `launched`、`launch_failed` 或 `cancelled` 只表示原记录字段，不能作为远端终态、无历史副作用或允许重放的证据。原 request_digest 不等于 HIA request_sha256；缺失时不以 fingerprint、源码摘要或 HIA 摘要替代。

## 严格边界

- 仅 reader/job registry 范围内零创建、零内容写入；普通 MCP dispatch 的请求审计仍照常发生，文件读取也可能由操作系统更新 atime。不得把整个 MCP 调用描述为零磁盘写入。
- 同一 FD 两次有界读取，加摘要、FD stamp、named stamp、目录身份及 owner 复核，只提供条件稳定的观测。它不是针对恶意同 UID 写者的线性化原子快照，也不完全覆盖所有 mmap 竞态。
- 接受的记录长度最多 4 MiB；每次读取最多原长度加 1 字节，用额外字节检测增长；两次读取尝试的合计上界是 8,388,610 字节。响应最多 8 KiB。解析分配受固定输入字节数约束，但不声称已测量或严格限制 RSS/allocator 开销。
- 2 秒是 reader 内 cooperative checkpoint，并非硬 wall-clock/I/O deadline；不能中止卡住的内核文件系统操作，owner/audit/调度还属于外层既有路径。
- 非 Unix 分支静态拒绝，不尝试退回有创建副作用的路径。

## 交付和资格

`PROCESS_RECORD_OBSERVE_V1.patch` 是面向固定 `hepta-runtime@aa477e92f51562b90824619d19287f32532156f4` 的完整七路径增量。三件新增源码以完整文件提供；四件修改的完整 before/after 身份及可取回 Git blobs 见 `INTEGRATION_IDENTITY_V1.json`。完整依赖基础是该固定仓库 checkout，不是独立可编译 crate。没有更改 Cargo 依赖、锁文件、HIA catalog 或 provider 路由。

`CONTRACT_V1_ZH.md` 说明信任边界和错误码；`QUALIFICATION_PLAN_V1.json` 逐项列出 18 个 Linux、17 个 macOS 计划测试及调用预算。测试仅用拥有的临时 fixtures，其中稀疏巨文件只测试不读取无关字节，不是百万行 registry 性能证明。

源码尚未经过 Rust formatter、编译器、clippy、nextest 或 provider。Runtime 在匹配基线的隔离 checkout 上完成格式化后，必须重新绑定实际输出字节，再经 ROOT/Runtime 的既有资格门；这份 source-only packet 不授权直接对原未知作业进行任何新观察、启动、退役或重放。发布后还需要确认实际 installed runtime 的能力和身份，才能按统一授权流程使用新接口。
