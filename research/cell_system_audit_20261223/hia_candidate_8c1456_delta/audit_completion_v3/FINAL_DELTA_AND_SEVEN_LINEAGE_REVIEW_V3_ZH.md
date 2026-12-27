# PR8667 固定增量与七功能谱系：完成审阅 V3

## 1. 结论与真实覆盖

固定旧提交为 `2855028ae10a302f6a0a193601bb501bdbdbd4ef`，固定新提交为 `8c1456bad6b6169c68591fece26f2da111d82b06`。本轮已完成 261 个专审路径中全部 246 个可审路径的实际阅读；另外 15 个属于已撤回的隐私内容，继续排除。不存在“尚未读取但记作通过”的剩余路径。此次后续阅读没有发现第二个确定的产品阻断；已确认的同树 tokenizer producer 摘要不一致仍按独立修复和资格处理。[S1][S2]

“246 已审”具体指每条路径至少完整阅读了 old→new 差分，或完整阅读了新版本正文，不等于 246 个新文件均全文阅读，更不等于整个仓库或全部 964 个变化路径逐行通过。可明确计为完整新正文的路径为 117；其余 129 条只按完整差分审阅记录。共有 146 条完整差分被读取，部分与完整正文阅读重叠。模式、输入身份和审阅来源逐条保留。[S1]

| 覆盖来源 | 路径数 | 本次合并账本的处理 |
|---|---:|---|
| 此前主审实际阅读 | 133 | 保留原阅读清单，不冒称最终汇总时又重读或重测 |
| 本代理后续实际阅读 | 86 | 38 份新正文、46 份完整差分、2 个固定提交的配置文件 |
| neuroscience 独立阅读 | 27 | 全部完整差分；其中完整新正文的并集为 16 |
| 已撤回隐私内容 | 15 | 只保留既知路径元数据，不取回、不恢复、不发布正文 |
| 合计 | 261 | 三个已审集合互不重叠，246 + 15 = 261 |

独立 27 项报告和逐条覆盖已全文读取并并入账本；没有把它们改写成主审亲自全文读取。独立审阅明确保留三个 HIA 合同的 SOURCE_ONLY / NOT_RUN 范围以及注入式 NativeBoundary 测试的限制。[S3]

## 2. 完整增量和版本边界

完整树比较仍为 964 条：812 新增、151 修改、1 删除。以固定 main `8ff72549f6972c29fa4466e1b77be918ad353b83` 为参照，703 条新内容逐 mode/type/blob 相同；剩余 143 条是旧版等于 main 而 candidate 改变，81 条三版不同，37 条 candidate 在该 main 中不存在，组成 261 条专审集合。完整远端提交比较是 179 个唯一 SHA，而不是本地浅图的 120 或 GitHub 第一页的 300 条文件上限。[S2]

这里的 8ff 是固定比较基准，**不是对当前 main 的声明**。根代理已另行记录后续 main 更新；本次审阅没有把固定比较合同改成新的主干，也没有重新取回后来撤回的研究内容。703 条内容相同不等于这些文件只有一种历史来源，更不把旧 main 资格转移为 8c14 的执行结果。

原 `READING_ASSIGNMENTS_V2.json` 的 old 字段有一个 39 字符笔误。完整 40 字符旧提交来自原 `inventory-once-v2/INVENTORY_RESULT.json`，与最初完整树报告一致。原件保持不变；`IDENTITY_READBACK_SIDECAR_V3.json` 记录了确切的错误文本、正确提交及原库存身份。[S4]

最后两个 codespell 配置没有包含在既有文本导出中。一次设置 GIT_NO_LAZY_FETCH=1 的只读 Git 命令因缺少固定 blob 以 128 退出，完整状态和 152 B stderr 保留；它没有变成隐式 fetch。随后依根代理明确授权，只从正确仓库 `TrillionniumFoundation/hepta-private-ci` 读取两个配置在固定提交的三个版本。只保留 Git blob、字节数和审阅结论，不再复制其中引用的研究片段，不沿引用取回内容。[S4]

## 3. 唯一已确认的产品阻断及修复状态

当前 Rust `generation_tokenizer.rs` 的独立 producer 准入 SHA 为 c9d493…，而当前同树 `generation_tokenizer_artifact.py` 实际为 05f3b47…。producer 完整字节被绑定到 artifact owner 和 tokenizer version，因此不能用历史 producer 的资格替代当前同树身份。固定正向 interop 使用同树 producer，会在启动 worker 前的哈希核验拒绝；这仍是源码控制流结论，不曾伪造一次 Rust interop 失败。[S2]

历史 c9 producer 与当前 05f3 producer 的完整差分已读，忽略位置的 AST 相等；变动为排版。修复仍保留独立固定准入摘要，只将该摘要改成经审过的当前精确字节；另在原 Python manifest 测试中增加第九项同树一致性回归。没有自动计算并信任任意 producer、删除准入门、加入 Rust include_bytes 跨构建依赖或重标旧 artifact。

| 层次 | 已有事实 | 不扩张成的结论 |
|---|---|---|
| 两文件候选 | Rust 精确 pin 更新；Python 新增同树回归 | 不等于新 Rust binary 已资格 |
| 源准备 | 10,970 条允许的 source/build 路径实际物化，排除撤回档案 | 不等于整个原 tree 都应恢复 |
| Python before | 新九项测试配原 Rust pin：8 项成功，唯一新增一致性项按预期失败 | 不把预期失败改成九项成功 |
| Python after | 同九项配候选 pin：9 项成功 | 不等于真实 tokenizers/Rust 互操作成功 |
| before_test | 根代理回报原只读观察 h0，10,970 源及 8 工具一致，probe/JUnit 原先不存在 | 只是编译前身份门 |
| 后续 Rust 门 | 全 Context Compiler 测试、新编译 example、原 5 个 interop、scoped fix/fmt 请求已冻结并由根审阅 | 尚未在本完成审阅中执行；不使用旧 example ELF |

Python 两轮使用独立 before 副本，四份 Python 输入与 after 相同，唯一变量是原 Rust pin；两个进程合计 18 次 unittest 调用、9 个不同测试，不重复计为 18 项新增回归。实际 job 为 `1a2a7a9b9c4-d253-1b0ec`，RESULT 3965 B / 4aedb404…。根代理独占后续派发；本轮没有另开 Cargo、测试、模型或 HIA f0。[S5][S6]

固定 tokenizers 0.22.1 runtime 已由根代理按官方 wheel 取得并核全 25 份 pin；本审阅不再搜索、下载、导入或替换版本。未来五项 interop 确实需要该 Python native extension；不能把它叫 HIA f0，也不能把源码准备称为跨 Rust/Python 消费已通过。

## 4. 后续 86 项的实质审阅结果

### 4.1 Windows SQLite 只读恢复

完整读取四个新 Windows 实现文件、实际测试支持与测试文件，并读取 Cargo/recovery 接线差分。它们以当前 owner、完整 DACL、无 junction 的规范父路径、相对句柄打开及稳定文件身份限制恢复输入；既有对象不通过偷偷修改 ACL 获得资格。读取使用固定偏移而不是共享游标；只读恢复与 writer 协调的含义分开。[S7]

相关测试源码覆盖冷副本、重复 reopen、硬链接/DACL/junction 拒绝、sidecar 出现、并发读取及超限不可用。它们没有为本次静审带来实际 Windows 运行结果。没有发现可据已读控制流确定的新阻断，也不签名“Windows 已通过”。

### 4.2 Memory → Core 物理请求及当前性

新增 observer/host/HTTP/canonical 测试不是只比较一张 schema。源码确实建立原 Memory owner、原签名 Objective/Prompt 材料、真实 canonical request，进入 AppServer/Core 的原 turn 分配与 ordered queue，再检查实际编码的 provider body。测试同时检查 post-admission 内容改写、模型或配置变化、owner 撤回、deadline、重复 selected fragment 及迟到的观察者失败。[S7]

关键边界在生产与测试中一致：

- 必需 Memory 路由失败时不回落到普通 recall。
- 同一个物理 attempt 的 proof、source、模型和最终完整 request body 必须一致。
- provider 完成事件是该 attempt 的事实；它不是 ObjectiveSucceeded。
- 取消、ack 丢失、未提交与不确定结果保持各自含义；既有 attempt 不通过重启或重新选择改写成成功。
- 原 material/admission/效用提供者仍由宿主显式安装；fixture 自带的签名 key、内容和 tokenizer 只是明确测试输入。

`objective_memory_physical_core_http_tests.rs` 中使用已 stage 的 scope 和实际 Core 分配 source 的两类夹具要分开；另有 canonical 前门测试接通原 Agentd 入口。不能把任何单个夹具的覆盖范围扩成所有真实宿主都已安装、所有网络路径都已执行。[S7]

### 4.3 NDU、排序预测与文本编译

实际 rank prediction 夹具用原 Bellman fit/predict 路径产生数值，缺值、原 frontier 外候选、未 scalarize 和范围外值都保留拒绝。当前新增 NDU `candidate_value` 的生产自动采用仍未接通；已读 callsite 是测试，不能把明确测试中的数值映射称为已安装的生产效用学习。[S2][S7]

文本测试覆盖 UTF-8 profile、完整 selected 次序、item/aggregate 容量、完整 provider body 计数以及两次完整计数不一致的拒绝。binary V2 语义未被文本入口替代。测试用 byte/scalar counter 不等于已资格的真实 generation tokenizer；真正的 tokenizer 消费仍需要上一节的原五项互操作门。[S7]

### 4.4 历史恢复与当前权威

Prompt/RunStart 恢复路径保留原 publication、checkpoint、dispatch、provider evidence 的完整关联；missing、conflict 或 ack 不确定继续拒绝或 Indeterminate。旧 schema2 可作为历史诊断读取，不能补出新的 canonical authority；schema3 也不通过降级读取获得成功。恢复不会重新查询 Memory、重新选择或再发送原请求。[S7][S3]

独立 27 项审阅另核了 owner 原文件游标恢复、真实恢复 sync 后的测试故障点、历史 RunStart 链与缺失/冲突处理。把历史 receipt 读回来不代表现在仍获准产生新效果；cold replay 与当前 owner 资格始终分开。

### 4.5 HIA 边界、CI 与声明文件

已有 native 排序入口检查完整 permutation、稳定 ID/revision ties 和全部输出域；返回错误不会以 Rust 重新计算冒充 native 成功。部分 native-error 测试通过 callback 注入错误，不能当作真实 FFI 错误调用原件。新增 framing 资格源码的调用预算也不等于已运行；若报告只在 FFI 返回后写入，缺少报告不能被推成“0 调用”。这是证据边界，不是本次观察到的 native 失败。[S3]

Bazel workflow 的差分将 query 结果先在 pipefail 下写入受控临时文件，再读成数组；失败/空输出测试对应原四 shard 选择。Cargo.lock 本段主要接入现有本地依赖及所需 Windows 支持，没有据此出现数值学习算法变化。两个 codespell 配置与大 blob allowlist 的变化属于开发检查范围；allowlist 的历史路径没有授权我们恢复或发布它们的正文。[S7][S4]

各 implementation map 和 SOURCE_BINDINGS 的新来源多为 a10c501…等固定中间提交。它们说明源码覆盖/接线状态，不是 8c14 的全门实际执行回执。已读合同明确要求 exact head / 合成 merge 门，不能把文字中的历史 PASS 转抄成当前通过。[S7]

## 5. 七功能谱系的当前完成度

下表沿用原固定七功能分组，Communication 是跨谱系职责。CellRoleV1 枚举、七个 HAR 参数改进方法、七个 Engram 组和 HIA 模块数量都不是这张表的七行。[S2][S3]

| 功能谱系 | 8c14 及本段实际增量 | 仍未接通或不能据此证明 |
|---|---|---|
| PERC / Representation | 已有 shared encoder 与 generation 绑定；新增真实输入材料、canonical 文本和 tokenizer 消费接口 | 不新增表示训练或编码参数采用；当前 producer pin 修复尚待 Rust interop |
| MEM / MemoryRead | 原 Memory 检索、排序、内容/admission/currentness、实际 provider 文本消费和冷恢复链 | 不新增持久写值 → 迟到读取损失 → 数值 eligibility → 参数候选 → 独立采用闭环 |
| PRED / Predictor | 已有 Bellman batch 预测被真实 rank adapter 只读消费 | 不证明新的世界预测训练或长程收益；MemoryCellModelPort 的 prediction_q24 仍不是 forecasting head |
| CTRL / Value、Decision、Planner、Router | 原 frontier 的有界 NDU 值接口、原 Core 队列、同 owner fence 和 final-use 检查 | NDU 值没有自动变成生产效用学习；路由与当前性不等于学得规划器 |
| VERIFY / Evaluator | 完整 wire body、原 semantic identity、Prompt dispatch 和历史 provider evidence 相互绑定 | 历史 digest 不赋当前效果权限；没有新的独立统计采用证据 |
| ACT / ActionProposal | 明确的原输入及 selected 指令被真实编码并送入原 provider 路径 | Provider Completed 不是任务成功；未新增外部动作学习与采用 |
| LEARN / Plasticity | 旧三因子、temporal credit、bounded update proposal 和已有 HIA 运算保留；新只读值/预测可作接线原料 | 不新增 trainer、持久信用、CURRENT 采用、真正 next-use 或 RSI |

Neuron 生产在固定 old→new 区间不变，唯一 Neuron 文件差分属于 metrics recovery 测试；Worker-host 无该区间路径变化。这一事实解释了为什么新增 Memory 消费链不能自动补齐持久 Cell/参数生命周期。[S2]

HIA manifest 声明 116 模块，其中 111 current_opt_in_production、5 retained_oracle_only。新增算法文件是 context_text_framing：实际 Context native wrapper 会消费它来作 bounded framing/UTF-8 检查；候选排序和 coverage 也确有原 native 纯运算消费者。owner、文件/数据库、锁、CURRENT、完整 provider 编码、效果授权和恢复仍在 Rust，tokenizers 仍由固定 Python producer/native wheel 提供。111 是声明分类，不是本次测过 111 个端到端消费者。[S2][S3]

现有 split plan 仍只构造完整状态投影，明确不写 journal、不切 route、不独立选择 artifact。此增量既不替代我们另做的 CJ05 parent-retire/双 child seed，也不证明 joint selection 与 late-install 已进入生产编排。

## 6. 对 39d / c96 MEM 垂直片的影响

已固定比较的 Stage A 十二条路径在 old→8c14 没有新增 delta，或两端均不存在；c96 两条是我们另发布的测试路径。8c14 仍不含后续真实 parameter reader / MEM direct adapter / credit parameter API，也不自动带入我们 R1、CJ04/CJ05 的 owner 语义。[S2]

因此，当前 HIA 增量未显示会直接破坏这些路径的新 API 变更，但后续组合不能用 8c14 的旧 lib/reader 全文件覆盖我们新 exports/owner 后再宣称兼容。A 的 583 项及 B 的五项是其原父链、原源、原执行事实，不能贴给未组合的 8c14；反过来，generation-tokenizer 的 pin 问题也不在那条固定数值 MEM direct Reader 链上，不应据它否认 A/B 原结果。

## 7. 完成范围与后续执行边界

本次补审已经把原先未读的可公开产品/合同/测试路径收尾。没有增加新的科学资格名单，也没有为了“全审”补回已撤回私有 payload。剩下的 tokenizer 工作是根代理已审的精确执行请求：全包测试、新 example 构建、原五项 interop，再 scoped fix/fmt 与原件差异留存；各阶段身份和成本分别保留，不把嵌套编译时长叠加为独立总耗，也不在格式化后重测并倒写前面的资格身份。[S6]

当前能作的最强结论是：新显式 Memory/Context 生产消费链具备真实调用和严格 owner/currentness/final-use 边界；存在一个已隔离并有回归捕获的 tokenizer 同树身份接线问题；七功能谱系的持续学习、持久信用、独立采用及 RSI 仍有具体未接通处。不存在由静态审阅、metadata PASS、历史 PR 正文或模块数量直接推出它们已完成的依据。

## 8. 来源与交付

审计根目录为：

`/home/alex/work/cell-fcf2-hia-8667-delta-audit-20261224-v1`

下文“本目录”指该根下的 `audit-completion-v3/`；其余相对路径均从审计根解析。

- [S1] 本目录 `COVERAGE_INDEX_V3.json` 与四份分区账本：BASELINE_133、FOLLOWUP_86、INDEPENDENT_27、EXCLUDED_15。每个路径列阅读方式；新增已读材料列实际输入 pin。
- [S2] `COMPLETE_DELTA_AND_SEVEN_LINEAGE_REVIEW_V1_ZH.md`，18685 B / c07d2d73ea1764fccb0f4afd8bcf03230cd7590702c7e5a471f85838441dc10e；其完整树与 source-export 原库存继续保留。V3 更新阅读覆盖和修复进展，不覆写 V1 当时范围。
- [S3] `neuroscience-followup-v1/INDEPENDENT_REVIEW_V1_ZH.md`，15752 B / d5874aee61d03885f47ceef36d890c4fb716ba8efc3c88dd87085cd0a96e38dc；原逐项覆盖 57409 B / 6480ab80219bbf4ad638c5064661c56c3db76329a9d9a4bec8f765bae916f777。
- [S4] 本目录 `IDENTITY_READBACK_SIDECAR_V3.json`：39 字符笔误纠正、原 h128、小范围 GitHub 配置读取、发布排除边界。
- [S5] `regression-once-v1/RESULT.json`，3965 B / 4aedb404d9dbde6e92f14d1516db162b5b861718684aa95d6a5fc28e9a012ad6；OBSERVED 346 B / 5ba1eda7d0aabdbb09b044aa017131d949af59ccaf57cd4ec0037d93f2042205。
- [S6] `repair-rust-gates-static-v1/EXECUTION_REQUESTS_V1.json`，22268 B / 504e6dee83c061fbb529a757eb1a4e2e21f648deca602bb437053afda2f01424；冻结源 manifest 2449 B / e4c0964d87c0f7ae8bfd2dfd2f4677a9b35249c81fe7a3f74337d556ee7993bb。
- [S7] 本目录 `FOLLOWUP_86_V3.json` 的 source/diff 身份，按正文所述文件路径对应；不把测试源码断言写成实际执行结果。

本次完成动作仅为已有源码/差分及两个获准配置的读取、覆盖账本合并、独立报告读取和新审阅文件写出。0 新 Cargo、0 新 testcase、0 新 HIA f0/模型、0 正式 E 读取、0 Git refs 改写。
