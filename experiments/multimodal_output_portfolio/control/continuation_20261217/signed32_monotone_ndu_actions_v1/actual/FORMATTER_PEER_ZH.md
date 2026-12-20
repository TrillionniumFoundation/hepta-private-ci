# Signed32 实际 rustfmt 后像窄独审

结论：在完整前后源码与 9 个实际差分块范围内，未见语义变化或应用阻断。未重跑测试、编译、AST、CI 或科学代码。

- 原 archive：Hepta_NDU_Signed32_50556593614_Originals.zip，2,324,497 B，SHA256 e352baeb56933f87eb70ced7ba7816db034324456fae7125cd3e5215da5c7626。
- 路径：codex-rs/hepta-ndu/src/signed32_monotone_step_shadow_tests.rs。
- 完整前像：7376d095dfaff821dc308c2a40681ec45d27c557，293 行，12,694 B；完整后像：bbf0753042278d8203b6425af4f5583e02741786，340 行，13,173 B。
- 原 final/source.patch：8108a82aca5c9f8874ac87ca614a1ac4c59dc79d，8,909 B；9 hunk 逐段及整文件正反重建均精确相等。

全部变化为断行、缩进、参数名注释后的空白，以及 `.map` 中原 if 表达式包入无新增语句的表达式块；条件、两支返回值、求值次数、闭包捕获与调用顺序保持。原 8 个测试名及顺序、字面字符串、数值/断言、DENY_ALL 和四 None 不变。去除空白后，全文唯一额外语法是该闭包的等价外层花括号。

before_test、after_test、after_fix 与原输入逐字相同；after_fmt 与 final 逐字相同。实际 execution_receipt 的 postprocessed_content_tested=false 已读，保持此边界。本 peer 不重复 ROOT 的完整 archive/JUnit 验收，也不把格式后像称为重新测试通过。

218 项纯文本/字节检查：e3240d8a40f4e7f9a279cc4676c3b00d2dbe88c3。原件未改写，ROOT 独占应用/ref。
