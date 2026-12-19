# 训练 attempt store 的显式 V2 容量与版本头
## 范围
本增量只扩展既有私有 store 的新空文件格式，未迁移任何训练调用者。
基线是 Stage1 e0f8ab928a7464c4e1c8e638e5532c93d2d2fa08；原 store 57392214a57562e25d80c586ccd9942eba5b690c、六测试 1e602dd26b5cfe5decec41a010a6fd2445beca0e。
现有自动配置仍使用 CreateEmpty（V1）；下一独立调用者迁移增量才可选择 CreateEmptyV2。
## 明确版本
- CreateEmpty：原 HPTATJ01、objective hepta.terminal-attempt-facts.v1、8 attempts/16 records，语义不变。
- CreateEmptyV2：新 HPTATJ02、objective hepta.terminal-attempt-facts.v2、16 attempts/32 records。
- RecoverReadOnly：只从既有 40 字节 header 识别 V1/V2，并核 owner scope；未知版本拒绝。
两个格式仍要求相同真实 owner、两个独立正规单链接文件及原独占锁；不增加签名、权限或能力。
新 header 和 witness objective 同时版本化，不能仅修改 journal 头把 V2 当 V1。
恢复不新建空文件，不升级、不重写、不 ACK，不允许任何新 attempt；只读状态不会变成可训练状态。
## 容量与崩溃语义
单帧仍最多 1,048,576 B，journal 仍最多 16,777,216 B；V2 witness 最多 32 条，不增 journal 字节限额。
每个 start 仍预留两个 record 槽及最坏 start/final 字节；字节不足可以先于 attempt 数量上限拒绝。
start → journal sync → witness CAS → fit、final → journal sync → witness CAS → reply 的顺序不动。
未知 pending、未 ACK final、可解析的有界 partial suffix、坏链及缺失历史处理原样保留。
V2 的 16 次只是有限窗口，不能称长期训练生命周期；历史可续写、轮换、跨版本原 ID 查询均未实现。
此处不把未执行、缺测或未知成本补零，也不将容量准入当资源或训练批准。
## 必要回归（全部未执行）
原六个 Unix store 测试原字保留，尤其 eight_attempts_reserve_a_final_record_and_fail_closed_at_capacity。
新增 v2_sixteen_attempts_preserve_caps_and_read_only_versioned_recovery：
真实文件写入 16 对 start/final，第 17 次拒绝；确认字节 cap 常量、V2 header、原样恢复和只读拒绝。
新增 v2_header_cannot_be_downgraded_to_a_v1_witness_scope：
真实 V2 文件仅改 journal magic 后，原 V2 witness 令 V1 恢复拒绝。
这两项是正常 crate fixture 的候选，未 AST、编译、测试或训练。
## 与下一阶段的关系
下一阶段以显式 caller attempt ID 包装五种已有训练请求，保留原授权和 fit 算法。
V2 容量为原真实签名 fixture 的 13/14 个明确请求提供有限空间，仍保留全部旧断言，不用放宽 V1 八次测试来隐藏问题。
当前文件不实现 envelope、默认附着变化或任何 H/CI 调度；ROOT 独审后决定正常工程门。
