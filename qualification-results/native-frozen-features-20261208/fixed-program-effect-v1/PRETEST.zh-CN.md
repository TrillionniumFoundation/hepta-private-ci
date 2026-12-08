# 新研究 namespace 的具体 FinalUse issuer（PRETEST）

当前只写入待验证 Rust 源码。每个冻结 fixed-program plan 在原 data/custody 根下创建唯一 absent 子目录，OS 生成新独立 issuer key，用既有 protected clock + 独立 `FinalUseFrontier` + `FinalUseAuthority::open_state_dir_with_trust`。不存在生产主体复用、测试 fixture key、自动 epoch/lease 延长或旧目录重置。

具体 issuer 只接受原完整 frozen-feature input/plan。`signed_grant` 要从同一个具体 Generator 取回已产生的原签名值，再由当前真实 writer 验签、检查 active Decision 和 exact `historical_decision_receipt` 的 WitnessAcknowledged 状态，独立重建完整 program request/binding。签名值缓存本身不代表 CURRENT 或许可。只有精确绑定才 create-only 持久化 INTENT 和唯一 GRANT；任何中途错误保留 Uncertain。重读只返回原 INTENT/GRANT，原 kernel nonce claim 不退款、不重发。原 grant 的 lifetime 最多 60 秒且不超过 namespace/Generator 既有到期时点。

namespace 和 effect 子目录均核原 held FD / path 身份。应用角色分离仍不声称同 UID 对手隔离。新普通测试在人工特征协议 fixture 上使用实际 enrollment/signature/ledger/frontier，先拒绝未 acknowledged 的 effect，再接受唯一精确 binding，拒绝替换/第二 nonce claim/同计划重新初始化。测试只 claim 后 drop，不 dispatch 任何程序。真实正常入口执行是下一阶段门。
