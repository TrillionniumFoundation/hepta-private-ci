# 从 HIA 时间步到固定原生算术的独立复核

核验对象为 [temporal.hepta](../../tools/hcsn/temporal_hia_20261229/temporal.hepta) 在 40 字节借用上限下导出的单个 Linux x86-64 共享对象。我们重建了 21,920 字节的文件，摘要与[上一轮本机及服务比对](../hcsn_temporal_hia_20261229/NATIVE.json)相同。检查器只接受这一份文件和固定源码，检查时不载入或执行它。这里的解释受限于这一组算术和数据移动，不能推广为编译器、完整 ISA 或服务的资格。

## 核验结果

|对象|实测|
|---|---:|
|完整代码段|11,987 字节，1,926 条指令|
|源码与目标对应|295 个操作，13 个终结符，全部有定位|
|条件与目标|6 个块出口条件，212 个目标，其中 152 个到陷阱|
|并行传参|74 个字，临时区 17 个字|
|局部验证|299 组共 798 项，每组先 SAT 再 UNSAT|
|错误算术模型|6 组均有反例，6 组都能在到达该源操作时取到相同操作数|
|复跑|8 项单测通过，两次独立导出 305 份 SMT-LIB 查询逐字节相同|

[CHECK.json](CHECK.json) 保留每组命题的摘要、位置、项数、求解结论与全部对照。[REACH.json](REACH.json) 保留两个同输入、不同输出长度的源级实例。输出长度 23 时在第一个检查处结束。长度 24 时，前态零、驱动负一、时间常数一、步长 4,294,967,295，运行完整的 130 轮。负驱动的高位需要模加，除数低字为零时，还能实测首轮严格小于与小于等于的差异。六项反例只替换被检验的局部关系，固定文件与实际指令均不变。它们证明局部检查能区分错误语义，不能把每处局部差异都解释成最终决策变化。

## 核验怎样衔接

1. [限定读取器](../../tools/hcsn/int01_xproof_20261229/decode.py)检查文件及代码段摘要、符号、唯一执行段和重定位落点。独立识别的地址、长度与规范化后的指令逐条和 GNU objdump 2.44 对照。
2. [对应器](../../tools/hcsn/int01_xproof_20261229/locate.py)从既有 SSA 读取器获得块、操作和参数。独立分配局部字、借用对和转移暂存字。逐段匹配序言、读写、终结、陷阱和外层入口。每条目标指令必须被唯一覆盖。块转移先用源槽序号作为互相独立的符号值，经暂存复制后核对所有目标槽。对除法自环也做同样核验。
3. [局部语义](../../tools/hcsn/int01_xproof_20261229/semantics.py)在每个操作起点仅给出其输入，分支遍历中跟踪所需寄存器、进位、零标志及单次外部访问。证明路径覆盖、陷阱谓词和结果一致，另核对八字节大端读写、地址提升、规范布尔数、三处左移不丢高位与外部入口的 29 条路径。入口先判长度上限，再判非空区域的指针与加法，最后判重叠。在分派成功时返回内核结果的低 32 位。主程序中借用长度仍须依次为 40 和 24。
4. 归纳依赖[源级义务与证明](../hcsn_int01_proof_20261229/README.md)。入口的四个参数字给出第一块的槽值。对应器验证每个非终结操作只可写指定目标或允许的字节区，所有后继操作用经检验的结果。并行转移保持新块形参值，按源程序的迭代次数推进。三处左移的输入上界分别为 2 的 28 次方、2 的 32 次方减一、2，来自有效驱动、低字掩码和商范围。源码证明给出合法路径不会执行陷阱。局部验证将到达陷阱视为停止，不对外部陷阱例程作进一步主张。

依赖项包括手写的受限语义、匹配和归纳衔接、Z3 4.13.3.0、加载和 ABI 约定、执行期间有效独占且稳定的内存、充足的栈及隔离的内外帧。内核帧 3,024 字节，外部入口帧 48 字节。没有证明操作系统调度、信号中断、物理地址可写、机器码全语义、恶意宿主或崩溃原子性。外层形式证明服务的 lowering 状态未改变。需把[真正的 HIA 执行测试](../hcsn_int01_hiaexec_20261229/README.md)和[跨进程完整交接](../hcsn_int01_handoff_20261229/README.md)作为单独证据。

## 重放

从本分支仓库根运行，使用前次固定的 [Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)并将其 hepta 包所在的父目录置于 PYTHONPATH。若共享对象摘要不同，检查器明确拒绝。仅临时目录接收编译物和导出查询。

~~~sh
set -e
export REPO_ROOT="$PWD"
work=$(mktemp -d)
export TEMPORAL_ELF="$work/trace.so"
python3 -B - <<'PY'
import os
from pathlib import Path
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_core_api import build_core
p=Path(os.environ['REPO_ROOT'])/'tools/hcsn/temporal_hia_20261229/temporal.hepta'
job=build_core(assemble_program(p.read_bytes()),Path(os.environ['TEMPORAL_ELF']),
               backend='native',kind='shared',
               foreign_buffer_exports=(('temporal_v2_step_be',40),))
if not job['ok']:raise RuntimeError('compile failed')
print(job['artifact_sha256'])
PY
T=tools/hcsn/int01_xproof_20261229
python3 -I -B "$T/test_proof.py" -v
python3 -I -B "$T/audit.py" "$REPO_ROOT" "$TEMPORAL_ELF" --export "$work/smt"
python3 -I -B "$T/reachable.py" "$REPO_ROOT" "$TEMPORAL_ELF" "$work/smt"
sha256sum -c research/hcsn_int01_xproof_20261229/SHA256SUMS
~~~

