# B54 全文静态审计：数值 cell、memory 消费者与原生资格边界

## 状态与范围

本批完成固定 main `9b849ab60cb26677831b3fcac409317093e9585e`、tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 的 50 个此前未计入路径：508,520 字节、12,173 行、122 个完整可见分段，主批没有截断获信用。原范围来自 B53 冻结 NEXT_SCOPE `9164cb490a7117c7494e1d2eef5290b63cfc296c`，未替换或缩减。

正式接收仍为 B36 的固定 1,793 / DD25 快照 1,795。B37 至本批尚待 ROOT 独立接收；作者候选精确并集由 2,643 增至 2,693，固定全树 12,636 个文件中尚有 9,943 个路径未计入候选全文覆盖。DD25 的 2,693 仅是按原四个变更路径证明形成的兼容候选；它不自动迁移到 7e606 或任何后来的 main。全仓审计尚未完成。

本批只有源码/文本阅读、元数据生成、普通内容完整性核对和不可变 Git create/full-fetch；没有执行项目、编译、测试、科学、AST/import、H 或 ref 操作。全部新文档仅保存在正常 Git 对象，`local_exact=false`，不声称已经落到 Library 磁盘。

## 一、与用户目标直接相关的结论

当前 Python 主研究已经生成完整四输出，联合评分含 mean/min，并允许至多两次 refinement；本批保持这一已经校准的结论。缺口是把相同 encoder/bank、数值 forward、递归 NDU、训练更新和 checkpoint 冷加载合同交给真实产品 cell/HIA 消费者，并取得逐项实际验证。主研究初值来自预编码 bank，不能把 adapter 训练写成基础 encoder 已重新联合训练。

本批确认 Q24 router 存在具体小规模拟合链：旧 16 个 whole-episode 成对入口、6×512 缓存特征、8×3073 ridge、三 λ×两规则、数值 profile、NativeInferencePort、Rust prepare/resume。它不是只有类型声明；但监督来自旧成功标签，采用 Q24 半远离零和向零整数除法，不是当前四输出主模型的全局递归 NDU 目标及 Q32 合同。

Memory-cell 的参数训练、发布、读取、源失效、重建与序列化路径同样存在。真实测试有时使用 InterfaceRouter stub，native bridge 消费来源受限的 readout 身份而不是新模型权重；这些事实分别写在主目标附录中，避免把局部功能扩成真实自然语言 encoder 或完整多模态训练。

V24/V25 native probe 确实读取旧 f32 参数并执行 scalar/packed forward，但只复制两份旧 head，encoder forward count 为 0、ModelDriver integration 为 false。full-bank 包含两组值；active32 在全部四种容量上只选偶数 slot，实际只取 head0。物理容量、参数多样性和新任务泛化是三件不同的事。

完整路径与行引用见 GOAL_INTEGRATION_ZH.md。该附录保留源码真实消费者，也保留其与当前主模型的数值差异。

## 二、本批新普通功能缺口

| 编号 | 固定源码 | 确认的源级问题 | 最小后继 |
|---|---|---|---|
| F54-01 | cell_circuit_route/qualify_identity.py 64–69、123–128 | zip 比较前没有固定结果数量和请求集合核验；summary 却固定计两 case、四比较 | 先核精确基数与身份，再逐值比较，计数来自实际接受记录 |
| F54-02 | cell_circuit_route/qualify_native.py 65–81 | Popen.wait 异常时缺单一 child owner、有限终态观察和本次 attempt receipt | 原等待预算不变，增加有界 cleanup 责任、异常/UNKNOWN 记录和受控生命周期回归 |

这两项来自完整源码控制流，不是对历史作业故障的归因，没有运行错误输入、网络操作或攻击流程。当前只有最小功能设计，未写 source postimage、未编译、未运行回归。FUNCTIONAL_FOLLOWUPS_ZH.md 给出正常 fixture、原门与明确的有限保证。

## 三、已解疑问与不应外推的观察

P54-01 原疑问是 auditor 是否应在新写入后清除 key tombstone。补读此前已计入的 learning.py 原 producer 合同后确认：最新 source 撤销会永久封闭该 key，新事件被 writer 拒绝，旧 event 幂等也不复活。因此审计器保留 tombstone 符合该研究合同，不改原件。原未决观察和后继解答都保留。

O54-02/03 是 active32 覆盖限制，不是 full-bank 数值错误；源码计算的 even-slot 事实不等于重新跑性能实验。V25 的 512 字节 stack scratch 是结构界，不能当硬件缓存、带宽、能耗或 SLA 证据。

audit_results 的记录完整性通过与 primary_joint_gate 是不同字段；作者 corpus 和 sealed grader 也不是独立真实世界 ground truth。source-truth/structure 观察器分别检查自己的原范围。CI tests 中受控 cargo/just/Node/仓库 fixture 不能在此静态审计中变成真实原生门通过。

algorithm-docs 只接受特定摘要语句及显式 nonclaim，禁止把 Hepta 工程扩展说成论文定理；native_source_bindings 也明确 consumerCallsitesProved/productExecutionProved 为 false。文档、符号和源身份对后续实现有用，但它们不闭合数值训练或产品调用。

四个 automation migration 补充此前已读 Rust consumer 的 immutable history、claim/fence、UNKNOWN reconciliation、step attempt rollover。0010 移除旧 trigger 的责任由真实 owner 事务承担，不是对未决效果自动重试的许可；该背景与旧 F27 关联，不重复登记为新缺陷。

## 四、覆盖、分类与读取凭据

SOURCE_IDENTITY_MANIFEST、SOURCE_READ_NOTES 与 COMPLETE_READ_LEDGER 提供全部 50 源的固定 blob、bytes、SHA256、完整 EOF 范围与逐文件语义笔记。原文件仅作为文本数据，没有导入或执行。

另一个已经覆盖的 learning.py 上下文读取最初发生截断，原 raw receipt 未留下完整正文。CROSS_CONTEXT_READ_LEDGER 明确保留“会话报告的原截断、零信用”，没有伪造原回执；新 1–80、81–130 两段已经完整可见，仅解决合同疑问，唯一文件信用为 0。它不混入主批的 122 段或 50 文件统计。

本批按现有类别可分 5 个 implementation、15 个 test/test-support，另 30 个 qualification 路径原分类合同仍未取得。语义角色另列为 16 个 implementation、34 个 test/support，不能拿它替代原分类。累计 82 个路径的原分类扣减待核；路径并集和 9,943 个未读路径是精确值，细分类剩余数仍明确为部分值。Hepta 路径本批新增 4 个，原范围尚余 168 个候选未读。

所有先前 pending/失败原件、阅读恢复快照与正常 Git 回读身份保留。作者元数据核验只证明文件/范围/集合的内部一致性，不能当 ROOT 独立接受或任何项目测试。

## 五、F52 实际构建阻断另案处理

ROOT 已提供实际 just fmt 正常后像，以及原 `cargo check --all-targets --locked` 的 exit101：standalone reference Cargo.lock 与当前 path 依赖不一致，尚未执行 Rust 测试。独立新静态包 `835325dabefff64a0e1ff3f5fb8f3f36facc1d6c` 已正常封存，确认八处格式 diff 无行为改动；旧 24-package reference lock 的 cognitive package 缺失当前 manifest 声明的 ed25519-dalek 依赖。hepta-types 自身的 sha2 直接边没有新改动。这里只做正常依赖/构建一致性维护，不分析密码算法。

该包建议先独立正常更新 standalone lock，审实际必要差分后保留所有原 --locked 门，并按根 AGENTS 运行 just bazel-lock-update。B54 封存前 ROOT 随后报告：该正常离线更新 actual0，原 24 包身份全保留，共 45 包、增加 21 包；实际 lock `06c8b7eee1c0115573b1d1901dc9fbde0893b2a4`，RESULT `e3436f9cdeaf8303c8ba2f24672b0cdd952e98d5`。这是 ROOT 的新观察，B54 未再次独立读取或执行；T 正在静态接续原门，不能预填 Rust 测试通过。

旧失败和旧锁保持原身份。我们没有重叠 F52 编辑，没有移除 --locked，也没有给本批增加源码信用。

## 六、后续固定范围

下一批 NEXT_SCOPE_PLAN 已固定 50 个未读路径、510,585 字节：memory_cell_mem1 的实际运行/原生接口、module-execution 合同、automation/matrix 未读 migration，以及 thread_manager、rollout truncation、thread delete/sections 的真实 owner/恢复消费者与正常测试。下一批尚未获任何阅读信用。

ROOT 负责全部实际 gate、科学、工作树修改与 Git ref；本批候选只提供可复核的源语义、最小功能设计和原件，不宣称所有 blocker 已闭合。
