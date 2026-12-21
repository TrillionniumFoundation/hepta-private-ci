# B33 固定源码全文审计：wire、operator 验收与多模态请求消费者

本文件是收到 B32 ROOT 正式验收后的最终报告；此前 REPORT_ZH.md 保留为验收通知前的准备快照，不能再用其旧正式计数替代本文件。

## 1. 已完成范围与仍未完成事项

本批完成 **50 个唯一固定源路径、762,263 字节、21,338 行**的逐段全文语义阅读。类别为 24 个实现文件、26 个测试/支持文件；其中 Hepta 目录 30 件（16 实现、14 测试），另 20 件是 app-server/core/protocol 的实际消费链和相应测试。全部原始 blob 通过正常 Git full-fetch 取得，逐文件保存字节身份；显示阅读与 transport 分开计数。

共 174 个源显示尝试：**172 段完整可见并已 ACK**，2 段因明确工具截断拒绝、零信用，其内容由 4 个后续完整段精确补齐。每个源从第 1 行至 EOF 连续覆盖，没有遗漏/重叠，后续元数据验证单独核每段字节/SHA 与完整并集。长源的 21 份中间语义记录不增加路径数。7 件上下文源、9 个完整显示范围也不加入本批 50 件或全仓新增覆盖。

本批只做静态源码、普通功能修复设计、字节/JSON/集合元数据和不可变 Git blob。没有运行被审项目、测试、模型、AST/import、H/native/cloud、科学任务，也没有创建 tree/commit 或移动 ref。没有查看凭据、执行风险复现或密码分析；既有密码库调用仅在普通接口与互操作范围阅读。

### 固定、候选与正式接受不可混用

| 项目 | 本包冻结时状态 |
|---|---|
| 固定提交 | 9b849ab60cb26677831b3fcac409317093e9585e |
| 固定 tree | 87bc796d1993c52fb13ebd1a45edd7b0cc446af2 |
| ROOT 最近已正式接受 | B32：固定 1593，DD25 1595 |
| B32 正式回执 | 81efe6 exit0，1842 独立检查，normal create + 全文 fetch 已完成 |
| B33 精确集合候选 | 固定 1643；DD25 可逐路径同 blob 对账后的候选 1645 |
| 全仓固定 blob 数 | 12636；本包候选并集外仍有 10993 个路径，不能称全仓完成 |

ROOT 的 B32 正式回执为 5b465e210bd273ab655d62bc52517bf3f19d6785；DD25 回执 e5ffb1514a8fd9971232c5e131388485684988e5，DD25 正式覆盖 bcb3856f703a1425eb432e3d8eff8576b3762d90。B32 固定 CURRENT_COVERAGE 为 2d229bac1e3c257eeb8bfacad8af49dc655de837，DELIVERY 为 118b3c24f5d85ce10f09f2049b48e46d20c6ca9d。ROOT 已明确正常验收，故本包最终前置是正式 1593/1595；只有 B33 的 50 件仍为待根接收候选。旧准备阶段的 FINAL_PREDECESSOR.json 与 REPORT_ZH.md 原字节保留，新前置见 FINAL_PREDECESSOR.ROOT_ACCEPTED.json。

## 2. 对用户目标最直接的结论

代码中确有图片文件处理、图像环境/权限配置、会话音频与转录事件、模型目录更新、实时 WebSocket/WebRTC、工具调用和会话恢复等产品消费者。不能因为它们使用脚本上游的测试就否认产品控制链存在。另一方面，**本批未建立新的“真实 encoder forward→全局 NDU 求值/伴随→数值 head update→checkpoint→实际 loader 恢复”链条**。

具体区分见 TRAINING_CONSUMER_CHAIN_ZH.md：

- 图片测试经过真实本地工具、格式/尺寸处理和后续 request，但模型答案由 mock 上游给出。
- 实时两套长测试覆盖 V1/V2/V3、ExistingCall、voice、音频/转录/handoff、单项与 turn 完成、停止与错误；固定 PCM/SDP/文字不是新训练或实际模型质量结果。
- ModelInfo/ModelPreset、InputModality、guard classifier 参数和模型 picker 是目录/配置，既无模型张量，也无 portfolio 最优性证明。InputModality 此 DTO 不含 Video 不等于全仓无视频。
- realtime initial items 与历史/fork/rollout 是请求/会话状态；bytes/4 是估计，不是 encoder 充分状态证明或数值 checkpoint。
- hepta-wire 的 objective="ndu" 是字段，不是递归效用求值；封包版本/校验/协商不替业务权限决定，也不替训练梯度。
- operator target-host runtime 是 Owner trait 的编排接缝；resource report 由外部传入；fake tests 的 lifecycle counters 不是真实 load/power-loss/CPU/GPU 观测。
- warehouse-only executed_tool_calls 实际记录本地 attempted calls，不是外部任务完成回执或训练 reward 证据。

本批普通修复有助于接口正确性和稳定运转，但不把研究模型、HIA 语言或运行时能力提前提升成全模态训练完成。ROOT 其他研究目录的新旧实验、负结果和 UNKNOWN/失败记录均保持原身份，不在本包改写或重算。

## 3. 三项确认的普通契约缺口

### F33-01：Windows sidecar guard 未实现与 Unix 相应的互斥

**证据**：durable.rs 272–343（Git 8bb702983c429d341c36c141ef802dd6c362e702）中 open_sidecar_lock 打开 read+write 文件，仅 Unix 调用排他非阻塞 flock；Windows 调用 durable_windows.rs 26–28（Git b5bad5edda165f670863ab5c72a22d571e8e5563）的 configure_open，只设置文件 flags。Drop 的显式解锁也只有 Unix。Rust 官方 [OpenOptionsExt/share_mode](https://doc.rust-lang.org/std/os/windows/fs/trait.OpenOptionsExt.html#tymethod.share_mode) 说明默认分享读取、写入、删除；这些 flags 本身没有补足 guard 互斥。

补读 lib.rs 195–358（Git f04a40e3d8bcb2d45334dc89317bb210bd34d83a）确认 prepare、verify_and_seal、verify_receipt 真正使用 guard。现有 lock 测试只先后获取/释放，没有覆盖持有一个 guard 时第二个 owner 的普通生命周期。

**边界**：补读 ceremony.rs 14–18、69–86（Git cdd5ce0e9b56c7b49f8b5ce053153812808337b3）显示 V1 正式路径仍固定 /Volumes/T5，非 Unix 签署测试后端也未支持。因此这里只确认 Windows helper 的契约缺口，不称已发生 Windows 正式部署事件。

**最小方向**：仅为 sidecar 打开建立锁专用 Windows sharing/locking。保留自己的只读 verify_unchanged 复核；不要把 share_mode(0) 塞进通用 configure_open。需要 Windows 上的正常二次 owner/Drop 后再取得/自身复核/只读不创建回归。本轮未复现或执行。

### F33-02：Windows 嵌套 inventory 的平台分隔符与规范 key 不一致

**证据**：manifest_inventory.rs 205–212、254–266（Git c679ca55a246777fac65c592cf3c49ff5c364516）把相对 Path 直接转字符串，后续规范 manifest key 禁反斜线。Windows 嵌套组件生成的平台分隔符与规范 "/" key 不同。现有 manifest_inventory_tests.rs（Git e5ac461d21e226cd29762d96ffc345ddad0af6fa）包含嵌套 parser 文本，但实际 VerifiedManifest 文件目录 fixture 是平铺的。

**最小方向**：将已核相对路径的 Component::Normal 逐个 UTF-8 转换再用 "/" 拼接，保持 containment、层数、文件集和 snapshot 检查；不得全字符串 replace，也不得接受 Unix 文件名中的字面反斜线。用普通实际嵌套文件夹 round trip 验证跨平台规范格式；未执行，亦不等于解除正式 V1 环境准入。

### F33-03：工具调用 metadata 的“精确 wire size”会保守高估

**证据**：executed_tool_calls.rs 16–45、414–425（Git 668b06e11df41a3b7bfb55d62e61a91952ab3f33）按 turn_id.is_some 判定外层字段是否已存在，但 models.rs 912–931（Git e8bcab9c981c7e613dec75b3c42aa1ed091c9877）还存在可单独保留的 create_time 与 content_item_kinds。clear_executed_tool_calls 只有清理后整个结构等于 Default 才删除外层。因此合法 metadata 只有后两者而没有 turn_id 时，实际外层并未随清理消失，helper 却重复计入 wrapper。

这是保守高估和可能提前截断，**不声称突破预算**。修复只统一“删除 attempted 字段后是否还有 metadata”的判据；不改 protocol 字段、skip_deserializing、8 KiB/32 KiB、fair/recent 规则。普通回归应把完整序列化前后差作为独立期望，覆盖 create_time/content_item_kinds 各自及组合、turn_id、有无其他 metadata。现有 turn_id 有/无测试不足以覆盖其他保留字段。

三项的兼容性、最小改法、完整原 gate 和未执行边界详见 MINIMAL_REPAIR_DESIGN_ZH.md。没有把 F32 的 provider/evidence/qualification 问题重编号成新发现；F33-01/02 属本批 portable file helper，F33-03 属 protocol metadata accounting，与 F32 的 owner 清理/状态回放问题不同。

## 4. 保留为问题、没有升格为已证错误的事项

**C33-01，stream partial-prefix 语义**：stream.rs 66–107（Git cbbdfaad2e3fa9a5f91a66fefe749f513a2f9f2b）在后续错误时排空先前已解析前缀，源注释明确该行为。需要具体消费者的 terminal-error/partial-results 合同才能判定是否矛盾。没有构造或执行出错流、没有第三方利用分析，也没有断言“生产丢消息”。

**C33-02，target-host 部分操作的 evidence owner**：cell_split_target_host_runtime.rs 75–85、107–155、202–208（Git c6ac390de3ac3093e2f068e114101fa4e4e13616）的 consuming runner 在后续 Err 时只返回 error。实际 owner 是否已经有持久 journal 还需沿消费者继续查明。既有 EmptyRuntime 测试只在第一步失败；当前不足以证明真实生产证据丢失。任何补充方案都须保持 UNKNOWN，不自动重放外部操作。

**测试范围校正**：evidence_tests 的“资源模拟”和“生命周期齐全”命名不能替代其实际断言；有的测试只核缺失 observer，有的只给完整 fixture。refresh worker 的 drop 测试显式释放当前 fetch。realtime streaming 测试不提供精确延迟基准；远端 CWD TODO/skip 原样保留。以上是验收范围和额外回归需求，不能转写成已经运行的失败或通过。

## 5. 原件、显示历史与验证说明

SOURCE_FETCH_LEDGER.actual.json 的 50 行均保持 read_credit=0/semantic_read_complete=false，因为获取字节本身没有阅读信用。COMPLETE_READ_INPUT.json、FULL_READ_MANIFEST.json 才记录逐源完成和连续段。RANGE_PLAN.json 为最初 170 段，RANGE_PLAN_SUPPLEMENT.json 追加 4 段；两原拒绝段保存在 READ_LEDGER.json 并映射如下：

| 原零信用段 | 原范围 | 精确完整替换 |
|---|---|---|
| b33r069 | app-server realtime 705–841 | b33r171 705–780；b33r172 781–841 |
| b33r070 | app-server realtime 842–992 | b33r173 842–912；b33r174 913–992 |

补充上下文的 broad rg 曾因旧假设文件路径不存在且输出过宽而返回 exit2/截断；只作搜索错误保留，未获源阅读信用。后续根据固定树真实路径和完整显示取得上下文。另一次 helper/metadata 输出截断也未改变任何源显示信用；没有把截断内容当审过。

本包的纯元数据 verifier 只读固定 tree、旧覆盖、原文、JSON、SHA/Git identity、显示段和集合，输出正常执行回执与新候选覆盖。它不 import 被审源码、不调用网络/H、不编译、不测试，也不证明源码功能运行成功。确切实际元数据结果以 METADATA_VALIDATION.actual.json 与 METADATA_EXECUTION.actual.json 为准，报告不预填一个尚未产生的检查总数。

每个本包 payload 与 DELIVERY 将通过正常 create_blob + normal full-fetch 逐字比对冻结。已存在的源 blob 则保留其正常 full-fetch 和本地字节校验记录。不因为某文件名含 NORMAL/COMPLETE 就推断一次任务已完成；这些字段由对应实际工具观察和 metadata 回执约束。

## 6. 后续范围和对 ROOT 的交接

NEXT_SCOPE_PLAN.final.json 固定下批 50 个尚未进入候选并集的路径、873201 字节：继续模型目录接口/provider 真实选择、context/history 投影、model policy 生命周期、音频/实时消费者与原测试。队列只有元数据、read_credit=0；没有预加覆盖，不能把名字像模型的路径直接称为数值模型实现。

按本批候选扣减后，剩余 implementation_candidate 为 3337，test_or_test_support_source 为 1466；Hepta 目录分别仍有 84 和 49。这只是明确的未读集合，不是生产 blocker 数量，其他文档/构建/数据/vendor 仍在全仓清单。

ROOT 可先独立接收本批完整原件和范围并集，再按三项普通修复实际优先级安排隔离补丁/原 gate。B33 交付保持 frozen；若 ROOT 随后接受 B33，则附新回执更新正式状态，不覆写原准备快照或最终冻结时的候选/正式边界。全仓审计、产品数值链整合与研究目标仍有明确未完成部分。
