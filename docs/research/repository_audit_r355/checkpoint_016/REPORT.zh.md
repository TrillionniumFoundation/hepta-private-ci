# 固定85f审计检查点016：provider治理、effect与真实HTTP边界

固定 85f378d4738b655294ff3b31647a2817ba87232c；父检查点8bad16f920f3c02d6e910923eefd9bb36174c31d。

新增十件完整正文：provider effect契约/SQLite持久层、model-provider真实工厂与HTTP adapter、extension API与governance binding/lease/policy/error。所有原文、原GET、精确未读来源接合、逐路径结论附入。测试代码仅阅读，0执行。

覆盖新增275+继承385=660唯一文件；全仓29670中29010仅身份/未读。hepta/src新增249+继承185=434，剩483/917。本次另外八件属于Core相邻canonical crate，不减少hepta/src分母。尚未完整读的Core client.rs162431B已取回但不计入。

具体可实施问题：HTTP effect body先完整bytes后64KiB检查；真实governance contributor缺少既有512B active字段preflight（已接到legacy store validator）；effect全历史fetch_all无工作上限；row.get可使不兼容SQLite类型走panic；重复相同Accepted状态在隔离后可能仍Indeterminate，明确是保守liveness语义，不是错误成功。

正常工厂默认fail-closed effect adapter；可调用HTTP实现存在，但须外部签名契约/显式注入，源与fixture并不证明live provider外部效果资格。Provider回复、ACK、actual费用、质量与conditional joint law仍各有边界。Shadow lease正常返回不等于已持久化，Enforce才将持久化错误返调用者。

普通hash/签名API仅做实现接合阅读，没有密码分析、key运行、H、测试、模型、数据库写入或普通ref。本包没有生产修改。
