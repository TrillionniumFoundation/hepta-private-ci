# Survival-cohort 原件与逐项断言独立审阅

## 结论和审阅范围

接受本次固定数学参考的保留原件与源码合同接合；未发现使这一次已报告结果不可信的确定缺陷。本审阅没有调用 COHORT_REFERENCE、FULL_HISTORY_ORACLE、COHORT_CHECKS 或 ENTRY_BODY 的任何函数，没有重新计算 flow、没有产生新样本或新增参考案例。执行的只有随本报告保存的 retained-byte 检查器：它读取现成 JSON、核字节和哈希、比对原字段、重建断言清单及结构计数；涉及分数时仅比较已有分数的相等或大小，不求新的 NDU 值。

源包：8ad3a27a3ad61cc05d9273ba74bd1a3dbffa8fdd，148332 B，SHA256 9420057df369469e9597c619d6bc15de6484facf7229fe447226f56fad200551。

Root 单次 actual 包：a45abad42f59d9414841f699c50fcec89d2f403e，148792 B，SHA256 94b24c5606d5948444c0767b2c76bcf922139990ad832ac66e4fc050a7bb341b。

其中 ACTUAL_RAW.json：124483 B，SHA256 d5b789be0e791e5cda59ad6420726735f6528b1bf42c62da6956ca17354f635e。原 complete=true、first_error=null、585 PASS/0 fail、source_entry_calls=1 均完整保留。这个 entry=1 属于 Root 原执行；本同行对原入口的调用为0。

## 1. 原件和冻结身份

完整两包逐字节核同。源33成员和实际4成员共37个原文 pin 全部一致；源 manifest 的32个非自身成员、18个 execution_members、11个输入及固定 FIXTURES/REQUEST/SOURCE_FREEZE 形成完整连接。实际 SOURCE_REF、EXECUTION_RECEIPT 与外层 source 身份相同，receipt 中的原结果 bytes/SHA 正好对应原 ACTUAL_RAW。

独立 retained 检查得到89项元数据/结构检查通过，以及585个原断言按原顺序逐一接合，无遗漏、无重名、无把后来的结论补成原记录。完整逐项表随报告保存。

这里没有把 JSON 反序列化对象的 Object.isFrozen 当成原运行时事实。8个 summary_immutable 项是“原源码中实际 Object.freeze 与主动修改测试 + 原返回观察”的静态接合；对象身份不能跨 JSON 保存。其余现成字段的相等、质量分组、声明菜单与所选首个最大值直接从保留数据比较。

## 2. 条件联合律和公开信息

已全文阅读五个计算模块、11输入、固定计划和本次 CONTRACT_AND_PROOF。构造器先核规范 UTF-8 字节/pin，再将 source、evidence、state/action/value 保存于闭包。evidence 全源去重；后续 age 中出现同一 evidence 只是原样本引用，不记为新观测。

等待中的信息严格限于原初始公共 history 和每 tick 的 StillPending/Done。Done 的分组键包含 history、completion tick、mark、累计费用、next state、source 和系数；不包含 hidden terminal value 或 evidence ID。原 hidden_atoms 两个样本确实处于同一完整公共组，take/flip 由同一组共同选择，而非按隐藏样本各选动作。原序平局选择 take 与 retained rows 一致。

终端净值严格是 multiplier×terminal+offset−initial_cost−cost；费用没有在 flow 外重复扣除。cost_joint_a/b 的区别保留完整 joint law 和一个明确的公开 post 段；本例不能被扩述成“只要 gross/cost 相关性不同，就必然使直接终止的 mean-before-flow 不同”。

## 3. 两种历史构造及所有585断言

CORE 从原 atom 按 age 过滤 cohort；oracle 独立插入完整 StillPending/Done 前缀树。它们共享同一有界有理原语，故是独立事件构造/运输表达式，而非独立算术实现。本审阅没有重新运行任一构造器。

对9个正质量根，逐 age 验证原 evidence、mass、done/survival 分割、唯一公共 pending 节点与两份保留条件值相同；对每个 Done 组核 evidence、mass、完整声明动作菜单、共同选中动作和全量动作结果。全部原 root 值与冻结手算值连接：

| 查询 | 保留根值 |
|---|---:|
| duration_correlated / public-A | −488/165 |
| duration_product_counterfactual / public-A | −104/33 |
| cost_joint_a / public-A | −176/57 |
| cost_joint_b / public-A | −16/5 |
| hidden_atoms / public-A | −16/5 |
| zero_hazard / public-A | −128/35 |
| different_histories / public-A | −488/165 |
| different_histories / public-B | −296/93 |
| prefix_cost / public-A | −8/3 |

第10个 query 的 absent-history 保持 conditional_value=null、mass=0、unnormalized contribution=0，不建条件节点或除以0。正质量查询内的零 suffix 同样不生成虚构条件值。

固定代数段的每个原 actual/expected 分数与源码中预声明常数相同；比较方向从保留分数直接核对。这里没有把该接合描述为独立重算这些 flow。插件 N=1/N=2 只是冻结二项抽样期望的有限代数示例，未调用 RNG、未引入自然观测，也不证明模型训练增益。

## 4. 计数、工作帽和失败前缀

仅从保留节点/组/动作结构独立计得：

| 项目 | 从原件重建 |
|---|---:|
| compile attempts / compiled laws | 11 / 8 |
| solve attempts / returns | 10 / 10 |
| positive / unreachable histories | 9 / 1 |
| expected source rejections | 3 |
| CORE flow（reachable pending + 非零 post 的每个动作） | 26 |
| oracle transport（pending + 各动作逐 post tick） | 27 |
| oracle created nodes | 36 |
| positive conditional divisions | 37 |

26与27相差1，来自 zero_hazard 的原 post_ticks=2：CORE 用 E² 一次运输，oracle 保留两次 tick 运输。这不是少做一次实际服务的声明。

实际工作快照的1675次规范分数构造、504比较、3016 GCD步、4996结构单位、最大12位约分数/21位中间数均处于原固定帽内。工作快照是原执行的观测值；本审阅没有通过重跑算术来复现它们。Root wall 86ms/内部 clock 76ms 仅作该数学入口的执行记录，不能作为物理服务或性能校准。

三拒绝分别保留 right_censored_tail（已验证1 atom）、unknown_completion（0 atom）、duplicate_evidence（1 atom）；均未返回可调用 law、views为空，错误种类/原前缀与冻结计划一致。未知/截尾没有补零，不表示物理服务已终止或已退款。

## 5. 证明适用边界

反向归纳成立依赖：完成时刻属于声明的有限 tick、等待中没有其他信号或可选动作、固定系数和 terminal-cost profile、Done key 保留全部影响条件律/菜单的公开信息。此时同源 cohort 给真实条件权重，Done/StillPending 是完整分割，条件均值在 flow 内，完成组共享动作。

这份证明不覆盖任意连续完成时间的生存信息、未知尾部、从实际数据识别 joint law、自然四模态 decoder、生产 owner pending 更新权限或真实统一预算。固定 E=2 只是声明的数学 profile，不是 canonical P=(0,0) 一 tick 的 exp(1/16)。

本报告只接受原数学原件及源码接合；原 native6→FIX→FMT→CAPTURE 和47文件最终父绑定仍独立。本同行0 H、0 Rust、0模型、0训练、0原参考入口。
