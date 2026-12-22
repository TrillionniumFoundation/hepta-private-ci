# 生产闭环接线审计

固定 Hepta EA82 / Chain 961a，后续 e712 / f1c 发布通知单列。未修改生产源码；未测试、训练、求解、前向、启用捕获或操作 Git。

完整结论见 [PRODUCTION_LOOP_INTEGRATION_AUDIT_20261221_ZH.md](PRODUCTION_LOOP_INTEGRATION_AUDIT_20261221_ZH.md)。

两个优先断点：

1. 真实 ExternalAgentConfigImport RPC 已接 optional observation host，但普通 AppServer 和 Agentd AppRuntime 都未装 concrete owner。现有类型不自动授用户 consent、retention 或 Replay。最小下一项是持久 host-owned consent/capture owner + 明确 Agentd bootstrap + 原 RPC 两进程验收，默认仍不捕获。
2. 当前 source-aware Circuit 持有 g2 专属 loaded/source 类型，并非只差一个 generation guard。现有 g3 V3 artifact 保留同 schema/Q24 head 接口，可复用；最小新合同先限全部已采用 g3，绑定实际 registered owner 的模型 CAS、完整 dual-source/ancestry、Automation ACK/fence。混代、直接接受 raw head、仅 published 冒充 adopted 均不能因此获准。

独立评价与结算边界亦见报告：真实 holdout/selection/checkpoint/settlement 组件存在，但没有据此认定已形成产品端到端效用→采用→付款资格。main-port 的 0/124 原状态保留。

## 文件

- SOURCE_MAP_V1.json：77 固定文件的完整原字节、原路径/commit、main 副本、SHA256 与 Git blob。
- SOURCE_BATCH_01.json 至 SOURCE_BATCH_06.json：分次复制原件的字节身份记录。
- source/hepta-ea82/ 与 source/chain-961a/：只读证据副本，包括已发布综合报告。
- PENDING_SOURCE_MAP_V1.json 与 pending/：四份实际可读候选/状态文件的原字及真实路径错误。
- CALLER_COVERAGE_V1.json：实读关键调用链、目录定位范围与非穷尽声明。
- FIXED_REFS_V1.json：固定基线与后续根代理发布通知。
- PACKAGE_MANIFEST.json：本独立包所有成员身份（自身不循环列入）。

完整原文件留存不等于全仓逐行审查；报告明确哪些是已实现、实际可达、已有资格和待实现设计。本包可作为第五批增量证据，不能据此激活候选生产接口。
