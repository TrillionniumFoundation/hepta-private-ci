# Gen3 的来源授权连续性：明确复用当前会话

状态：设计冻结；本文件不表示恢复命令、Gen3 发布或任何实验已经通过。源代码的 V2 数值 warm start 已独立准备；下一阶段按本合同接入真实来源、ModelUpdate、发布和冷读。

## 1. 已发生的版本转换不能忽略

第一次原生训练得到 gen2 时，Artifact 内 `REPLAY-USES.json` 是原始来源授权的完整历史描述，一般为各 policy 的 revision 1。NEXT 的显式新 source session 对同一实际 Memory policy 追加 revision 2。原 Artifact 中 revision 1、原签名与原截止时间保持原字节。

CONTINUE3 不得再调用只从原 `REPLAY-USES.json` 构造 predecessor 的首次 session 准备器；那会用 revision 1 对已经是 revision 2 的 SQLite 当前状态请求后继。正确拒绝这个请求不能用覆盖旧描述、重新 grant_first、忽略 revision 或重置 namespace 来绕过。

本阶段选择最窄路径：**显式只读恢复 NEXT 已完成、仍有效的同一个 source session**。CONTINUE3 的新请求必须给出这个原 session ID。恢复不签新来源证明、不增加 policy revision、不延长任何期限、不执行旧 NEXT 操作。

## 2. 状态与允许的转换

| 状态 | 实际来源事实 | 允许操作 | 拒绝条件 |
| --- | --- | --- | --- |
| ORIGINAL_RECORDED | gen2 原件保留 revision 1；它可能仍当前，也可能已过期 | 验证历史出处；首次显式新会话准备 | 不得把历史描述当当前 Replay |
| SESSION_RESERVED | create-only REQUESTED、PREPARED 已留存 | 同一次已授权签名/后继事务按原流程推进 | 重复创建相同 session、缺原请求、身份不同 |
| SESSION_PARTIAL | 原签名或至少一次后继已经发生，但批次缺完整终态 | 只读保留原签名、实际返回、Pending 与错误 | 不补签、不补发、不盲重试；不构造 Issued 类型 |
| SESSION_COMPLETE | 新签名、每项真实 grant 返回、cut completion、完整批次 archive 已成功 | 按完整原件重建描述，向实际 owners 请求当前核验 | 任一原件缺失/摘要或签名不符/批次错误/条目重复或遗漏 |
| SESSION_CURRENT | 原普通签名仍有效；原窗口未结束；实际 cut 当前；SQLite 最新 policy 恰为原返回 revision 2 | 当前作用域下的 Replay；另行获取本次 ModelUse/ModelUpdate | revision 已变、过期、撤回、内容/引用修订、权限/根变化、Pending 或失败 cut |
| CONTINUATION_RUNNING | 同一 live source scope + actual current parent + 新 D2 + 两项数值权限已入场 | 从完整当前父参数执行一次有界优化 | 不允许先释放来源/父模型，再凭描述训练 |
| CONTINUATION_RETURNED | 原训练返回、部分进度、成本和后置检查都已捕获 | 后置检查通过时申请真实 Artifact 发布；失败只保留事实 | 不能把失败误记作零成本/零执行，也不能自动重训 |

`SESSION_CURRENT` 是当前 owner 核验结果，不是能够序列化或跨进程复用的权限。每个新进程都从真实 owners 重新得到它。

## 3. 只读恢复必须逐项核对的原件

使用原已核验 namespace/custody directory FD，在由原 session ID 派生的同一目录读取完整 `REQUESTED.json`、`PREPARED.json`、`SIGNED-RETURN.json`、每个 `GRANT-XX.json` 和 `ORIGINAL-RETURN.json`。目录和关键原件缺失均拒绝；恢复入口不得创建空目录或补文件。

完整 PREPARED payload 必须重新核验其原普通 Evaluator 签名，使用原 issued/expires 字节和当前真实 protected time。原 root/trust/role/credential/revocation 不变地生效。此处不能用 Recorded 历史签名接口给过期的新 source-session 签名恢复当前权限。

载入的 session 必须仍绑定同一原 Artifact、完整 gen2 数值模型、authored root、原 native Dataset、完整来源字节/引用承诺、consumer/workspace/parameter scope、原 Memory/learning/clock 身份。PREPARED 中记录的当时 CURRENT 观察是历史出处；现在仍须重新读取真实 Artifact CURRENT、完整祖先以及所有 Dataset withdrawal。

每个原 grant 返回必须与同项 signed intent、原 predecessor 和请求匹配，包括 policy ID、revision 恰为 predecessor+1、owner、consumer、workspace、Memory revision/content/引用、purpose、expires、operation digest。每项 cut completion/authority postcheck/archive 以及最终 batch result 必须完整成功。只允许完整集合，不能丢弃失败来源后重归一化。

再通过现有 actual owner 的 `read_observed_goal_error_grants` 和标准 live Replay 读取**原返回的 revision 2**。同 ID 的其他修订、相同 bytes 的其他 Memory、任一真实 tombstone、修改/撤回、到期以及未知当前 cut 都拒绝。返回的描述本身不代替 SQLite 当前记录。

## 4. 过期与未知结果

若复用会话已经过期，本阶段明确返回 HOLD_EXPIRED；不得自动再签一个不同会话、不续用旧签名或旧 lease。需要的新后继协议必须另外绑定**实际即时 predecessor revision 2**和完整先前 session 发行事实，再由新的当前 owner 明确授权，经过原 owner 的事务性 MAX revision/tombstone 检查。这不是把 revision 1 的首次路径换一个 session 名字。

当前第三次普通入口的 UNKNOWN 操作不进入本阶段恢复或重执行。新的验收实验使用独立、预先固定的新 namespace；旧失败与 UNKNOWN 的成本和原件继续保留。

## 5. 从当前 gen2 到真实 gen3

CONTINUE3 使用同一当前会话授予的旧来源 revision 2，以及第二个真实任务新产生且经 owner 准入的来源 revision 1。原冻结器冻结完整 ledger prefix，因此 D2 必须明确包含原行与新增真实行，形成累计重放；不以更换 snapshot ID 冒充新信息。

旧来源和新来源在同一个真实 Memory/SQLite live scope 中去重读取。原 D1 的历史身份、当前撤回与父 Artifact 完整祖先继续核验；D2 使用本次新冻结、真实当前 Evaluator 证明。新会话只使来源可用，不能延长旧训练、评估或 namespace 的任何权限。

进入数值前另行核验 actual Registry 中绑定完整当前父模型的 ModelUse，以及绑定完整新 D2/训练计划/原 source session/代码与运行映像的 ModelUpdate。两者都是新事务的真实权限；source session、Dataset 与 Artifact 描述不能替代它们。

优化初值是当前父模型完整 1024 weights+bias；3073 个持久化参数（包括固定 mean=0/scale=32）逐字节保留、验证和继承。本次实际数值预算仍固定 **5,000,000 微秒**；不把既有 API 的上限用作扩大本次预算的理由。

gen3 使用新的 create-only intent、完整训练原返回和真实 publication ACK、独立 CURRENT floor。full V2 manifest 保存真实单一 gen2 前代和从完整递归材料重建的所有祖先 Dataset union。新 runtime 身份来自本次实际 `/proc/self/exe`，不复制旧运行映像摘要。

冷恢复必须读取完整 gen3 payload/3073 参数/真实来源与授权原件，并在当前 owner 下重新检查祖先、withdrawal、CURRENT 和权限。冷解码本身不授采用资格。本阶段继续 **NO_ADOPTION**；旧任务保持、独立校准和同预算优越性仍需真实新验证证据。

## 6. 数值入场的末端时间门

实际 Host/SQLite live scope 排除 Memory、引用和 policy 的并发修订，不能阻止时间流逝，也不能锁住独立 Learning writer 或 Registry 管理事件。

在最后 Artifact I/O 之后，每个 dot 重新获取 actual learning writer 的短锁，核私有不可变 receipt 对应的真实 source active projection、binding、完整 backend/witness 与原 prefix ACK。新的 opaque borrowed current cut 不重复原 receipt 哈希；它必须拒绝 backend 已前进但尚未 ACK。

真实 ModelUse 的 `verify_use` 和 `with_verified_use` 可能等待 Registry，所以末次来源时间门放在它们的最内层 consumer callback 中。源码中 `validate_token_live_witness` 返回 owned witness 时已释放 Registry MutexGuard；`with_verified_use` 的 consumer 不持 Registry guard，区别于 `with_dispatch_boundary`。因此原 live entry 可以在这里安全重入同一 Registry，重验真实 Memory/Cut/Replay，而不是只检查之前记下的时间。

之后使用原 live entry 的真实 protected clock/Registry/Replay deadline，再核新普通 source-session signature、原角色当前性、实际 owner/完整祖先时间。writer 锁保持到该 dot 返回。没有大 hash 或第二轮 Artifact 扫描放在这个末端时间门之后。这里保证的是有界 consumer 的入点复验；不声称从入点到整个计算完成期间所有独立 authority 都不可撤销。原值与后置检查因此仍必须一同保留。

任何已经返回的标量/训练部分进度均先保留；后来 source、Dataset、Artifact 或权限检查失败只使结果不可继续使用，不把已发生工作抹成没有执行，不自动重试。
