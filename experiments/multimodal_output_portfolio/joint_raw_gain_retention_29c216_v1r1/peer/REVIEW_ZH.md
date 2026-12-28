# Joint V1R1 保全表示独立静审

## 结论

绑定 a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4。本次已读范围内，新 dense tuple 保全与 inert 展开没有发现确定源码阻断；生产者数学八模块和 193 个依赖保持原字，既有资源门没有扩大。**随包 verify_saved 仍有确定的继承 START ABI 阻断，不能把它记作可直接验收实际的 reader。** 根已明确要求在独立 causal consumer 修复；本 peer 未修改任何作者文件。

## START-ABI-01

实际完整 START 工具原件保存 canonical job 对象：job.id 为 1a2baed00f5-49c7-3c80，顶层字段为 audit_recorded/job/launch/local_record_pending/reused，没有 job_id。旧 reader 的 start.get('job_id') 会拒绝这一真实形状。新消费者应按 job.id 与同一 job 的完整 status/logs 连接，并核 job 中真实 argv、host、cwd、executable、idempotency_key 与原请求；资源只核原请求和固定生产者合同，不能声称 START 未返回的资源字段已经逐字段回显。原 request_digest/nonce 只能作为实际服务值保留或在有相应原字段时核对，不能用自造 body hash 替代 normal 身份。

本旧作业本来失败，故这份 witness 仅证明正常入口形状，不把其失败转换为新 reader 成功。冻结 reader 是先核 normal 成功后才触及 START 检查，因此旧失败的实际第一拒绝仍可能先来自 normal。

## 无损表示与 ACK

dense 仅接受长度 64..65536 的精确 builtin 同类 tuple：i64 或 binary64。bool、混合类型、越界 int 等继续由原 typed codec 处理，不转换或裁剪。raw 按 little-endian 8 字节保存；unpack 后 repack 全字相等，producer 另逐词比对原 tuple。signed zero 保留；异常非有限 F64 的保留不等于数值有效性批准。

catalog 是内容复用，instance 是对象别名。每逻辑图同一对象复用 marker，不同对象即使内容相同也有不同 instance；decoder 为每个 instance 恢复独立 tuple。完整 expected-instance 表、contiguous id、不同 marker node 不共用 instance、无缺失/无未用实例均有门。全图 mapping-key descendant 预扫描保证作为 key 或 key 后代的 tuple 不变 marker，并保留先前出现的同对象关系。原 stencil 边界规则仍拒绝跨边界共享后代；不把 externalization 说成允许任意图切割。

原 raw CAS、压缩 EOF、全 SHA、typed 完整图、producer 原值比较与目录/file fsync 都先于 ACK。candidate 的缓存只复用保存图，计算已经发生；每次新返回仍完整比较。reader 在同一完整图遍历里先 dense.expand_inert，再作实际字段/receipt/计数连接。

## 原失败与资源

旧 INDEX 全字节身份现已核同，763 entries，最后为 generator_minus_row1 的 gain.complete_forward.return；该 INDEX 仅是失败前缀，candidate_unique_returns=24，probe.return 数量不足完整矩阵。INDEX.failed=false 不可独立作为科学成功门。原 PROCESS/RECEIPT/normal 的失败保持。

16MiB skeleton、32MiB stencil、232MiB raw、240MiB evidence 与 3GiB AS 等门均原字保留。此次是降低某类重复 scalar-node 的表示开销，尚无本版完整运行的容量/速度/峰值保证。若仍超过上限必须真实失败，不扩大门或裁剪图。

## 准确范围

全核 240 payload、241 ZIP 成员的 SHA/CRC/EOF；四份变更 Python 仅 AST/compile。全文与部分阅读范围在 READ_SCOPE.json。193 依赖是原字继承核对，未把它们全部冒称本次新的语义全文审阅。

独立 causal consumer 还需在同一全档遍历内核两次实际 readout PB，以及 center forward→probe→reverse seed→readout 的原字因果连接。这些是保存数据身份检查，不重新计算梯度和 FD。此报告零 reader/codec/candidate/模型/native/H/新科学执行。
