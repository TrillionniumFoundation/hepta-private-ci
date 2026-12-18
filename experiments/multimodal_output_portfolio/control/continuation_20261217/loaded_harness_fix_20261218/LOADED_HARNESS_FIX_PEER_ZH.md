# 旧 loaded 子进程测试修复：独立静态审阅

结论：PASS_STATIC，实际 Rust 编译与整 crate 门仍待新 source 唯一运行。
原件：loaded_tests.rs Git 629b36757ff16637cd85030418afead577849dc5，258行，来自固定E873。
新件：Git预计算 f6481d1868e9930059e7317c2bfc586d37e6c7d2，274行/11137B，
SHA256 10a77c15e18aa4bced1acabec6d54c5e5f4cd1e6b47ba3138f2bfc8fd212c16e。
全文读原258行、新274行与完整FIX.patch；新件byte/hash/Git身份已独立重算。

实际E873 run50272875469原ZIP 574682B、97members，
SHA256 6b0a1f2c50a549b32046119869489f89d3b3d2938f6be9f128c280b81d1fc565 已独立核。
原stderr显示编译完成、55测试54pass/1fail，两次仓内自动尝试均在247行“observed prediction”失败。
receipt中just_test exit100、group_absent=true；fmt未进入，源clean，accepted=false。
子进程status.success断言已经通过；直接失败是找不到行首marker。原inner stdout未被panic输出，不能声称已观察其完整前缀。
由libtest --nocapture与单线程进度输出可解释旧starts_with假定；新实现不再依赖该表现层协议。

child继续实际载入host-pinned payload、预测并核expected，随后create_new写本次独立observation文件及sync。
已有std::io::Write导入支持writeln!(mut File)；父output()等待child退出后读取，文件生命周期与借用未见问题。
父为三个序号提供三个不同文件名，不复用或改写旧observation；缺文件、额外冒号或不可解析数字均失败。
parent明确parse pid:u32、actual:i64，核1→7→1目标、pid非自身且三次不同，并重验原payload digest。
--exact若错误匹配零测试，也不会产生新文件，因此无法仅靠子退出0冒充观测成功。
env仅传给Command子进程，不修改全局进程环境；普通无payload的fixture分支保持原有行为。
生产loaded实现、payload pin/训练/预测语义未修改，旧测试未删除、忽略或放宽。

本次只读代码、原CI文件与普通文本/hash；没有AST、Rust、fixture、H或新科学执行。
root负责发布新source；后续owner gate须重新绑定新commit/tree/第28针/五Rust与真实祖先数，不复用或重跑原E873结果。
