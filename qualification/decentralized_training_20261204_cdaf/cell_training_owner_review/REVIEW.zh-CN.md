# 原 Cell head-training owner：独立只读复核

复核对象为 PR 8000 基础 `3a001eaa79bdfc149d42afbd3120a327c80a1939` 上的 14 文件冻结 overlay。逐一读取并核对 `qualification/cell_head_training_20261204/SOURCE.json` 中全部 SHA256，均匹配。未改源码、未运行 Rust 测试，也不把原 385 项通过说成我独立重跑。

**本次复核未发现需要阻止发布这个窄切片的新问题。** 这是范围明确的源码审查结论，不是生产授权、分布式 exactly-once、端到端训练资源计量或 useful-work 资格已完成的结论。

## 已具体核对的路径

1. **不会从未知状态重新发出原训练许可。** 新 admission 只接受 Empty 且 learner 无既有 attempt；原完整输入和两份授权观察先写文件、sync，再更新独立 witness，之后才返回不可 Clone 的独占 permit。permit 消耗后无论双权限重读失败、数值完成还是 completion 写入不确定，都没有从冷 `AdmittedUnknown` 再构造 permit 的入口。数据解码也没有构造 SharedFeatureBatch 或 learner。

2. **两份权限观察不是调用方哈希直接变成能力。** 当前 API 接受 host 注入的原 owner adapter。admit 分别检查 source/use 与 model/update 的 owner ID、authorization ID、非零 revision/frontier/digest、完整 use digest；run 再调用两方法并要求与 admission 完全相同。source frontier 还与请求绑定。完整 use 预像含 owner binding、原 request、普通 parent artifact、head binding、source scope、route/action/target law、实际训练及 retention 行观察；没有省略预算、generation 或参数 mask。模型更新 permission 并未从 Memory Replay 名称直接导出。

3. **冷重放不会恢复被截断的已确认结果。** recover 重建两个 frame 的完整 hash chain，先要求 witness 指向已存在的有效前缀，再裁掉不完整尾部。若原 witness 是 completion，文件却退回 admission 加 partial tail，返回 `AcknowledgedHistoryMissing`，不会先 trim 让回滚看似正常。完整但 acknowledgement 丢失的 frame 可以被同步并追认至相同 witness 链；它只恢复数据，不重新运行 fit。`next_anchor` 的 previous 来自内部重建的至多两项序列，不接受外部 arbitrary sequence 进入 `+1`，未见可达整数溢出。

4. **canonical codec 绑定完整原输入与结果。** request tuple 解构包含所有现存字段，decode 后要求重新编码逐字相同；dataset 原 bytes 按固定 tuple 解码、重编码相同并核对 request digest/bytes、source frontier、scope、parent、credit、plan、row identity、encoder/generation/input/features/one-hot targets。retention IDs/input 与 training、其他 retention 不能重合；重复 training input 仍是原允许语义，不伪造新样本。Binding 由普通 parent 重新构造，context 同时绑定 source 与 head scope。

5. **候选冷加载保留普通 dense artifact 的约束。** completion 用现有 `CellHeadArtifactV1::from_bytes`；shape/encoder/cell/generation 检查在冻结参数切片之前短路，未见越界 panic 路径。changed-parameter 列表按 request 的完整规范 mask 重新推导；artifact digest、frozen value/uncertainty rows、bias、abstention threshold 和 `DENY_ALL` 一并检查。NoUpdate／错误必须无 artifact，成功结果必须有完整 paired retention 次数。原 fit-attempt、partial retention counters 和 elapsed window 没有在冷读时改成新结果。

6. **已披露的资源计量范围与代码一致。** 材料单独最多 1 MiB、training 和 retention 各最多 256 行、训练 profile 输入宽度最多 64、action head 最多 16，mask 最多 1024 参数；这些上限使重新计算的 solver/retention steps 表达式远离 u64 溢出。每 frame 最多 8 MiB，journal 总长固定为 `40 + 2*(8 MiB+36)`。这些界限不等于请求里 fitter 的 numerical payload bound。admission clone/canonical 编码、owner read、文件 sync/recovery 与整个进程 RSS 仍需 enclosing host 单独计量；文档已明确，不能对外把 `peak_working_bytes` 或 fit elapsed 叫作全流程消耗。

## 必须继续保持的资格边界

- **生产 adapter 尚未提供。** 公开 Rust trait 的任意 fixture 实现不是生产 grant；真实 API owner 必须独立验证完整 rows、目标 law、source use 和 exact-model update。当前 feature 是可接入的所有者边界，未完成真实 Agentd／Memory／模型更新授权接线。
- **两个顺序读取不是跨 owner 的原子 revocation 事务。** grant 可能在 read 后改变或过期。当前切片保留已开始 attempt 的历史事实；后续采用／使用 artifact 必须再由真实 owner 检查 withdrawal/adoption，不能把旧观察继续当许可。
- **文件和 witness 的唯一原对象路由由 host 负责。** file lock 排斥同原文件上的合作进程；它不覆盖另起文件、副本、共享 open-description 克隆、两存储同时回滚、目录未持久化或跨主机 owner 选举。代码和 DESIGN 已正确说明，不应提高措辞。
- **严格 source frontier 等值会拒绝一些合法的增量进展。** 这是当前保守 liveness 边界，不是实际已支持跨 frontier 在线训练。放宽需要证明冻结 source cut 的继续使用权限，不能只删除等值检查。
- **新 attempt 不是新 utility credit。** 重新计算可以有另一个显式 attempt 和预算；去重、撤回传播、真实效用／奖励归属仍需上层原 owner 的记录与验证。

此次没有提出只为镜像实现而增加测试，也没有改动已通过的 385 项原资格记录。完整核对身份见 `REVIEW_RECEIPT.json`。
