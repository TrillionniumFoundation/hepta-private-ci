# HIA 新生成动作准入：源码候选 V1

## 功能与精确命题

\`admit_generation\` 接收六个完整 u64：request_mask、available_mask、cost、remaining_budget、expected_revision、current_revision，返回完整 u64 的 0 或 1。四位 mask 固定按 T/I/S/V 编码；具体 bit 到模态的绑定须由调用方的固定协议给出。

对任意六个合法 u64，结果为 1 当且仅当下列条件同时成立：

1. 1 ≤ request_mask ≤ 15 且 available_mask ≤ 15。
2. request_mask & available_mask = request_mask。
3. 1 ≤ cost ≤ remaining_budget。
4. expected_revision = current_revision。

其余合法输入返回 0。超出 u64、字符串歧义或 ABI 错误属于调用方拒绝条件，不属于本函数的输入域。

## 证明与预算进展

三个 const 产生 0、1、15。五个无符号比较、一个 bit.and 与一个相等比较分别给出上述各项；另一个相等比较给出 revision 条件。六个 bool.and 形成全部条件的合取，select 只返回 1 或 0。所有运算均无副作用，不发生加减乘、整数截断、溢出或浮点舍入。直线程序固定 18 个操作、一个函数、一个 block、六个参数、一个结果。此段是 Core 语义的人工证明，尚无实际 parser、lowering 或机器码验证结果。

若 owner 在同一成功提交事务内再次检查该 revision，并将 B 更新为 B−cost，且每次新的生成动作都适用此门，则 B 始终为非负整数。从初值 B0 开始，任一路径最多成功提交 B0 次新生成动作。证明由每次至少减少 1 的整数预算归纳得到。该命题只约束新生成提交次数；不把 logical work unit 等同于墙钟、MAC、物理神经元时间或总系统成本。

STOP、读取已提交 outbox、幂等 replay 与恢复不得伪装成新的生成动作。它们按已有 owner 协议处理，不能为重放再次扣费或调用本门强造正费用。

## 事务与模型边界

调用方必须在不可变的 cost profile 下计算 cost，并以 checked arithmetic 聚合各输出费用。输入数值相等不证明费用真实。owner 应绑定 task/request 身份、capture、完整状态及模型版本、kernel/value profile、可用性来源和预算单位；六个 u64 不替代这些绑定。

revision 相等只是输入快照的必要条件。并发期间仍需真实 compare-and-swap/事务重检，不能先调用本函数再无条件提交。revision 不得静默回绕，也不能把一个 revision 当作模型、状态和任务摘要的通用替身。已执行而尚未提交的计算、失败尝试、归档和输出投递的费用须另行记账；前述 B0 次数界不限制这些工作。

## 当前安装契约与选择理由

读取的是当前服务签发的 manifest e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53 与 catalog e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9。完整 language registry 原字节 SHA 为 91801442f1ebe39842f378a18dcee5520a31ccf360530ab5e5fbd68f37e65c41；所选 backend 原字节 SHA 为 18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76。

该 registry 当前 primitive scalar/type/opcode 列表没有 f32/f64，所选 x86 后端列的是整数、布尔、所有权和字节存储操作。Typed scalar module 文档也限定 unsigned/bool。这个观察针对本次安装契约，不否定仓库其他分支的 F64 算法、软件浮点或独立数值后端。

本候选只用这些实际列出的操作。采用已支持的 primitive Core v7 和 canonical hia-asm.v1；不需要 v8 的返回借用或 v9 的字节字操作。若按当前 unsigned single-function native profile 进一步资格，必须重新绑定实际安装、该 Core、实际 object/final ELF、ABI 和独立 checker，不能凭本说明宣称 native PASS。

## 交付状态与下一步

这是一份源码候选。附带 16 个预先声明的边界用例，全部 u64 参数写为十进制字符串以避免 JSON 客户端的二进制64位浮点窄化；它们是审阅数据，尚未转换成 provider workload 或运行。

真实集成还需 controller 在当前 owner 协议中提供上述绑定，以及 operator 对 exact source 执行实际 parser/Core admission、保留目标字节、独立 lowering 检查和有界原生返回值观察。HIA 在这里承担离散准入逻辑；NDU 的 sqrt/logcosh、矩阵/协方差及 HCSN 前向/反向仍需要相应数值实现和误差界。
