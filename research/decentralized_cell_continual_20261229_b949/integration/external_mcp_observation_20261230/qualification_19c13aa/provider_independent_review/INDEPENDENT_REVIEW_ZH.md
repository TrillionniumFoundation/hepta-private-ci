# 19c13aa 外部 Agentd 资格对象独立审查

## 结论

对固定源码 `19c13aa380ad337943be7a5924effd766420032a` 的五个新增 CI 文件、两个原执行 helper，以及固定证据提交 `6b666f15442a7b0c3d336c563e93a92bc6ac45f9` 的十一件原始记录完成只读审查。本次未发现阻止该精确对象激活的具体缺陷。结论只涉及编排和接收规则，不预先证明 27 个 Rust 用例通过。

本审查未导入项目模块、未运行控制测试、未构建 CLI、未执行 Rust、MCP 或模型。既有 14 项控制的通过事实来自原日志的完整字节核验，未重新运行。审查期间没有改动被审源码、生产分支、工作流或请求。

## 固定身份和原件

受审源码的唯一父提交为 `6b2307479b6213e1b64a1da1e2cd11a25d4557c6`，生产树为 `67ef4ff363e7fc6d44c7c8434d7dc64567819ee0`。Git 比较仅含五个新增路径；运行时还会核父提交、生产树、精确新增路径集合和保留文件的原 blob。稀疏 checkout 保留完整 Rust 工作区、文档/include/fixture、原锁和工具；请求身份从 Git 对象读取，不要求把无关研究二进制物化。

审查核验的七份源码和十一份原件，其 UTF-8 字节计算所得 Git blob 均等于读取响应的 blob；完整清单见同目录 `INDEPENDENT_READBACK.json`。原始控制日志为 12,568 B，SHA256 为 `4bdcfda450706cbb5321b160cd9fb0baf27873321dfb47c9ef8ae750792dcf1d`。日志实际结尾为 14 tests / 0.163s / OK，14 个具名控制条目齐全；原 RESULT 的 exit 0、14/0、0.9994909159995586 秒与原日志一致。原 INTENT、frozen identities、RESULT before/after 的七项源码身份逐项相等。

对原生产和修复生产的两级非截断树原件复核：`codex-rs` 仅 `hepta-agentd` 子树发生变化，无删除项。此事实限定重测范围，不替代实际编译。

## 逐项审查

| 项目 | 固定规则与审查结果 |
| --- | --- |
| 触发 | 仅指定研究分支 push，且仅本 workflow 或请求路径；无 schedule、无手工自动重试；仓库和完整 ref 再检查。 |
| 权限和工具 | `contents: read`，action 使用原完整 commit pins；Ubuntu 24.04、Rust 1.96.0、nextest 0.9.103、just 1.51.0、uv 0.11.3；保留原 V8、nextest profile、Cargo/Bazel 锁及原 formatter。 |
| 测试集合 | `external_mcp_cell` 4 项、`native_q24_encoder` 18 项、`external_mcp_cell_adoption` 4 项、`native_public_mcp_projection` 1 项。driver 和请求的完整函数名集合一致，合计 27。 |
| 精确测试接收 | 每目标必须是唯一所需 binary、完整且不重复的 case 集合、一次 local-profile Run ID、正确 Starting/Summary 计数。错误名、缺项、重复、零项、FAIL、SKIP、FLAKY 或 retry 均不接受。首次 TRY 1 的 SLOW 只有在同一 pending case、递增阈值、真实 PASS 时长及 Summary slow 计数一致时才允许。 |
| 原日志绑定 | 接收的是执行 helper 本次创建的 invocation 日志，核文件名、大小、SHA 和 64 MiB 界。不会用历史日志满足本次名称集合。JUnit 只在实际存在时保存，不作为必然产物虚报。 |
| 同源 CLI | 先完成 `cargo build --locked -p codex-cli --bin codex`；之后四目标经 `just test --locked` 指向同一明确二进制。regular/nonempty/executable 条件、内容摘要、device/inode/mtime 在构建后及每个目标前后核验，读取身份过程也核 lstat 稳定性。构建不准入或文件改变会阻断后续使用。 |
| 共享预算 | 单一 110 分钟 monotonic 起点在 initialize 记下，后续 setup、各阶段、fix、fmt 共享剩余量；预算耗尽记 not_started，不重置时钟。120 分钟 job 是外层上限。 |
| 失败保留 | 单个独立目标失败后可保留其他独立目标诊断，但不因此放行整批或 postprocess。interrupted 中断、未派发项、实际失败与 setup outcomes 均保存。collect 成功只表示收集步骤成功，SUMMARY 仍保留 failed_or_incomplete。 |
| 收尾 | 只有构建及全部 27 具名用例准入才进入原四 crate `just fix`，随后按固定 `cd2e213602ab13db218fd2ca5eb43e29c934fc1c` 执行 `just fmt --base`。二者均须成功；之后不再测试。 |
| 修改身份 | 保存完整 binary patch、每个改变文件、未跟踪文件、前后锁和 HEAD。原测试提交与 postprocess 衍生字节分开，不把未重测补丁称为原测试源；无自动提交或推送。 |

## 结论边界

110 分钟从 initialize 开始；checkout 和 runner 分配前置并不属于这个 monotonic 窗口，仍受 job 外层时限。原执行 helper 对自身子进程组的清理规则不应扩写成可阻止任意恶意逃逸会话的安全沙箱证明。

本对象只资格上述 CLI 和 27 个 Agentd 用例，不是 Agentd 全库、整 workspace、Mac 未知作业或任何科学训练的通过凭证。旧 715 源的四项 parser 通过仅作为固定历史原件引用，既不重跑，也不改记为 19c 源通过，更不能把本对象称为同一次 31 项资格。

本结论允许推进该固定对象的真实资格；实际编译、实际用例和最终 fix/fmt 仍以新运行的原始终态为准。
