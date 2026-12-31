# HIA 常量 u64 右移 32：隔离源码补齐与资格边界

## 源码与原发行身份

此次审阅的 Git 固定版本为 `TrillionniumFoundation/Hepta@809f3523b585a33f2229db941de052cce9b35be8`。其中 `hia_safe_core.py` 为 57,903 B，SHA `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78`；`hia_safe_core_x64.py` 为 27,292 B，SHA `dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9`。两者与上一轮真实 HIA 链保留的发行 source inventory 完全相同。这是对原记录的绑定，不是新请求得到的服务安装观察。

已阅读 Core 操作库存、checker 身份、完整 scalar-call 展开、完整 `_Theory`、supplied-artifact 路径选择和相关 machine 构造；x64 decoder/Executor 全文及 discovery 全文。其余 Core 的 ELF/solver 汇总路径由原实现继承，本次不宣称重新审计其所有依赖。producer 只读当前固定版本的相关 shift lowering/encoder 段，没有运行 producer。

## 实际缺口

原 Core `OPERATIONS`/`SCALAR_CALL_OPERATIONS` 未包含 `int.shr.checked`，独立 `_Theory.reference` 也没有其语义。原 x64 decoder 已支持 `C1 /4,/5` 的 64 位立即数 shift；因此不能笼统声称全部机器移位都缺失。

固定版本的 canonical Python reference lowering 对 checked shift 先载入 RCX、比较类型宽度并生成 abort 分支，再调用 `shift_cl`。对应 encoder 的 `SHR RAX,CL` 是 `48 D3 E8`；原独立 decoder 不支持 D3。这里仍未发射新的宽乘法工件，真正新工件的字节与选择路径必须在以后完整资格中观察。

## 补丁范围

补丁只写到本地隔离 `patched/` 副本，保留 `original/` 原字节。它没有改 live 安装、发行 profile、tool registry、权限或资源上限，也没有提出新服务请求。

1. 仅 scalar-call 的源操作集合增加 `int.shr.checked`，同时逐条检查：输入和输出恰为 u64，计数由该函数中此前出现的 `const` 产生，计数类型为 u64，字面量是整数 32。计数来自参数、运算结果、其他宽度或其他数值均拒绝。
2. 独立 Core 模型再次检查 u64 与精确常量 32，再使用 `LShR`。由于 `32<64`，这个受限 checked 操作没有 abort 路径。输入最高位为 1 时仍是逻辑右移。
3. 只有完整 scalar-call proof 中出现该受限 Core 操作时，validator 才向机器模型传递新的内部语义选择。默认值为 false；单函数/default profile 的操作库存不变。
4. 机器 decoder 只新增精确 `48 D3 E8`，不接纳其他寄存器、内存、32 位、算术右移或左移的 D3 拼写。执行时读取前态 RCX，以 6 位硬件有效计数 `RCX & 63` 核验可简化为常量 32；未知或其他计数直接拒绝。
5. 新操作复用原立即数 SHR 的独立执行语义：结果逻辑右移 32，ZF 等于结果是否零，CF 等于原 bit 31。OF 对 count>1 不被强制设为 false。模型仍只允许现有 unsigned/equality 的 ZF/CF 观察；OF、SF、PF 条件以及 LAHF/SAHF 等读写未建模标志的编码仍拒绝。返回接口也不增加 RFLAGS 保持主张。
6. discovery 源码只补充上述限制的描述。`execution_authority_granted=false`、发布入口选择与全部预算不变。补丁后 checker 文件 SHA 会改变，未来必须重新冻结/资格并由正式发行流程重新绑定，旧 `a5e07e...` 发行引用不能被拿来宣称新操作已可用。

## 数学语义

令 unsigned64 输入为 `x=2^32*h+l`，`0<=h,l<2^32`。逻辑右移 32 的结果恰为 h，因此与四 limb 乘法中所需的 `floor(x/2^32)` 相同。机器 effective count 为 32 时，移出的最后一位为原 bit 31；ZF 由 h 是否为零确定。计数符号化检查与源 literal 检查分别约束 producer 结果和 Core 输入，不能用其中一个替代另一个。

`RCX=32+64*k` 的机器有效计数仍为 32，所以可以具有相同移位语义；这不扩大源 Core 的计数域。若前序机器 checked 宽度分支导致 abort，完整 return/abort 比较仍必须把它纳入证明。机器模型不因低 6 位相同而忽略控制流。

## 分阶段资格

### A. 本轮可执行的非 SMT 单元

`test_scope_decode.py` 对实际隔离源中的 profile 函数做 AST 精确片段加载，并加载完整独立 x64 decoder。这样不导入 producer/admission 的依赖链。fixture 仅提供内部函数输入形状，**不宣称通过 whole-program admission**。

检查原源对该 Core/机器拼写的拒绝、新 literal32 scope 的接纳、重复 helper 的 hygienic 展开、错误计数与类型、源操作预算、默认库存不变、精确新 opcode、错误前缀/宽度/寄存器/内存/截断、未建模 flag 条件拒绝、旧 C1 移位解码不变。期望值与机器字节由独立明确列表给出，不调用 producer 生成 expected。

本轮 fresh 本地环境未安装 Z3 或 pytest；A 使用 Python 标准库 unittest，不能被称为整个 checker 的 qualification。其控制输出必须单独记录 SMT tests=0、required pinned-Z3 qualification pending。

### B. 必须补齐的 Z3 4.15.4 符号语义

保留 solver binding/library 的实际 SHA，不能换一个版本冒用旧资格。使用完整隔离依赖闭包导入 checker，并另外使用独立 bit-vector oracle `Concat(0_32, Extract(63,32,x))`；全部 x 的差异查询应为 UNSAT。

机器阶段使用人工给定字节，不调用 lowering 产生 oracle。覆盖输入 0、1、`2^31`、`2^32-1`、`2^32`、`2^63`、`2^64-1`，并做全输入差异查询。分别读取 CF 和 ZF 验证原 bit31 与结果零，避免仅在随后 CMP 覆盖 flags 的程序上测试。计数 32、96、160 应按实际 masked 语义核对；可达计数 0、1、31、33、63、64、符号计数必须拒绝或在正式扩大语义后另立资格，本补丁不扩大。

变异控制应把逻辑右移换成算术右移、把结果位段换成错误范围、保持旧 ZF/CF、使用 wrong-width/memory/SAR/D3 其他寄存器编码，确认得到 SAT 反例或明确 unsupported，而不是同一错误实现彼此比较。

### C. 之后独立的完整工件链

需要完成真实 whole-program admission、exact original object/final ELF 绑定、同一 source/object/image 的五项实际 SMT obligations，并保留 unknown/timeout/失败。在正式工具发行接通前，源码单元通过不代表当前服务支持。

宽 `u64` 乘积比较的既有 proposal 是 34 static / 50 expanded 操作、五个源 shift、十个展开 shift；这只说明静态预算可能合格，不能推出 256 位联合输入的 SMT 成本可控。之后若执行有限 native workload，必须另冻结协议、明确资源与完整返回计数，不用有限样例替代 all-input proof。

当前宽 u64 原语仍未闭合。本轮没有 build、ELF loader/native 执行、HIA 服务请求、模型/NPZ/权重计算，也没有运行原恢复 metadata 审计。
