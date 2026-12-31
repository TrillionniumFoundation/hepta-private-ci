# R11：原任务恢复接口的限定兼容性审阅

## 结论与当前范围

原金融反馈字段的唯一构造和独立整数检查已经通过并完整归档；HIA 源登记仍是原身份的 **UNKNOWN**。本记录不把控制器登记、远端目录缺失或源码准备结果解释成原 HIA 操作未执行，也不允许换键重放。

已有 `process_record_observe` 提案可在冻结运行时源码上继续隔离功能验证：提案修改的四个既有文件与当前冻结版本逐个 Git blob 相同，三个新增文件在该版本中不存在。原补丁能够保持既有调用身份和权限检查。这里的结论是源码兼容性，不是已安装控制器身份相同，也不是编译、测试或部署通过。

- 运行时源码：[ee6104c5008e589a57405c9857360b9ac10e8391](https://github.com/TrillionniumFoundation/hepta-runtime/tree/ee6104c5008e589a57405c9857360b9ac10e8391)。
- 原提案：[eb8c9cf2433fe8215f0ed5b1c7bf38005a231356](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/eb8c9cf2433fe8215f0ed5b1c7bf38005a231356/research/ndu_portfolio_continuation_20261229/hia_process_record_observe_source_v1)。
- 原补丁 SHA256：`3085b97fc353a3faec9ca573000203bba7dacc1505ef826bbcff2d557f933825`。
- 本次原始 HIA 身份：`hia_bb45482e36d9dfd8231086620652bed463307bcc4c6a1c43323064719034fb2b`，原 job `1a2cc6db20e-13a23-4c9b`，host `x230`。

## 逐项语义核对

1. 入口只接受既有 host 和 job_id。实现读取一个已存在的控制器任务记录；没有目录扫描、远端 SSH、启动、取消、退休、重派或修改任务记录的路径。
2. 它沿用现有运行时 owner 检查、注册表只读 gate、host/执行模式/原远端目录绑定检查，而非让客户端指定控制器私有路径。
3. 打开操作保留原描述符并拒绝符号链接；文件须属当前有效 UID、单硬链接、普通文件、模式 0600、非空且不超过 4 MiB。目录与文件的既有安全检查保持有效。
4. 第一次完整读取后解析原 JobRecord；第二次从同一描述符重新读取并核对内容摘要，同时比较文件、命名入口和根/jobs 目录身份。成功前再次核对 owner。明确不声称对任意同账户恶意并发写入提供线性化快照。
5. 投影只返回约束后的身份、原 request_digest（若确实存在）、受限 launch_state 类别、字节/摘要信息。命令、参数、环境键、私有路径和任意错误字符串均不返回。
6. 缺失原 request_digest 不会被新计算值补造；缺失 launch_state 不会被 JobRecord 的反序列化默认值伪装成启动确认。未知 launch 文本不原样外泄。
7. 返回的 `status_authoritative` 恒为 false，`historical_execution_outcome` 恒为 unknown。原记录中的 launched/cancelled 等词不是远端终态证据。
8. 2 秒是读取过程中的协作式预算检查，不是整个 MCP 调用的硬截止；返回文本上限 8192 字节，也不是进程 RSS 上限。最多两轮有界文件读取；本次没有性能或大注册表吞吐实测。
9. 服务路由继续隐藏未配置运行时的工具，异步入口在阻塞任务中执行同步记录读取，并保留普通 MCP 审计。零写入声明仅针对原任务记录，不包括正常审计记录。

## 隔离功能验证合同

Rust 1.95.0，cargo-nextest 0.9.137。提案所列 Linux 18 个测试函数分属两个固定模块：记录读取夹具与内存 MCP 路由夹具。所有状态目录由测试自行创建；远端执行和写入均关闭。两个测试使用全局 OnceLock，必须由 nextest 分进程运行，不能用同进程 cargo test 批量替代。

测试覆盖原摘要/隐私投影、旧字段缺失、身份与原 host 绑定、完整 schema、目录缺失、链接、权限/UID、空/超长/FIFO、内容及路径替换、脏共享映射、owner/gate，以及工具隐藏与端到端路由。1 TiB 对照文件只用稀疏 set_len 创建，不是写入 1 TiB 数据；文件大小限额不能误设为小于这个已声明夹具。

先冻结格式化后的实际源码摘要，随后进行 locked all-target check/clippy（两个 feature 配置），列出并核对实际测试名单，再各执行一次上述 18 夹具。全部结果必须保留失败和实际次数。这些隔离测试即使通过，也不等于所有仓库回归、发布门或真实控制器恢复通过。

## 源码准备失败与身份

| 准备 | 原 job | 权威结果 | 实际时间 | 已执行编译/测试 |
|---|---|---|---:|---:|
| 初次 sparse checkout | 1a2cc884552-13a23-4e26 | failed / exit 1；输出完整持久 | 129.174469 s | 0 / 0 |
| 保留原 FETCH_HEAD 的恢复 | 1a2cc92877a-13a23-4e6b | failed / exit 1；输出完整持久 | 195.044463 s | 0 / 0 |
| 收窄依赖树 | 1a2cc9d3f29-13a23-4ec4 | failed / exit 1；输出完整持久 | 240.015767 s | 0 / 0 |

这三个任务的已启动受控子进程均有回收记录。第二次明确记录连接重置、early EOF 和 promisor fetch 失败；第三次达到 checkout 的 240 秒限额。不能据此推断已安装 HIA 后端的根因。

下一准备采用同一冻结提交的逐文件原始字节，校验 Git blob 和长度后在独立快照中重建必要依赖；不再重复 checkout。源码与合同固定于 [8e24bd039925e13287ecb6afae5254d41babd0b4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e24bd039925e13287ecb6afae5254d41babd0b4)，唯一准备 job 为 `1a2cca46d34-13a23-4f17`。该 job 已返回 launched；随后的观察发生 Transport closed / MCP timeout，当前等待同一身份恢复，不另起替代任务。

## 部署与科学边界

此阶段没有服务部署、重启、真实控制器私有记录读取或原 HIA 科学重派。原 HIA request SHA 与 ProcessStartParams 的 request_digest 是不同对象，不能互相代用。公开 HIA catalog / worker/backend 身份也不自动证明整个已安装运行时源码版本。

测试测通后仍须先排清原有任务和安装身份，再决定是否、如何接入。缺失远端 job 目录不能作为零启动证明；任何取消/未来执行栅栏也不能抹去历史效果未知。当前数值字段资格只证明值误差，整数 Q58 程序不因此获得连续梯度或整网训练资格。
