# 导入 Dataset 的作用域内当前性优化：待验证阶段

原 v3 唯一实际导入测试在 24.665 秒后因 10 秒 Replay consumer deadline 拒绝。该结果保留；没有运行 count child。只读核对原 realm 发现六份 RECEIVED、SOURCE-APPENDED、MEMORY-CREATED 均存在，Evaluator 签名也已持久化；顶层 DATASET.json 与 REQUEST-PREVIEW.json 均不存在。因此它已完成原件接收和 proposal 签名，在 admit_dataset 的当前性验证中停止。原 realm 不重导入，不用其过期权限继续新效果。

旧代码每次 entry.check_current() 都调用 validate_dataset：重新解析所有完整外部原件、重新验证原始 reference/check join、重新序列化整个 Dataset proposal、重新验六份 Observer 签名和 Evaluator 签名。初次准入、回调前检查、回调内部检查、回调后检查重复了相同内容工作。未来 child 的每次非阻塞发送和等待检查也会重复这条路径。

本阶段不增加生产或原测试超时：原十秒导入测试、生产三十秒 Replay 上限、二十五秒 child 截止都保持原值。

## 等价性条件

1. 原 HostCurrentCutMemoryV1 mutex 在整个同步作用域内保持持有；原 SQLite BEGIN IMMEDIATE 事务在整个回调内排除 Memory、grant、source 的写入。正文、引用、grant 元数据均从这些真实 owner 读取并保留在作用域内部。
2. 首次 validate_dataset 仍完整解析并核对全部源、全部签名、完整 Dataset payload 等式以及独立角色。新 VerifiedDatasetScope 仅此路径私有构造，不可从外部 bool、JSON 或哈希恢复。
3. 签名的密码学真实性只依赖已经固定的原字节、公钥和算法。它们在该作用域内不变，因此重复密码学计算不产生新的当前性事实。
4. 每次后续检查仍读取原 Memory 当前 cut、真实 authority lease、原受保护时钟、Replay 时间窗口和当前 writer。它对每份 opaque VerifiedLearningEvidenceV1 调用现有 revalidate_current，重新检查实际 trust、root/distribution 窗口、角色、credential、epoch、公钥身份、撤回和原始签名到期时间；独立角色检查也保留。
5. 每份原 reception 的 trust distribution digest/generation 必须一致，并在初次 Dataset 准入以及每次使用时与实际 writer 完全相同。即便轮换后的公钥恰好相同，旧 generation 也不能继续使用。初次解析到最终准入之间发生轮换同样拒绝。
6. 所有缓存只活在同一次 owner 作用域内。离开该作用域后，下一次使用重新读取原 Memory、重新做完整源准入。原回调结果与 provenance/Memory postcheck 分别返回；后检失败不授权自动重做。

## 计时边界

新 outcome 记录首次完整源准入用时、当前性重验调用数及合计用时、同步回调作用域用时。它们是实际单调时钟观测，不是资格或预算豁免。测试另将 proposal、admit 和 actual request scope 的耗时原件写入新 realm，失败也保留已经完成的阶段耗时。

本文件提交时尚未编译或执行优化版，没有声称速度提升、导入通过、模型收益或采用。后续需在新的明确 realm 和同一原十秒测试 profile 下实际验证，再记录同源域的成本差异。
