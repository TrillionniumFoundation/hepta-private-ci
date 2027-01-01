# Hepta 主干 8849 固定截点增量审计

## 1. 结论与范围

本次固定 `TrillionniumFoundation/hepta-private-ci` 的 `8849d1af11a157f8d8a7fb8965f1df3048d6e9c7`，相对于 `71deb99e030db5a80feeb134f66a7137801a294c` 完成完整 Git 路径重建。共 **104 个 blob 路径变化：91 新增、13 修改、0 删除**；其中 **18 个 codex-rs 路径、86 个 research 路径，13 个 Rust 文件**。未继续追逐其后的 main。

生产变化集中于 PhaseBelief 的显式 HIA 数值后端及其构建、谱系和测试接入。它保留默认 Rust 后端、原 owner 与整数绝对时钟，新增后端身份和完整数值 ABI。该截点保存的是新源码和测试源码；不能把旧 Mixed 的 516 项、已有内核的 179 个 fixture 行，或其他分支的测试/合同刷新结果算作这批新源码的实际原生通过。

研究进展包含：联合状态充分性的精确反例；同一固定终点下带观察成本的有限 PRED→CTRL 决策参考；新 seed 诊断的完整冻结方案；共享预算反馈的条件理论；既有 CFD/QPR 证据的复核；NDU Bank 诊断序列化修复后的普通控制。各自的理论、保存结果、源候选和未完成项在第 4 节分别说明。

本审阅 **0 仓库代码导入、0 项目编译/测试、0 科学或模型执行、0 Git/ref 修改**。实际执行的 Python 仅重建并核验 Git 元数据、文件身份和交付容器；该程序不是项目资格。没有读取隐藏推理或接续未知云任务。[M1–M3]

## 2. 精确提交、完整清单与来源

| 项目 | 本次固定事实 |
| --- | --- |
| 目标 commit | `8849d1af11a157f8d8a7fb8965f1df3048d6e9c7` |
| 目标 root tree | `de0cd5ecccb8b2cfdb2d8e7aa85ec94a745958a3` |
| 目标唯一父提交 | `58853560a69f1bfaca3b306f6b09fbd288b20db8` |
| 目标提交时间 | `2027-01-01T13:47:56Z` |
| 根代理实际观察该 ref 的时间 | `2027-01-01 13:49:22 UTC`，与提交时间不同 |
| 基线 commit | `71deb99e030db5a80feeb134f66a7137801a294c` |
| 基线 root tree | `7f071e62433bbc4d060dc6f2429a8bc3987d2aaa` |
| compare | ahead 15、behind 0；merge base 等于固定基线 |
| 目标非根 entries | 63,723 |
| blob 路径数 | 54,637 |
| 非根 tree 路径数 | 9,086；含根为 9,087 |
| 目标唯一 tree 对象数 | 7,384，不能与 tree 路径数混用 |
| blob 路径逻辑字节合计 | 1,328,500,435 B；这是清单 size 合计，不是本次下载量 |
| 全部变动路径 | 138，包含目录 tree 项；其中 blob 路径为 104 |
| 变更后 blob 字节合计 | 2,302,057 B |

基线来自此前已闭合的 `recovery/main_71deb_inventory/result/Hepta_71DEB_Full_Tree.jsonl`，原件 12,891,121 B，SHA256 `249f1e1cf2a9c1552cdcb9ffe627eaedde09c656d0da6d0d360b1bd4898aaa2d`。此次重新计算基线的 9,067 个 tree 路径身份（7,365 个唯一对象），再通过 GitHub 非递归 tree API 取得 **34 个新唯一 tree 对象**。所有返回均非截断，并按 Git tree 原始编码重算 SHA-1。

从目标真实 root 递归展开全部引用后才计算增量；没有用 compare 的文件列表枚举仓库。compare 返回的 104 路径随后与独立完整增量精确相等，因而本次没有 300 文件截断问题。最终缺失 tree、重复路径、未展开目录和 tree hash 不符均为 0。完整原 API、独立重建程序及其 exit 0 原终态均保留。该次元数据程序记录 wall 3.357874143 s；没有把它写成项目 CPU 或科学成本。[M1–M3]

全部 104 个后像和 13 个被修改文件的前像均完整下载，117 个文件、2,624,888 B；每件长度与 Git blob SHA 均独立核对，并另存 SHA256。另取得 3 个未变的链接/ABI上下文文件，单独列身份。全仓路径清单不等于全仓逐行语义审计。[M4]

## 3. 18 个生产/配置变化：实际闭合了什么

### 3.1 显式数值后端与身份

`PhaseBeliefConfigV1` 新增 `RustP32` 与启用 feature 后的 `HiaP32B3 { build_seal }`。旧 `parse_numeric` 仍选择 Rust；新 `parse_numeric_hia` 才进入 HIA。相同原 F32 模型字节可以保留同一模型摘要，但配置 digest 与 forecast/filter digest 增加后端域和实际静态归档身份；clone 要求后端也一致。因此不能只改标签，就把原 Rust checkpoint 或 journal 当成 HIA checkpoint 使用。[P1–P3]

该 build seal 来自原 `link_native` 已验收并复制到 Cargo `OUT_DIR` 的归档实际字节。继续读取原链接器可确认：它核原 toolchain、源、构建驱动、producer、B1/B2/B3、object/archive 及链接回执，然后链接已捕获字节。原准入目标为 **Linux、GNU、x86_64、64 位、小端**；新增代码没有把范围扩大到 Darwin、Windows 或任意 CPU。归档摘要证明所绑定归档的身份，不单独证明整个 consumer 二进制、运行主机或任务效用。[P4、C1]

### 3.2 数值、时钟和调用边界

原 owner 保留 u64 绝对时间，ABI 使用经界检查的 elapsed/horizon，不把可能超过 2^53 的绝对时钟转为浮点。新输入为 200 B、输出为 72 B、workspace 为空；包括四项原 F64 belief、原 F32 参数、两个观测符号、elapsed/horizon，返回完整 posterior/evidence/forecast。decoder 拒绝非有限值、负号值（含负零）、非法概率/总质量及非法 evidence。错误返回拒绝，不静默回退到 Rust 计算。[P1、P2、P5]

一个数值 step 对应一次原生调用；这不是整个 owner commit 只调用一次的承诺。新增 owner 测试源码显式区分正常提交中的 dispatch 与验证调用、replay，以及 dedup 无新增数值调用。成本报告应沿真实调用层级计算，不能把 kernel 次数直接当完整任务次数。[P6]

### 3.3 谱系与测试资格

新增源码覆盖安全 ABI、有限 oracle 数据、非法输入/输出、后端身份、同进程 journal drop/reopen、dedup、两 child clone 与只读 forecast。clone 是保留父态的 shadow clone，不是已经实现父 writer 停写和生产路由切换。forecast 保留后端及状态来源，不把预测分支写为真实观察。新 fixture 测试使用浮点容差，不能改述为 Rust/HIA 全输出逐位相同。[P3、P6]

本次完整审读生产源码和配置变化，未发现足以据此宣告通过的运行结果，也未发现必须据已读增量立即改动的静态合同错误。实际仍需这批后像自身的编译、链接、数值/恢复门和对应平台回执。已有 `PHASE_NATIVE_MAIN_INCREMENT_ZH.md` 同样明确保留此限制。179 个 fixture 数据行仅完整保存和核字节，本审阅没有重新执行其断言。[P7]

### 3.4 合并与业务边界

该增量没有改变 `hia/` 源树、workflow 或其他顶层生产目录。HIA 模块在基线 toolchain 中已有声明；本次主要把既有数值内核显式接到 Rust typed owner。与独立 Gaussian 待发布分支在两库的 Cargo/BUILD、`utils/hia-native` 的 `build.rs/lib.rs` 等父文件相交，后续必须按真实父版本合并，不能用旧整文件覆盖两个 feature 的接线。

PR8937 的 b38/final33 和 HIA 合同刷新是另一套固定来源。其实际通过、失败、formatter 后像和 45 方法回执均不能自动迁移给 main 8849。新后端接入也没有自行增加 MCP 轨迹到训练目标、真实 outcome 到参数采用、全局 NDU 净收益或基础模型训练能力。

## 4. 86 个研究路径的关键变化与资格

### 4.1 联合状态：真实数学缺口被具体化

完整读取 `PRED_JOINT_STATE_SUFFICIENCY_ZH.md`、评审及结果结构。两种全正八原子 belief 的全部二元边缘和六项摘要相同，三阶矩不同，使下一观察概率为 31/64 与 33/64、最佳预测动作相反。只见共同摘要的确定策略最坏 regret 至少 1/32，随机策略至少 1/64。文稿明确：这是合法 belief 类上的反例，不是已经证明二者都可由当前固定连续先验和已执行历史到达。

固定八原子支持加入三阶矩即可恢复全部质量；文稿已更正把一般不闭合误套到该有限支持的说法。现有 Gaussian 内部完整 joint frame 并未因此被证明错误，问题在于后续端口不能把六摘要当任意未来查询的充分状态。保存的 checker/review 记录 exit 0、**21 项 Fraction 检查**；本审阅读原件，没有新增执行。[R1]

### 4.2 PRED→CTRL：有限、同目标、带取样成本的正面参考

新参考把 commit、abstain、wait、observe 放在同一个固定终点隐状态奖励下，明确 wait 不读发射、observe 支付成本且读发射；两者都不改变被动潜在动力学。有限支持最多四组参数/八原子，深度最多六。按完整 belief 递推得到有限策略最优值，零证据分支不制造后验。

保存结果/交付回执记录最终 **15 项有理检查**：243 个两步策略在 32 条完整潜在路径上的全部值被保存；最优 wait→observe 值为 139/200。三步例的自适应取样保持 27/32 正确率、期望观察数 19/8，净值 637/800；总是取三次为 627/800。这是有限任务定义下的真实算术收益，尚未扣真实搜索/CPU/owner 执行费用，也不是部署收益。

连续先验到 Gaussian 的条件桥要求被动共同生成律、相同有限策略集、精确算术与次数条件 `t+H ≤ 2q_p−1`、`t−1+H ≤ 2q_h−1`。它不扩大原 T64 ABI，也不证明实际 F64 argmax 不变。1,093 节点/728 观察分支是组合数界，不是任意位宽 Fraction 的 CPU 上界。

原 14 检查版保留，随后增加固定终点反例得到 15；不能写成历史上只运行过一次。当前没有新增 Gaussian/HIA 调用、生产 owner query 或随机任务资格。[R2]

### 4.3 新 seed 诊断仍为 source-only

固定两个已知失败家族、每族 16 个新 seed，再整体符号取反形成镜像，共 32 个独立 seed 单元、64 条有依赖流。四个非特权方法为 Gaussian、direct-complement、原 reset、原 no-reset；known-law 另列作诊断参考。原两 NPZ 不训练、不改字节。主比较、所有负结果、pair bootstrap 和全部成本已预定；镜像流不能按两个独立样本计数，也不能把新 seed 称新 family。

完整范围/容量证明、冻结包及输入 seed 审计均已取回。8,320 帧、20,775,168 个 F64 槽位和每族 92,452,972 B 的 trace 上界是**计划数**。在本 cut 中，科学执行仍为 **0**，没有结果可以填入收益表。对九组已读历史 seed 范围的无碰撞核验不证明全仓所有旧实验或 PRNG 的数学独立性。[R3]

### 4.4 共享预算反馈理论

完整读取 `shared_budget_feedback_20270101/THEORY_ZH.md`。它在完全观察、固定有限时域、常数物理参数、完整 refractory、匹配二次控制成本等假设下，用固定根惩罚参数的指数变换形成反馈与共享预算风险；同一时刻多次触发按中间状态势差 telescoping，不能遗漏交互成本。条件风险是沿实际历史的 martingale，可以超过根风险阈值；逐历史重选惩罚参数会改变问题。

文稿明确实际无惩罚目标应减去真实超预算概率项，超预算后执行仍有定义；只在实际概率等于阈值时才能代换为阈值。该理论没有提供新的物理连续反馈实现、可观测 Agent 状态充分性、数值残差证书或真实收益运行。本次静读未发现需要纠正的上述代数/范围项；没有执行其源码。[R4]

### 4.5 CFD/QPR：既有数值修复复核，不是新原生能力

新 review 描述稀有 Gaussian 格质量的稳定差分和绝对 log 一阶反传修复，并复核既有 **82/82 方法**及保存的 721 项检查/39 调用。必须保留两项限制：82 方法中一个训练访问用例实际执行过 **2 次 Adam/BP 更新**，所以 `formal_fits_started=0` 不能扩成“零优化”；此前 18 次正式训练缺少原回执的 HOLD 没有被这次复核解除。

QPR 的有限投影并非精确 CTMC 半群，报告保留 semigroup 差和 early-release 偏差。它与 Gaussian posterior、有限相位状态、确定 refractory 的表示语义不同，不能因都称 Cell 就互换 checkpoint。这里新增的是 review 与原件保全；本审阅读其完整报告和结构回执，没有重复原科学，也未把报告作者的更广 readset 冒充自己的阅读全文范围。[R5]

### 4.6 NDU Bank：普通诊断修复成功，原生产失败仍保留

诊断首轮六方法为 5 pass / 1 fail，原因是保存/读回 JSON 后 tuple/list 的比较差异。新研究代码只将对外诊断版本序列化为 list，原内存版本/快照 tuple 与 guard 保持。cohort2 保存的普通执行验收记录 **6/6、exit 0**，supervised wall 1.874425197 s、所有 child 已回收；当前 cohort 一次、累计两次普通运行。实际成本/原失败均保留。

这修复了诊断可读回性，没有修好原 Bank compose 的 module-name 生产失败，也没有产生模型训练或 NDU 任务收益。最新 commit 保留先前 publication review，不是又一次科学运行。ROOT_ACTUAL 验收原件已完整读取；其更大私有执行 ZIP 本审阅没有重新下载。[R6]

## 5. 必须保留的未闭合项

1. Phase HIA 新后端没有由本次增量审计取得真实新编译/原生测试资格；旧测试不可转借。
2. 新 seed PRED 面板仍 source-only，计划计数不能写成 actual。
3. 有限控制参考和条件反馈定理不等于同 owner 的真实取样、采用及净收益闭环。
4. CURRENT 文档还报告了独立 84-source 执行链的依赖/编译失败与后继修复、Gaussian 新封装的 parser/分配器边界，以及 selected-ranker provenance 适配缺口。这里只按该固定文档的增量状态记录，没有取得这些任务全部原日志，不能独立授予通过或将 UNKNOWN 改为失败/成功。
5. 本次没有重新核验 CURRENT 中未变的外部论文引用，亦没有证明“随 Cell/用户数增长自然提升”“全面取代 BP”或 PoUW 净收益。此次正面进展是更具体的状态、查询、成本和后端合同。

## 6. 实际 readset 与交付使用

`SEMANTIC_READSET.json` 对全部 104 个变更后像逐件标注：生产/配置全文、仅变更段、完整研究文稿、结果结构核验、fixture 头部、或仅字节身份保全。`SOURCE_MANIFEST.json` 包含全部 117 前后像的精确 Git SHA、SHA256 与长度。3 个未变上下文另见 `CONTEXT_MANIFEST.json`。独立 peer 因主任务仍在处理 HIA 交接，未审本次五篇研究文稿；本报告没有把该请求写成已完成同行审阅。

可直接用于总报告的短表述：

> 交付前最后固定观察到的 Hepta 主干是 8849d1af11a157f8d8a7fb8965f1df3048d6e9c7（ref 观察 2027-01-01 13:49:22 UTC，commit 时间 13:47:56Z）。相对 71deb 完整树核验得到 104 个 blob 路径变化，18 个生产/配置路径与 86 个研究路径；目标共 54,637 个 blob 路径。新增 PhaseBelief 显式 HIA 后端、完整后端身份与测试源码，但本 cut 的新增原生资格仍未由所读证据建立。PRED 联合状态反例与有限控制参考分别保存 21 与 15 项精确检查，新 seed 面板仍为冻结源码；NDU 普通诊断 cohort2 的 6/6 不消除原生产 compose 失败。此固定主干审计与 PR8937 最终源码/锁/HIA 合同刷新分别记账，不互借通过结果。

## 7. 精确来源索引

以下均属于固定 8849 内容；完整路径及前后像身份见附带 manifest。

| 编号 | 原件/路径 | 精确身份 |
| --- | --- | --- |
| M1 | `INITIAL.json`，原 commit/root/compare API | 目标 root `de0cd5ecccb8b2cfdb2d8e7aa85ec94a745958a3` |
| M2 | `result/SUMMARY.json`、完整 tree、delta 与 tree checks | 完整 JSONL SHA256 `23ee48929a1220aff37d1b915a54f278fd9dcbc9c3e98895bf0e1c02e3f9a3c5` |
| M3 | `reconstruct.py`、`RECONSTRUCTION_TERMINAL.json` | 程序 SHA256 `665d1d45b81428d737259aa9c1496c5d81d657a886bb45228b1786c39f4380a6` |
| M4 | `SOURCE_MANIFEST.json`、`after/`、`before/` | 117 件逐 blob 验收，另有 3 个上下文 |
| P1 | `codex-rs/hepta-neuron/src/phase_belief_cell.rs` | `3a7ac8d9c1a4e0000cef19d6ab06606822027c11` |
| P2 | `codex-rs/hepta-neuron/src/phase_belief_native.rs` | `70defe40768d7fe935ef02e46253683373da56c7` |
| P3 | `phase_belief_clone.rs` / `phase_belief_forecast.rs` | `0a5144318efef0b34ce1be05db21e918827524ce` / `6e4dccdde55703f2dee62c6cab45957fe4131b1e` |
| P4 | `codex-rs/utils/hia-native/build.rs` | `c7e5108b1f99c1484f76d6a41a2ee0a7c54403b8` |
| P5 | `codex-rs/utils/hia-native/src/neuron_phase_belief.rs` | `aff698d9f24e8dc05ed7b056b77e15380b7c36bd` |
| P6 | `codex-rs/hepta-neuron/src/cell_phase_belief_hia_tests.rs` | `9b7dd6aff74bc55278ded5b5ca1838b3bfc49e53` |
| P7 | `research/cell_system_review_20261231/PHASE_NATIVE_MAIN_INCREMENT_ZH.md` | `e44634c20da1303a6c876ff5435b79236db80ed5` |
| C1 | 未变的 `hia/cargo_build.rs` | `3dd73ee702936c4ef8802aaf782bfd034b20940a` |
| R1 | `PRED_JOINT_STATE_SUFFICIENCY_ZH.md` / RESULT | `635bd049c1ef68baaeb0d9903e39f9c94f8b3a1f` / `9b0791c51d6680929c1cdd3eb0225a579c630915` |
| R2 | `pred_control_reference_r1/THEORY_AND_HIA_PLAN_ZH.md` / RESULT | `9a595c0c5bd5464fbafef7fb9e8276e4ff210fd3` / `7be4e8e19a5c640de82c8d45ac04d3f3b8e9f8c0` |
| R3 | `pred_new_seed_diagnostic_r1/SCOPE_AND_CAPACITY_ZH.md` / input audit | `eb4bd6aec71b86d0dc1dc687fc403808b629bb02` / `fe6ca0e98691e3a1568d4138f7602e0367d35fb8` |
| R4 | `research/hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md` | `3aca0b1ad1cc976361f67a50e0d0739428eaa906` |
| R5 | `research/hcsn/20270101_phase_type_stem/latest_parallel_review_v2/CFD_REVIEW_ZH.md` | `f68cf39b33455dc1307f40778539e8836c14850a` |
| R6 | `research/ndu_portfolio_continuation_20261229/bank_module_continuity_diagnostic_v1/cohort2_v1/ROOT_ACTUAL_ORDINARY_ACCEPTANCE_V1.json` | `ed133f68e6ee098d80ad95466858278f71e4c072` |

本报告不再读取后续 main；Chain 截点沿根代理已固定的 `660e56ddb933c9a30740599d86ea932d07dc6f5e`，未在本次重新审计或执行 Chain。
