# 原60秒执行上限冲突：保留失败与有限运行器修订

## 原尝试的实际状态

原任务 `1a24cb3bb94-e37d-14b29`、Nextest run `f3601c60-2285-4f69-b814-2a9a361ed28f` 的唯一 integration test 在 **60.005 秒 TIMEOUT**，Nextest exit 100，外层 exit 1。原测试状态永久保留为 FAILED，不能改记 PASS。

该尝试此前已实际完成一次新合成拟合，落盘的候选为659字节，SHA-256：
`10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50`。
原文件、真实签名发布回执、六项整数预测、数值后置失败、CURRENT文件缺失及祖先来源撤回等结果均在原作用域保留。实际数值回调数为7。最后的来源过期断言尚未到达，不能用前序通过推断它已执行。

原持久来源窗口为：
- observed_at = 1796583329；
- expires_at = 1796583389；
- 固定时长60秒。

原 Nextest default/local 继承的执行上限为 `30s × 2 = 60s`，而用例要先完成真实初始化、拟合和发布，并等待原来源窗口实际结束。测试循环还要求实际整秒时间严格大于 expires_at。这使整个用例的执行时间超过来源窗口本身。此次停止来自已记录的运行器 watchdog，不能解释为来源授权拒绝、数值误差或模型退化。

## 已冻结的最小修订

仅给这一确切包、integration binary 和测试名增加有限覆盖：

```toml
[[profile.default.overrides]]
filter = 'package(=codex-hepta-agentd) & binary(=cell_head_artifact_publication) & test(=dense_cell_head_publication_one_fit_current_shadow_and_refusals)'
slow-timeout = { period = "30s", terminate-after = 4 }
retries = 0
```

等号是 Nextest 已有的精确名称匹配语法，参见[官方 filterset 文档](https://www.nexte.st/docs/filtersets/reference/)。
原配置其他条目、原60秒来源到期条件、受保护时间源2秒偏差上限、Memory/ModelUpdate租约、拟合参数和数值验收门槛都不变。

修订身份：
- 原18文件完整冻结包：`fe0967228d8c34ea0183e3e2c865a03a1cf12209`；
- 新 Nextest 配置：`940abbf8364d185501cb41773622852d91073dfe`；
- 新协议：`0a5fd3d2ec9f3fdcef9779b32409a414a71db3eb`；
- 两文件修订包：`0d910d22db7126588330c4880c0aa7ea5addc42b`。

第二次实际任务为 `1a24cc0db5d-e37d-14b8a`，新建 `fit_attempt_02` 作用域。它使用新的持久owner、source/grant和OS随机Artifact签名key；原18文件按SHA逐项不变。原失效的私有SharedExperienceUse没有从JSON恢复，没有续发旧grant，也没有改签旧attempt。

## 计数与解释

预算经明确协调调整为总计最多2次合成拟合、0次教师provider调用、0次BP调用。两轮均使用同一组6条公开合成输入、同一标签、5训练/1保留划分和同一目标候选。第二轮是运行器修订复核，不构成新的独立训练数据、用户或质量样本。所有失败、编译、I/O、等待和实际拟合成本都保留。

原源码还存在真实的冷策略读取API `CognitiveStore::read_shared_experience`；它在实际事务中检验policy及有效期后才构造私有Use。CurrentCut目前未公开这一loader。这里仅记录该接口审计，没有增加公开能力构造口或临时私有access测试，也没有以冷读替代原完整用例。

本文件在第二轮尚在执行时写成，只解释原失败及冻结修订。第二轮PASS/FAIL必须以其自己的终态、实际来源拒绝和回执为准。
