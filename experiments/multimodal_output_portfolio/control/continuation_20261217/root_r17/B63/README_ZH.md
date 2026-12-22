# B63：进程生命周期与 transport 的固定源码审计

## 本批结果

本批已完整阅读固定 commit `9b849ab60cb26677831b3fcac409317093e9585e` 的 50 个文件：720,249 UTF-8 字节、20,220 行，59 个无缺口且无重叠的有效阅读区间。每个源 blob 均通过正常 Git blob 获取，并核对字节数、Git blob SHA 与 SHA-256。两次初始聚合输出截断被明确拒收；对应文件已完整重读。没有沿用已丢失 agent 的完成声明。

根 tree 为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。递归 tree API 两次失败后，改为正常读取 17 棵非递归 tree，并重建其 Git tree 对象核对 SHA；50 个文件的路径、类型、size 和 blob 都与固定根 tree 相符。完整过程见 SOURCE_READSET.json 与 TREE_PROOF.json；纯 JavaScript 身份、区间重构与集合检查见 STATIC_CHECKS.json。这些检查只证明材料身份与阅读范围，不是原生产品测试。

正式前序 index 为 `0d2d5e6a7cb07a2cb95661dd33a2f6d4b373e450`，有 3,093 个已接收路径。本批 50 路径与其零交集。ROOT 尚未接收前，正式覆盖保持 3,093；接收后候选为 3,143 / 12,636，剩余 9,493，classification pending 仍为 217。不存在全仓完成声明，也不向变化中的 main 转移覆盖。

## 四项主缺陷

| 本批编号 | 源码结论 | 运行证据与后续 |
| --- | --- | --- |
| B63-01 | macOS FD 清理 fallback 将描述符条目数当作最高 FD 上界；稀疏高 FD 可遗漏。 | source-confirmed；需要 macOS 有界 fixture。 |
| B63-02 | openpty 成功后到 File RAII 接管前有两次 fallible CLOEXEC 操作；错误路径泄漏 master/slave。 | source-confirmed；拟定先拥有 FD 的最小补丁，需第一/第二次错误注入回归。 |
| B63-03 | command/exec 的 Write 控制分支内部 await 满的 stdin channel；此期间外层 select 不再检查 timeout / exit / Terminate。 | source-confirmed cancellation gap；需要容量 1 的受控有限回归，不能用无限压力替代。 |
| B63-04 | 主动 TERM 后只等 root；root 在 grace 内退出则不再 group KILL，同组忽略 TERM 的 descendant 可存活。 | source-confirmed cleanup gap；拟定补上剩余组清理，需有限进程组 witness 回归。 |

这里 source-confirmed 表示精确源码控制流已核对；native-confirmed 全部为 false。后续补丁草案与原生测试结果应另附 receipt，不能回填为本次已运行。

## 另外五项契约／预算事项

B63-05：local_process 丢失 exit observation 时使用 -1 且没有 failure；与 command_exec 的 lost-exit 错误语义不同。尚未证明正常生产路径必然触发，需对已存在退出证据问题去重。

B63-06：request dispatcher 的 semaphore 限制 active work，不限制已解析且等待 permit 的 task / payload 总字节。控制 lane 的保留有效，但不能由并发上限推导内存上限。与前批预算事项去重。

B63-07：stdio stderr 的 lines() 无行长上限；stdout JSONRPC 的 64 MiB frame cap 不约束 stderr。可能与 F58 重复，应以 ROOT 现有登记为准。

B63-08：portable PTY 把 arg0 传给 CommandBuilder::new，实际 executable 可被改变；既有非 TTY arg0 集成测试未覆盖该路径。

B63-09：旧 file-read 错误按 handle_id 删除，若 ID 已关闭并重用，可删掉新 entry。它是条件 API race；常见 remote client 使用 UUID，不能据此宣称已发生生产事故。

每一项的精确源文件、blob、行号、成立条件、影响、修复方向和有界回归方案均在 FINDINGS.json。FILE_REVIEWS.json 提供 50 个文件各自的阅读结果、具体风险及未授予的保证。

## 已排除或收窄的推测

已读 Unix pipe / preserving-fd PTY 路径在实际 spawn 后到 ProcessHandle 拥有 child 之间没有 await。ProcessHandle Drop 请求终止并停止 reader/writer，等待 child 的任务不被 abort，使回收仍可完成。因此本批未将泛化的“spawn 到 handle 之间 await 导致 orphan”升级为缺陷。Windows job fallback 和正常退出保留 descendants 是单独的契约，不能混在这个结论内。

local backend map 才是 RunningProcess 的主要所有者；RemoteExecProcess Drop 的异步 unregister 不是 native tree 清理收据。Exited、Closed、输出 tail drain、完整 artifact 冷读也是不同阶段。write-id 缓存、replay 窗口和恢复期限都有上限，不能叫无限 exactly-once 或永久恢复。

## 与全模态 NDU 工作的关系

这些文件支撑任务启动、取消、观测和制品读取。它们对可信实验是必要的基础设施，但不能单独证明 encoder → 初值、全局 NDU、动态 portfolio policy、共同 θ 的训练目标或全模态效果成立。需保留实际资源 identity、已观察的退出状态、完整 artifact identity 和训练／评估区分，具体接口建议见 INTEGRATION_NOTES.md。

## 执行与权限

本 agent 没有启动 H、native command、项目测试、模型训练或研究计算；没有更新 branch ref 或创建 commit。只执行纯 JS 身份/集合/区间检查与正常 Git 读取／blob 写入。所有 artifacts 是给 ROOT 的候选证据；只有 ROOT 可决定接收覆盖、运行有限回归和发布。

只审计功能正确性、生命周期、错误传播、资源预算和既有库接入。没有开展密码学弱点或数学基础分析。
