# v4 原任务退役：独立归档审阅

结论：**v4 原 Colab job 已确认没有 claim/派发，并已本地终结。** 这足以支撑后续对该已知失败尝试的版本化处理，不能授权重放其他未知命令。v5 源码与新绑定门须在作者冻结后另审，本文件不预先宣告 v5 通过。

## 1. 独立检查范围

对 `physical_v4_actual` 的 123 个成员逐一核对成员集合、字节数与完整 SHA，合计 768,292 B；全部与 root 的完整归档 manifest 相符。归档 zip 身份沿用 root 的读回回执，本次未再次打开 zip。本次仅本地读、哈希、解析和一致性核对，没有重新执行准备、求解器、owner、模型、CLI 或远端操作，也未修改总报告。

49 个事件的原始行均符合 canonical JSON，序号、前驱 SHA、独立 event 文件及 STOPPED 最后事件互相匹配。账本 SHA 为 `86e97091452cba77654f7047aa02c072c289e9b1930c35f69ee47d2f74797b55`，末事件 SHA 为 `242b338e9db9b73eadee3049e34b0ab536b191af5806ba9de481b6a675d7b840`。

## 2. 八条命令的完整结果

| 顺序 | 命令阶段 | 退出码 | 本地进程组 |
|---:|---|---:|---|
| 0 | preparation | 0 | 已停止、leader 已回收 |
| 1 | controller_init | 0 | 已停止、leader 已回收 |
| 2 | rog_owner | 0 | 已停止、leader 已回收 |
| 3 | controller_ingest_0 | 0 | 已停止、leader 已回收 |
| 4 | colab_source_build | 0 | 已停止、leader 已回收 |
| 5 | colab_inspect_key | 0 | 已停止、leader 已回收 |
| 6 | colab_submit | 0 | 已停止、leader 已回收 |
| 7 | colab_run | 2 | 已停止、leader 已回收 |

每条命令的 intent、PID/进程组、receipt、stdout/stderr 原字节和事件相互绑定；七条成功命令的解析 JSON 也匹配保存的 stdout。最后一条返回 `fixed_cloud_runtime_no_longer_exists`，其 receipt 正是 STOPPED 引用的最后命令；没有自动重试、自动取消或信号触发的未决停止。

## 3. 单个原 key/job 的无派发与退役证据

原 submit 给出 queued、submit_attempts=0。停止后的原 key inspect 仍给出同一个 job，且整个 job 对象与 submit 观察一致。之后 root 的 cancel 给出 cancelled、local_only_cancel=true，attempts 仍为 0，dispatched_at/worker_pid/worker_start_ticks/receipt 均为 null。原始 inspect、cancel 与归档内 submit、ORIGINAL_JOB、STOPPED 的 key/job/payload/code/endpoint/kernel/session/remote_dir 均相互匹配。

本次另外从保存的完整 COLAB_TASK.py、profile hash、runner hash、120 秒期限和唯一 artifact 名重算 adapter payload SHA，匹配原 job；控制器 request 与 ROG response 的原字节也完成核对。没有只凭 local_only_cancel 布尔值接受退役。

安装版源码的 Engine.run 在 claim 前构造 provider，所以固定 runtime 不存在可以在 claim 前失败。Ledger.claim 只接受 queued/0；Ledger.request_cancel 在事务中把 queued 改为 cancelled；因此这个已退役 job 不能再次 claim 成功。取消的 local 分支不构造 provider。这里 cloud_execution_stopped=false 来自没有云 receipt，不是远端停止失败的证据，也没有据此声称已杀停某个远端进程。

## 4. 科学结果能说明什么

保存的真实 Q 记录显示：原 F64 残差为 5.2936711695621166e−8，原门为 4.3195969151363185e−8；同 Q 的第一次修正后为 3.063241491130381e−8，通过原门。准备没有提前计算 alpha 解。数组包、Q 记录、problem 和 owner packets 的 SHA 均已核对；本次没有重新求解数值问题。

ROG owner 0 有一份真实首轮响应，Colab owner 1 没有响应；没有完成的双 owner 聚合轮次、终态 scalar solution 或训练加速证据。归档中不存在可冒充最终结果的 RESULT 文件。

## 5. 失败历史与资源成本须保留

| 范围 | 命令数 | 命令墙钟之和（秒） | 命令 CPU 之和（秒） |
|---|---:|---:|---:|
| v3 失败尝试 | 1 | 1.0488104799 | 0.6355810000 |
| v4 失败尝试 | 8 | 9.3998144798 | 4.0895450000 |
| 两次尝试合计 | 9 | 10.4486249597 | 4.7251260000 |

九条命令中有两条非零退出，其余七条属于最终未完成的 v4 尝试，均应计入实际工作成本。v4 supervisor 本身记录会话墙钟 10.2126127300 秒、CPU 0.512648269 秒；这些与子命令墙钟嵌套，不能直接全部相加。原 v3 部署、Q 诊断及 v4 source staging 的证据仍保留；没有测量的部署时间不是零。

额外原 job 取消墙钟为 0.8822903980 秒。新 CPU create 为 24.9687607000 秒，bind 为 17.4669030441 秒，属于新资源准备，应与科学执行分别保留。原 key inspect 没有墙钟字段；没有 provider 账单或 TCP 线速字节的完整测量，不宣称费用总额已经齐全。inner owner/preparation cost 已包含在相应 outer command 中，不能重复累加。

## 6. 新 CPU 绑定已读回，v5 门仍待审

root 的实际 create 与 bind 回执均退出码 0、未超时；新资源为 NONE / STANDARD / DEFAULT，owned_runtime=true、runtime_submit_attempts=1。最终 phase=bound、owned_kernel=true、kernel_submit_attempts=1，四个 binding 字段均与 v4 不同，create/bind 的资源身份与契约连续一致。

v5 应固定这些新四身份、同一个新 provision key 和原科学 v2 freeze，并在任何新命令前验证原退役证据。它必须创建新输出、不得恢复或覆盖 v4 输出、不得自动换 key/endpoint 重试 unknown，且必须携带上述历史与新准备成本。本次对此仍标记 PENDING_AUTHOR_FREEZE，待冻结源码完成后另附独立结论。
