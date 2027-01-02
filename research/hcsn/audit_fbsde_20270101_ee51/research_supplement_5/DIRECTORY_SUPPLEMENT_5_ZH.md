# HCSN 研究进度：五个原元数据目录的独立补充审阅

固定仓库：`TrillionniumFoundation/hepta-private-ci`；固定提交：`1533030be50eb790c62095c4c766a631a43329f4`。

本补件把原 57 行概览中五个“仅元数据”目录向明确子包入口展开，补上进度语义。**原 57 行、原阅读范围及原包保持不变。** 这次新读 45 份选定原文（41 份 Markdown、4 份 Python），另循 README 显式链接读 2 份实际复核 JSON；47 份共 270,193 字节、3,654 行，原字节与固定树 Git blob 全部匹配。没有复用未明确核验的阅读结论。

全文阅读用于判断实现作用、进度、失败、来源与适用条件；不等于逐式重证所有理论或展开全部依赖/实验原件。本次没有导入候选源码、模型/native 调用、ODE/随机模拟、科学资格重跑或云派发。所有下面的运行数字均来自所引固定历史报告。

## 五行补充矩阵

| 目录 | 本次范围 | 入口形态 | 已确认进度 | 仍有边界 | 来源 |
|---|---:|---|---|---|---|
| `research/exact_cell_projection_review_20261231` | 1 | 源码＋关联实际报告 | 整数组合复核记录可追至同源 reviewer；查询算术和来源闭包已有有限结果。 | 完整 episode、生产采用和任务收益仍未由这份复核建立。 | [S01](SOURCE_INDEX.md#s01)、[S22](SOURCE_INDEX.md#s22)、[S23](SOURCE_INDEX.md#s23) |
| `research/hcsn_continuation_20261228` | 19 | 八类子线入口 | 一次 head 编辑/冷恢复、native 研究桥、GPU scan 与单周期灵敏度有历史结果。 | HAR 最终测试不在本次文字入口；局部加速/回放不能转授完整模型。 | [S02](SOURCE_INDEX.md#s02)、[S07](SOURCE_INDEX.md#s07)、[S12](SOURCE_INDEX.md#s12)、[S18](SOURCE_INDEX.md#s18)、[S15](SOURCE_INDEX.md#s15)、[S13](SOURCE_INDEX.md#s13)、[S17](SOURCE_INDEX.md#s17)、[S14](SOURCE_INDEX.md#s14) |
| `research/hcsn_rsi_continuation_20261231` | 9＋2 报告 | 九子线＋两份实际 JSON | 正整数递推、查询投影、alpha 组合、resolver/organ 有具体工程记录。 | regime、dense64、renewal 质量门失败保留；完整 episode/RSI 未由此闭合。 | [S26](SOURCE_INDEX.md#s26)、[S27](SOURCE_INDEX.md#s27)、[S22](SOURCE_INDEX.md#s22)、[S24](SOURCE_INDEX.md#s24)、[S21](SOURCE_INDEX.md#s21)、[S31](SOURCE_INDEX.md#s31)、[S28](SOURCE_INDEX.md#s28)、[S29](SOURCE_INDEX.md#s29)、[S30](SOURCE_INDEX.md#s30)、[S23](SOURCE_INDEX.md#s23)、[S25](SOURCE_INDEX.md#s25)、[S01](SOURCE_INDEX.md#s01)、[S34](SOURCE_INDEX.md#s34)、[S33](SOURCE_INDEX.md#s33) |
| `research/ndu_native_independent_20261231` | 3 | 三份历史源码快照 | _02 binding/reviewer 与实际旧 native 复核报告逐字绑定。 | 只是有限 head 数值合同；不是过滤误差、授权或 FBSDE ABI。 | [S32](SOURCE_INDEX.md#s32)、[S33](SOURCE_INDEX.md#s33)、[S34](SOURCE_INDEX.md#s34)、[S25](SOURCE_INDEX.md#s25) |
| `research/pft_stable_transport_20261230_9712` | 13 | 三份显式整合入口 | 精确事件代数、一个实际确定性 Phase4 事件、耦合 FBSDE 不可辨识性证明均已存在。 | prepared 历史状态不能掩盖实际结果；Brownian/多事件/普遍提升不继承。 | [S39](SOURCE_INDEX.md#s39)、[S43](SOURCE_INDEX.md#s43)、[S35](SOURCE_INDEX.md#s35)、[S45](SOURCE_INDEX.md#s45) |

## 各目录的进度、失败与 fixed-dual 接口条件

### 1. `research/exact_cell_projection_review_20261231`

**入口与身份。** 本目录只有复核源码，没有自有 README/CURRENT；用 review.py 说明作用，并沿已读关联目录的显式链接定位实际报告。 固定目录 tree：`e72aa3607f070c2215146da5ca7a7c86e35084d2`。来源：[S01](SOURCE_INDEX.md#s01)、[S22](SOURCE_INDEX.md#s22)、[S23](SOURCE_INDEX.md#s23)。

**已到达的进度。** 保存记录独立复核器用 Fraction 重算正整数状态到 Q30 的投影、有限 Q24 alpha 查询及相关来源/返回闭包。本次读到关联 ROOT_REVIEW.json 的实际 passed 记录；报告内 review_source_sha256 与本目录源码逐字匹配，因而不是仅由源码中条件性的 passed 分支推定曾运行。历史报告记录 40 次已留存 native 调用、80 引用、55 独立 payload、18 条完整决策；本次没有重放这些算术。

**失败、未知与限制。** 报告明确 new_native_calls=0、new_scientific_samples=0、production_adoption=false、episode_return_established=false。保留给定状态的查询一致性不推出完整有限时域策略执行、真实任务增益或生产采用；源码使用 NumPy 加载 NPZ，不应称全程只有标准库。

**与 FBSDE 的关系及最小接线条件。** 可借鉴原状态不被查询投影改写、同目标与余时、完整返回及身份绑定的接口约束。当前整数/Q24 alpha 查询没有消费连续 fixed-dual 的 H/V/J/风险梯度；需要显式范围、单位、符号、状态与精度适配，不能把该 passed 报告转授给 FBSDE。

**本次阅读范围。** 1 份源码全文进度语义审阅；关联报告计入第 3 行，避免重复计算。无源码 import、模型/native/科学执行。

### 2. `research/hcsn_continuation_20261228`

**入口与身份。** 聚合目录没有统一 CURRENT。editing/CURRENT_CAPABILITY_ZH.md 只规范编辑子线；其余沿各子线 RESULT/README/独审，不按日期猜整个目录的 latest。 固定目录 tree：`5e013d48ed91e025acf4a5713fda5e636a74cfb9`。来源：[S02](SOURCE_INDEX.md#s02)、[S07](SOURCE_INDEX.md#s07)、[S12](SOURCE_INDEX.md#s12)、[S18](SOURCE_INDEX.md#s18)、[S15](SOURCE_INDEX.md#s15)、[S13](SOURCE_INDEX.md#s13)、[S17](SOURCE_INDEX.md#s17)、[S14](SOURCE_INDEX.md#s14)。

**已到达的进度。** 历史报告已完成固定主体 head 的 generation 7→8 单次采用与冷恢复、tiny 真实输出到原 Rust projection/cache/SharedEncoderOwner/CellHead 的接线、三角 renewal 的完整一阶线性工作量扫描及 AMD GPU 有限对照、一个自主无硬 reset 周期的事件/相位灵敏度。编辑 local V1/0.1B V1/local V2 分别为 54/54/56 项；native 桥 45 项、16 行及 30 项保存复核；GPU 扫描 80 项与 112 正式样本。它们均为所读报告的既有结果，不是本次新跑。

**失败、未知与限制。** V2 修读回风险没有重新跑 0.1B；native 桥的新 body 只有 tiny 七事件，0.1B 是保存回放，普通产品路由/owner 采用未由这些报告建立。扫描最长形状优于旧并行版，最短形状反而慢约 7.74%，仍是 BP。周期数值不是区间存在性或多 cell 硬 reset 证明。HAR 文档提供七臂/21 fit 的协议与启动、开发状态，未在本次选择的文字入口中给出最终 TEST 汇总，故不推定完成或胜出。

**与 FBSDE 的关系及最小接线条件。** 当前 direct renewal 三角层、确定性自主振荡、Brownian 首达控制是不同模型。接 fixed-dual 需要保留原 phase/age/count 与绝对终点、同目标成本和执行 profile；改变反馈依赖后不能继续无条件继承旧 scan 的同层系数独立于旧状态假设。原 BP 与非 BP PFT handoff 各有真实合同，不能用研究 marker 冒充采用权限。

**本次阅读范围。** 19 份 md 全文进度语义审阅；4 份纯 txt 日志排除。理论只审条件和进度，不逐证重做。原 inventory 数量绑定旧 a09f6a，不冒称当前 1533030 全仓统计。

### 3. `research/hcsn_rsi_continuation_20261231`

**入口与身份。** 九条子线分别有 README/REVIEW；没有可把所有历史段落覆盖成一个最新状态的单一总入口。新增读取两个显式关联实际复核 JSON。 固定目录 tree：`fa25c62404af02c95b63d6a4b67c47faedd609a4`。来源：[S26](SOURCE_INDEX.md#s26)、[S27](SOURCE_INDEX.md#s27)、[S22](SOURCE_INDEX.md#s22)、[S24](SOURCE_INDEX.md#s24)、[S21](SOURCE_INDEX.md#s21)、[S31](SOURCE_INDEX.md#s31)、[S28](SOURCE_INDEX.md#s28)、[S29](SOURCE_INDEX.md#s29)、[S30](SOURCE_INDEX.md#s30)、[S23](SOURCE_INDEX.md#s23)、[S25](SOURCE_INDEX.md#s25)、[S01](SOURCE_INDEX.md#s01)、[S34](SOURCE_INDEX.md#s34)、[S33](SOURCE_INDEX.md#s33)。

**已到达的进度。** Q30 支持丢失反例推动了有限容量正整数递推、只读 Q30 查询投影和 alpha 查询组合；本次两份实际 passed 复核 JSON 分别确认旧 20-call Q30 查询及 40-call 整数组合的已存记录，且源码身份对应。还报告有限同动作行支配压缩、历史 Cell/journal 的 typed resolver、belief-organ 记录与回滚校验修复。142 次正整数复合、143 次 raw HIA、40 次投影、40 次复合及旧 20 次查询是不同阶段/对象，不能随意求和或把独审当新调用。

**失败、未知与限制。** regime panel、dense64、B24/R128 的预设任务接受门失败均保留，未采用。renewal 只执行第一档 128 pair look 即失败，不能写成三档全跑；R128 的分支收缩/误差界不覆盖全 bank，也不修复 F64 任务退化。完整 episode 还需固定策略树、child_rows、递减 horizon 与实际付费；重复默认 h=2 查询不是两步策略。真实生产主链、任意长期位宽与新任务收益未由这些入口建立。

**与 FBSDE 的关系及最小接线条件。** 离散 Bayesian posterior/停止格与 R19 Brownian active/age/count 不是同一状态。可以共享完整充分状态、余时和费用账本、历史身份重验及查询不回写原则；引入 fixed-dual 不会消除已有表示/任务失败。实际条件风险可随状态超过初始阈值，不能沿途重新拟合 dual 或把新模型反馈投回旧整数 recurrence。

**本次阅读范围。** 9 份 md 与 2 份显式实际报告全文审阅；JSON 只读全部字段/决策，未重放原数组。1 份纯 stderr 日志排除。row_reduction 与原 57 行相关行引用同一历史实验，不计新科学结果。

### 4. `research/ndu_native_independent_20261231`

**入口与身份。** 本目录只有两个历史 qualified binding 快照和一个复核器；没有本目录的结果文件。实际结果沿第 3 行 ndu_exact 的显式报告关联。 固定目录 tree：`473951ac7fe0c9a1dd5093484dd08fdf2b73666d`。来源：[S32](SOURCE_INDEX.md#s32)、[S33](SOURCE_INDEX.md#s33)、[S34](SOURCE_INDEX.md#s34)、[S25](SOURCE_INDEX.md#s25)。

**已到达的进度。** 有限 NDU head/bank 绑定限定行数、Q24 系数、正偏置、实际 Q30 总质量归一化及确定 tie 规则。_02 扩完整 runtime dependency closure；实际 passed 报告的 reviewer SHA 与 _02 binding SHA 均与本次取得源逐字匹配。该报告记录 20 次已有 native 调用、40 返回引用、26 payload、零数值不符、空依赖遗漏。

**失败、未知与限制。** 复核器报告在闭包不全时可只给 numeric_records_passed_with_source_closure_gap，源码条件分支本身不证明成功；本次另读实际报告才确认 _02 对应的旧结果。历史复核程序会导入 NDUHead/BoundNumericBank 并加载 binding，不能误写成完全无候选导入；本次只读，未 import。舍入稳定性只针对同一 Q30 belief 的 head，不是过滤误差、授权、任务质量或生产部署证明。

**与 FBSDE 的关系及最小接线条件。** 可复用有限数值合同、完整 dependency closure 和原 belief 不被查询改变的原则；该绑定没有一般有符号/可能变大的 V/J 或梯度 ABI，也没有消费 fixed-dual。应另定范围与误差，不继承旧 Q24 查询 passed。

**本次阅读范围。** 3 份 Python 全文进度语义审阅；关联 JSON 只在第 3 行计数。相对导入表明快照依赖预期 tools 包布局，不是独立可运行产品入口。

### 5. `research/pft_stable_transport_20261230_9712`

**入口与身份。** 以三份显式 INTEGRATION_REVIEW_20270101 为整合导航，连到原理论/peer/实际结果；保留原 PREPARED 文本历史身份，不以文件日期猜测或改写原状态。 固定目录 tree：`01c52148d41f003dca871b8ff2d6ef8d64d93338`。来源：[S39](SOURCE_INDEX.md#s39)、[S43](SOURCE_INDEX.md#s43)、[S35](SOURCE_INDEX.md#s35)、[S45](SOURCE_INDEX.md#s45)。

**已到达的进度。** 已有三条不同成果：给定确定性事件 jet 的精确 saltation/费用/参数反传核，历史 18 组/174 检查、20 API；真正调用原 Phase4 流的一次确定性单事件桥，历史 7 hybrid/16 ODE/5 exact API/3384 flow，三条固定差分方向通过；非退化真正耦合 FBSDE 的给定系数唯一解与端点/有限网格参数不可辨识性自包含证明及独审。整合报告已把这些旧分支成果按原字节带回 main，不应再写成只有准备文档。

**失败、未知与限制。** 精确代数只精确于所给数值 jet；Phase4 的 guard=0 来自单调坐标表示，不等于精确 ODE/首达时间。样例确定性、单个横截、固定拓扑与金融继续域，不能转授 Brownian 首达、多事件拓扑、全域机器误差、native 或任务收益。三差分方向不是 16 个独立坐标实验。可辨识性反例限定确定性参数场、sigma>0、0<alpha*T<1 与已知系数/滤过；不否定额外先验下的有限维识别或已知被动律的 matched-control 设计。

**与 FBSDE 的关系及最小接线条件。** FBSDE 解析可解不会自动恢复未知权重或带来全面能力提升；已知模型的最优反馈与未知历史参数反演须分开。事件导数可用于相容的确定性局部适配器，随机首达接口继续使用其概率/边界/reset 合同，不能直接套 ODE saltation。与 fixed-dual 的关系是补充明确接口条件和不可辨识性边界，不是取代已有 R19 或再次证明一般多 cell FBSDE 强解。

**本次阅读范围。** 13 份 md 全文进度语义审阅，含理论和 peer 的条件/结论；未逐式重证、未运行 checker/ODE。vendor 与双层 terminal 是证据快照；导航去重，不删除冻结依赖。

## 去重与接受口径

1. 同一实验在 README、独审、RESULT 导航中反复出现，按同一事件引用，不再相加。特别是旧 20-call NDU、40-call 整数组合及 row-reduction 已有线的独审，不算本次新增调用或新候选。
2. 原 PREPARED 文档与后续实际结果各保留身份。PFT 三份 INTEGRATION_REVIEW 明确指出已整合的旧实验证据；不能因原协议仍写未执行而抹去结果，也不能反向修改冻结准备稿。
3. vendor 相同 blob 和双层 terminal 是实验来源闭包，不是重复方法成果。整理权威导航和研究状态，不删除冻结证据依赖。
4. 三个 SHA256 关系已由原字节核对：exact-cell reviewer 对 ROOT_REVIEW；NDU reviewer 和 qualified_binding_02 对 NDU_NATIVE_INDEPENDENT_REVIEW。此操作证明报告引用对应源码；没有验证原 native 执行历史或重放保存数组。
5. 这份补件关闭的是五条入口的进度阅读缺口，不是所有科学/工程 blocker。没有唯一根入口的聚合目录仍如实记录；HAR 最终测试、生产实际采用及未展开的科学原件保持未知或其原报告范围。

## 交付与复核文件

- `DIRECTORY_SUPPLEMENT_5.json`：五行机器可读矩阵，含各目录精确 tree 和来源映射。
- `SOURCE_READ_RECEIPTS.json`、`SOURCE_INDEX.md`：47 份原文的 ref、blob、SHA256、字节、行数和实际语义范围。
- `SELECTION.json`：原 45 份选择与 5 份纯日志排除；`ADDITIONAL_REPORT_SELECTION.json` 记录两份显式关联报告。
- `RELATED_REPORT_SOURCE_BINDINGS.json`：三个报告—源码身份关系。
- `sources/`：全部 47 份固定来源原字节；`SOURCE_MANIFEST.json` 绑定交付文件，`SUMMARY.json` 给精确计数。

环境重启后使用原工具缓存恢复这些来源，并再次核对 Git blob/字节；没有从参数猜测科学数组或把新运行冒充旧原件。本补充是新编写的进度报告。
