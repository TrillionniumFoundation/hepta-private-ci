# B48 普通接口后继与未证实观察

本批无新增已确诊生产缺陷，FINDINGS.json 为空。不修改生产源码或原测试，避免把接口存在与运行能力混成一个“修复完成”结论。

## A. 已经消除的一项孤立怀疑

Browser reconnect 仅检查 app 活性后调 start_once；孤立看旧请求返回时 session 不符会被忽略，可能猜测 busy 永久留下。已补读固定 B47 Controller blob `972917c5069f2f25f8c327dd0d71195536b9ee8b` 的 1–120、190–245、452–506。begin_connect 在 session 存在时拒绝 AlreadyConnected（60–63），显式 close_session 又会重置 chat host、epoch 与计时器。因此该孤立路径不足以确认缺陷，本批没有对其编写补丁或故障复现。三段上下文只记零新增路径信用。

## B. 两项保留未决的事件语义核对

1. close_agent.rs 保存 previous_status，在真实 close 调用后发 completion event，event.status 仍由旧状态计算；原 Err 会继续返回。是否存在消费者把该 event 误作本次关闭成功，需读实际事件转换/展示层。禁止仅凭字段名和原状态推断 OS worker 已停止。
2. send_input.rs 的 completion event 携带当前 agent 状态，submission 结果另行返回。需按实际 consumer 区分发送受理与 agent 运行状态，不能把二者合成模型输出完成。

后继固定 B49 包括 app-server 的 bespoke_event_handling.rs 与 outgoing_message.rs，供沿真实消费者确认。如果 consumer 本就按历史状态呈现，应明确关闭该疑问，不做无必要修改。尚未执行任何 agent 操作、测试或错误复现。

## C. 与主目标直接有关的正常接口回归需求

- 文本 ChatRequest 保留 Unicode/换行；增加其他模态需独立 typed 输入/encoder 初值合同，不能改写现有文本语义。
- 固定权重身份下的正常 forward 必须由数值模型消费，而不是由会话 rollout/localStorage recovery 或 metrics 记录替代。
- 联合四输出的 artifact/law/utility 需要同版本进入 NDU evaluator；accepted/persisted/queued 等操作状态仍保持原含义。
- 正常取消、关闭与冷恢复只在当前 owner/epoch/generation 上结束责任，未知结果保原身份；不增加权限、重放原操作或放宽测试。
- 对未来真正生产 postimage，遵守当前仓库 AGENTS 的 just fmt、原 scoped just fix 与 just test；涉及依赖变化须按原要求更新 Bazel lock。这里没有产生新的编译目标或通过回执。

B47 F47-01 的 read-only evidence store 首次失败永久缓存设计仍留在原冻结包，ROOT 未要求本批改动它；F44/F46 已由 ROOT 统一进入真实门。该状态不能用本批静态接口说明替换。
