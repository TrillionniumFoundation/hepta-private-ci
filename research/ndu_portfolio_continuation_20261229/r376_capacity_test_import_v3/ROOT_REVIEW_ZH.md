# 根复核：容量测试导入 V3

完整 packet d1b8221c43de315b3a9a440d16e61b411254f619 已按 1368090 字节与 SHA-256 6e440416de730477e43dca569532a17387e945be725c8b12ff109361fd4f9092 读回。根逐份核对全部 42 成员的长度和哈希，并全文阅读最小补丁及说明。

根以两个原始 before 文件做独立精确字符串变换：仅加入两处 pretty_assertions::assert_eq 显式导入，并将单元测试的 TurnContext import 改为 crate::session::turn_context::TurnContext；变换后的两份全文恰与 final 文件相等。生产源码、断言函数体和测试逻辑没有被这份后继补丁改变。

原 session/mod.rs 的 pub(crate) mod turn_context 和私有 use self::turn_context::TurnContext 与修复方向一致。原始 stderr 含 9 个 E0659 与 1 个 E0603 诊断；首次 core 门在编译阶段退出 101，没有开始运行测试。

这份复核接受最小源修复进入原正常准入/测试流程，不把静态检查写成编译或测试通过。后继必须使用新的请求身份并保留首次失败；原 core、全仓、fix、fmt 的门和依赖顺序继续有效。根未发起或重派该测试任务。

固定源准入覆盖的是 b33629dd4317cc12ca359cb4fa611385dc905b7d 的完整工作树与候选替换；本项不增加固定 85f 研究语义审计的 1387/3898 文件计数。
