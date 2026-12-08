# 正常新 readout Memory owner（PRETEST）

在真实 `ResearchLearningNamespaceV1` 内新增 crate-private `create_readout_memory` / `open_readout_memory`。新 root 必须是完整数值核验过的 AuthoredGoalErrorRootV1，不能传旧 trained head；实际 AgentId 来自新16字节OS随机UUIDv4，不使用测试固定ID。独立 namespace custody 持有 identity floor、AuthorityLease frontier、Memory CurrentCut；实际SQLite/registry-state与公开 descriptor位于data根。

创建只作用于新 `authored-readout-memory` 子目录，冻结原 namespace external pin、完整zero-root SHA、独立新workspace、原root对应的参数family、实际registry/cut owner与lease。真实admin发 exact current-cut source owner lease，再由既有 RegistryMemoryAuthorityV1 验证及 HostCurrentCutMemoryV1 Pending→Current 初始化；没有 descriptor 自授信、没有测试 verifier、没有合成 clock。

冷恢复先读原独立identity floor，逐字节核data descriptor和完整root，再打开原registry frontier/当前lease/CurrentCut，通过既有 exact-current recovery。缺少或Pending的外部cut只拒绝，不重新创建genesis、续期lease或重导入数据。该模块不改变原 CurrentCut 语义、不提供 public registry admin 或 generic 签名口。

固定参数family绑定这个新 root 与冻结basis；后续每次 ModelUpdate 仍必须另外绑定精确parent参数、当前Dataset和具体梯度计划，family字符串本身不授任何学习。初始化只创建源 owner，不制造Observer Outcome、Dataset、训练或采用。

一项实际owner单测已写并注册：新正常namespace/Memory→持久原作者文本→真实Replay grant→原cut冷恢复→完整原bytes/current entry→真实grant撤销拒绝→丢失独立cut拒绝且不重建。文本明确为机械fixture，不伪装程序执行/训练标签；15s只用于该来源读取测试，未调整生产上限。该新Rust阶段尚未运行gate/fix/fmt。
