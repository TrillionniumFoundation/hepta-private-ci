# Pocket4 报价停滞的实证根因与 source → guard 边界

取证日期：2026-12-17。远端只读快照时间为 13:55:14–14:12:38 UTC，即纽约时间 08:55:14–09:12:38 EST。本报告追加在已冻结的 live checkpoint 审计之后，不修改其原始证据。账户、订单标识、原始 execution 行、恢复 attestation 和原始工具回执只保存到私有证据包；公开结果仅保留输入摘要、行偏移和可复现的检查分支。

## 1. 已确认的因果链

**本次无法获得新有效报价，直接原因是执行服务在恢复已接受命令时缺少绑定的完成证据，继而网关无法启动报价入口。不是 Hepta Neuron 权重缺陷，也不是通过改变训练 period 就能解决的问题。**

| 层 | 本次实际观察 | 对下游的影响 |
|---|---|---|
| 执行恢复 | `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`；启动进程 exit 6；服务反复重启 | 未形成已就绪的执行事件服务 |
| Tool Gateway | `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`；每轮等待约 240 秒后 exit 7 | `/run/user/1000/heptatrader/tools.sock` 与 `supervisor.sock` 未创建 |
| 报价采集 | 原始 segment 连续记录 `SOCKET_CONNECT_FAILED`；一次快照中 187 次采集全部失败，`QUOTE=0` | 进程活着、文件增长，但没有新增有效报价 |
| Readiness | 最近可用报价时间仍为 `1793768352990`；24 个固定 probe 均 `INPUT_UNAVAILABLE` | `HOLD_NEW_FUSION_WINDOW`，不产生新的效果验证样本 |
| 前向验证门禁 | 要求最新报价不超过 5 秒、固定 probe 至少 20/24 可用，并重新核实原始 source proof | 当前 HOLD 不能获得前向注册或 evaluator 准入 |

这条链由当前状态、当前新 segment 的原始失败事件、systemd 原始日志、已部署二进制来源，以及一次隔离原生重放共同支持。它解释本次故障及当前新数据阻塞；本次没有逐日重放过去 43 天的全部运行日志，因此不把当前根因外推为这 43 天每一时刻唯一的故障。

## 2. 恢复检查拒绝的是哪份真实输入

正在使用的 execution 二进制为 `execution-candidates/sdk-9682cca-20261027/payload/bin/hepta-ib-executiond`，5,832,328 字节，SHA-256：

`b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`

它与已安装发布 manifest 的二进制摘要完全一致。manifest SHA-256 为 `c8d7258efc59bd70c420f4bf61aef114790842af5366bfa738e3ef6f6a62480a`，标记源 commit 为 `9682ccade08f936c1ffe48952e3036d06244a684`。没有凭发布目录名称猜测正在使用的源码版本。

两份真实恢复输入为：

| 输入 | 字节数 | SHA-256 |
|---|---:|---|
| `ib-fx-cash-restart-attestation` | 192 | `d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447` |
| `oms-journal.jsonl` | 53,092,563 | `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80` |

attestation 是 `HFXR1` 格式，记录内 `sha256:` 校验一致；恢复起点为 `1793743883318`。journal 完整读取并摘要校验，共 47,519 行。起点之后有 12 行：一次接受记录、一次已发送记录、一次订单状态记录，另有两次发送前事件和七次 broker error。**没有 `broker_execution` 完成记录；唯一相关状态是 `PreSubmitted`，没有可作为零成交完成证明的 `Cancelled` / `ApiCancelled` 终态。**

已部署源码中的 `ApplyIbPaperFxCashRestartCatchUp` 最后要求每条已接受的提交均属于 `completedOrders` 或 `zeroFillCancellations`。本次真实输入不满足该条件，所以返回上述拒绝码。源码链接：

- [已部署版本的 catch-up 检查](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)
- [已部署版本的恢复读取与 journal 筛选](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp)

catch-up 文件 Git blob 为 `2c25816274a91aa33021b3b5a4d39cbd92aaa503`，与本次检查的最新 HeptaTrader commit `ffec655e69c610e0c4af41c00e3565e84edeb940` 中该文件完全相同。因此没有证据表明仅升级到该最新文件就会修复此输入；当前拒绝也不是旧 checkpoint 过期检查或 period 摘要失配。

**缺少完成证据，不等于订单目前仍有效，也不等于订单从未成交。** 本报告没有向 broker 查询现状，没有提交、重发或取消任何命令，也没有把某条缺失记录伪造成新的原始证据。

## 3. 一次隔离的原生重放

重放使用上面实际源码的未修改 C++ catch-up 函数。所需三个类型声明从同一 commit 的原始头文件逐字提取；字段布局依赖的经济证据头文件也固定到原 blob。编译使用 `g++ 14.2.0`、`-std=c++17 -O2 -fno-fast-math`，只运行独立纯函数，没有启动任何生产 daemon 或 broker client。

输入是原始三条相关 journal 行，分别保留其完整字节、行号、字节偏移、长度和 SHA-256。其余九条起点后事件不属于此函数消费的接受/提交/执行/状态类型。公开的 [CATCHUP_REPLAY_RESULT.json](CATCHUP_REPLAY_RESULT.json) 给出这些偏移与摘要，不含原始账户和订单字段；原始行只在私有包内。

结果：

```json
{
  "accepted": false,
  "reason": "IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID",
  "baseline_unchanged": true
}
```

因为没有执行记录、唯一状态不是终态，而函数已经通过 baseline、提交和接受记录检查，这个返回定位到最后的“已接受提交缺少完成证据”分支。没有改阈值或删记录来使重放通过。

[replay_catchup_failure.py](replay_catchup_failure.py) 在重新运行前逐一检查源码 Git blob、attestation 字节摘要、记录内校验、三条 journal 原始行摘要以及输入总体 population。它只写指定的本地隔离工作目录。重放说明与全部工具回执位于私有包中；它不构成生产恢复操作。

## 4. 为什么不是旧目录或固定 period 排除了新报价

feed、trainer 和实际 readiness 进程的配置都指向同一 `laya-resident-reset-1791349390533/input` 目录，并绑定相同 period SHA-256：

`61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f`

当前 period 文件摘要与配置一致。文件包含开始时间，没有结束时间上界。实际 quote reader 读取 `segment-*/quotes.jsonl` 与显式 `completed_history_sources`，不会从旧 `export_directory` 取代当前 feed；本次 `completed_history_sources` 为空。旧 EUR.USD 导出目录确实很久没有更新，BTC.USD 导出目录不存在，但这不是当前 readiness 读取旧报价的路径原因。

readiness 的实际进程为 PID 3214，工作目录对应 release `b6d69fd56b201431e9c34f186c1290b400a07feb99fa8aeb891d83e94675c021`。本次直接读取它自己的配置和源码，不能用 feed release `cfd9…` 的相似文件替代。

该版本为近期 probe 保留近期完整记录，只有近期集合为空时才返回最新一条旧记录用于诊断；它仍保留旧价格冲突检查。报价的 `known_at_ms > now_ms` 才会按因果可知性排除，不存在把全部新报价挡在旧 period 结束时间之外的规则。当前旧报价同时得到新的原始 `FAILURE` 记录与缺失 socket 的独立解释，并非只凭缓存状态猜测采集停滞。

`STALE_HOLD_HEARTBEAT` 仅可复用已拒绝的 HOLD；不能复用 READY 授权。它显式保留最近一次完整 source 检查时间，新的失败记录不会被当成新的 quote，也不会刷新 quote TTL。当前失败事实不支持放宽这些规则。

## 5. Source 到训练/验证门禁的真实边界

实际 trainer/evaluator 通过独立 guard release `d0cd7ea3c18b9eaef9c28559a812785830c042f0fa829b7b29db67895890d9e1` 的 `historical_training/resident_resource_guard.py` 启动。该文件 SHA-256 为 `2eb29494f25e7c94c7d9b109e36479e01044c5d5e846aee252634f97ebea1cc7`，由运行进程的 `PYTHONPATH` 定位后实际读取。

- **历史训练资源检查**：普通 trainer worker 只在这一层检查资源与 hold；`admission_scope=HISTORICAL_TRAINING_RESOURCES_ONLY`。仍须由 resident 校验真实不可变历史数据、因果成熟标签和未使用行。当前 live quote 不是该层历史训练的必要条件。因此不能把 trainer 当前没有 GPU forward 全部归因于报价故障；之前观测到的时间窗口、候选队列和资源压力约束仍须分别成立。
- **前向注册与 evaluator**：检查原 period/schema/rule、状态不超过 120 秒、quote 不超过 5 秒、24 个固定 probe 至少 20 个可用。若原 source health 已 HOLD，则显式追加 `SOURCE_QUALITY_HOLD_NO_REFRESH_AUTHORITY`，不请求新的来源授权；即使状态为 READY，也须再次验证原始 source prefix 与新鲜扩展。

因此当前执行恢复缺证据会阻塞真实未来质量对比。它不能靠直接编辑 ACT/PRICE 权重解决；同样，离线 WSP 的数学定位和历史固定输入实验仍可继续，但不能据此声称已经完成新的真实端到端收益验证。

## 6. 可 review 的最小修复方向

本次已经完成诊断与纯函数重放，生产 hold、服务、attestation、journal、模型权重均未改动。下一步应围绕真实缺失证据做修复：

1. **保持原命令身份和原始历史**。把本次 command 的内部关联标识、输入行 pins 与 checkpoint pins 带入已有的只读 reconciliation 流程；只接受 broker 原始、能绑定到同一命令和服务/连接身份的完成证据。不得从 `PreSubmitted` 推断最终状态，不得重发命令。
2. **离线验证追加的真实证据**。获得有效的完整 execution 或满足现有严格条件的零成交终态后，在私有副本上重新运行同一原生函数，并验证所有相关接受记录均闭合、baseline 仍满足原约束。不能靠删除接受记录、重写 attestation、人工移动 checkpoint 时间或跳过失败分支完成恢复。
3. **改进诊断而保持拒绝语义**。可以在 `ApplyIbPaperFxCashRestartCatchUp` 的最后拒绝分支增加独立诊断字段：缺失的证据类别、接受/提交原始行摘要和关联身份摘要；保留现有总拒绝码与返回值。再由采集状态暴露“执行恢复未就绪 → gateway 无 listener → quote transport 失败”的只读依赖信息。这样 agent 能定位真实阻塞，不会把 `systemd active` 当作报价服务可用。这是可 review 的代码改进建议，本次未部署。
4. **恢复后重新满足原数据门禁**。实际 listener 和原始新鲜 quote 恢复后，还要重新满足原始 5 秒 quote TTL、5 秒 endpoint tolerance、30 秒 path gap 和固定 20/24 probe 规则。任何新的前向质量比较必须重新冻结候选并取得独立未来样本；本次历史恢复输入不能充当模型效果样本。

## 7. 原始来源 pins 与保存范围

| 实际读取的文件/配置 | SHA-256 |
|---|---|
| feed config `b7ac48…` | `4428063fc149344022ff55e33bfabedac98e7ef5324cd2ccc64a6b6003259bf9` |
| readiness config `f47d7a…` | `11bd8a4bfd3bf14a9e6eb28215bb3e4903f8fa1fd11fe825f3d5fff4038f0f51` |
| 实际 feed `shadow_source.py` | `d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6` |
| 实际 readiness `source_readiness.py` | `30c2fddec8277c552cdccd63ce41f9ad09fdefd9084a68855d639bf129b552bf` |
| 实际 readiness `readiness_heartbeat.py` | `bc13d0d2e591d8445e804603ee13e4ac7e071fb9849443ef2ba9420cf42f4461` |
| 实际 readiness `resident_data.py` | `b39fd1470c56f53f6753f5fcd22f3de2f6ce678aa4b052319e5cae9fa1fba5c1` |
| 实际 readiness cache | `8e027876561cec8b16bba7a92fa6fe0261f4faad769b0b37a081e14111e00390` |
| 实际 operator CLI wrapper | `1611e218c9b627b88d2336beea9492e5d86cbf5cf2233c2f423a9f2f22b39a51` |

readiness 配置中的对应源码摘要均已核对；缓存实现另行读取并固定摘要。原始 runtime 源码、所有九次只读远端任务的请求/状态/分页回执、原始 payload、私有三行 capsule、源码版本 pins、离线重放源与结果，保存在 `Hepta_WSP_Source_Readiness_Evidence_20261217_77ebb_private.zip`。完整 53 MB journal 未下载保存；已在远端完整流式读取两次且获得同一摘要，仅抽取纯函数实际消费的原始三行。私有包的完整 archive SHA 见 [PRIVATE_SOURCE_EVIDENCE_PIN.json](PRIVATE_SOURCE_EVIDENCE_PIN.json)。Library 定位保存在私有回执中。

`temperature` buffer 与 base scalar count 的区分另见 live checkpoint 审计的 `PARAMETER_COUNT_ADDENDUM.md`。新私有包同时保存了该 installed `register_buffer` 源码取证回执；不改写先前已经保存的 live checkpoint archive。
