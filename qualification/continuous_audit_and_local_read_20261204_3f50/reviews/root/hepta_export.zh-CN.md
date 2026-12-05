# Root 对 Hepta LocalRead 原始 journal 导出的完整增量审查

结论：**接受为独立 LocalRead transport 的源码层；没有发现确定静态阻断。Chain consumer 仍须匹配其确切 profile，新测试与真实冷读路径没有执行。**

审查 manifest 为 `db7531b63682ba7dda09ecd1867fe182fff879c42b4e4ed1c6bf0eaaedc62552`，patch 为 `724489f3f908071fe315059316ffe0b330ccf6e8b5d3cc570026a61036b52315`。Root 全文读取三个新增体（export 7,619 B、wire 8,872 B、test helper 2,735 B）、六个旧文件的完整增量，并核对 LocalSources 的原 preview/current-source 上下文。独立机械检查核对六个 before、九个 after、三条新路径；完整重生 29,508 B patch，530 增加、1 删除，与 V4 完整输入表匹配。

## 1. 为什么必须有新域

现有 Ordered 字节输入与 LocalRead 数值状态都可能有 64 维，但对应的 encoder、action 与原始语义不同。同维度不能作为互操作证明。此层增加 HQLX0001 和独立 checksum domain；没有修改原 Ordered export/wire，也没有把 LocalRead 重标为旧 Ordered 输入。

新的 binding schema 是 `trnm.cell-q24.local-read-binding.v1`，recipe 与 feature schema 明确绑定原 LocalRead schema digest，encoder 绑定原 LocalRead feature-space digest，有序 action 为 `read_primary/read_backup/stop`。这只是显式兼容域，不提供 teacher 真值或参数学习效用。

## 2. 确切原始对象与历史读取

Context 只能由实际 LocalRead attempt 的私有 LocalSources 生成；它先调用原 require_preview，再核定 Dual profile、64×3 shape、encoder、有序 actions 和完整 dataset bytes 上界。它保存原完整 preview、实际 source cut 与 consumer workspace，不能反序列化，Finite/Ordered material 无法铸造该域。

导出使用传入的原 journal 和原 request 调用 readback，再比较 admission 的完整 inputs（含 canonical rows/plan）、use digest、source owner/authorization/revision/frontier/authorization digest，以及 model owner/authorization/use。它不以几个摘要替换整个 inputs。原 journal/witness 验证仍是历史一致性的边界；这些字段不被宣称为当前授权。

只有真实 Completed Candidate、完整 artifact 及原 `readback_dual_evidence` 同时存在才导出。numerical receipt 与原 certificate profile、父/子 head digest、candidate artifact digest、generation、cell/encoder、辅助行、abstain threshold 和至少一个 action 参数变化逐项检查。原 artifact 的全部字节保持原编码。

Empty 与 AdmittedUnknown 作为各自事实返回；失败或 NoUpdate 不能附带候选 artifact。任何内层拒绝都连同原 journal 返回。外层 executor panic/error 或调用方丢掉 await 并不保证取回 journal，也不表示 rollback；源码注释明确该限制。spawn_blocking 中的原 semaphore slot 保留到真实读取结束。

## 3. Wire 上界与无权姿态

四段依次为 canonical metadata、binding、parent artifact、candidate artifact。各段有 4-byte big-endian 长度，metadata 至多 16,384 B、binding 8,192 B、两个 head 各 1,048,576 B。Root 独立计算 `8+4*4+16384+8192+2*1048576+32=2121784`，与 packet bound 一致。checked size arithmetic、非空检查和 bounded serde writer 在实际分配/写入处拒绝越界。

Checksum 绑定完整带长度 framing 的四段及独立 domain，尾部 32 B 不参与自身 digest。metadata 另绑定 binding/artifact SHA、原 profile/use/dataset/source、generation 与历史授权等；它没有携带可独立验证的完整训练历史或可用工作证明。checksum 不认证 exporter 身份。

`current_authority`、`adoption_permission`、`transported_training_history_verified`、`task_utility_verified` 全部固定 false，Rust export/context 的 authority 固定 DENY_ALL。已撤销模型权限后仍可读取合法历史数据，不等于许可重训、采用或发奖。后继 Chain reader 必须保留这一界限。

Context Clone 可逐份保留至多原 dataset bound 加 head/identity 数据，export 多次读取可重复产生 packet。代码没有宣称这些对象的总 RSS 或系统吞吐上界；executor 只界定同时实际读取的 slot。

## 4. 原真实场景中的新增断言

没有新增 test definition；在原两个真实 LocalRead episode 的 Dual fit 场景中扩展读取。它使用实际另一 request 所产生的 context 测拒绝，并确认返回同一原 journal；然后在已撤销模型权限的条件下导出既有 Candidate，重开原 cold journal 再读应返回相同 packet。原历史文件不变、原 request 不可再次 admission 等断言保持。

新 helper 解码实际返回 packet，检查独立 magic/domain、四段、原完整 parent/candidate、明确 binding、retention 计数及四个 false 标志。helper 没有构造 private export。原两个 episode、两个 teacher/mock 请求和两个 FinalUse claim 的预算不增加。所有这些仍是未执行的定义，不能记为冷读 PASS。

## 5. 本层留下的边界

此冻结层只接受原 legacy Dual 的 receipt。新的 one-hot 数值 profile 需要自己的真实 typed Candidate/completion/cold evidence 才能扩展；不得直接把它写成 Dual。Chain 的实际 decoder、projection/readout/preparation 和明确 CLI 入口仍是独立后继工作。本层没有修改奖励、共识、NoGain、采用规则或 production trust provider，也没有证明当前源树已安装或通过 Cargo/Bazel。
