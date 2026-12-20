# 把实际 HIA 根选择器接入完整组合轨迹

本增量只改变有限组合执行的根 component 选择实现。此前 `portfolio_execution` 的 Python sampler 明确为零 HIA 调用，保持不变；这里另外建立实际原生接口，不能用新结果回写旧运行的调用数。

## 1. 实际字节与职责

根选择器是已冻结的 `root_lottery.hia`，经 HIA direct codegen 生成 Linux x86-64 shared ELF，13,712 B，SHA256 `61f682cd4c76af7ee14bb3c9934f0687014ae5cd1186e96f28845a7df35079af`。原始 Core、object、ELF、build receipt 和独立机器码证明 evidence 均已完整接收并核同服务端摘要。

其 ABI 是 `choose(u64 draw, u64 first_count, u32 first_id, u32 second_id) -> u32`。分母固定 `D=2^40`；合法域为 `draw<D`、`first_count<=D`、ID<3。函数在 `draw<first_count` 时返回 first_id，否则返回 second_id，域外返回 u32 最大值。独立机器码证明限定于这个 unsigned scalar acyclic 函数及明确的 caller、loader、stack 和验证器模型假设，不是整个 HIA 语言、张量后端或硬件 ISA 的无条件定理。

本实验通过 ctypes 调用上述原字 ELF。每条 episode 的 component 确实取自这一次 native 返回；随后用该 ID 索引所有动作分布，直到 STOP 或 horizon。参考 Python 分支也运行，用相同 draws 做逐条符合性比较；它的返回 ID 不参与 native 分支的控制。

## 2. 两支持压缩的精确性

现有校准 LP 与保守取整返回至多两个正质量 component，其 ID 位于 0、1、2。将正质量 ID 按原索引升序写为 `i<j`，令 `first_count=counts[i]`。原完整 CDF 的零质量区间没有任何整数 draw，因此其选择正好是 `draw<counts[i]` 时 i、否则 j。只有一个正质量 ID 时令 `first_count=D` 且两个 ID 均为它，所有合法 draw 均返回该 ID。

所以在 native 合同内，两支持压缩与原完整整数 CDF 对全部 `0<=draw<D` 等价。固定共同的后继 draws、kernel、policy 和状态转移，沿深度归纳，两支每一步的动作、后继状态及终态相同。该推导与完整采样轨迹核对互补：前者依赖明确的 ABI/程序语义，后者检查实际加载、调用和连接。

## 3. 冻结执行

沿用原 128 个 context、32,768 样本查看点、两个目标 profile、完整候选和所有拒绝。每个合格组合恰有 8,192 条 episode，种子仍为原 `[2026121943, context_index, profile_index]`。复用种子用于实现一致性，不作为新独立质量样本或效果提升证据。

先逐字节核对当前冻结 Git 中的三件源码/协议/方法与全部输入，再导入旧参考模块、加载原生 ELF。每个成功 native 调用计数一次；逐条比较实际 component ID 与完整终态 ID，保存全部选择、拒绝、直方图和 draws/两个分支输出的摘要。任一差异即失败，保留已有记录。原函数参数的域外行为由独立原工作负载检查；本桥接使用经过原编译器验证的合法组合。

科学工作上限 300 秒，launcher 必须施加科学子进程 timeout300；外层可另留 30 秒保存日志。进程内每个 context 边界及最后接受前也检查时间。资源目标为 2 GiB、一核；实际宿主的限额和线程数必须随回执记录。原生崩溃或外部终止可能使 Python 只留下 running 索引，须按原任务身份恢复，不得视为通过。

本增量没有新增模型训练、媒体生成、target scorer 或性能比较，也不自动 adopt 到任何生产消费者。它闭合的是“已校准有限组合的根决策实际经过 HIA native”的一段接口；预算与后继解释器仍为已绑定 Python 实现。
