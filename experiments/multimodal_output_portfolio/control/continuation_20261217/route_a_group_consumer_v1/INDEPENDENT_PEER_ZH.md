# Route A → Group 实际数值 consumer：独立静态审阅
结论：PASS_STATIC_WITH_ENGINEERING_GATE_PENDING。本范围未发现尚需改动的静态阻断；没有编译、测试或真实consumer执行结果。
作者repo_audit_v2；固定base fb486b6ae05b0fca18f63914ab0960d9a5977bbf/tree38f952f06ba1013f982650f7ca23da8ef94f9914。
绑定完整交付2d663b8a81006c3c1eea978a6b37c8c31071c4a2；旧RouteA whole-Neuron门不覆盖本次新增intelligence consumer。
## 阅读与重建
全文core11034211e18a394e2337e11eb5077ea21f9ba4df（425行23529B）、tests0cc9668284b864bb97a221537b50bbb752dc0147（266行16011B）。
全文lib4f2850a72742ef64545c88d3657556b89ff12e1c（369）、Cargo93d6054644ff9513e2345448e357868ee0cc2b0d（41）、合同1ebae4ec004828314b6438e38c06dfa1683b5e7c（64）。
9件原文均独算UTF8长度/SHA256/Git blob同；正常fb486独取两前像6015026/5dfcc2同、两新路径404。
2唯一替换正反全文同；4文件完整unified patch逐上下文重建全文。源+700/−0，加合同64共764，新增非test核心425。
正常fb486独取Group5557036931785474c250d74253cac1226d8104fe、RouteA e0ce0da2edb7f385d6e94136c7ac3279c68b79c5、feature03fab127ea8daedd4f5b1d332a47c2e78aa5f8b6同针。
本轮重读原Group540、RouteA322、feature414、Cell binding669e224、infer a4dc291全文；F32 binding51–225、Cell decide171–307、CellTypes181–285选段。
其余依赖旧同针全文账，不冒称全仓或全部传递依赖新读。55项独核是纯字节/文本/字段检查，不是测试次数。
## Rust接口与原数据
Group错误/decision/budget/trace和RouteA input/attempt实际具有Clone/Debug/Eq/PartialEq，新增容器trait闭包可见；无新增递归或引用逃逸。
父模块私有query.roles对子test可见；consumer只读public getter/函数，不越过Prepared字段。infer-core为已有workspace本地依赖，正常dependency接线无外部包，tempfile和Neuron测试接口已有。
入口拥有全部slot/bounds/costs，每种返回都把原对象保在report；先验证再算候选，不改原Cell/scalar/native Result、不填unknown成本。
首槽缺observation先MissingObservation；其它原Cell Err可先OriginalCellError。拒绝次序如此，但原返回仍可查询。
完整scope/run/principal/frontier/objective/NDU、observation、clock/deadline、ordered mask、stem/state和recurrent数值逐项比同；role绑定完整definition/scalar head/runtime/request。
原F32 observation133–167绑定profile、word-input/result身份及长度/缺失状态；semantic request含该observation，不是拿新words代入同Q24后自动当原input。
原receipt verifier核request/tuple/output/receipt/no-authority，再核Cell表示/latency/memory/queue/转换后的model_output_digest和完整one-hot mask。身份核不认证远端producer。
query构造本身不能证明早于head；真实fixture明确先冻结query再调用head/control。真实host仍须遵守该顺序。
恢复成功但保留早先native Err仍Hold；完成replay缺scalar也Hold。consumer无重派、head重算、journal写、commit或reservation入口。
## 算术、时间和真实排序
中心与半径先i128加减，乘256后checked i64：两个i64的和差乘256落在i128域，Q32不合域直接拒绝不夹值。
baseline为(U0,U0)，其它为(U0,Li)，cost/risk字段0表示约定root净值已含该项，不表示物理费用为零。
原Group真实算continuation−current−cost−risk；net严格大于0及baseline才继续，值相同时按ID破并列。新candidate因此真正改变排序，而非仅改trace.value。
future preflight实际重算同bound decision；每个合法nonbaseline quote须正且≤remaining及deadline−now；baseline/masked-out quote为0。
past charges求和checked，至少原native latency+queue；这个下限不证明完整费用，scalar elapsed/CPU/RSS/durable I/O不能补零。
同时覆盖同一比较时刻、共同目标/共同候选可行性成立时，max J−J_selected≤max_legal U−L_selected；该差最大2^64−1，checked u64保存。
缺bounds/cost、过期、溢出、原native/Cell未完成均Hold；覆盖真实和费用完整仍为外部事实前提，不由coverage_document非空证明。
## 两个真实journal叶（未运行）
使用FileAnchorWitnessStore、CellOwnerJournal和真实RouteA execute；Query在全部head/control之前建立，不手造私有RouteA结果。
clock10/11/14/15/16使host queue3，加native queue3和latency20，charge26与原infer实现吻合。
bias0,3/4,1/4；radius1/32,1/16,1/16：La=11/16、U0=1/32，gain21/32，gap1/8。交换两个真实bias后选b的断言正确。
阴性对照只改旧Group trace.value不改candidate，选择不变而digest变；可区分真实数值消费与仅摘要记录。
扩大uncertainty返回baseline；缺两声明、过期窗口、超deadline quote、drop/reopen replay缺scalar、native Indeterminate保pending均有实际路径断言。
完整journal bytes前后不变，原control计数不增。测试构造的常数真值/半径及latency+queue口径不是自然critic界或完整物理资源证据。
## 限定结论
原Cell已提交选择与本层下一continuation建议是不同阶段；此consumer不修改旧commit，也不把旧Cell成功变成下一effect许可。
比较now由caller提供，本函数不采时钟、不持有当前owner/frontier lease；窗口/quote是必要域检查，真正执行仍须owner当时admission/reservation。
scalar observation仍瞬态，丢失后unknown；没有新增durable scalar账或producer认证。真实coverage/cost缺失必须为None，不能自报完成。
这里只对有限共同候选给条件gap，不称fixed-decoder以外全局最优、训练收敛、自然语义改善或默认Agentd四模态闭环。
本审无需改候选；ROOT fresh前像应用后须固定新源正常whole intelligence门及两必要叶。0 AST/import/compile/test/fmt/H/tree/ref。
