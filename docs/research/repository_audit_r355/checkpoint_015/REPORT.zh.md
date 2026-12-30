# 固定 85f 主线审计：检查点 015

固定主头 85f378d4738b655294ff3b31647a2817ba87232c，树 eee74624a5298d89daeb1000a3ded54535275ee8；父检查点 5bc1fd27334e95233a9417b6c8aca3833eac5618。

本批全文审阅 Core 的 model_provider_policy 八件，覆盖实际 provider lease 聚合、single-use attempt owner、Memory 上下文、ephemeral input、transport 语义身份与终态保存。全部原文及原 GET 返回附入，嵌入测试只读未执行；外部测试文件不冒作已读。

这八件不在 hepta/src 子集，因此更新总全文计数但不扣该子集剩余数。每件精确路径与 blob 均在原 CHECKPOINT_001 的 CANONICAL_REMAINING.v3.tsv 中，且没有 inherited full-text 行；已从八分片原运输完整恢复原包并核 whole SHA、307 唯一成员。本包附逐行接合，原索引为 76413612ffb5bb5951fb675183c0ca752756869e。组包器 V2 仅扩展真实未读 Cargo/Core 来源资格，保留 V1 原全文。

总数：29670 文件；新全文265 + 精确身份继承385 = 650 唯一路径；29020 仍为身份/未读。hepta/src 的 917 件中432已全文（185继承+247当前），485仍未读。这不是整仓语义完成或模型运行资格。

实际接合边界：请求内容及 transport 身份、lease/终态 persistence 实现可复用；source hash/usage digest 不是费用总额、质量真值或同条件 joint law。具体 send/client 调用方和 contributor 仍须逐件接合；不因模块注册宣称所有 production send 已受该策略覆盖。

本批没有源码修改、测试、模型/solver/NDU调用、H process 或普通 ref 操作。函数工具中一次读取因上下文截断未算全文，随后逐段补读原文；旧失败和传输记录不重写。
