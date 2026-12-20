# 固定零 LP 核验合同

唯一目的：证明拟议的全部 320 条同-reach sibling coupling 不等式已由原 160 条 alias/feature_alias 等式蕴含，并确认当前已接收的上界/下界保持原身份。

ROOT 是唯一 launcher。此目录为新身份；此前任何源、输出或失败前缀不得覆盖。源码在静态准备期未执行、未 compile、未 AST、未 import。正常 Git blob 全文回读只验证文本交付。

## 固定输入和执行

INPUT.json 固定九件原件：原 ZIP、COUPLED_MATRIX、原独立 matrix audit REPORT/FINAL、已正常 variance-dual-transport LP_SYSTEM、原 root-variance ROOT_NORMAL/RESULT、新 shared90 strict-real ROOT_NORMAL/RESULT。每件 bytes/SHA 在源中再次固定。源自己的完整 bytes/SHA 在 INPUT 中固定，ROOT 执行前须全文读源并核全部十针。stdin 必须逐字等于磁盘 INPUT。

PROCESS.json 的唯一 exec_command_request 为可执行请求。使用固定 Python3.12.16 的 -I -B -u 模式，stdin 输入完整 INPUT。不接受后台 H、GPU、网络调用或任何 project import。没有 SciPy/NumPy，没有科学重求值；Fraction 只做已有行、固定整数证据和已有上下界的有理检查。

输出目录 actual_one 必须尚不存在。资源上限与前续有限包相同：25 CPU 秒/40 wall 秒工作，28/43 秒封装；RLIMIT_CPU30/31、512MiB AS、1MiB单文件、64fd、core0、45秒alarm、一个允许CPU、nice≥15。核验器独立选择当前允许集合的最小 CPU，记录实际 affinity 由 ROOT 执行上下文审查。

## 固定菜单

16 archive members；72 physical nodes；32 sibling pairs；2344 base rows；3856 saved current LP rows；232 retained E；2112 retained F；280 already-existing root Lipschitz rows；64 child flow rows；160 exact alias equalities；320 signed redundancy directions；3 unchanged profile links。完整菜单必须全部等于这些次数，不能删去失败的 context、action、profile 或符号方向。

新 LP、训练、搜索、R、inverse、exp/tanh、F32 数值解码、模型及 project import 均为零。仅检查 F32 exponent 位的有限性和原始字节，不进行浮点执行。

## 成功与失败

成功需原进程正常 exit0，状态 COMPLETE_SIBLING320_REDUNDANCY_AND_UNCHANGED_BOUND_LINK，全部八件输出和 manifest 完整，并由 ROOT 独立核完整字节后写正常接收证明。生成器自行保存的 complete 或布尔值不是独立证据。

全部输出：
ADMISSION.json、FEATURES.json、REDUNDANCY.json、SYSTEM_CHECK.json、BOUND_CARRY.json、RESULT.json、RECEIPT.json、MANIFEST.json。

任何原件失配、错误、不全菜单、时间或文件限额都输出 UNKNOWN；保留可见前缀，不自动重放、不加预算、不改阈值。新核验失败不否定也不替换先前已正常接收的 upper/lower。

## 不做的科学宣称

P 与 P 加 320 行完全相同，objective 不变，最优目标不变。本包没有新上界改善，不能把数值重优化舍入差异包装为共享耦合进展。新 strict lower 保持 ROOT a3bac8 已接收的身份，原 upper 仍来自 root-variance 包。无需为此重求 LP。

后续不同 reach 或 root 子集 TV 研究另立新身份、完整证明和有限请求。本合同不授权其执行或把它们预填为成功。

## v2 输出表示修复

v1 原进程761e4a→45828→c49a34以exit1结束，只有ADMISSION前缀；主体状态文字不作为完整成功验收。v2 保留全部源逻辑和限额，仅将 FEATURES 中重复的完整 public history 字符串改为每个已核原字节串的长度、SHA256及已有的同键判定。原 archive 与原字节比较、全部节点的 public_history_sha256 检查不变；不重新选择样本、约束、上下界或预算。v1原件与失败前缀保留；v2独立输出目录，待 ROOT 完整复核后唯一执行。
