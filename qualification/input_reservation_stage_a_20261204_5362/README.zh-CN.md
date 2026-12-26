# 原 Learning 账本输入预约：阶段 A（永久历史与格式边界）

本切片以已发布的 Agentd 提交 `266e3644dc02f13bfdf39193f2b6f9666780c788`（tree `8eef45e88a9d909b04198aadab1bd15102257f61`）为父版本。它实现首次因果预约协议的账本基础；当前文档写入时，原生验证尚未开始，测试代码存在不等于测试通过。

## 已实现的窄边界

新增事件 tag 10：`AuthenticatedInputReservationV1`。原 tag 0..9 的编码分支、字段顺序与摘要域不变。新事件不复制原输入字节，只记录有界的原 capture/RunStart 身份和锚点、精确输入长度与摘要、canonical snapshot、objective/policy、完整预算承诺、生命周期边界及 Generator/信任分发元数据。输入 profile 仅接受现有 structured invocation；request 与 run context 各限 1..65536 字节。既有单事件 64 KiB 和账本容量没有放大。

原 LearningLedger 新增从完整事件链重建的 episode→reservation 索引。它与历史 decisions 索引永久互斥：已经有任何历史 V1/V2 Decision 的 episode 不能追加预约；已经有预约的 episode 不能追加另一预约或旧 V1/V2 Decision。换 record ID、签名 key、预算、generation 或撤销记录均不清除已用状态。精确原事件重放保留 IdempotentReplay 语义，只返回历史 receipt。

新预约显式承诺原 predecessor，首次追加必须等于原 core 的当前 head；genesis 可以使用零 predecessor。全历史回放重新执行同样规则。checkpoint 只从原完整链重建，增加 tag 10 的类型说明；它没有被变成可单独恢复已用状态的可信缓存。

`historical_input_reservation` 只返回原链中的只读记录，包括已撤销记录，不创建执行许可，不推进 witness，不声称当前授权。撤销影响 active 投影，永久 episode 索引不变。预约不是 Decision/Outcome，不能独自产生 dataset、credit 或 episode terminality，也不允许伪装成 dataset→artifact 的 unlearning source；原 Revocation 仍可明确撤销预约。

RetrievalAssignment 是独立输入事实，不在 decisions 索引中。它可以在同 episode 的预约前后合法存在；此切片不把检索误判为已完成 canonical Decision。Agentd 的旧 Decision→Memory Replay relation 显式拒绝预约事件，不把它降级解释为旧 Decision。

## 还没有实现的能力

这些公开 record/context 值和其他 pure-core 类型一样，首先是结构化断言。Generator 字段与 authentication_digest 的非零检查不是验签。本阶段没有给 LedgerWriter 增加生产预约入口，没有让普通调用者绕过原 typed writer 持有底层可变文件，也没有签发任何 fresh token。

原 writer 当前验签、同一原 witness ACK 后才产生 non-Clone live token、强 profile 的 fresh RunStart、真实 worker 内消费许可、完成后的新 Decision V3 签名，以及预约撤销的 V3→outcome/credit 传递失活，属于后续阶段。tag 11 尚未定义。不能根据本阶段的冷读、摘要或新类型名称声称已证明首次实际计算。

原 owner 的文件路由和独立 witness 不可回退仍是将来的生产前提；pure core 自身可被复制，不能证明跨恶意机器的全局 exactly-once。Memory Replay、ModelUpdate、FinalUse 和可付费 usefulness 均没有因为本事件新增而获得许可。保存结构化输入也不代表保存了七 owner 的全部输入或任意外部老师的完整 token/tool 轨迹。

## 必须执行的资格门

新增 7 项 ledger 测试覆盖：历史预约经过撤销、精确重放和冷重建仍永久占用；两种旧 Decision 在活跃和撤销后均拒绝预约；预约不能成为旧 completion、dataset 或 unlearning source；错误 predecessor/profile/长度/身份约束在追加前拒绝；真实原 DurableLedger 文件冷恢复与 inspect 保持逐字节一致且不追加新事实；新 codec 完整解码并拒绝所有严格前缀及尾随材料；检索输入可以围绕预约存在。

新增 Agentd 集成测试使用实际 CognitiveStore 的 Source/Memory revision/current Replay grant，证明一个实际 pure-core 原链预约不能被旧 relation adapter 兑换成 Decision source。它使用显式测试身份元数据，不声称真实生产 Generator 已签署预约。

计划使用项目规定的 just 命令：初始化 fmt/scoped fix/ready fmt，核验机械 delta 后分别运行整个 learning-ledger 项目与 Agentd decision_replay_binding 集成目标，offline、locked、retries=0。有资格后执行最终 scoped fix 与 fmt，核对最终源码与通过版本一致，不在最终修复/格式化后重跑测试。任何编译失败、超时、辅助 wrapper 错误或源码语义变化均保留原证据并按真实新版本处理。

## 后续顺序

先完成本阶段原生门槛与独立审查，再增加原 LedgerWriter 的新的签名域和 fresh-append/witness 返回类型。生产接入仍保持关闭，直到同一条私有控制流能把 input ACK、reservation ACK、一次真实 worker entry 和新的 Decision V3 连起来。强 profile 的首次资格只允许原 host 当次新发表的 RunStart；历史重放和 UNKNOWN 不重新铸造执行许可。
