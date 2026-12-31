# 消费者比较与原子采用边界：SOURCE_ONLY V1

本文件描述未来调用者必须满足的条件，不新增ordinary consumer、不执行采用，也不把现有研究资格器说成具备事务接口。

## 当前源码能够完成的部分

propose_nested_rebind_source_only_v1 是纯值函数。它从两个完整 DeclaredMIB1SnapshotV1 检查同一state bytes、history声明和generation，并产生replacement。该函数返回不改变任何消费者状态；不拥有锁、事务、存储或跨进程authority。

因此“调用时current=expected”只是前置比较，不能防止返回后current变化。返回类中的source-only/未认证标志也不是可由外部布尔值覆盖的权限。Python dataclass不是不可伪造能力对象。

## 后续真正调用者的最小线性化协议

以下为设计步骤，不是已存在的产品代码：

1. 由实际消费者读取自己保管的当前snapshot，不能用外部请求提供的current替代。
2. 在覆盖该stream状态变更的锁或事务中重新读取current。
3. 将current与请求的完整expected snapshot逐字比较。需要比较32B、sidecar generation、stream、初态实例、模型与条件化字段，以及完整prefix；仅比较cursor或32B不够。
4. 在该串行化范围内，以实际current、请求expected、新盒和经过外部独立审查的依据重新调用纯值提案函数。不能接受客户端自行构造的replacement或“verified=true”字段。
5. 按实际存储后端的原子机制，一同写入replacement的MIB1、同history绑定、新generation以及采用记录。完成提交后才返回已采用结果。
6. 若提交结果未知，保留未知并重新读取同一事务／记录身份。不能猜成功、猜失败或自动以旧generation重复采用。

本源码没有实现上述锁或提交。真实backend须单独证明其原子与持久行为；普通赋值、裸文件写、仅写32B或一个字符串receipt不能替代该证明。

## 必须分开的交错

- **与新观察并发。** 提案基于generation g。另一个更新消费Y并提交g+1后，该提案在提交前必须因expected不匹配被拒绝；不能只在提案计算前比较。
- **同盒无数值变更。** 即使32B完全相同，每次真正采用也增加generation，因此相同旧提案不能重复提交。这一语义仍取决于实际消费者维持generation。
- **重置初态。** 相同uniform32B和空prefix可能来自另一个初始化实例。initial_instance_ref必须由实际消费者稳定分配，不能由请求者任选来掩盖重置。
- **崩溃后恢复。** 必须恢复一个一致的state/history/generation/采用记录。仅有MIB1.loads成功，不能重建来源或全参数包含前提；缺件时拒绝采用或走独立已证恢复流程。
- **ABA／回滚。** 本候选的u64计数不证明跨重启不回滚，也不证明唯一incarnation；实际存储合同须承担这部分。不得把sidecar generation解释成安全租约或委员会epoch。

## 预定范围之外

本提案不负责新标签取得、真实性、D独立性、时间一致覆盖事件、证明文档核验或普通Owner授权。它不会从declared counts生成信任，不会在预测轨迹追加X标签后继续宣称仅条件于Y的后验，也不会自动收窄当前L/U。

未来值级资格可以验证过期snapshot、不同prefix、相同32B不同generation等拒绝，以及纯函数旧对象不变；它不能证明真实并发线程或持久事务已经接线。若后续增加真正consumer，需单独源码、固定交错输入、真实锁／事务和崩溃结果，不能沿用这份SOURCE_ONLY方案当通过。
