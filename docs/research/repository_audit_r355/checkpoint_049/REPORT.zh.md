# 固定85f审计 checkpoint049

新增hepta-authbus八个完整源码：lib/authority/schema/quota/settlement/signed/sqlite/trust，共999行。当前446新全文＋385精确继承＝831/29670；hepta/src 583/917，余334。

本包补齐真正AuthBus crate的基础接线：它确实调用既有Ed25519库完成已登记issuer的标准验签，且有持久policy/quota/recovery owner接口，不能混同B3仅结构验证的local sentinel。这里仅审标准库调用与应用身份/时钟/状态合同，没有密码学弱点研究或任何执行。

所有成功policy、verification及settlement receipt仍DENY_ALL；验签、Allow、配额预留、外部效果与最终消费的权力边界保持分离。随后继续读其真实存储/host，不能在仅这八件基础代码上提前宣称完整持久恢复闭合。

完整原字、fixed85f GET、notes、精确累计/剩余ledger、V4及前像均封存。0H/模型/编译/测试/普通ref。
