# Terminal-table V2 独立静态审阅

## 结论与身份

结论：PASS_STATIC_WITH_ENGINEERING_GATE_REQUIRED。本次读到的完整候选及 ACK 重试窄修未留静态阻断；这不是编译、测试、fmt、内存物理上界或训练改善的通过记录。
审阅者：control_theory；作者：repo_audit_v2。基线固定 8335ae83f0df47fe9f6edd0d4f0995ba6dbae5bf，tree 9aeaa5bc1568044a0e5ec531b4342f98b401ab95。
最终包 8ac8a8c2a152b353fcd2c78aab77f41cf0fc353c；原候选包 7897632fa1377a98a6087e3cd9e799bebf98de72 保留，不能当作已修版本。
最终身份表 ca363e36a93b15e59effc7ac33af2720f754eb17；完整差分 3f0633b03a5edb3fc427fcff8ed35730b1866b93；合同 deec849b94b9753b1aabc50fb7f8d6283d607dbe；来源范围 01c16ec50e0cf299de2ba3ed0666bf762e4418fd。

|关键实际源|最终 Git blob|
|---|---|
|shared_terminal_table_update.rs|a46f78852887b25d87818d503565e0b428d5ec46|
|shared_terminal_table_update_runtime.rs|e40d3a6207a8fd19b74274b36c0a9834a017ba16|
|shared_terminal_table_update_tests.rs|8ec2a40075aa33f01d9d97c14922fcf984d38d1a|
|shared_terminal_runtime_protocol.rs|459c73e894fcfbb69bd4473b69b3f08b48e29a28|
|shared_terminal_runtime_training_tests.rs|f71eb65b93faf8efeea1f85c0d9fcfdbab2829df|

## 实际阅读与身份复核

已完整静读三个新模块、原九源的所有候选差分、合同及机械身份表；随后全文读最终发布函数、恢复错误定义、真实 fixture 的重试位置，并用正常 Git 取回四份原候选逐项重放 ACK_RETRY_DELTA。
四文件分别 5、2、5、2 个明确替换，重放均与最终本地文本逐字相等；不是依据作者的 true 字段直接采信。最终 REVIEW_PACKAGE 的 Git 原文与本地也逐字相等。
纯文件/hash/diff reader 独立重算十二源共 166162 B，九个前像，所有 Git/SHA256/字节与行数均匹配；重建统一差分与最终 PATCH 逐字相同，实际 +789/−5，共 794 行源变更。
九前像此前已分别从固定基线的对应路径取回并逐字比较；本轮没有改其身份。三新路径的不存在观察由作者记录，本审不冒领重复执行该 API 检查。
已读相关真实上游：production.rs 9b45e099134fb06df367fd13eac87f06f26f4980 的 freeze/read/revalidate；signed evidence 979019c0a447e0c7e61a730024d31e4e0873524b 的角色/签名/时效检查；publication aa4c5ddf61967715220d08d29389043e2f9de7e8 的 intent framing；owner service b20bd96b5756f1b0dfd37636b68299d0c2d764d6 的发布、历史 ACK、请求及回执校验。
没有 AST、Rust 解析、编译、测试、fmt、H、模型、RNG 或科学运行，也没有 tree/commit/ref 写入。文件读取、摘要和字符串差分不是候选执行。

## 已核闭合的真实接线

基线来自 runtime 持有的 opaque resident；当前 Memory、原 source relation、registry/trust、manifest、pinned load 均沿真实路径复核。请求没有接受 caller 已训练 artifact、frontier、成本数值或批准位。
canonical full-mean scope 只产生名称，必须与实际 Replay grant 完全一致；没有把旧任意 scope 字符串提升为全表修改权限。sensor/action 完整 mask 来源于实际 base，changed_means 来自真实 FixedQ32 比较。
writer.freeze_dataset 实际验证原完整 Evaluator signed evidence 和当前 ledger snapshot；拟合后及发布检查中再次 freeze 同一 plan/evidence，要求完全同一 dataset。旧 receipt 的 active-record 重验本身没有被误称为原签名验证。
profile 是相同 producer/objective/run 的不同 artifact、下一 generation；原 training_profile_digest 的字段并不包含 artifact/generation，新增显式检查与它相容。source、完整 cell key、sample/cell 完成数及非倒退 frontier/watermark 都有实际绑定。
private candidate 保存父模型、父 manifest、真实训练 artifact、完整 freeze evidence、范围、变化 mask、实际 work/process 观察；公开只读 getter 或 digest 不提供重造候选或转回旧训练入口的构造器。
发布要求唯一真实父 predecessor/rollback 及 binding/父 manifest lineage，仍调用原 durable owner、真实 registry/load/use。这里没有选中全局最新 generation 的 CAS，也没有禁止合法分叉或授予 selection/FinalUse。
原 owner 内借用、异步 Memory 检查与 writer guard 生命周期、Box 递归错误、同模块可见性和转换方向静态相容；是否被当前完整依赖编译接受仍需正常工程门。

## 发现并修复的 ACK 重试问题

原候选在读取 resident/当前基线之前没有独立准备精确请求；已发布 operation 在 resident 被清除或 source 撤销后，前置错误会绕过旧 owner 的历史 ACK 恢复。
最终代码先用 private proposal 的 clone 做 into_bound_publication，再由 PreparedTerminalPublicationV1 校验原 payload、manifest、artifact 与 lineage，得到拥有请求原字的 prepared 对象。
原 publication 流程随后原样执行。只有返回错误且该错误尚无 recovery 时，才以 prepared 的同一完整请求读取真实 owner 的历史 acknowledged_receipt；不是按任意 caller operation id 返回收据。
存在经 owner 认证的 ACK 时，新增 boxed TerminalTablePublicationAcknowledgedV2 同时保留完整 receipt 和原错误；recovery 只暴露历史事实。它不返回可用 publication/model，不恢复当前使用许可，不绕过失败的 freeze/source/base 检查。
没有 ACK 时保留原错误；原错误已有 recovery 时不覆盖。如果 owner 的历史查账自身失败，则当前代码返回该查账错误，不宣称已拿到历史 ACK，也不保证同时保留先前错误；这不是本轮 durability 或所有失败可恢复的保证。
真实 fixture 将成功 child 发布的原请求及 ACK 保留到 source 实际 revoke、两次 Predict 已确认 resident 不再存在之后，再调用 V2 retry 并要求完整相同 receipt；原 V1 revoke/历史恢复断言仍保留。这些是未执行的必要覆盖，不是已观察成功。

## 工作、预算与失败口径

实际 fit 计数只在 sample/cell 完成后累加；update 继续保留原 fit Err、partial work 和 fit/update 两种 process 观察。最终 binding 后再次用原 WorkControl checkpoint；deadline/cancel 为合作式且包含排队消耗，不是硬抢占。
操作数是实际 fit 的 sample+cell units，不含所有 freeze I/O、哈希、内存解析、指令或整个发布过程；同一 control 也不是自动跨调用扣减的累计账本。
新 /proc 两次原观察及 PID、kB/bytes/hash 保留；reported-process-HWM 是共享进程历史峰值且 Linux 官方口径近似，不能解释成本次独占 working set 或物理硬上界。旧 working_bytes=None/MemoryUnobserved 没有被伪造的零值覆盖。
post-admission 拒绝移除成功候选而保留 attempt；普通失败保留已完成观察。panic、进程死亡、allocator abort、回复丢失与耐久失败费用账本不在本阶段闭合。
真实 fixture 的同数据 changed_means 为空，不能称质量提升；wrong-role 使用其余合法下一代 profile，意图准确定位签名角色拒绝。non-Linux 分支只验证 missing-memory 拒绝，不声称运行了 Linux 拟合和出版。

## 放行范围

可交 ROOT 固定源码的正常两 crate 工程门；本 peer 不代替其 just test、required fix、fmt 与真实 JUnit/原件收回。后处理改变源时必须保存差分，不能将测试前结果自动外推到后处理内容。
源码 794 行与 35 行合同应按作者明确的两阶段提交保留，不能借本审阅声称一个超过既定行数门的合并提交符合约束。
这是 Terminal-table 条件均值监督的专用 V2 owner 接线；不是一般 CellUpdatePort、NDU advantage/因果 credit、SparseConfig、自然多模态训练或任何全局效用改善。所有这些更强主张保持未建立。
