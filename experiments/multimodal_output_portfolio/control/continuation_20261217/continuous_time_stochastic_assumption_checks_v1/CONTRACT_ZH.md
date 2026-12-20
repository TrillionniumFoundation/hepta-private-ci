# 单次精确假设反例验证合同

## 固定目标与准入

本任务独立于旧 continuous_time_ndu_scaling_v2，只检查冻结 VECTORS_ZH.md 的四个 dyadic h、五个面板和36条主 case。主文及完整误差证明按 INPUT 的完整文件 SHA 绑定。科学执行唯一人为 ROOT；作者仅静态写文件与不可变 Git blob，不运行源码、AST、compile、import、R、模型、求解器或 H。

INPUT 使用固定 schema/state/menu/scope，stdin 与 INPUT.json 原字节相等，最大16 KiB。程序核本源、主文、附录、向量说明、新预算、合同、原预算、精确解释器与 INPUT 全文；输入必须为稳定常规文件，无符号链接，全部结束后原字节 postimage 再核。

解释器固定为已用 CPython 3.12.16，使用 -I -S -B。源码仅使用 Python 标准库。程序不 import 项目源、不调用 old runner、不读候选头或原 catalog。所有科学量为 Fraction；浮点只用于 CPU/wall 计时报告。Python 文件没有 __future__ import。

## 固定工作量

每 h 主 law7条、条件 law2条，合计36条 law、88原子槽位。主 case36条，分别 A8/B8/C4/D12/E4；其中24条写 CASE_CHECKS.json、12条写 SCALE_CHECKS.json。全部36条 law 的原始值、概率和矩写 VECTORS.json。条件 law 与主 law 的计数明确分开。

固定 guard 菜单为：4个 h、28主 law、8条件 law、36完整 law、88归一项、352原始矩项、88绝对三阶项、88中心方差项、72两两方差项、72方差一致性检查、8同矩比较、4 reset、12尺度、4非单调对、36主 case。源码的 CAPS 逐项限制并在完成时逐项取等；checks 是动态检查总数，不伪称 Fraction 内部算术总次数。

本次 inverse、模型、LP、随机数、项目科学 import 均为0。没有新增更小 h、随机 mark 搜索、Monte Carlo、迭代求解或隐藏候选选择；α/h 只在固定反例面板出现，不被接纳为实际可行训练模型。

## 资源预算

沿用已核验 CT2 的资源数值：全部面板共享工作 CPU10秒/wall20秒；封存总 CPU12秒/wall24秒；alarm25秒；RLIMIT_CPU 15/16秒；AS128 MiB；单文件1 MiB；总输出2 MiB；NOFILE64；CORE0；单核、nice≥15。计时在标准库导入前开始且不重置。读取原 CT2 BUDGET 并逐项比较数值，不能为新菜单增限。

继承系统更严限制时取最小值，不放松。未宣称 cgroup 或外部 watchdog 已配置。程序内部工作门、OS limits 和实际 ROOT 启动/终态共同构成执行记录，静态 PROCESS 不等于已启动。

## 输出和正常判定

输出目录固定新命名空间 actual_one，启动时必须不存在。仅写八件：

1. ADMISSION.json：输入原件、runtime、完整菜单和 caps。
2. VECTORS.json：36条原始/条件 law 的原子、概率、一至四阶矩、绝对三阶矩及三种方差公式。
3. CASE_CHECKS.json：24条 A/B/C/E 有理值和对应解析恒等式。
4. SCALE_CHECKS.json：12条 α固定/乘h/除h 的罚项及充分门状态。
5. PROOF_MAP.json：实际有限检查与解析定理范围，不把有限点升级为随机全局证明。
6. RESULT.json：主阶段状态、计数、scope。
7. RECEIPT.json：原件 postimages、真实 CPU/wall/RSS、runtime 和计数。
8. MANIFEST.json：前七件完整 bytes/SHA/Git，明确不自包含；stdout 另报全部八件总量。

仅当真实进程 exit0、status 为 COMPLETE_EXACT_STOCHASTIC_ASSUMPTION_COUNTEREXAMPLES、publication_complete=true、八件完整字节和 manifest 都核验时，才算该固定有限检查正常完成。RESULT/RECEIPT 的 checks 是主阶段快照，封存的 need 检查可能继续增加；科学菜单各计数必须完全一致。用户可审的充分证据包含具体有理结果，不只 PASS。

## 失败前缀

准入/公式不符给 REJECTED_INPUT_OR_FORMULA；工作时间、内存等给 UNKNOWN_RESOURCE_PREFIX；IO 或实现异常分别保留 UNKNOWN_IO_PREFIX/UNKNOWN_IMPLEMENTATION_PREFIX。在已拥有的输出目录内，尽可能保存已观察的部分 law/case，再写结果与 receipt。未拥有目录、写入未完成或封存超限则 stdout 为 UNKNOWN_PUBLICATION_PREFIX。OS 硬终止可能没有可封存前缀，须保留实际终态，不伪造成功。

没有失败后增加预算、减小菜单或同身份自动重试。不能因 stdout 主阶段曾 complete 而忽略 publication failure。任何实现修复均另建身份与合同，旧失败文件保留。

## 结论边界

有限精确检查验证的是向量公式和反例，不是实际模型 law 的经验验证，不证明 viscosity 比较/存在、资源/质量边界一致性、encoder Markov 性或共享网络全局最优。旧20个确定性 case、原 κ/guards、已接收 lower/upper 及 Git 历史均不替换。理论中的渐近结论来自已冻结主文/附录的解析证明。
