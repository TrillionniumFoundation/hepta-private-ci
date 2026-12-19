# 有限树递归 NDU 误差组合器：固定有理参考合同

状态：源码候选；未 AST、import、运行、调用 H 或改 ref。ROOT 独审和普通资源准入后才可执行。
源码 finite_ndu_residual_composer.py：Git b0c6f86768fcf54ba68b7035663de4dd96038672，331 行 / 17,807 B。
SHA256 3fba5be32646b0dd05684f7686c25dc580438b4aeb59122f2693573402dec84d。
依据已独审的 ede6eb63fba6fe03c3bdd53f271d8b64962bb329 式(8)–(9)；接口 e4f5f1b5e9f8a70fe171cd6c45f3faa9a4843894。
本候选落实接口中的有限树 aggregation 子项，不读取真实 critic、媒体、模型、连续内层报告或 owner 状态。

## 1. 计算的含义

终端 E_n⁺=β⁺、E_n⁻=β⁻；逐层计算
E_k⁺=r_k⁺+κ_k+Λ_k E_{k+1}⁺，
E_k⁻=r_k⁻+κ_k+η_k+Λ_k E_{k+1}⁻。
within_class_regret=E_0⁺+E_0⁻；full_class_regret=within_class_regret+Δclass。
这是给定数值的精确合成，不从局部 solver 的 small gap 推出 r、κ、β 或 Δclass。
真实策略近优结论仍须逐项满足原证明的共同目标、全比较域包络、可行提升及边界条件。
固定例的 synthetic SHA 只用于同一输入包内身份相等检查，不能认证事实或生成 capability。
报告始终 global_NDU_or_model_claim=false、owner_authorized=false、assumption_proofs_checked=false。

## 2. 输入域、绑定与 unknown

compose 的输入必须具有源码列出的精确字段；本次 main 只调用源内预固定例，不接受用户数据或外部 JSON。
绑定项 query、objective、critic_checkpoint、model、driver、noise、lifting、policy_class、boundary、grid 都是 64 位小写 hex。
每层、终端及 class_gap 的完整绑定必须逐字段等于顶层；query 是整个比较问题的身份，index 是层号。
该一致性门不验证 hash 所指对象是否存在，也不证明时钟、预算或权限在排队后仍然有效。
层数 0..16；层号必须是真整数且连续；Λ、r±、κ、η、β±、Δclass 和容差都非负。
已知数使用两个 canonical 十进制字符串 [numerator,denominator]，分母严格正，各输入整数 ≤256 bit，拒 bool/float/负数/Infinity/前导零。
null 是明确 unknown；字段缺失或类型错误是 DomainError。禁止省略后补零。
add、multiply 遇 unknown 保守传播，包括 0×unknown；这是保守报告规则，不声称零 Lipschitz 时不能另行证明更紧界。
assumptions 的八项仅允许 true/false/null。false 或 null 均阻止 conditional_tolerance_met。
arithmetic_tolerance_met 只比较已知合成数与容差；conditional_tolerance_met 另要求全假设声明 true、无 unknown/限额中断。
后者仍是“若声明成立则满足”的数值结果；本候选不验证任何声明，不能把 true 用作真实全局验收。

## 3. 固定解析例与拒绝例

各手算预期为源内独立常量，验证不调用第二个相同递推，也不调用既有 grid/连续 solver。
| 固定例 | E_0⁺ | E_0⁻ | 同类 / 加类差后总界 | 关键作用 |
|---|---:|---:|---:|---|
| two_stage_mixed | 37/24 | 99/40 | 241/60 / 253/60 | 非整数 Λ、全部项及容差 17/4 |
| boundary_cannot_be_omitted | 1/2 | 1 | 3/2 / 3/2 | 非零终端必须乘全路径 Λ |
| model_error_enters_both_sides | 2/5 | 2/5 | 4/5 / 4/5 | κ 进入两侧，超过 3/4 |
| selection_error_enters_once | 0 | 1/7 | 1/7 / 1/7 | η 只进入所选策略下侧 |
| class_gap_cannot_be_omitted | 0 | 0 | 0 / 1 | 有限类零界不替代全类界 |
| unknown_terminal_not_zero_even_with_zero_multiplier | null | 0 | null / null | 零乘子不擅自消除缺失 |
| unknown_model_bound | null | null | null / null | 缺模型界不伪零 |
| unknown_policy_class_gap | 0 | 0 | 0 / null | 同类已知与全类未知分开 |
| unproved_concatenation | 0 | 0 | 0 / 0 | 数值满足但条件门为 false |
| terminal_only | 1/4 | 1/4 | 1/2 / 1/2 | 零层边界 |
12 项域拒绝：负数、bool 分子、零分母、前导零、float 标量、Infinity、257 bit、缺 κ、objective 不匹配、bool 层号、17 层、未定类型假设。
逐例先写完整 input/result/expected 再断言；拒绝检查的已观察前缀进入失败 report，不抹去失败输入。

## 4. 预算和实际原件

普通 configured host desktop，固定 Linux x86_64 / CPython 3.12.3 / /usr/bin/python3.12；环境不符即失败，不换解释器。
正常显式 argv：-I -S -B -u、绝对源码路径、唯一源码 SHA；参数不承载科学输入。
H 请求候选：30 s、MemoryMax=256 MiB、CPUQuota=100%、nice=5。没有子进程、网络、模型、第三方依赖或 RNG。
内部共享 alarm/checkpoint 20 s；每进程 RLIMIT_CPU soft/hard=10/12 s、AS=256 MiB、FSIZE=1 MiB、CORE=0。
只缩到一个原 allowed CPU；记录 inherited/applied 限额及 nice。不会把这些设置称为物理 CPU 或内存预留。
compose 的总计数门 4096；输入/保留 Fraction 为 256/1024 bit，临时乘加也由输入、层数及固定项数有界。
若递推内触发 Limit，返回 unknown 的界及已完成 trace；若在解析前/解析中或外层触发，则保存 worker 失败前缀，不声称有完整组合结果。
固定案例成功时 15 文件：source.original.py、cases.json、10 个 case_XX.json、rejections.json、manifest.json、report.json。
最多 16 文件、每件 131072 B、全部已跟踪写入累计 ≤1 MiB；正常写入保留 64 KiB 给末尾原件。
1 MiB 是业务原件总门，不含正常 H 的独立持久 stdout/stderr；FSIZE 不被解释为管道日志限额。
输出目录 create-only；每写 fsync，失败 partial 保留并记录实际 fd size。计数/字节门在写之前检查，不删除或替换旧文件。
manifest 列出此前原件的 SHA/bytes/write_complete，明确不含 manifest/report 自身；后两者由 ROOT 正常收件另核。
进程 CPU/wall/RSS 是 pre-final-report 快照，最终 H 终态成本另记。hard kill、磁盘失败或 publication 错误可无最后 report；不能填零或自动重跑。
REPORT.passed 仅算术/域验收；最终 publication 失败返回 2 且 stdout passed=false，正常验收须同时有终态、完整原字与所有成员。
源在准备和完成验证后各读一次 SHA/版本，前后相同只是观测，不是只读 lease 或全系统依赖闭包。

## 5. 执行顺序和未闭合项

CREATE 只用当前正常 binary_write 的四字段，expected_version="absent"，不会创建或覆盖业务输出目录。
独立输出 /home/qian-qi/HeptaRuntimeTasks/ndu-finite-ndu-residual-composer-20261218-v1。
单次 normal PROCESS 由 ROOT 决定；未知结果只按原 job 读取，不另开 ID 试跑。
本候选不消费 Colab v2 的已收 24 原件，因此也不把其局部数值验收继承为真实 r/κ/β/Δclass。
后续若接真实 producer，须把相同 query/checkpoint/objective、域、边界、所选可行性和同时覆盖的原始依据填入另审接口；现阶段这些业务义务仍未闭合。
