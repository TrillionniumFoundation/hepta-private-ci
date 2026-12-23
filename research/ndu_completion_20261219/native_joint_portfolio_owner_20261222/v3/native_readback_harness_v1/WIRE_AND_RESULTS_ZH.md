# 有界 wire 与结果使用

两种 wire 都以专用 header、Native commit、case、producer manifest SHA 和 graph canonical SHA 开始。
core 随后传递 target_id、reward contract、eta 原位串、预期 target digest、entry 数及完整 (state_id,F64 bits)。
state_id 随后传递所有 Config 字段、policy、三个 Context digest、根 ID 和全部 Ready Snapshot 字段。
只有 ASCII、StableId 格式和固定十六进制字值；输入至多 128 KiB。Rust 直接调用原生类型/函数，Python codec 不实现原生 framing。

原件均来自已完成的 producer run。prepare.py 核对实际产物 SHA，不 import producer 的任何模块，不再生成树或数值表。
输入 wire 和 BINDING.json 的 SHA 进入 PREPARED.json；编译阶段可以更新外部 Cargo.lock，但不得更新这些输入或 Rust 源码。
各 Native stdout 使用固定 TSV，按完整事件顺序复核；缺少 DONE、额外行、缺 entry 或重复/不匹配的 state-id 都不通过。

core 输出体现实际 constructor、每项 continuation getter 和公开 estimate 中的实际 target 字段。
单原子 synthetic probe 仅用来通过公开 API 读取私有 digest；model_digest 是该 probe 的身份，不是全图 empirical model 的身份。
第一案例另输出逆序构造与四个真实 constructor 负例；没有把 bridge 的强 terminal 条件误加到 Native constructor 的自身合同。
state_id 输出实际 Session 初始根、逐状态 ID 和五个动作 ID；不执行 Host::decide 或 owner.choose。

新 receipt 保留 producer 原来的 unresolved/历史 verified=false 字段，并独立绑定本次实际二进制、source/lock、原 packet 和观测输出。
完整六案例 core pass 只覆盖 109 个 continuation 字值及目标 digest 兼容性；state_id pass 另覆盖 103 个 Ready 身份。
两阶段分别报告，未编译、失败、未运行和已验证不能合并。F64 numerical_error、选择阈值、全图模型、真实执行与一般 NDU 均不由这些结果代替。
