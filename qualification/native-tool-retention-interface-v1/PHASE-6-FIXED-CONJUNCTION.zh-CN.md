# 三个真实许可的同一派发门：PRETEST

短 U 不继承原七操作或 retention permission 的使用权限。本阶段只提供同一个 Registry 内三个不同 opaque token 的明确 AND：原 Memory owner、显式 retention permission、新短 Use。并未签发 U，也未授权 ModelUpdate/ACT。

单、双、三派发共享同一个私有固定数组核：同 Arc、逐一完整 binding/lease/revision/epoch、不同 lease ID、原撤回集合、同一次锁后 protected clock；锁保持到有界本地 callback 返回。公开调用面仍为单/双/三明确形状，不接受 bool、公开 lease 或 witness 充当 token。callback 的 T 与所有原 witness 一起返回，即使 T 是 Err。

原单 token wire 与单派发返回形状不改；binding hash 现在在最终时钟读取前完成。`with_verified_use` 原先释放 Registry mutex 后执行普通消费的语义完全不改。不得在受锁 callback 内重入同 Registry、await、运行 worker 或等待远端终态；未来源/ModelUse组合应复用内部核与明确 typed profile，不能套嵌同锁。

新增三项测试源码覆盖完整三见证和仅第三许可撤回、第三许可来自其他 Registry/重复身份、真实等待 owner 锁后第三短窗口已到期。原 single/pair 回归保留。0 编译/测试/任务，PRETEST。
