# 固定 85f 语义审计 checkpoint 052

本包对 Bao 的真实 HTTPS consumer、注册 callback host 与 metadata-only boundary 三件源码全文审阅，新增3个 canonical 路径。累计455新读+385精确继承=840/29670；hepta/src 592/917，剩325。父051的完整历史及来源不变，固定快照仍85f378d4738b655294ff3b31647a2817ba87232c。

## 可复用与缺口

HTTPS consumer 是实际网络调用实现，使用既有 codex-http-client，绑定CA/源站/KV版本/字段/摘要，完整回复帽1MiB，先claim再网络，最终交付前再次经过authority。AuthBus组合有原operation/reservation和先落DispatchAttempted后作用的顺序。metadata boundary则明确 DENY_ALL、dispatch=false；两者不能互相冒名。

BaoFinalUseHost另有注册callback、独立approval、revocation freshness，但其调用的是guarded低层consumer；quota组合public方法接收任意trusted caller closure。完整生产接合尚须同一host把这些前件汇合，不能称两套独立入口已自动一体。

在真实provider成功之后，settle_observed内两处evidence producer的裸?会直接返回，丢掉本已可保留的receipt/reservation上下文。其余控制失败有SettlementPending封装，因此这是具体记录缺口；不建议把失败改为重试provider。051已给出另一独立的host checkpoint交错风险。

## 测试与历史范围

随附完整750行HTTPS测试作为支持原文，不纳入原canonical分母/增量，0执行。README中的旧成功与TLS失败、空间/格式/Bazel阻塞全部保留；没有据其摘要接受当前head资格。只评标准库安全实现和功能互操作，不研究密码学弱点。

0 H/编译/测试/模型/科学/普通ref；所有源码、raw GET、逐路径账与分类边界完整保存。
