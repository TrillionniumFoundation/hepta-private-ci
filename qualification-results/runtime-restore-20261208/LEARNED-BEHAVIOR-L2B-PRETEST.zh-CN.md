# L2b：独立真实 Decision ModelUse，PRETEST

新 `research_readout_decision_use.rs` 只能从实际 cold、L2a 原 plan/真实feature返回、同一 namespace/Memory consumer、opaque issued source session 形成 binding。scope绑定完整预冻plan、完整source-session原件的逐长度编码、原签名、完整manifest/native Dataset/basis、完整features/public request及源码。新 operation/destination 与原 shadow/ranking 完全不同；原真实Registry create-only发行并保存 actual put/dispatch witness/完整completion，任何后置失败保留原返回且不重新issue。

大 source readback/归档在短 ModelUse window之前；新lease仍最多60s并受原namespace/source签名截止限制。新增封闭 `NumericalUse::Decision`，actual Registry consumer释放锁后做实际source复验，再在它的最后protected time重验ModelUse绝对窗口。算后撤回保留原scalar，postcheck另拒；不宣称整个计算不可撤销。当前此phase尚未构造Generator Decision或FinalUse，报告仍NO_ADOPTION。

三项待执行实际Registry/scalar测试覆盖旧ranking绑定不匹配、source刷新真实等待跨ModelUse expiry时0scalar、撤销后原标量保留及旧rev1/实际rev2分别拒绝。它们不构造产品Dataset，也不运行模型。尚未接新scoring orchestrator/真实效果/普通CLI；本阶段只源码与diff检查，0实际feature调用、0随机、0程序、0训练，待父线独立新epoch测试。
