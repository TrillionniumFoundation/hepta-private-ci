# checked-u64 MUL 扩展的独立只读窄审

本文件只审查 Core 参考语义及 x86-64 消费者新增的无符号乘法分支。尚未审查或执行完整证明编排、SMT 查询、结果判定或最终资格；不能把本审查当作全输入机器证明。

## 审查身份

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| checked_mul_core.py | 9719 | fdc163beea42ac90091278d6e4dc4acd739f459faf3be03cee8f5fa8767e3d13 |
| checked_mul_x64.py | 22719 | 43699f64e39a67fc112ad6b5c0d1eba61b03e17b7bd2421185a4b9401df9c56c |
| SEMANTIC_EXTENSION.diff | 3130 | 01e19133ed3792df1fd040c0a64e1b01055ac224b4e339ead042fb2030285bc7 |
| 原 hepta/hia_safe_core.py | 57903 | fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78 |
| 原 hepta/hia_safe_core_x64.py | 27292 | dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9 |

读取了两个新增源文件的全部内容，并以 `ast.parse` 提取原文件与新增文件的方法文本作差。`Executor.__init__` 与新类同名方法完全同字节；`reference`、`decode`、`run` 的差异恰为声明的三处追加。没有执行这些模块或其 import，也没有修改历史 checker、冻结 Core、对象或 ELF。

## Core 语义

两个 u64 输入先零扩展到 128 位再相乘。真实最大乘积为 (2^64−1)^2，严格小于 2^128，因此 128 位位向量乘法保留完整无符号积。取低 64 位为结果，高 64 位非零当且仅当乘积超出 u64 范围；这与 checked-u64 MUL 的返回/陷阱语义一致。这里必须用零扩展，不能替换成有符号扩展。

新增分支限定输出类型 u64；`admit_subject` 还要求冻结 canonical Core SHA、单一入口、五个 u64 参数、明确块库存与无环控制流。其 SHA 常量为原资格 Core `a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9`。这是一份针对固定对象的新增消费者 profile，没有声称原 checker 已经支持 checked MUL。

## 指令字节与寄存器

新增解码条件 `rex == 0x48`、`mode == 3`、`group == 4`、`rm == 1` 合起来恰为字节 `48 F7 E1`。其中 REX 的 R/X/B 扩展位均为零，ModRM 为 E1，指定寄存器 RCX；不接纳另一宽度、内存操作数、扩展寄存器或额外前缀。未命中新增分支的原 F7 路径仍仅接纳既有的宽寄存器 NOT，不会把其它 MUL 编码误认成新指令。

执行分支先读取旧 RAX 与旧 RCX，形成同样的 128 位无符号积，随后同时赋低半部给 RAX、高半部给 RDX；RCX 保留。更新不误用写后 RAX，不丢弃高半部，也不混同既有有符号双操作数 IMUL 的截断标志。

CF 被精确定义为高半部非零。该解码器允许的条件集合只读取 CF/ZF，不读取 OF/SF/PF；因此不需要为本 profile 扩展其它标志的分支语义。MUL 的 ZF 不由乘积决定，新增实现每个动态执行步使用一个新的任意 Boolean 过近似，避免错误保留旧 ZF 或硬编码 ZF。`self.steps` 在单个 Executor 的完整探索中递增，提供该实例内的独立变量名。后续真实 TEST 可正常覆盖它。

## 结论与待完成边界

在上述固定源身份与现有条件集合内，未发现新增乘法语义或精确编码门的阻断。完整编排仍须独立核对：实际 object/最终 ELF 与 Core 绑定、继承方法的源身份、Z3 上下文和输入假设、所有 raw u64 的覆盖、timeout/unknown 的失败关闭处理、反例查询的实际终态及资源门。不能仅凭本次源码阅读宣称 UNSAT、ABI 安全或全输入精化已经取得。

本次求解器 import/查询、Core 执行、机器模拟、编译、原生 ABI 调用及新增模型调用全部为 **0**。只完成文件读取、文本解析、摘要与差异核对。
