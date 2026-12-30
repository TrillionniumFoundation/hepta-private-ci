# 固定 85f 语义审计检查点 013

本批新增全文读取 8 件 hepta-context-compiler 源码，覆盖 V1、规范 V2、要求组、wire、canonical provider-final-request、preparation 与 delivery evidence。所有原文件、固定提交 GET 原对象、逐件结论和累积覆盖账随包保留。

固定快照：85f378d4738b655294ff3b31647a2817ba87232c，tree eee74624a5298d89daeb1000a3ded54535275ee8。完整清单 29,670 文件。新增本轮已读累计 244，精确原路径/同 blob 继承 385，总 629；29,041 仍仅身份/未读。917 件 hepta/src 候选中已读 419，剩 498。这不是全仓语义通过。

## 真实消费边界

V2 不是空接口：实际做精确 realized bytes/role/digest、tokenizer/profile、完整 revoke frontier、provider request 分段覆盖与 final-byte tokenization、预派发再校验和回执身份接合。但 admission、tokenizer、serializer 和独立 provider evidence verifier 都是需宿主资格的信任接口；该 crate 自身没有模型/网络 effect。选材为确定性的 mandatory-floor + optional value/token greedy，不是全局 NDU 最优或学习到的物理 joint law。

## 可修的源内问题

候选相对绑定 wrapper 在候选数上限前 clone；legacy wire encode 在 ID 总数上限前转 String。更具体的 canonical serialization wrapper 先 BTreeMap 收集（重复 ID 静默覆盖）、复制 selected content、构建/hash payload，之后才让原 V2 strict realization validator 检查数量/1MiB 单件/16MiB 总量/重复。应复用严格父校验前移，合法 canonical 字节与摘要保持。直接 V2 record_serialization 的先校验路径本身不同，不能一并称坏。

## 验证与限制

这里只读源、保存文本和普通内容身份校验；0 H、0 模型、0 import/compile/test、0 普通 ref。source-local 缺陷未执行，具体宿主调用与其额外前置帽需继续接合。历史已验证链与负结果未修改。完整 8 件读完才加入 ledger；此前截断工具输出不计全文。
