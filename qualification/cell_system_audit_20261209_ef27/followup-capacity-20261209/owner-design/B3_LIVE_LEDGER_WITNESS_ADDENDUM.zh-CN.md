# B3 补充：live LedgerWriter 的 snapshot 与 witness 边界

固定基线 ec8844c4a4e7ad89dd8b26ecf22407c174db07db。状态：adapter 设计，0 次原生行为执行。本文不认定现有只读 snapshot API 违反其契约；新的 Plasticity/训练资格桥接不能把普通 snapshot 当成独立 witness 已确认的当前事实。

## 已核实的源码行为

| 位置 | 行为 | 对新 adapter 的含义 |
|---|---|---|
| hepta-learning-ledger/src/production.rs:272 | LedgerWriter::snapshot 直接返回 backend snapshot | 此方法不核对独立 witness |
| 同文件:308 | witness_frontier 独立读取 witness | snapshot 与 witness 是不同 owner 事实 |
| 同文件私有 commit（约676） | 先检查原 ledger/witness，append backend，再推进 witness | backend 先成功、witness 后失败是明确建模的状态 |
| 同文件约724 | witness 推进失败返回 IndeterminateAfterLedgerCommit，保留实际 receipt | 不能归为没有 append，也不能当作已独立确认 |
| 同文件:1127 | validate_witness_state 返回允许的 lag | 校验成功不等于 lag=0；lag=1 仅用于原事件严格重试/恢复 |
| hepta-agentd/src/intuition_policy.rs:101,114 | 同步 with_writer 与不等待的 try_with_writer | 借同一个实际 writer，不能重开/复制持锁文件绕过 owner |

原 writer 构造核对 ledger/witness binding。frontier 包含 anchor(sequence、chain digest)、segment、sealed。分段 ledger 不能只比较 head 或 sequence。原 validator 支持初始空 segment 的受限表示差异；新读取入口应复用该语义并要求零 lag，不用宽松的 head-only 判断替代，也不随意破坏原合法初始化状态。

## snapshot 为什么不足以独立确认

真实 backend append 成功后，witness.advance 可以失败。此时原 writer 保留已知 append receipt 和 backend 新 head；snapshot 可读到新 head，而 witness 仍停留在此前确认点。该 snapshot 对诊断/历史读取有用，但不能直接当成新资格使用所要求的确认 frontier。

历史记录仍存在、签名能验证，也不证明当前可训练。撤销、correction、dataset cut、角色分离和当前 owner 检查仍保留。live head 接线不会自动建立这些资格。

## 最小受控读取能力

新 composition 应取得与实际 policy/Outcome sink 同一个 Arc<IntuitionPolicyLearningSink>，从 host 内部实际句柄来源建立关联，不能只凭相同 digest 接受另一个 writer。

建议在原 LedgerWriter 模块内提供受控同步入口，读取私有 backend/witness，核对原 binding/frontier 语义，明确要求 validate_witness_state(...) == 0，再把作用域受限只读视图交给调用方。不能公开 from_parts(snapshot,digest)，不返回可复用训练 permit，不执行 append/CAS/修复/截断/自动 reconciliation。

owner lock 内至少保持：

1. 原 backend、witness、trust 的实际身份，不导入外部 snapshot。
2. 零 lag 及原 segment/sealed 语义。
3. 实际 writer 当前 trust distribution/generation/verifier。rotate_trust 可更换 writer 信任；不能静默沿用 bootstrap 保存的旧 verifier。
4. proposal 的 qualification head 与真实当前 head 相同；变化则原 admission drift，不能把新 head 填回旧签名。
5. gate 到实际 proposal 接受的当前性边界；释放 lock 后再使用时重新进入同一 owner 复核，复制 snapshot 不是永久当前。

lag=1 时拒绝新资格使用或回到原事件既有恢复流程。只读入口自身不能补 witness、mint fresh reservation 或提交 CreditBatch。

## 锁与时间约束

try_with_writer 可在另一个 owner 已持有时及时报告 busy，但不自动解决 callback 内的重入。若 owner-evidence resolver 在持有 writer 的 callback 中又等待同一 sink，仍可能形成循环。

实现前必须核对 resolver 调用图：要么消费同一同步作用域提供的只读 view 而不重新取锁；要么外部有界取得证据，再在原 writer 内复核完整 head/trust/时间绑定后接受 proposal。不能只把现有 proposal 函数包在 mutex callback 里就宣称并发边界闭合。

callback 不跨 await。队列、证据查询、锁竞争后的最终检查使用真实 owner 当前时间并保持原 deadline，不因已经入队就永久沿用先前有效期，更不能修改旧签名字段刷新资格。

## 待执行 gate

| Gate | 必须观察的行为 |
|---|---|
| 正常共享路径 | 原 policy/Outcome append 后，adapter 看到同一 owner 已确认 frontier |
| witness 不确定性 | backend 推进但 witness 未确认时，新资格使用拒绝；保留实际 receipt，不额外 append/CAS |
| 恢复后再读 | 原事件完成确认后，下一次只读 gate 才通过；没有制造新事件或 fresh execution |
| 分段边界 | 错误 segment/sealed 不被 head-only 判断放过；合法空段初始化保持原语义 |
| trust 轮换 | 新 trust 生效后，旧 verifier/旧签名不冒充当前资格 |
| 竞争/重入 | 同 writer 忙时及时拒绝，resolver 不形成同锁等待循环 |
| head 漂移 | 外部取证据后 head 改变，旧 admission 拒绝，不自动替换 head |

以上均为必要设计条件，尚非通过结果。此 adapter 不产生 CreditAllocator 签名、不证明 Neural→Decision 因果效能、不自动生成 NDU 调制器或应用参数。
