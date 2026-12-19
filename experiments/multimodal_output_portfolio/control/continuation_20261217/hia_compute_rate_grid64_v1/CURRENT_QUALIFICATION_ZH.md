# HIA grid64：正常合同恢复与首次源码保留的当前状态

## 已完成的正常读取

当前 manifest、validation、workload、compiler、artifact 与 cost-policy 合同均已通过正常 HIA 工具完整取得。objective 原请求的 HIA 包装观察仍为 unknown；ROOT 从其原 host/job 的正常 process_read/status 补齐 1603 B 原报告，确认 success/exit 0、complete/durable，并独立核正文 SHA256 与 manifest 引用 d4a9b4f4db91f673c6ea7456600c7e326f9a9e9f6b76d084917d94d260a72894 相同。旧 unknown 原件保留，不能把恢复元数据写成原包装已经成功。

目录 SHA256 为 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8，backend 为 929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe，worker 为 7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642。完整原返回保存在 normal_contract_originals/，没有把 u64 指纹或纳秒经 JS Number 重写为原件。

## 首次 source_artifact 保留仍未闭合

精确 request_key 为 ndu-grid64-greedy-source-20261218-v1，host x230，原 job 1a28c4d8990-774e-720c，request SHA256 fd319a6b8c90ec7c4cc5f30d82c2c66c642a665dceb53c368a22f8604b0e0e5a。首次正常 artifact 返回 accepted；用同一工具、同一正文与同一 key 观察得到 HIA_OPERATION_UNKNOWN。正常 process_status 对原 job 返回目录 FileNotFoundError。

这些观察不证明全局未执行、没有资源消耗或可以替换 key。尚未收到可用的 source artifact 引用；没有推测 URI，没有新 context/candidate/compile/evaluate。保留该唯一身份等待原 owner 正常恢复。

## 已冻结但未派发的功能验证输入

qualification_prepared/ 收录 28 个固定 workload case：16 个已独立验收的正系数 grid64 参考，加 12 个 packed 输入拒绝。warmup=0，repetitions=1；完整参考计数、gap 与原 report/leaf 身份保存在 provenance。初步 objective 只声明 core_admission 与 encoding_check，allow_unchanged=true，min_improvement_ratio=0；这不构成 native 行为等价、性能改善或一般模型优化结论，也不豁免正常运行时的任何 gate。

cost-policy 中 model_tokens/model_wall_ns/discovery_wall_ns 都是 null，complete=false，expected_invocations="28"。准备中的单候选、256 MiB、30 s native/120 s total 等数字是未派发提案；不存在已批准的 context 或实际配额记录。

227 行 HIA 候选仍只适用 d>=0 的离散四通道分配。当前已知 native refinement profile 限定 unsigned/acyclic/single-function/single-Shared-borrow 的范围，不能覆盖这个 signed-loop/two-function 候选。validation 正文与 schema_registry 不提供 hia_verify 的实际输入 union；取得正常输入契约后才可组装该请求。新的 signed 连续理论与 Python 参考未被冒认为 HIA 已实现。
