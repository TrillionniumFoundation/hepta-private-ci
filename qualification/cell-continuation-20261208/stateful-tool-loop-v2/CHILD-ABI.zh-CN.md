# 新 stage-CAS v2 的公开进程 ABI

入口为 `experiments.stateful_tool_loop_v2.child`，唯一数据入口是 stdin 完整 canonical JSON bytes；命令行只接受 `--request-sha256`。最大 6 MiB。子进程没有选择 checkpoint/source 文件路径、扫描磁盘原件或读取私有 native envelope 的数据接口。真实执行使用新建公开目录中的固定七个 `.py` 文件：`__init__.py`、common、exposure、belief、planner、child_identity、child；不包含 owner、SQLite store、boundary、测试、原始 PLAN 或审计目录。

请求顶层精确为 schema=`hepta.public-stage-cas-child-request.v2`、operation_id、mode、expected_identity、prior_artifact、sources、task。sources 的每一项精确为 `{body_utf8,body_sha256}`，携带整个公开正文与实际原字节 SHA；至少 1、最多 256 个完整互异 body。不同 source ID 或同 ID 不同 bytes 的隔离由实际 reducer 完成，不能先把不利正文过滤掉。

mode 包括 fit、continue、restore、decide。fit 的 prior_artifact 必须为空；其他模式需要同一源码/声明运行时 epoch 的完整 `hepta.public-stage-cas-artifact.v2`，它精确包含 schema、identity、checkpoint。continue 的全部 prior source 必须仍出现在外部 owner 本次授权的完整 sources 集合中；restore/decide 还要求两个集合完全相同。prior 内复制的旧正文不能自行恢复真实读取权利。撤权后的新 fit 可使用当前仍获授权的集合，但这不是自动保留已撤权原信息的接口。

fit/continue/restore 的 task 必须为空；decide 的 task 精确为 goal、current_steps、read_intents。current_steps 每项同样是完整公开正文字符串及 SHA，最多五项；intents 与实际第 1、3、5 条 fresh read 逐一对应。解析和身份检查完成后，planner 重算 prior 状态再处理完整实际前缀。旧 v1 artifact、私有字段、错误来源字节、隐藏数据路径、改变的源码/运行时或未获当前准入的 prior source 都不能降级为有效结果。

COMPLETED 回应包含实际 source/task read manifest、prior 字符串拷贝数、完整 checkpoint 重算次数、实际函数算术/枚举节点数、进程内 CPU/wall。fit/continue/restore 返回完整 artifact；decide 返回经过复核的 artifact SHA 与公开决策，artifact 字段为空，避免无意义重复输出完整状态。完整子进程 CPU/wall、stdout/stderr 和失败由外层调用记录，进程内 CPU 已包含其中，不能重复相加。

身份固定七个源文件全文 SHA、CPython 版本、实际解释器二进制 SHA、Unicode 表版本、byteorder、优化级别及列明的 stdlib 源码/二进制 SHA，并在操作开始和结束各复核一次。这是明确的依赖身份范围，不是所有动态链接库或 OS 的完整证明，也不是 OS sandbox。子进程仅可见数据由真实 owner 的启动边界控制，不能由 Python 自报 native permission。

未来原生接线分工：实际 tool owner 持有数据库和私有路由，预冻结 intent；实际 Observer 核对 request/journal/response 后产生完整公开 v2 ToolObservation；Memory current source entry 保持该完整公开正文的当前读取权利；当前 Artifact owner 提供同 epoch 完整 artifact。Rust 把所有被授权正文复制进上述 stdin request，随后才启动 child。返回的 next_action 交由实际 v2 工具 owner 执行，私有 environment commitment 由该 owner 添加。任何旧 external-finite/count profile 都不作为这些来源的伪装 envelope。

与 runtime 工作线核实：`ExternalToolObservation → PolicyEligibleToolExposureV2` 目前是拟议且未实现的原生类型接缝。已有 namespace ceremony、RegisteredSoftwareOutcome 和 imported-count 都不等于 v2 工具 owner。未来 native 接收签名、cut 与 Replay grant 留在 host，Memory source 正文则保存核验后的这八字段完整原字节，不能将 host 签名 envelope 转交公开 child。

本阶段纯 ABI 检查使用公开 literal probe/prefix，0 新工具调用、0 OS child、0 科学 N。真实独立 child 与 fourteen-call 工程任务按已冻结协议另行执行并记录 source/runtime pins、完整 stdin/stdout 和成本。所有 Python 回应保留 native_authority=false、qualified_risk=null、NO_ADOPTION；用户最终目标要求的 native CURRENT 采用与系统级收益不因本 ABI 完成而被宣称闭合。
