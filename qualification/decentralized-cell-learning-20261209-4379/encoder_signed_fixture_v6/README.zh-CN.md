# V6：签名测试正文已冻结，远端提交效果未知

**UNKNOWN。** 原请求 `hepta-objective-qwen-preinstalled-cpu-4379-v6` 的唯一一次提交意图遇到 HTTP 499。原受管路由状态为 RECONCILIATION_REQUIRED，提供方适配器本地账本返回 MAY_HAVE_BEEN_SENT。没有已确认的任务版本、远端状态、执行制品或账单。因此加载次数、前向尝试次数和完成次数、耗时、下载量与费用都是 null。未重提、未换账号，未用 V5 的向量替代。确切的零仅是**本轮回收制品 0、获证用户轨迹 0、采纳训练更新 0、V6 原生读出验证 0**。

## 冻结对象

输入来自同级 `encoder_owner_replay_v5/evidence/FIXED_AUTHBUS_INPUT.json` 的 body 字段。它是仓库固定合成请求经原 Agentd AuthBus 测试签名、RunStart 和 Memory Replay 校验后的 ObjectiveFunction。协议正文 2,576 B，原样保存在 `input/OBJECTIVE.json`，SHA-256 `8b3e8c8228263c0281cfdd2b76b0dac2e4234c776ed747c83c14e394d2be2159`。云端源码只携带这份公开合成正文，不含签名、观察凭据、真实用户内容或授权材料。

V6 是独立预先固定的 CPU 配置，输入上限 1,024 token，超限拒绝；模型程序至多一次前向。任务申请 600 s，源码内部预算 540 s，私有、禁网，复用原 Qwen 挂载与 V4 元数据。它与 V5 的 739 B 输入不是同一请求，原模型资产在 V6 **是否实际校验未知**。未把预算上限当作计费，也未把计划中的 Q24 测试计为执行结果。

## 证据链

| 步骤 | 事实 |
| --- | --- |
| 冻结和来源 | 源码 37,048 B，SHA-256 `1d6a6c0e54c33996c8aecf72b2036315232f744f58066acee4684ac0b5753093`。上传主机回执完整状态退出 0，单独读取 stdout 遇传输错误；后续正式计划核对了同一源码摘要。 |
| 原执行 | 路由器使用受管执行封装，摘要 `35c85fe94b8ebb995c71a8870835d9e0d451c86b6d7c04deb70a114a413768f9` 与适配器 intent 完全相符。原始 provider_request_id 为 `hc-41fc0d514eb6a0df416b48f92274474ae98e1e9b`。路由记录 1 个 submit intent，无已确认回执。 |
| 两次原请求核对 | 原请求仍需对账。外层命令退出 0 不是模型成功。 |
| 官方适配器 inspect / status | inspect 为 local_ledger_only；status 为 observed_remote=false。两者均未绑定 kernel_id 或 notebook_version，均有 HTTP 499 和 remote_effect_unknown=true。不能将这些数据解释为已确认未启动。 |
| 只读源码核对 | `runtime_receipts/QWEN_MANAGED_STATUS_CONTRACT_V6.json` 固定适配器源码摘要及关键行。其 kaggle_jobs.py:639–654 在 submission_state 未取得受理凭据时直接返回本地状态，不会给出远端实测。重复读取此本地状态无法提供运行证据。 |

在本目录运行 `python3 verify_receipts.py` 可仅用标准库离线复核原件与提交身份，不会访问远端、执行模型或触发工具。输出对应 `SOURCE_AND_RESULT_PINS.json`。原始提交程序与工作目录生成脚本在 `source/`。下一阶段的两个无训练线性探针、拒绝错配和撤销检查仅为待验证合同，见 `runtime_receipts/QWEN_OWNER_V6_PREFLIGHT.json`。只有恢复同一已核版本和制品后才能验，不得沿用旧特征。
