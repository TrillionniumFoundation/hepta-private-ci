# D2 原 journal：历史 outcome 与当前 Completed 资格分离

## 精确问题

数值 fitter 进入以后，source Current 或同一 ModelUpdate lease 可能在耗时计算、结果 codec、文件写入、fsync、独立 witness 更新或者用户回调期间失效。不能因为已产生 candidate bytes 就返回 Completed 权限；也不能把真实已发生的 fit / 成本擦成“没训练”。任何有限的最后检查都不能保证返回后未来不撤销，所以本合同明确线性化区间和历史事实，不承诺永久有效。

## 保留的原机制

新 profile 复用原私有 frame_store::Store 的独占文件、原 independent witness、先 admitted intent 后数值执行、最多两帧、完整恢复校验与原 fsync。旧 profile、旧 Completed 类型和所有原门禁保持原样。新状态明确命名：

- Empty：尚未入场。
- AdmittedUnknown：原 intent 已 durable，但未有完整 outcome；冷恢复绝不重 fit。缺失成本度量是未知，不能记成零。
- OutcomeRecorded：第二帧已经记录原实际 attempt、数值收据、候选或 NoUpdate/错误、完整来源绑定、入场 token observation 以及 durable 写入前的独立权限观察。这是历史数据状态，不叫 Completed，不提供 permit。

## 三类不同类型

1. CellHeadDualTrainingUseV1 / PreviewV1 / PermitV1：新域的完整数据与原 owner 对象，Preview/Permit 不可 Deserialize；只有 journal 从真实 private learner 构造。
2. CellHeadDualTrainingCurrentGuardV1：Host owner 实现的同步借用边界，必须从原实际 Memory/Current/registry 回读每个 source 和同一 ModelUpdate。返回完整的每源 Result 和 model Result，全部独立执行；不能用一个聚合 bool 或已有摘要当检查。
3. CellHeadDualCompletedEntryV1：只在真实 guard 有效、原 journal/witness healthy、原入场 readback 一致且所有必要后验成功时，在同步 consume 回调内临时构造的借用对象。不可 Clone/Deserialize；不能从 OutcomeRecorded/JSON/新 lease 重造。它只表明该 strict update 完成物在此检查区间可被检查，不是 publication/ParentUse/Evaluation/adoption 权限。

Current 检查必须比较完整原 Readback，包括 owner、authorization ID、revision、frontier、authorization digest、complete-use digest。后来新签一个 lease 不能追认原已失效 attempt。原 grant 到期/撤销/修订是独立否决，不能为空值或旧 grant fallback。

## 实际执行顺序

1. admission 在完整真实源读回和新 ModelUpdate 原 owner 读回后，先写入原 intent 和 witness。此时没有 fit。
2. permit 消费时再次观察所有原 source 与 ModelUpdate，分别与 admission 比较。不能恢复/克隆 permit；任一拒绝则不进入 fitter。若能安全保留第二帧，记录未进入数值的拒绝事实。
3. 原 registry with_verified_use 接受一个新 opaque token；用该 token 自身的 lease snapshot 形成 ModelUpdate 入场观察。该闭包内检查实际 source Current 后，调用 D1 learner 一次。
4. 不管 D1 得到 candidate、NoUpdate 还是错误，立即保存原 attempt 和实际 elapsed / fitter observation。这里还没有 qualified Completed。
5. 在第二帧写入前再次回读所有 source 与同一 ModelUpdate，全部观察结果独立保留。任一失效，写入的只能是拒绝资格的历史 outcome；不得调用 Completed consumer。
6. 使用原 store 持久化第二帧，包含 write、sync_all 和 independent witness CAS；不删改耐久性。persist 不确定或 journal unhealthy 时，只返回未获资格的 attempt/cost 和具体错误，不消费 Completed。
7. 第二帧/witness 完成后再次独立回读全部 source + 同一 ModelUpdate。只有这次及之前所有必要观察一致、原 numerical outcome 完整、journal healthy，才进入临时 Completed consumer。
8. consumer 后仍执行全部独立 source/model 后验。若失效，保留已经进入的 consumer 返回值和原成本，但整体结果明确未通过当前完成资格；不得把 callback value 单独包装成授权成功。

每个 postcheck 的错误保留为 SourceUseDenied / ModelUpdateDenied / AuthorizationUnavailable 等原类别，不以 first-error 提前跳过其他原 owner。

## 两帧限制与冷读的含义

写后检查发生在第二帧之后，不能伪称其已被写在更早的同一帧内，也不新增第三帧或修改原 Store 上限。OutcomeRecorded 永远仅是历史事实；运行返回的后验含实际写后观察。若写后 owner 不可用，则当前资格未知/拒绝；若原 grant 被撤销/到期，日后新 grant 也不能把它改成原权利仍有效。

冷读可以验证历史 outcome，但不产生 permit 或自动 Completed。需要消费完成物时，必须从同一原 journal/witness 重新进入实际 owner，复核已记录的入场及写前观察，再以完整原 source / 同一 ModelUpdate 当前检查包住同步读取和后验。原 registry 的不可回滚 epoch/revision 与完整 lease digest 使“恢复旧有效权利”不能靠换新 lease 达成。

若真实停机发生在 fit 已执行但第二帧尚未完整 durable，AdmittedUnknown 保留“可能发生数值”的事实，不重 fit，精确已耗时仍可能不可恢复；必须报告未知/保留原预算责任，不能补造测量或以0成本结算。这是故障边界，D2 不声称解决无法观测的断电瞬间成本。

## D2 / D3 / D4 资格边界

D2 可先用可控 owner trait 测试状态机、两帧存储、错用途/完整 request、重复/冷恢复和各边界拒绝；这只是协议单元测试。D3 production adapter 必须调用真实 Memory entry 和原 AuthorityLeaseVerifier，不接外部布尔。D4 再以实际原 registry、Current、journal、witness 执行撤销/到期/换行/换 owner。允许测试专用 wrapper 在检查次数处调用真实原 registry 的 revoke，然后委托实际 guard 检查；它不能伪造通过观察或直接改生产 verifier。

这次高维父模型先使用 authored baseline 与实际原 owner；不把旧固定14/2 gen4谱系假扮成1024维继承链。完成物仍 DENY_ALL；新的高维发布/继承、独立 Evaluation 与真实 Qwen教师质量各自保持未闭合。
