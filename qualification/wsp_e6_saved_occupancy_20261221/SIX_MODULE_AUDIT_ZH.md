# 六模块审计的代码边界

实际Pocket4、HCSN和Q147/Joint196是不同对象；六个tensor不能按名字当成六个研究模块。

| 模块 | 已核实依据 | 当前结论与未证范围 |
|---|---|---|
| 状态表示 | HCSN两真实checkpoint各166参数，76个body/初始状态在七臂实验中冻结；12个非零head候选全部退化。既有joint196编译器按完整hidden/mask组取共同安全动作交集。 | 精确读出解不等于表示改善。227回退目标是自由状态表下界，尚未验证同观测组一致性或共享Q147参数可实现性。 |
| First-Passage / Reset | Laya输入窗口超过30秒断点重置连续后缀，点间至少10秒、最多24点、至少6点；该规则不等同外部Neuron First-Passage。新e6固定图tick严格加1，REPAIR沿原边。 | 354精确图证书只适用于该固定有限图。IID26:117的SUBMIT_1→REPAIR真实优势-0.03625，是动作价值错误；未定位一般Reset算子代码错误。 |
| Call / Put双通道 | Pocket4六个adapter tensor是三组低秩A/B，分属PRICE和ACT；ACT为ACT/ESCALATE。Q147的SUBMIT_0/1是二元终止决策。 | 不能直接映射成金融Call/Put或BUY/SELL。227坏切换中85个是终止→继续，显示terminal通道不变也会因continuation排序而损害决策。 |
| Belief | e6固定R3非Q通道；原Q147编译证明将固定Belief、terminal界和Q参数变量明确分开。 | 本轮未新增Belief拟合，未重建候选自身law。B49训练对照属于另一协议，不能混入本次Q-only增益。 |
| Continuation Q | 三头Q147；979改动作；两law各225负优势、union227；11个负根/law各由一个到达错误切换完整解释。 | 已导出95非严格/132严格分差条件。还没有共享F32参数求解，不把F32后分数阈值称为权重证书。 |
| NDU价值控制 | 既有安全action compiler与路径保护；本轮精确验证Delta(root)=sum d*A。Pocket4 predictive utility是负raw Brier事件及时间折扣。 | 平均增益掩盖IID负根；OOD根不降仍每law128负状态。逐点双law门是充分条件，不是最大NDU或实际交易利润证明。 |

## 精确来源

- 提交 `7a7083b305e4a3d5cf2d31b98e7e90b82a065752`：`research/wsp_causal_scope_hcsn_20261220/README.md`、`OBJECTIVE_ANALYSIS.md`、`pocket4/IDENTITY_GROUNDING_REVIEW.md`。前向连边和输入窗口均在该审计中按实际源码绑定。当前live状态须使用本轮Pocket4代理的新快照，不以历史日志充当新训练。
- 提交 `a185b38e6c9b59c9c451638eaa6b07588addcb6b`：`qualification/wsp_reference_advantage_q147_20261220_4e1f_r1/01_reference_advantage/PROOF_AND_SCOPE_ZH.md` 和 `03_q147_construction/PROOF_AND_SCOPE_ZH.md`。
- 本目录：[source/exact_saved_rows.py](source/exact_saved_rows.py)给出固定原图语义；[source/attribution_core.py](source/attribution_core.py)给出全占用及残差核对；[source/occupancy_worker.py](source/occupancy_worker.py)绑定全部177原件；[SAFE_REPAIR_PROOF_ZH.md](SAFE_REPAIR_PROOF_ZH.md)区分可达性、最小二选一回退及参数可实现性。
- 原 value core SHA256为 `b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314`。本次只绑定它的原语义，不新增调用价值求解器。
