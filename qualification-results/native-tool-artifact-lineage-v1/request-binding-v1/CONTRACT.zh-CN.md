# 完整祖先约束进入实际 Tool 学习请求（待原生门检验）

本阶段以 a5a1ae1 的完整 manifest 闭包为前提，把它接入当前真实 Memory/Artifact source、独立冻结、ModelUpdate 和固定 Tool 子进程入口。源码尚未执行 Rust 测试；旧 f63fbb3 的独立工程运行不包含本阶段，也不能用其结果证明本阶段通过。

## 条件与不变量

1. 原只读 proposal v1 保留原完整正文和签名材料；其 opaque entry 没有祖先凭据，不能建立学习 request。新增入口要求 `ToolArtifactLineageV1` 和包裹同一实际 `LearningArtifactOwnerService` 的 `RefCell`，没有 caller bool、伪 CURRENT 或旁路权限。
2. 每一次 current 检查都短借用该 owner，读取实际受保护时钟与已验证 CURRENT，核对完整祖先 manifest 的原 V1 投影/support digest，并检查每代 Dataset 撤回、有效期和候选状态。借用失败直接拒绝，不回退到历史成功。
3. 新 owner-only proposal v2 完整保留祖先 descriptor；独立 Observer/Evaluator 冻结其原字节。公共输入及固定 public10 child ABI 不变，祖先 Dataset、grant、citation、私有审计、签名与路径不进入 child。
4. 预览和真实 stdin 派发都要求同一完整闭包；进程准备仍在 live Memory/Artifact scope 之外。实际数值使用期间沿用每次 current/ModelUpdate 检查，且每层后检保留原执行返回。完整祖先材料本身不是可缓存的授权。
5. Artifact 发布之前所有 owner 只读借用结束；独立的实际 writer 发布结束后才再次借用并检查。已返回的 ACK/错误、单次后检与两项存档结果先进入 capture，之后才传播外层检查失败。若最后的 OS 写入也失败，只能保留 owner 原事务及失败状态，不能声称新 capture 已持久化，也不能据此重发。

## 本阶段的可观察检验

已增加原生只读 entry 不能建立祖先授权的断言；原真实 Tool fixture 改为 root 完整闭包与冷恢复两代完整闭包，并检查 stdin 未出现私有祖先字段。a5a1ae1 的原生三代机制检验独立保留：V1 leaf 候选仍可用且 leaf 自身 Dataset 没撤回时，middle Dataset 撤回仍应使完整 guard 拒绝。下一原生 gate 须实际执行这些源码，不能用只读代码审查代替。

本阶段 0 Rust 测试、0 Python 学习 child、0 新工具调用、0 神经 forward、0 独立科学样本。公共 14 条历史观察、2 个窗口和既有映射辨识度均不增加。完整 manifest 闭包不单独证明每代参数与训练事件的数值传承，也不赋予 native Dataset V3、独立 GoalError、采用资格或 Hepta 优势。

工程 gate/`just fmt` 由父线在其唯一冻结 Rust 源码下执行；本地只完成逐调用点审查、独立第二审和 `git diff --check`。未改当前远端测试树或期限。后续正常 Tool publisher/CLI 仍需复用真实 owner 与独立 CURRENT floor，不能用本 fixture 的测试 signer 冒充普通入口。
