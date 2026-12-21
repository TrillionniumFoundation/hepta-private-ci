# Batch 42：会话样本保真、实际观测链及 Hepta 生产边界

## 交付结论

固定 main `9b849ab60cb26677831b3fcac409317093e9585e` / tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 的下一批 **50 件、518,015 字节、13,504 行**已逐段完整语义阅读。本批实际 143 次显示中，140 段完整；b42r081–083 的一次工具输出整体截断，三段保留零信用，分别由新的 b42r141–143 完整同字节替换。不是读取了 Git 元数据就算语义审计。

本批准备两项普通代码正确性修复及一项文档一致性修正，包含精确 preimage/postimage、完整补丁、独立测试模块与原构建入口；没有执行项目/测试/科学、调用 H 或移动 refs。正式 ROOT 接收仍是 B36：fixed **1793**、DD25 snapshot **1795**。B37–42 的累计待接收并集为 fixed **2093**、DD25 snapshot **2093**，不能提前记为正式。全仓 12,636 blob 中仍有 **10,543** 个路径未纳入该候选完整覆盖，全仓审计未完。

DD25 相对固定树的四个 prompt blob 只按已冻结完整树差分处理：两个此前未读旧测试在后来批次读完时，其新 DD25 版本早已正式接收，因此不再加两次。当前 main 曾推进到 7e6060e；这份 DD25 候选没有自动迁移至该 live tree。

## 新发现与最小改动

| 编号 | 完整源证据 | 本批处理 |
|---|---|---|
| F42-01 | conversation.rs 209–255 的位置复用缺少 467–479 fallback 已有的 used-ID 排除，违反 515–525 的 FullSnapshot 一次性复用合同 | 增加相同 unused guard；一条普通重复消息/重排回归，旧 call-id/owner/AppendOnly 校验不变 |
| F42-02 | normalize.rs 500–508 按固定字节位置截 JSON 摘要，没有确认 UTF-8 边界 | 保留 240 字节上限与原省略号，退到合法边界；短多语言、长多语言、ASCII 三条普通回归 |
| F42-03 | NATIVE_MAPPING 表称 signed V2 crate-internal；实际 lib.rs197 公开，Agentd evaluate124–130 消费 supplied bundle；规范合同124–135已说明不同路径 | 仅对 mapping 做两处文字对齐，不改运行时、信任/签名或统计权限 |

三项均为静态源码结论，未观察或复现旧代码的运行故障。源码 postimages 和正常未来验证入口完整列在 PATCH_IDENTITIES、GATE_PLAN 和 MINIMAL_FIX_REVIEW。

另保留 **F42-O01**：bounded Json.summary 被用于 item equality，并忽略 raw payload identifier，不能承担完整 JSON 语义身份。UTF-8 修复不会关闭此问题。后继需要单独的完整规范化身份/兼容性设计，保持原字段有界与旧 bundle 可读；本批没有提供攻击输入或执行复现。

## 实际产品链核查

本批完整读到的是诊断 trace 的两端：producer 在具体 provider attempt、tool dispatch、runtime lifecycle 和 thread/turn 事件上记录原始证据；reducer 再建立会话/工具/terminal/code-cell 图。模型可见调用与 runtime parent 各有 ID 命名空间，迟到证据可回填，caller-facing output 与原 runtime output 分开。turn 结束时对本地观测流做收尾，不意味着远端物理作业已证实停止。writer 是 best-effort，payload-before-event 加 flush 也不等于断电事务或科学产物完整接收。

AgentGraphStore 是实际 SQLite 状态适配的会话图，UI ledger model 是请求与显示状态；两者都不是神经计算图或 weight loader。媒体部分保留 payload 引用，没有在 normalization 中调用四模态 encoder。新发现的一次性复用问题因此属于实验/会话样本的保真基础，而不是一个新的模型优化算法。

10 份 Hepta 文档进一步澄清正向能力与边界。MemoryCell lab 明确小型实际 SGD、tensor artifact 和 artifact-only child process 恢复；不能因此说项目没有任何真实训练。反过来，文档也明确它是冻结 32-feature 词编码器、4 类/2 域 pilot，非全模态 LLM 或已安装 neuron.runtime。NDU 条件协方差回归与 Q24 坐标转换是具体数值接口，但其 production profile/consumer、条件识别、FBSDE 资格和 host 资源仍有独立 gate。

evaluated shadow 落下的是 durable Decision，未合成 Outcome/Credit；前七个 neural/prompt/context/model/dispatch ports 仍由 host 供应。Agentd 当前 signed-V2 path 与 sealed ProductRunner 不等价。CellSplit 的七个 live-owner 组合未装入 canonical startup；TaskFlow 的 ABI 接入不能外推到所有神经模块。详见 TRAINING_CONSUMER_CHAIN 中逐环节表和原始 Git/行范围。

## 已排除的误报

模型 provider 合并看似同时保留 AWS 与 command bearer 字段，若只看 generic validate 会误判。四段实际 consumer context 显示 Bedrock 的 `has_command_auth` 分支优先且有独立 CommandBearer adapter 路径。因此不增加一个破坏既有正常路径的 merge 后校验，也不把最初疑点报告成已确认失败。原阶段记录保留，最后结论及源码针见 PROVIDER_MERGE_CONTEXT_REVIEW。

当前 Agentd supplied-bundle 集成边界来自先前已覆盖的实际 consumer，本批不重复计源码信用；F42-03 新增的是文档与规范/实现的对齐。所有额外 Cargo/BUILD/AGENTS/provider context 均零新增覆盖。未完成的可选 peer 不算通过。

## 验证、类别和归档

根 AGENTS 已全文核对，原针 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；Rust 使用原 `just fmt`、scoped lint 和 `just test -p codex-rollout-trace`，本代理不执行。新测试放独立 sibling *_tests.rs，原 dev dependencies 和 recursive Bazel src glob 可容纳，无 Cargo/lock 或额外资源变更。实际运行仍由 ROOT 独立调度、接收与发表。

本批类别为 31 ordinary implementation、9 test/test-support、10 documentation。原分类器未恢复造成的 **25 个继承路径分类未决**原样保留，完整路径/原字语义覆盖不受影响，不声称每类余量精确。只进行纯 metadata 一致性核验，结果在独立 actual metadata 文件；它不是 Rust 测试或模型质量实验。

本批 canonical 交付为正常 Git create_blob 后完整 fetch 原字相等；没有把本地 offline/未 materialize 状态写成已落盘。所有原始读段、三条拒绝、补读、旧阶段记录及静态 source proposal 保留。无实际运行占位被填为成功。

NEXT_SCOPE_PLAN 固定下一批 50 个未读路径、**499,673 字节**：继续剩余 agent/terminal trace consumer、实际 core agent/response/history/state lifecycle 及 learning artifact/数值转换/迁移合同。下一批尚无语义信用，也不等待本批 ROOT 接收才能做允许的只读推进。
