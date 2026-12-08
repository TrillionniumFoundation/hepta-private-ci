# 事件分层记忆：可更新状态与冷恢复接口

## 已定位的旧接口缺口

旧 SourceKeyMemory 仅按源码投影 key 汇总，观察行没有 finite-event/checker/sampling 身份；全局 source_ids 又拒绝同一程序的后续操作。不同事件的标签及未命中 key 的 prior 可能被混合，而同程序合法的新 suite 反馈无法加入。
旧冷恢复会逐条重放既有 TRAIN60，确有状态保持，但没有 operation 级幂等、证据冲突隔离、撤回或反事实界面。其已封存源码、checkpoint 53d 和原校准映射均未改写。

## 新接口和不变量

| 接口 | 行为 |
| --- | --- |
| observe(receipt, expected_sha256) | expected_sha256 为完整 receipt 的 canonical 内容摘要；保存原始有类型值、expected、异常和 origin 摘要，按 checker 口径派生标签；没有 goal_error 布尔入口 |
| forecast(public, event) | key 和未命中时的 prior 均按完整 v3 event 身份隔离；checker specification SHA 必须匹配原 public specification 的 canonical 摘要 |
| operation 身份 | 使用产生 outcome 前的 attempt 摘要；同程序的不同 operation 可以继续更新；完全相同 receipt 幂等 |
| 冲突 | 同 operation 的不同 receipt 全部保留并全部隔离，不以新覆盖旧；随机 suite 的 0/1 混合仅标 empirical_mixture |
| retract | 追加带原因与证据摘要的撤回；从未撤回、未冲突、可解释的原回执重新计算所有 cell 和 event prior |
| counterfactual | 返回显式假设分数，additional_observed_credit=0，原日志和状态不变 |
| save/load/restore | 完整递归源码、runtime 身份和追加日志封存；按一次读取的完整字节验 SHA，再冷重放派生全部状态；返回的 snapshot 是深拷贝 |

分数只是 (errors+1)/(count+2) 的普通平滑统计量，不是独立或校准的风险保证。内容摘要与 typed-value 校验也不认证实际 checker、sampler、expected 值来源或 owner；origin_authority 始终 UNANCHORED，qualified_risk=null，NO_ADOPTION。
返回值以显式 builtin 类型标签跨 JSON 保存，避免 bool/int、tuple/list 被普通 JSON 或宽松 equality 混同；不可表示的值不能产生观察信用。
旧 53d 只保留独立 legacy_namespace 指针，event_status=UNBOUND、copied_labels=0、calibration_reused=false。这里验证的是新状态隔离和保存机制，并未证明新模型的旧任务能力保持。

## 本阶段真实验证及边界

8 项测试通过，耗时 1.075 秒。它们只读已封存公开 saturated_mutant 的真实返回值，原 03-RESULT 文件 SHA 为 368d4df07c51c44040131d30dcab751b52b2a6594a2b5dc19f3ac052f1450e71。
测试中的 operation/event 关联是明确的机械状态 fixture；没有把原手工网格追认成真实 v3 随机 suite。额外候选执行、模型前向、神经训练/校准拟合、独立科学标签均为 0；存在 fixture observe/retract 的实际状态更新与重放。
其中 1 个真实独立冷进程恢复了含撤回的状态，并给出相同 count=1、errors=0、score=1/3；冷进程墙钟为 255238856 ns。完整输出及退出码保存在 COLD_PROCESS_RECEIPT.json。
测试最初使用临时 checkpoint；本目录随后按相同 fixture 日志重新生成字节，并确认完整 SHA 与原冷进程使用的 checkpoint 完全相同：050f4a148ab4dee060ff6dc4de88381260d0fa7a4370428b29db5cbb0a4559ce。该保存没有再启动冷进程或候选程序。
CHECKPOINT.json 和 REQUEST.json 可供只读审阅；保存的 canonical snapshot SHA 为 a241bcebcfa4d763d5d52129849799cbf6f977c7f3e2594436315fce03de06b1。

下一阶段须先冻结真实公开 DEV suite、采样/checker 源码和预算，再执行少量新程序验证 receipt→更新→checkpoint→独立冷恢复→下一查询的完整闭环。保留原 53d 与 pending cohorts；本阶段不是 Hepta 相对 ordinary 控制的收益证明。
