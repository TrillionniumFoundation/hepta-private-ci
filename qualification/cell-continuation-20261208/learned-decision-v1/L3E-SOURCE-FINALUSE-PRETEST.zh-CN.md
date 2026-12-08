# L3e：真实来源与 FinalUse 的同一次派发入点

状态：仅源码 PRETEST。没有运行测试、模型、程序、梯度或行为抽样；没有新增科学样本、采用或收益结论。依赖原 L3d 完整 Decision 原件、093/1d2 held worker，以及独立 `1c16839d2` 的双 Registry 权限内核。

此阶段不复用固定左动作或旧二分之一行为协议。实际动作仍是完整 learned research Decision 中的左或右程序，原完整 source、μ、唯一 OS word 和 ACK 不变。

## 派发顺序与锁

1. 在来源作用域之外，消耗一次原 FinalUse grant，先写 create-only claim intent，再调用真实 `claim_final_use`。返回的 opaque token 与原 witness SHA、原错误分别保留；claim 或归档失败不再领取替代 token。
2. 已经启动且仍阻塞 stdin 的唯一 worker 留在调用者中。实际 source scope 持有原 Host current-cut 与 SQLite writer 排他；实际 learning writer 核完整 Dataset active source/backend+witness、原 Decision ACK/active 及完整 Generator 签名。
3. 从实际 Memory owner 与私有 typed research ModelUse 取两个真正 token，内核要求同一个 Registry Arc、不同 lease ID、精确原 binding、当前 epoch/revision/revocation。实际 protected clock 在 Registry 锁内读取。
4. 在该短 fence 内进入独立的 FinalUse mutex。它从同一实际 namespace clock 取得最新时间。原 Replay/Memory 绝对时窗与 Instant deadline、Dataset/角色/session、ModelUse、全部两个 Artifact 祖先、原 Generator 和 effect 时窗在这个时点复验。Generator opaque evidence 在锁前验完整签名，锁内使用原 revalidate；不补签或改原期限。
5. 只有上述入点成功，才创建不可外构造的 dispatch entry，并对原 stdin 做一次 nonblocking 65 字节写入和 EOF。内层不做 Registry/Memory 重入，不重哈希原正文，不启动/等待子进程，不做归档。
6. 原 FinalUse 返回与 witness、原 Registry pair 返回与两个 witness 各自先捕获，再检查错误。任何后置失败不能抹去已写入的头。worker 的运行/终态/归档由后续外层在这些锁释放后完成，并保留来源作用域的所有 postcheck。

此设计只保证有界实际派发入点，不声称整个程序期间权限不可撤销。witness 是已发生核验的审计原件，不是可反序列化的许可。组消失不明、等待失败或原件归档失败仍是 UNKNOWN；不得从错误推断程序未运行并重放。

新 source/claim/Memory bridge 的完整源码摘要进入冻结计划。旧 kernel 单 token API、fixed-left、prospective、qualified-policy 路径及原签名/TTL 不变。新双锁路径必须由 root 冻结整体源码后做真实 native gate；普通 CLI 完整消费与独立 Outcome 是后续同一竖向闭环的下一步，当前不称已经执行集成。
