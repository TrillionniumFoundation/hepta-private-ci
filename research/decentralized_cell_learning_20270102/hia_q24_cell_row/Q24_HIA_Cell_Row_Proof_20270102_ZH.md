# 有界 unsigned Q24 Cell row：HIA 原生数值单元与资格边界

## 1. 本轮实际完成的范围

固定五参数 Core 程序已经过已连接 HIA 工具的导入、Core 检查和真实 x86_64 ELF 发射；已有隔离研究配置对同一 Core、原始 object、最终 ELF 完成独立模型验证，错误 shift25 机器码被反驳。随后正版本执行了冻结的 113 个不同输入，全部完成预定有限检查。

已安装配置仍不支持本程序所需的 checked shift，因此连接工具的 `lowering_refinement` 和 `h_hia_evaluate` 准入没有闭合。隔离研究验证不改变任何安装配置、slot、权重或 Cell 采用状态。本轮没有真实模型训练、Cell owner 安装、收益采用、网络训练或 BP 对照。

原始源码、对象、ELF、完整 SMT 查询、失败诊断、运行日志和前后身份在 `NATIVE_ORIGINAL_EVIDENCE.tar.gz`；工具请求/回执在三份 `HIA_TOOL_EVIDENCE_*.json.gz`。完整成员清单另存 `NATIVE_ARCHIVE_MANIFEST.json.gz`。这些压缩文件保留原字节，格式化不会改写原运行。

## 2. 完整数值合同

令整数尺度 $S=2^{24}$。ABI 输入均为 `u64`，依次为 $x_0,x_1,w_0,w_1,b$。合法域为

$$
0\le x_i\le8S,\quad 0\le w_i\le S/2,\quad
w_0+w_1\le S/2,\quad 0\le b\le4S.
$$

合法输入返回整数 word

$$
Q(x_0,x_1,w_0,w_1,b)
=\left\lfloor\frac{w_0x_0+w_1x_1}{S}\right\rfloor+b.
$$

非法域进入 trap。Core 使用 `division_by_zero` trap code；当前 native ABI 只承诺不可返回的 libc abort，不保留不同 Core trap code 的可区分性。没有缩减五参数域，也没有删除最大 u64 等非法输入。

Core 的四个块依次负责逐参数界限、权重行和、计算、拒绝。只有前两层检查成功才能到达乘法。规范 source 为 `cell_row.core.json`，它与实际 SMT 输入的 canonical bytes 相同。

## 3. 受保护 wrap 算术为何与原 checked 算术等价

合法计算分支满足

$$
0\le P=w_0x_0+w_1x_1
\le (w_0+w_1)\max(x_0,x_1)
\le4S^2=2^{50}<2^{64}.
$$

两个单项乘积也分别不超过这个界。因而此分支内的 `int.mul.wrap` 没有回绕，与数学乘法及原 `int.mul.checked` 一致。权重行和计算最多为 $S$；后续两次 checked addition 同样不会溢出。固定合法移位量 24 满足 checked shift 的计数域，unsigned 右移等于除以 $S$ 向下取整。最终

$$
0\le Q\le4S+4S=8S.
$$

非法输入在乘法之前拒绝，不能利用回绕进入合法输出。原 invalid 块的 checked $0/0$ 与新显式 trap 都不可返回；本程序没有外部可见内存写。因此，以上是完整五参数数值/终止合同下的手工等价推导。

这项推导与工具状态分开：v002 的 checked divide/checked shift Core 等价检查实际 proved，shift25 负控实际 refuted；v003 改为显式 trap 后，现有对齐式 Core 等价检查返回 unknown，原因为 CFG/interface/ordered effects 不同，且没有调用 SMT。没有把该 unknown 改写成机器证明。

## 4. Lipschitz、量化误差与异步 Circuit 的连接

将输入、权重、偏置 word 分别除以 $S$。在一个固定参数版本中，理想仿射行

$$
F(u)=\alpha_0u_0+\alpha_1u_1+\beta,
\qquad\alpha_i=w_i/S,\quad\beta=b/S
$$

满足 $\alpha_0+\alpha_1\le1/2$，故在输入的无穷范数下

$$
|F(u)-F(v)|\le\tfrac12\|u-v\|_\infty.
$$

它把 Cartesian product $[0,8]^2$ 映入 $[0,8]$，所以异步混合旧输入仍在同一域内。此 $1/2$ 界不适用于把权重/偏置也作为可变输入的五参数联合映射；HIA 函数也没有强制相邻调用使用同一组参数。真实 Circuit 必须另外绑定参数版本，参数更新需使用 tracking 定理的漂移条件。

离散行本身不能称为 $1/2$-Lipschitz：取 $w_0=S/2,w_1=b=0$，输入 word 从 1 到 2，输出从 0 到 1，物理 Q24 距离之比是 1。

令 $P=aS+r$，$0\le r\le S-1$。实际物理输出与理想行之差为

$$
Q/S-F(u)=-r/S^2,\qquad
\eta\le(S-1)/S^2<1/S.
$$

因此可以接入既有异步证明中的有界扰动项，但必须按所选范数换算误差单位。记逐坐标物理误差上界为 $\varepsilon_i$，本单元为 $\varepsilon_Q=(S-1)/S^2$。

若整个固定 Circuit 另已满足未加权无穷范数下的共同收缩界 $q\le1/2$、有界 delay、公平更新及其余域条件，而且各行 $\varepsilon_i\le\varepsilon_Q$，其物理无穷范数的渐近误差底至多

$$
\eta_\infty/(1-q)\le2\varepsilon_Q<2/S,
\qquad\eta_\infty=\max_i\varepsilon_i.
$$

对于一般正坐标度量 $v_i>0$（区别于行参数 word $w_0,w_1$），必须使用

$$
\|e\|_v=\max_i |e_i|/v_i,\qquad
\eta_v=\max_i\varepsilon_i/v_i.
$$

若完整系统在这一度量下满足共同收缩界 $q<1$ 及同样的异步前提，则归一化误差的渐近上界为 $\eta_v/(1-q)$，坐标 $i$ 的物理误差上界为 $v_i\eta_v/(1-q)$。只有明确采用 $v_{\min}\ge1$ 的归一化、各行 $\varepsilon_i\le\varepsilon_Q$ 且 $q\le1/2$ 时，才能对这个归一化范数也写出数值 $<2/S$；其物理坐标界仍要乘 $v_i$。整体放大度量权重只改变规范误差的数值，不改善物理坐标误差保证。

一个可直接计算的反例是自环 $w_0=S/2,w_1=0,b=1$ word：实际 word 映射为 $z\mapsto\lfloor z/2\rfloor+1$，word $z=1$ 是固定点；理想物理映射的固定点是 $2/S$。实际物理误差为 $1/S$，但选度量 $v=1/4$ 后归一化误差为 $4/S$，已大于原先误写的 $2/S$。这是一项解析反例，没有增加 native 运行或有限样本计数。

这里没有从单行运行推出全网的收缩、调度、故障恢复或学习能力；这些仍需对应 Circuit 的合同和证据。

## 5. 实际验证链及保留的失败

| 阶段 | 实际观察 | 适用范围 |
| --- | --- | --- |
| v001 导入 | 自定义 trap code `q24_domain` 不被接受；三次失败耗尽该 context 的 candidate 预算 | 原诊断和后续 budget 拒绝原样保留 |
| v002 Core | 正 shift24 等价 proved，shift25 refuted，均 Core admission proved | 原 checked 算术程序 |
| v002 native | ELF 发射成功、encoding_check proved；lowering_refinement 因 `int.mul.checked` unsupported | 没有运行 native 工作负载 |
| v002 evaluate | 一次错误混入 baseline receipt 被拒绝；修正后因缺少 exact proved lowering_refinement 被拒绝 | 没有删除 required claim |
| v003 installed native | wrap 乘法改写后，仍因 `int.shr.checked` unsupported；零 SMT 查询 | 原安装 gate 继续拒绝 |
| v003 isolated positive | 既有 `ce99.checked-shifts.r1` 配置对精确 Core/object/final ELF：smt_validated、complete、ok | 独立 Python 模型和已识别 Z3 的条件结论 |
| v003 isolated negative | 正 shift24 Core 对错误 shift25 object/ELF：refuted | 错误机器码没有被执行 |
| finite001 | 原 113 输入完成；源码/输入/隔离 checker/安装源码前后均不变 | 有限功能执行，非安装/采用资格 |

隔离配置来自已有研究实现，完整复制 311 个文件并逐字核验；本轮没有重复发明 checked-shift checker，也没有把它安装到 connected profile。验证使用原 object 和最终 ELF，没有重新发射一个替代物来充当被验证对象。

正例有 7 条 Core terminal paths、6 条机器 terminal paths、186 条解码指令；最大模型栈使用 464 字节。非空条件 SAT，3 项结构/安全义务 UNSAT，最终 refinement 的 3 项分区结构检查及 42 个全交叉终态格子全部 UNSAT，共 49 次实际 SMT 查询。各原始查询保留在归档内。

负例在 `terminal_pair_06_00` 得到 SAT。具体 ABI word 为 $(0,8S,0,S/2,4S)$：正确结果是 $8S$，错误 shift25 结果是 $6S$。原模型与反例文件中的大整数由 Python 精确保留，未经过 JavaScript Number 重新编码。

信任条件包括独立 Python Core/x86/ELF 模型、canonical verifier、Z3 4.15.4、SysV AMD64 调用合同、可用 16 KiB 栈、检查后的 ELF 映射与不可返回的 libc abort。没有完整 ISA 的内核级证明、Python checker soundness 证明、并发/信号/硬件故障/计时/侧信道结论。

## 6. 113 输入的实际执行与成本口径

有限运行复用未修改的 `hia_agent_runner.run_native_batch`：owned child 内对字节重新计算哈希，用 sealed memfd 加载，并核对实际 loaded symbol 映射；父进程检查 artifact、case 数、warmup、repetitions 和返回观察。正 ELF 的 SHA256 为 `847d61e1ea5d077dd15a7f3f0f2acc99c9fe10a21572b124c4de098ecb6a1098`。

- 100 个不同合法输入：每个 1 次预热、8 次计量；完整报告记录 800 次计量调用，所有返回值和任一轮 mismatch 标志均正确。
- 13 个不同非法输入：每个按同样 9 轮分别提交一个 owned child；117 个进程均观察到 SIGABRT、终止确认。该观察不单独证明已进入目标函数，也不区分精确触发的 guard 或 Core trap code。
- 全局 native 阶段预算保持 60,000 ms；每次子进程只能使用剩余预算，没有延期。成功完成条件也检查整个 native 阶段不超时。
- 512 MiB 是每个 child 的 RLIMIT_AS；它不表示整个 harness 的 RSS 上限。监督作业另设 512 MiB MemoryMax，二者含义不同。
- native 阶段为 23.300109728 s；harness 报告计算前的总阶段为 23.608542810 s；外层完成进程及日志收集为 23.719021917 s。超时清理可以越过 60 s，但那种结果不得标 complete。
- 合法输入的 800 次计量合计 1,617,030 ns，计时包含 ctypes FFI；它不包含 worker 创建、加载、快照和所有报告写盘。harness 的 total_elapsed 也不含最终 RESULT 写盘。
- 本轮没有执行旧 divide ELF 进行匹配性能比较，没有证明 shift24 加速；外部服务/能源/机会成本不完整，不能称净收益或 proof-of-useful-work 奖励依据。

原作业 `1a2d6674ab6-2493-1c14` 的 authoritative state 为 succeeded/exit0，没有自动重试、超时、取消或日志截断。实际 argv 使用 pinned Python 的 `-B -E -s` 且没有 `-O`；原运行没有另记录 sys.flags，不补造该历史字段。

## 7. 独立审查后的单独源码适配

独立审查确认了原字节绑定、owned runner 和预算递减，同时指出可复用驱动依赖 assert，应显式拒绝优化解释器。当前 `finite_native.py` 在参数解析和任何 root/输出效果前，以普通 if 拒绝非零 `sys.flags.optimize`。

原 finite001 源 SHA256 为 `1d57d22293c866383b3252a79faff0710b9ab71b1624ae35157ef17d59cb4a3e`；加 guard 的发布候选为 `5ff06a896e2d5dd2cfabee9a66eb5fd47aecd8670a3824bf661ecff8f2bbc43d`。去除唯一新增 guard 后 AST 完全相同。新的 `-O` 负控在创建 root 前以明确错误退出；这项检查没有执行任何 native 程序。原 113 输入没有重跑，也不把原资格改记为新源码实跑。

完整审查和适配记录分别在 `HIA_FINITE_NATIVE_SOURCE_REVIEW_001.json`、`FINITE_SOURCE_ADAPTATION.json`；若仓库格式化改变当前源码，另见 `FORMATTING_RECEIPT.json` 的前后身份，不改变归档原件。

## 8. HIA 的实际价值与仍未闭合的边界

这个例子证明 HIA 已能在一个受限数值任务上产出真实原生代码，且既有隔离验证器可以对保留的最终机器字节给出模型内全输入结果，再由独立有限执行发现实际运行问题。它为 Cell Circuit 提供可明确界定的数值、错误和执行合同。

后续生产接线仍需要合格的新安装 profile、固定 checker/solver/tool 身份、fresh owner 权限、Cell 参数版本绑定和实际安装/撤销路径。本轮没有这些采用动作。当前程序只处理两输入、非负权重、非负偏置和有界 unsigned Q24；不能推广成任意 signed head、全模型优化或 BP 的全面替代。

继续核验时，应在新的隔离目录使用归档原件与明确的新运行编号。原 `proof-001`、`finite-001` 及其 hash 不得覆盖；原 driver 对既存输出目录会拒绝。重复同一 113 输入也不能扩大独立工作负载或真实训练样本数。
