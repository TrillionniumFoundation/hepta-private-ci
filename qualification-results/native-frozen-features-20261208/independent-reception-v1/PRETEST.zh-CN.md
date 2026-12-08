# 精确的独立软件 producer 接收分支（PRETEST）

静态接线追踪发现：原 NativeOriginalReception 只接受 canonical selected-program frame，而固定程序控制器实际产出 independently-verified frame。这会在真实程序与 Outcome 已完成后拒绝 native reception，故单独修复这一机械堵点。

新增分支只接精确 `hepta.agentd.independently-verified-registered-program-observation.v1`，还必须由原 Observer 签名 relation 说明 `explicit-independent-registered-verification` 且没有 canonical observation。原完整三来源 SHA、原 revision IDs、原 request、实际 ledger 中独立 Generator/Observer、原签名及 WitnessAcknowledged join/current source 全部保留。未知域及工具 profile 不被接入。此处仍不授 Dataset/Replay/ModelUpdate/采用。

新普通测试仅用明确人工 transport 源和真实 owner/signature/ledger 验证独立 producer 原 bytes 完整留存；不运行 Qwen/程序。旧 canonical fixture 与门保留。源码尚未测试；旧 phase 原结果不会被改写为这轮结果。
