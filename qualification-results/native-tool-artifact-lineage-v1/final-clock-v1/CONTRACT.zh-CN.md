# 完整祖先验证之后的真实时效门（PRETEST）

父线审查发现：原 a5a1/fc28 在开头获取 CURRENT 及受保护时钟，随后遍历最多 64 个完整 manifest 的哈希、withdrawal 和 registry 校验，末尾却直接返回。若祖先在遍历期间到期，仅开头的时间不能支撑末尾当前性。

本阶段在所有完整校验完成后，再通过原 `current_observation_for_owner` 实际读取同一 owner。前后 registry receipt、trust digest、witness digest 必须相等，受保护毫秒时钟不得倒退。校验过程中从每个已核完整 immutable manifest 汇总 `max(created_at)` 和 `min(expires_at)`，尾部按新观察的秒时钟做两项标量检查。这与逐代窗口的逻辑合取完全等价，且新时钟之后不再重复完整哈希/准入遍历。原闭区间有效期口径来自 `validate_artifact_manifest_v2`，没有延长任何已有 TTL。

原 `CurrentArtifactReplayCostV1` 会记录开头和末尾两次真正 owner 检查、CURRENT 读取与各自开销，外层 Dataset/Memory scope 保留全过程耗时与原结果。此检查仍是当次观察，不能缓存成后续租约。

新增测试仅扩展已有 `cfg(test)` 可控 read-delay，使它可以跳过第一次同类型读取。真实 owner 发布两代明确作者编写的机制载体：祖先原有效期 6 秒、叶节点 90 秒。所有准备完成后在 live Replay 之外等待进入祖先末段窗口，第二次 SameOwner read 暂停 4 秒。断言必须由新增的完整祖先时效门拒绝；叶节点单独准入仍通过、原 Artifact/Memory 后检通过、延迟恰一次、实际 owner check 恰两次。若装载/调度已耗尽开头的有效期，测试应报告原失败，不能用任意拒绝当作通过。

当前状态：源码 PRETEST；0 Rust 测试执行、0 Python child、0 新工具调用、0 forward、0 科学样本。下一门由父线按冻结源码实际编译执行。旧 f63、当前 core v6 与原实验结果均不改写；本阶段不证明长时保留、正常 Tool CLI 已完成或方法有净收益。
