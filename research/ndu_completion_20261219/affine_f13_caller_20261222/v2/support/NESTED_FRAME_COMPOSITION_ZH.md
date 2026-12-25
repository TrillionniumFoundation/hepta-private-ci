# f13 机器体与嵌套 frame 组合

本批直接保留原 f12 caller checker 的完整整数解释循环，改变的对象限固定 f13 body/range/call 表；新增原 d3 已有 IMUL 语义和独立 IMUL 模型工作计数。未执行 decoder、Core interpreter、SMT、Native 或资格；f12 的实际成功尚未作为本批字段写入。

## 机器状态与一处摘要

原 LeafExecutor 对 parent 的每次栈访问仍检查当前 RSP 与 4096 字节界。进入 f13，S 表示初始 RSP；PUSH RBP 后 B=S−8，固定 SUB 1904 得 S−1912。唯一 E8 将精确 continuation code_base+29277 写在 S−1920，callee f12 的 private entry RSP 因而 16-byte 对齐余数为 8。参数表为 S−1912 起四个 16 字节槽；结果 scratch 是 S−1400 起 8 B。

前置实参从这四个实际地址独立读取。Core 和机器对同一纯字 A12/V12 进行函数应用，不能预设它们读出的值一致。abort 分支在正常 scratch 写入之前保存外部 memory，不执行 caller continuation。正常分支写八字节结果，核确切返回地址、恢复 RSP 与六个保留寄存器，其他 volatile 寄存器和 CF/ZF 都允许任意值。

f12 的 8192 字节嵌套 private span 映射到 [S−10112,S−1920)，返回地址 [S−1920,S−1912) 单独保留。f13 的实际 ordinary frame 写点必须精确为 local 1、4；唯一 ordinary PUSH 在入口，全部 LEAVE 必须紧接 RET。因而摘要之后，callee private span 低于 caller 当前 RSP，无任何原父指令可读；末尾 LEAVE 只提高 RSP 并终止。这里投影的是任意变化，不声明 child-private 原字节相等。

假设整个 12288 字节组合栈与外部 argument/result 分离，完整代码不可变且与可写栈和 result 分离。10112 的实际覆盖小于 12288；最上方 caller 原返回字仍属于单独保护范围。本片没有观察或设置硬件映射，也没有扩大旧 f12 的 8192 上限或原叶子的 4096 上限。

## IMUL 与工作范围

machine 中 IMUL 语义语句逐字取自固定 d3 Executor.run：128 位有符号全积、低64输出、signed-truncation CF、每步任意 ZF。只在这些语句之后追加 imul_steps 与 pc/step/目标/源/opcode 事件。原状态更新顺序、输入别名行为及 flags 语义不变；不会把 RAX 的新值拿去算旧 operands 的乘积。

静态四处均为 RAX×RCX→RAX；按路径展开的实际解释次数独立记录，不能用静态 4 替代模型工作。summary 的子指令执行数恒为 0，表示没有在该模型中展开 callee；不表示真实调用免费。模型 instruction/UF/IO 工作与 Native、神经模型或 Linear MAC 不混算。

## 组合前提与证明出口

最终五义务会分别检验非空地址域、访问界、ABI、终态覆盖及返回/abort/可观察字节。只有这些实际查询和固定 f12 原证据完整绑定后，才能形成条件化 full-f13 结论。f12 的 f10/f11 前提需要传递，不能靠本层 file hash 消除。

此批不是整个 affine 或 public lowering_refinement 的准入。外部 readbuf/mutbuf、f7 loop/f8、f0 loops/final copy 和 wrapper 各自尚未闭合；硬件 ISA、loader、并发与异步 fault 仍在明确假设之外。
