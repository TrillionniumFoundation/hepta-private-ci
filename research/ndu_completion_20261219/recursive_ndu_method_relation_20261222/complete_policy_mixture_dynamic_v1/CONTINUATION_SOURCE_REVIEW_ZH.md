# Finite continuation 输入：限定独立源码审阅

结论：对最终索引 ef8da55669a2a73621f02639f37a0043dd109383 的指定范围，未发现新的确定实现或有限递推阻断。13对象111515 B全文首末同；lib.rs 2 hunks +6/−0 正反逐字重构。没有编译、AST/import、模型、测试、H、宿主或ref操作。

## 已读范围

新增 generation_continuation_input.rs 189行、八测试250行、最终 CONTINUATION_SELECTION_ZH.md、TEST_PLAN、作者 READ_IDENTITIES；原 completion/control/execution/execution_evidence 四核；lib.rs 完整父/子及patch、总索引。完整逐件pins见同包SOURCE_BINDINGS.json。

本次没有重审全部Native、Cell、FinalUse、numerical producer或Cargo闭包。八例仍未执行；此前原40/10或任何source资格不能代替它们。Native真实caller未接、完整未来值模型与状态充分性未认证的边界保持。

## 入口与原owner接合

六个非零scope digest、scope一致、utility、task/initial observation先核。全状态terminal槽和每状态charge数与原完整结构一致，非法Emit的None不能变Some；值范围/非有限检查先于写入。上界256状态、2048 charge均不溢出u16。

唯一改变是本地owned结构内emission.utility与refinement.utility_charge；成本、概率、支持、动作顺序、horizon、预算和utility不改。随后只委托一次原Session::new，原完整模型/初始可行性检查保留。receipt取该session实际finite-model digest和初始snapshot，不伪造权重身份、completion或dispatch。

原私有solution仍由plan/begin一致消费；begin只扣一次modeled units，pending拒绝下一计划，observe必须匹配原支持/版本/validator。新API没有中途换表方法。Digest非零且相等不证明外部来源真实性，最终文稿已明确保留这些前提。

## 数学与八例预期

固定完整状态、正有限η、确定阶段扣费c时，M_emit=exp(−ηg)、M_refine=exp(ηc)ΣpM_next并取合法动作最小，符号与原风险聚合一致。有限horizon严格递减、所有正后继可终止和策略可拼接是归纳前提；随机动作moment的凸组合不低于最小值。它不自动处理跨路径平均预算或额外root hard门。

概率容差1e−12与按原总质量归一化保留；这是表语义，不是统计或F64误差证书。理想实数最优性不升级原binary64 exp/log为认证最优。V1新Emit抽样需完整终端law/同η CE；V2封存已观察候选需绑定实际内容；失败不能成功条件化后抹掉。

手核确定例旧Refine=−1/8、Emit=1/4，新完整g=7/8后Refine=3/4，原begin扣2/余1。等概率终端−1/2、1的均值1/4高于Emit1/8，而η5 CE<0；两个固定profile应不同选取。

八方法中的新API调用26=5返回+21指定拒；另1个旧基线session，原solver尝试8（其中1转移检查拒、1解完但初始不可行），返回原session6。按原loops逐项手算合108 table cells，均为源码预期，非运行计数。

## 保留事项

真实八例/编译尚待；完整g/c/law producer、encoder信息态、物理MAC/decoder、全部hard可行集和一般recursive NDU全解均未由这段入口关闭。本文没有要求修改冻结源，也没有将源码无阻断记为实际通过。
