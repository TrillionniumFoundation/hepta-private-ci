# u128 预算内核：隔离的 checked-shift 独立验证候选

## 1. 范围、身份与现有证据

本包研究的是函数正确性与 Core 到实际 ELF 字节的翻译验证。它不授予
执行、发布、采纳或生产 profile 权限。已安装验证器、已有 profile、原来
`unsupported` 回执以及原始 u128 机器码全部保留。

新候选必须显式指定 `profile_version="ce99.checked-shifts.r1"`，其 supplied ELF
profile 名称为
`hia.research.ce99.unsigned-acyclic-scalar-checked-shifts.supplied-elf.x86_64.r1`。
整数 1、2、3 的旧 profile 路由未扩展；默认机器解码也不接纳新增 D3 指令。
它位于任务自己的目录中，未替换安装。候选只接受 primitive v8、一个函数、
无借用内存的 unsigned scalar 参数/结果、至多 trap effects，以及原有
16 blocks / 64 operations / 6 ABI words 等有限预算。新的变化为 unsigned
checked left/right shifts 及其实际 64-bit CL-count 机器形式。

固定的已安装源码：

| 文件 | SHA256 |
|---|---|
| `hia_safe_core.py` | `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78` |
| `hia_safe_core_x64.py` | `dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9` |
| `hia_program_runtime.py` | `db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0` |
| `hia_program_native.py` | `6af8724c9127b1357ec1d3906f5d5e0a732736fb8f5361b0237c82612dfc592c` |
| `hia_safe_core_partitions.py` | `402e96f818070b4851875636a0c2282047e333bfea474c00051ad7ecb9e12f8a` |

实际包位置末尾是 `hepta/hepta/`。最初一次只读定位少了一层目录；这不证明
安装消失。随后读取安装自己的 `pyproject.toml` 与虚拟环境，实测 Python 3.12
环境中的 Z3 版本为 4.15.4。绑定 SHA 为
`47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61`，
动态库 SHA 为
`56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3`。
具体 Python 小版本、全部源码与实际报告均由运行记录保留。

原 u128 输入没有重编译：Core SHA `412e6a6c0ff2b44c46d5c2ecee7ce4c28b728c90cdf910020106de7d7426f0e4`，
object SHA `6cb8f361eab4b5b70c1edb0e7d9bf8d4034e58b3d69e77b80e95be9a4faa9ea7`，
final ELF SHA `0c454951f1c7afda4eab72789425b807e49f0c8d939c24c89c3b110afc5f1381`。
提取器逐项核对原 48-artifact 归档的 manifest、实际字节摘要与 artifact ID。

## 2. 两个实际缺口

原 Core 含两个 `int.shr.checked`，分别用于除以 `2^32`、`2^31`；还含一个
`int.shl.checked`，用于乘以 `2^33`。旧独立 Core whitelist 在首个右移处
返回 `E_HIA_SAFE_CORE: operation lies outside Safe Core: int.shr.checked`。

实际 object 的三个 shift 以 `48 d3` 开头，文件 offsets 为 327、469、512。
已安装独立解码器只支持 C1 immediate-count 形式；原生 producer 即使面对
Core 常量，也先把 count 放入 RCX，再生成 D3 /4 或 /5。因此仅增加 Core
whitelist/参考值会遇到第二个独立解码缺口。

候选把两项扩展一起明确版本化。D3 解码必须是 REX.W、register operand、
group /4 或 /5，拒绝 32-bit、memory、SAR/rotate、未知前缀以及不完整指令。
REX.B 可扩展目的寄存器。原来的其他 instruction profiles 不自动获得该能力。

## 3. 精确 Core 语义

令 `w` 为值类型的位宽，`a,b` 为 ABI 归一化后的 unsigned 值，满足
`0 ≤ a,b < 2^w`。候选接纳的数值宽度为 8、32、64；`usize` 为 64。
canonical opcode 合同要求两个操作数和结果具有同一 integer type。

若 `b ≥ w`，两个 checked-shift 操作均终止为 abort。否则：

\[
\operatorname{shr}_w(a,b)=\left\lfloor a/2^b\right\rfloor,\qquad
\operatorname{shl}_w(a,b)=a2^b\pmod {2^w}.
\]

这里 checked 检查的是 count。合法 count 下，左移丢弃高位是既有 HIA
语义，不额外触发算术溢出。安装的 `hia_program_runtime.py` 238–242 行
明确先检查 count，随后左移调用 wrap；`hia_program_native.py` 372–376 行
明确比较完整 count 与类型宽度，再发出 CL shift 并归一化结果。

参考模型独立使用 unsigned `UGE` 表达 abort 条件，并在路径中保留原有
abort/return 分离。它没有调用 producer 的执行函数。结果用 64-bit
bitvectors 表示，随后按结果类型归一化。对窄参数，ABI 高位先依既有合同
归一化；例如 u8 count 的原始 ABI word 256 表示 count 0。这与 u64 count
64 必须 abort 是不同的已声明类型条件。

## 4. 实际 D3 机器语义与 flags

令机器指令前的目的寄存器为 `R`，RCX 为 `C`，有效 count 为
`c=C mod 64`。64-bit D3 的值结果为：

\[
V_L=R2^c\pmod {2^{64}},\qquad V_R=\lfloor R/2^c\rfloor.
\]

若 `c=0`，结果与已建模的 CF、ZF 均保持。若 `1≤c≤63`：

\[
ZF=[V=0],\quad
CF_L=\lfloor R/2^{64-c}\rfloor\bmod2,\quad
CF_R=\lfloor R/2^{c-1}\rfloor\bmod2.
\]

先读取旧 `R` 与旧 `C`，再写目的寄存器；这样 `SHL RCX,CL` 也使用旧 CL。
这些是该有限模型会观察的两个 flags。解码器仍拒绝读取其他 flags 的条件码；
没有把本次扩展说成完整 x86 flags/ISA 证明。

Intel 的官方 SDM 说明 64-bit REX.W count mask 为六位、zero count 不改
flags、CF 保存最后移出的位。来源：Intel SDM Combined Volumes 090，
SAL/SAR/SHL/SHR 条目，PDF pages 1889–1890：
https://cdrdv2-public.intel.com/874240/325462-090-sdm-vol-1-2abcd-3abcd-4.pdf#page=1889
（2026-12-29 读取官方来源；报告无长篇原文复制。）

Core 的完整 count 检查必须独立成立。例 `a=123,b=64,w=64`：Core abort，
未经 guard 的 D3 把 count 当作 0 并返回 123。因此硬件 mask 不能替代
checked-shift guard。负例在保持 object/final relocation 一致时删除真实
count guard，由独立全输入验证器寻找这个语义差异。

## 5. u128 预算推导的连接

令 `delta=a+2^32 b`，其中 `0≤a,b≤2^32−1`。定义 `t=ab`、`aa=a²`、`bb=b²`，
以及 `tlo=(t mod 2^31)2^33`、`thi=floor(t/2^31)`。于是

\[
delta^2=aa+tlo+2^{64}(bb+thi).
\]

取 `plo=(aa+tlo) mod 2^64`、`carry=[plo<aa]`、`phi=bb+thi+carry`，则
`delta²=plo+2^64 phi`。由于 `bb≤2^64−2^33+1`、`thi≤2^33−4`，
`bb+thi≤2^64−3`、`phi≤2^64−2`，两个 checked add 的中间值都不会溢出。
`t mod 2^31≤2^31−1`，所以 shift-left 33 的结果也确实位于 u64 范围。

`newlo=(lo−plo) mod 2^64`，`borrow=[lo<plo]`。先检查 `hi−phi`，再检查
减 `borrow`，恰好在原 u128 预算小于 `delta²` 时 abort；否则返回
`newhi·2^64+newlo=hi·2^64+lo−delta²`。参数 `part` 只在全部检查之后选择
输出 limb。调用者用相同只读输入调用两次时，两个调用具有一致的充分性判定。
不存在第一次调用写状态后第二次才失败的部分更新。

这段数学连接保留原 full-u64 delta 范围。此次新工作验证的是固定 Core 的
新独立 lowering 模型；原先的 130 个实际 native 病例属于历史执行证据，
不会改名为本次重跑。

## 6. 资格设计与未知结果的处理

`test_checked_shifts.py` 使用 Python 大整数乘法/整除作为 Core oracle，
覆盖类型边界、所有代表性合法/非法 counts、随机 64-bit ABI 高位；机器
模型用 bit extraction/concatenation oracle，对每个有效 count 核验任意
64-bit 输入的结果与 CF/ZF，还核验 RCX alias 和明确拒绝的编码。
测试实际使用安装的 pinned Z3 虚拟环境，不能用系统缺包假装通过。

`validate_artifacts.py` 保留首次 monolithic 尝试。原 u64 回归通过；原 u128
在 60,000 ms 合同内完成 caller/nonvacuity、memory、SysV 与 terminal
coverage 四项，最后 return/abort/caller-bytes obligation 返回 unknown/timeout。
这个结果不是证明。首次 driver 的完整 linked-text 搜索还触发一个测试工具
错误，因为 object 的 CALL relocation 字段与 final image 不同；该错误、
原源码和完整日志均保留。

`validate_artifacts_v2.py` 对该具体问题使用既有
`terminal-cross-product.v1`，保留同一个 60,000 ms 总 deadline、原四项
obligations 与全部 ABI 条件。它检查完整真实 outcome 笛卡尔积的 coverage、
两侧路径不相交性和每一个 cell，不删 unreachable/abort cell，不由用户
提供谓词。已有上限为两侧各 32 terminal paths、最多 256 cells、三个
structural queries、总 SMT 文本 64 MiB。此策略源码未修改。

V2 的负例编辑根据实际 ELF section offset 定位各指令，明确避开四字节
CALL relocation 字段，逐项保留编辑前后 bytes；每个负例随后重新经过
独立 object/final binder，不能依靠单纯 hash 不同制造语义测试成功。

最终真实结果以各 `RESULT.json`、`RESULTS.json`、原 SMT2 与 result JSON 为准。
任何 unknown、未完成、counterexample 或工具失败均完整保留，不改称 pass。

## 7. 仍需区分的结论

即使固定 u128 的新 profile 查询全部 UNSAT，结论仍以被识别的 Python
Core/x86/ELF 模型、canonical Core verifier、Z3、合法 caller stack 与
nonreturning libc abort/loader 合同为前提。它不是完整硬件 ISA 的 kernel
证明，不证明任意 HIA 程序、任意并发、side channels 或资源耗尽行为。

本包可供维护者审阅独立新 profile 的实现与证据。把候选接入生产的发布、
策略登记、准入测试和所有权审核仍是后续独立动作。研究回执不会自动替换
已有 HIA agent gate，更不改变 Chain 的源谱系发布条件。
