# 原生轮次的终态究竟保存了什么

以下是对同一固定提交的补充追踪。路径相对 `codex-rs/`，逐文件及逐段身份见 `TURN_ITEM_PINS.json`。原始入口的完整审计见同级 `agent_action_source_audit/`；本补充文件与新增源码段记录由本目录 `PACKAGE_MANIFEST.json` 单独校验。

## 只能确认一轮输入与累计输出

在 `app-server/src/bespoke_event_handling.rs:1308–1333,1501–1553`，正常的 `emit_turn_completed_with_status` 只做以下选择：

| 条件 | items | items_view |
| --- | --- | --- |
| 有最后一条 Agent 消息 | 该单项 | Summary |
| 没有最后消息，含中断/错误路径 | 空 | NotLoaded |

因此该路径没有把本轮所有工具动作放入完成通知。虽然 `app-server-protocol/src/protocol/v2/thread_data.rs:353–386` 的通用 DTO 也支持 Full，且缺省反序列化值为 Full，不能把这个类型默认值当作本次实际覆盖证明。Full 自己的说明也只覆盖持久化历史中可得的 ThreadItem。

`hepta-infer-worker-host/src/native_app_server.rs:1484–1558` 的观察器把匹配 thread 和 turn 的 AgentMessageDelta 追加到一条有界输出字符串，检查累计输出 token 没有回退，并使用真实完成事件核验适配器的终态关联。该输出不是逐 item 的分段记录，更不是每次调用前输入、模型提议、工具执行与结果的交替序列。

`hepta-infer-core/src/native_control.rs:65–99` 中的 succeeded 要求同时满足实际终态、Completed、边界 Succeeded、没有停止原因、ObservedReady 与非空终态关联。成功结算才会进入可选本地捕获。对该集合估计总体成功率将产生选择偏差；没有失败分母时不计算成功率。

## 为什么另一条内部事件流仍不能直接用于监督

原 worker 在 `native_app_server.rs:554–576` 创建临时线程时没有请求原始事件。协议 `v2/thread.rs:149–155` 明确把 experimental_raw_events 定义为默认关闭的内部用途选项，`app-server/src/request_processors/thread_lifecycle.rs:325–339` 在未启用时跳过两类原始通知。本次没有变更此设置或采集原始事件。

即使既有合法宿主具备此事件源，`v2/item.rs:1339–1346` 的原始项只有 thread_id、turn_id、item，`v2/thread.rs:1810–1820` 的完成通知才有 response_id 和可选 usage。缺少共同的物理生成 attempt、原始项次序及相应输入承诺。而 `core/src/session/mod.rs:3481–3519,3729–3742,3903–3916` 还可从会话记录或跨 Agent 通信记录发送原始项。见到原始 DTO 不等于确认是某一教师的物理输出。

最小验证路径仍应从实际宿主取得生成前的输入 witness，在原物理 attempt 内为每条观察到的模型提议绑定次序和原项，再将被接受的提议关联到相应的工具执行 attempt。整轮完成、模型响应完成、工具终态和学习授权各自保留。缺项或冲突应明确标未知，不能用一条最终消息、拼接字符串或时间顺序补造动作。
