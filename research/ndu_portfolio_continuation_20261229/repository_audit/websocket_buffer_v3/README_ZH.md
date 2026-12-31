# WebSocket receive pump 有界接收：V3 SOURCE_ONLY

本包是可审阅源码及正常门计划。Rust编译、功能测试、FIX、FMT、本候选H执行均为0；七项回归是待运行定义。Root负责正常门和普通Git refs。

## 固定父本

候选基于已发表SSE修复提交15669799eca2d9583b9b442196fcc28c16cf7b58。目标codex-rs/codex-api/src/endpoint/responses_websocket.rs的Git blob为013541c473beb98af951ed6ee852d43f8406a226，53465B / f8b8364529d1fdd0d70c22958ab47cf5fcb6b821d51a37303061459ea00bcc4b。它与已读main38d229cf1b4cea13170d60c666d8a3c371263949及85f审计基准逐字相同；这不代表三棵完整树及依赖相同。

156的Cargo.lock为419881B / 70491b899f28f76e53dc901c1263e1a028d5e2decebae9268ce5ff0650d67a23，与38d锁对象不同。capacity b336的14件候选、target、V8配对与普通门完全独立。SOURCE_BINDINGS保留固定父本及支持件原始身份；两个新源在156完整src目录树中原本缺席。

## 真实调用与修复

原WsStream::new持续从真实WebSocket读取，向无界mpsc写入。上层虽有1600槽ResponseStream队列，run阻塞于下游send期间仍不能限制底层排队消息。此为源码上可达的慢消费者风险，本轮没有运行旧实现复现。

新私有receive_buffer对等待队列限制1600个消息槽及64MiB的Message::len逻辑payload。空消息也占槽。OwnedSemaphorePermit随拒绝、出队提取message或队列drop释放。预算不要求下游继续poll。

容量拒绝/满队列时不能把终态错误再排到已满队列。固定一个oneshot保存原owned WsError，watch仅保存首错文本；先保存错误再通知。next是oneshot唯一消费者，保持原Option<Result<Message,WsError>>及公开WebsocketTelemetry签名。outer run仅读watch文本，可以中断等待下游send的run，并沿原guard.take→drop guard→drop stream→发送终态的次序退休连接。

普通transport/Pong错误有槽时仍按原类型Err入FIFO，保持前序消息。只有容量/满队列终态走独立watch，不能描述成所有网络错误都立即越过阻塞下游。显式失败后可丢弃该失败响应尚未交付的数据，不会静默丢帧并声称正常完成。

Ping/Pong、正常Close、现有32槽命令队列、协议解码限制与派发标记不改。现有Drop仍abort唯一pump，无新增后台任务。next遇watch关闭且无终态时只关闭该select分支，继续等FIFO，不会忙等。probe与run均能看到真实错误。

## 界的真实范围

64MiB只约束排队逻辑Message::len总和，不是进程RSS/全链内存上限。一个已解码当前消息、协议/压缩缓冲、对象与帧头、下游事件、解析瞬时分配另计。错误槽数量固定，不宣称错误文本字节固定。没有为阈值运行负载筛选。

生产改动3文件共413行：旧大模块仅52新增/9删除的必要接线，新生产模块97行，新测试255行；未改Cargo、锁或公开接口。旧内联测试helper只调整可见性供同父的测试模块复用，没有新增单用test-only生产函数。

## 原草稿与独立意见

v0把错误只写watch，probe仍仅读next，产生error→EOF回归；完整草稿及peer d7b660原文保留。中间v2尝试Arc<WsError>错误类型，与telemetry既有签名不相容，未编译/运行。V3使用oneshot，保持原错误类型并增加真实probe回归。上述都是SOURCE_ONLY发现，未伪造运行失败。

V3窄审b52c71834da1513d4f23c977f3eac5f313a8ab28已全字读取：未见新的确定终态所有权/竞态阻断，但明确0编译/测试，不当作资格通过。

## 正常验证

在独立固定156 checkout/target，以完整before与absent守卫应用。just test -p codex-api，成功后just test -p codex-websocket-client，再just fix -p codex-api、just fmt。保留runner、锁、features、sandbox、nextest默认retries/timeout；FIX/FMT后不复测。实际H0/full/durable/双EOF及全部结果/日志才接纳下一门。详见NORMAL_GATE_PLAN.json；目前没有为该候选创建远端checkout或派发命令。

本文不改变Root的全仓coverage计数；这里的来源与先前6源审计信用去重。
