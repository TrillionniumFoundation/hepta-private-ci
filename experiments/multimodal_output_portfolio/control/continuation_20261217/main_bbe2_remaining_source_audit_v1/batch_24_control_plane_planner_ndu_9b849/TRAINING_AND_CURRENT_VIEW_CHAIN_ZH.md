# Batch24：从输入与权重证据到 NDU 和运行时的实际消费边界

## 本批真正执行数值运算的源码入口

`planner_ndu.rs` 86–141 行把冻结 prepared plan、profile/policy、objective/generation 和必需 owner contributions 做精确绑定；142–148 行确实调用 `codex_hepta_ndu::evaluate_candidates_with_policy`，149–200 行投影 disposition 并 finalize。它不是仅制造一个名为 NDU 的摘要；但它处理的是显式给定的有限候选与贡献集合，不会自动求解研究中的全模态 forward trajectory、递归随机效用、共享参数训练或全局 HJB。

`planner_weight.rs::plan_weight_comparison` 140 行开始组合一对 baseline/候选。它要求冻结基模型/容器/候选身份、绝对质量区间、完整 owner 成本观测与单位定义；对绝对质量先正规化/裁剪再比较，把成本作为另行观察的项，以保守端点送入实际 NDU 评价。380–383 行是真调用；结果对象显式不声称 all-state net noninferiority 或 global weight-space optimum。这些限制应保留在后续研究接入的产品语义中。

## 逐环节映射

| 环节 | 固定源码中的实际行为 | 尚不能推出的结论 |
|---|---|---|
| 原文字/声音/图片/视频 | 本批没有这些输入的数值 encoder adapter | 有 organ graph 不等于已经执行多模态编码 |
| 已观察 context | authenticated_context.rs 49–137 绑定完整记录集与读取来源；planner_context.rs 62–224 用至多 4 条/24KiB 的已完成记录生成 read/abstain 贡献 | record count 是局部效用代理，不是训练得到的未来全局价值 |
| 科学质量证据 | wsp_evidence.rs 173–216 从选定宿主 source 读完整已资格化记录；272–318 做人口、pins、区间与会计的一致性检查 | 布尔 all_state_gross_noninferiority 及 digest 不执行科学证明 |
| 效用口径 | wsp_context.rs 226–367 解析完整注册内容，检查 metric/law/aggregation/unit/normalization/cost placement | 不允许因“正 delta”就换算任意产品效用；不凭空填入 price |
| 成本 | wsp_pricing.rs 107–333 要求 inference、dispatch、一次成本摊销三类，明确 baseline/candidate 原量与 accounting ID | declared edit cost=0 不是实际成本为零；scenario 不是 calibration |
| NDU 选择 | planner_ndu 的真实有限候选调用；WSP 两候选在保守区间端点评价 | 不等于研究 profile 的递归 NDU 已和产品实现数学等价，更不等于全模型全局最优 |
| 数值权重更新 | 本批没有 optimizer、adjoint、梯度应用或 tensor payload 写入 | 一个计划、选择摘要或 candidate artifact digest 不构成权重更新 |
| planner checkpoint | planner_checkpoint.rs 保存 store_id/sequence/head/retired；planner_store 约束持久历史与当前 checkpoint | 不保存模型数值权重，不能替代模型 cold loader |
| runtime module | module_runtime.rs 管代际、候选、writer reservation、host 提供的 handoff 证据 | snapshot().active 仅分派视图，不含全部 generation fences，不是恢复 checkpoint |
| organ host | organ_runtime.rs 738–813 把已给定 bytes 路由一跳给已编译 handler | 该 trait 明确禁止 model invocation/I/O/spawn；不能借这个接口偷接模型执行 |
| state migration | organ_runtime.rs 513–696 调用实际 owner 的 snapshot/migrate/rollback | snapshot 是有界 bytes，无数字模型 schema；测试的 state-v1 与 17-byte tuple 不是模型 weights |

## WSP fixture 与部署 source 的区别

`wsp_test_support.rs` 第 1 行明确 synthetic；55–70 行 source 的 qualified_profile 只是一个布尔值。73–119 行手填 +0.25、两 world、四 state、全部非劣标志与 fixture identities。122–135 行 context/cost source 直接 clone 测试结构。175–387 行的价格和资源量也由固定常数给出。测试确实组合正常 admission/normalize/NDU API，但没有测量真实生成成本、验证真实研究产物或激活数值模型。

本次有限 rg 只在已落盘审计源中查找消费者，在该语料里上述三类 source 实现只命中这些测试适配器。还没有资格将“未在该语料中命中”升级成全仓不存在生产适配器。

## 与上一批数值链的关系

已验收 Batch23 报告 Git `81b4ba551cad1cb33fe8f43f2ca5cd22e59e92de` 区分了真实 tabular fitting/pinned cold loader 与 echo encoder、手填 policy probabilities、Decision-only learning stage。本批没有改写那些事实；它补出了注册效用/成本与 finite candidate NDU 的真实可用接口，同时明确了该接口不做权重加载或训练。

下一步产品集成应选定一个真实模型类，沿原输入→实际 encoder→数值 head/transition→预声明 profile 的 NDU/cost→合格更新→数值 payload→新进程 loader 建立一条小闭环。把模型调用放进具备相应 compute 合同的现有或新 owner，而不是违反 TrustedReadOnlyOrganV1 的禁止模型调用约束。每一阶段应记录实际输入/权重/输出和调用次数，cold restore 不能重新 fit，也不能用事件 checkpoint 替代 tensor payload。

## 当前 owner 与恢复

`ControlRuntimeOwnerV1` 365–392 行使用旧 DurablePlannerJournalV1。它用标准签名库认证 owner summary、从 owner-controlled clock 取得时间，在最终 grant projection 前再读时钟；只保存 grant request 不代表 authority 已批准或 dispatch 已发生。

`execution_attempt.rs` 336–438 行明确授权/分派后的超时或撤销为 Indeterminate，禁止盲目新任务重试；只有实际 dispatch 的独立终态观察才能结清。该语义与已有研究任务 UNKNOWN 状态应一致保留。

更强的 PlannerStoreV1 与 ScopeLaneFileWalV1 各有新的锁和恢复合同，不能因为它们存在就声称 ControlRuntimeOwner 已切换过去。旧 journal→publication 的跨日志冷恢复缺口、具体部署 source、真实数值更新与 loader 仍要分别闭合。本批是源码审计，不新增任何科学实验成功结论。
