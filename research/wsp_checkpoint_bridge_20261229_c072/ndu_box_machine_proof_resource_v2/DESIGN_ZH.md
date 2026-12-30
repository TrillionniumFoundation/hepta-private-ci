# 固定 NDU ELF 的独立全输入精化：执行前设计

## 目标与当前状态

本设计补充已实际运行的 NDU 单调性整数门。原 9,380 次 ABI 检查及 32 项 host 拒绝仍按其原来源保存，不在本次重跑。拟验证的是同一份最终 ELF 与同一份 primitive Core 在独立模型中的全输入返回、abort、内存与 SysV 状态关系，不重新生成、编译、链接、加载或调用被审 ELF。

本文件及 PROTOCOL 记录执行前设计。源码准备仅使用文本、AST、文件摘要与只读反汇编；没有导入 solver、启动 SMT 查询或执行 HIA。只有 root 完整读取冻结源码与协议后，才允许一次有界证明作业。未知、资源不足、超时、反例或输入身份不符均原样保留，不自动调参、重试或改证明分区。

## 旧检查器不能直接复用的原因

原 `hia_safe_core.py` 的 Core 闭集合只允许 `int.mul.wrap`，未允许 `int.mul.checked`；其独立解释器也缺该 checked 分支。原 `hia_safe_core_x64.py` 对 `F7` 只支持 `/2 NOT`，未支持本工件实际使用的 `/4 MUL`。原有两操作数 `IMUL` 的有符号溢出语义不能替代无符号 `MUL`。

固定 NDU Core 为 5 个 u64 参数、5 块、37 操作，其中 12 次 checked 乘法、1 次 checked 减法、1 次 checked 加法。已读实际最终字节包含 12 个 `48 F7 E1`，每次高半部在后续 TEST/JNE 中检查。其余编码、无环控制流、栈与 ABI 形式属于原检查器现有闭集。

新建独立 consumer profile `hepta.ndu-box.checked-u64-mul.supplied-elf.x86_64.v1`，不更改或 monkey-patch 原检查器。沿用原 ELF binder、基本理论、栈/内存/ABI 方法。三个复制函数仅有 `SEMANTIC_EXTENSION.diff` 展示的三处语义追加；复制的 constructor 与原字节相同。

## 唯一新增语义

对两个 u64 位向量 (a,b)，定义 128 位积

\[
P=\operatorname{ZeroExt}_{64}(a)\operatorname{ZeroExt}_{64}(b).
\]

因为 ((2^{64}-1)^2<2^{128})，此位宽含全部无符号乘积。Core checked 结果为低 64 位，高 64 位非零即 abort；不改成 wrap，不假定乘积提前有界。

机器 decoder 仅新增确切三个字节 `48 F7 E1`。解释器先读取旧 RAX、RCX，再同时写 RAX 为低半部、RDX 为高半部。CF 为高半部非零。MUL 的 ZF 没有定义，因此每个动态步骤使用新的任意布尔值；不能保留旧 ZF 或从乘积猜测它。实际后续 TEST 重设 ZF。原闭集只使用 CF/ZF 相关 unsigned/equality 条件，没有新增对未建模 OF/SF/PF/AF 的读取。

此扩展不接受其他 MUL 寄存器、宽度、内存或 prefix。独立 Core profile 又绑定唯一 canonical Core SHA，并限制具体函数、参数、块、操作和类型。因此它不是任意程序或整个 HIA 的新增通用资格。

## 五项义务与完整输入域

| 义务 | 要求 |
| --- | --- |
| caller_contract_nonvacuous | SAT |
| machine_memory_access_bounds | UNSAT |
| sysv_stack_alignment_and_preservation | UNSAT |
| all_inputs_reach_a_terminal_model_outcome | UNSAT |
| core_to_final_image_return_abort_and_caller_bytes | UNSAT |

前四个 violation 公式和最后的 return/abort/caller-memory 差异公式与原检查器一致。每项独立 Solver 使用同一剩余总期限，不重置 60 秒。保留每个实际 query 的完整 SMT2、SHA、大小、求解状态、耗时、unknown 原因及必要的原始 ABI 反例。第一项不符即停止，不追加分区或微型查询。

五个原始 ABI word 全部符号化，共 320 位。只假设原 SysV live-stack 条件：RSP 的非回绕可用范围、16 KiB 下方栈空间与入口对齐。**不得把 n、b、d、m、delta 的合法数值域作为 SMT 前提。** 因此非法 u64 值进入源码拒绝分支、返回 2 的行为也在覆盖范围内。`2` 不能当作 truthy 通过；原门只有 `1` 表示准入，`0` 表示域内未过不等式。

五项义务允许 Core 与机器具有相同 abort；“终态覆盖”包括 abort，不单独等于“所有输入都返回”。合法域算术不溢出另由已审原源码的整数上界说明：域内 (1\le n\le256,0\le b,m\le256,1\le d\le65535,1\le\delta\le256)，减法 (n-1\ge0)，各乘法中间量均受正单调端点界限制，left 最大 71,495,743,596,134,400，right 两项最大分别为 72,055,395,031,449,600 和 71,773,928,644,608,000，其和 143,829,323,676,057,600 小于 (2^{57})。这些是原解析算术界，不冒称本次额外第六个 SMT 义务已完成。

## 身份与载入边界

只接收原 Core 文件 SHA `fea99d354f9c46a94c1dbb68c55ec58dcf86e65c82fe1801dee147d656f971ea`、canonical Core SHA `a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9`、object SHA `7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce`、最终 ELF SHA `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f`。

协议逐件绑定五份新源码、原 checker 的 53 份声明源码、包入口、原实际对象/ELF/编译回执/资格来源以及已保留 Z3 4.15.4 的 Python 与共享库身份。新 loader 对每个实际导入的受审 Python module 直接编译刚校验的源码 bytes，不消费既有 pyc；旧源码仍原字节。标准库、Python 解释器和 OS 保留为信任基础。Z3 共享库是求解计算的实际 native 依赖，不称为“纯 Python 证明”。

已配置的 HIA native helper 或外部 Z3 环境选择会拒绝本任务，不静默清除或改变选择。任务内 audit 拒绝 subprocess、网络连接、Python mmap 和非固定 solver 的 ctypes 动态库打开。此 guard 用于核对本任务行为，不声称构成恶意代码安全沙箱。

## 有界执行与失败保留

一次新进程，`python -I -S run_proof.py --protocol-sha256 <已审精确摘要>`。输出目录固定为本包全新 `qualification/`，既有目录即拒绝，不覆盖或重放。

- 1 个现有允许的 CPU，nice 至少 10；512 MiB 地址空间上限，不提高更严格的既有限额。
- 共享 checker 期限 60,000 ms，从新 Theory 建立开始，包含 Core admission、ELF binding、模型构建、所有查询、留存和成功前身份复核。每项 query 只取得剩余时间。
- 整体 wall alarm 180 秒，CPU soft/hard 为 90/95 秒，单输出文件最多 16 MiB，五项 SMT query 合计最多 80 MiB。执行前要求输出位置至少 128 MiB 可用。
- 记录实际 affinity、nice、地址空间/CPU 限额、主进程 RSS 与 wall/CPU 耗时。这不是 cgroup OOM 计数；不制造未读取的 OOM 结论。
- 启动、query 完成与失败进度追加并 fsync。所有 query 与状态原样保留；极端进程硬终止时以实际工具终态和已留下的部分文件为准，不能承诺杀进程后还能生成最终 JSON。

多项式的最高总次数为 7，实际查询含 12 个 128 位乘法及 overflow 分支，非线性位向量可能困难。两个模型表达式相似可能减少工作，但未预运行，不能预测本次必定快速 UNSAT。资源不足或 unknown 只说明本次没有完整证明，不改写原 9,380 次资格，也不等于已发现组件错误。

## 完成后仍保留的限制

只有五项均满足预声明期望、期限未耗尽、固定输入未变，才能报告同一精确组件在独立模型中的全输入精化。Python 模型、独立 ISA 子集语义、ELF parser、Z3、动态 loader 与 nonreturning libc abort 合同仍受信任；不是完整硬件 ISA、整个语言、并发/故障/侧信道或任意调用者安全证明。

这也不证明调用者提供的 n、b/d、M、delta 真正覆盖模型/策略的概率律和值域，不把 binary64 的 0.1 自动等同精确 1/10，不改变固定律 SOCP 前提，不赋予模型编辑、交易或生产晋级权限。Checkpoint 质量、真实 ACT 标签和 NDU 收益的结论均不因此改变。
