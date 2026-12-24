# Buffer R3 完整源码独立审阅

## 结论与范围

本次完整静态审阅未发现确定阻断。新的 f1 coverage 公式在固定完整执行器与原 H 下等价于原第四目标；它没有借用 R2 旧结果、本次先前 UNSAT 或未来 cutoff 目标作为假设。这是源码结论，不是 R3 实际资格成功，也不证明 f3 在原时限内完成。

完整读取 R3 全 27 件、179,356 B，核全 26 项 MF、23 项 freeze 及各批清单；另对前次已全文审阅的三份守恒依赖重新完整读取。共 30 件、238,865 B 首末全文/bytes/SHA/版本一致。六个复用 Python 与已有 R2 全文逐字比较相同。完整读取身份、旧新映射和差分检查见 READ_IDENTITIES.json。

R3 SOURCE_MANIFEST 为 3,838 B / 6be33d3c4b2ca1eb1ebc82830ab425e4badcda3fc28bb8d4a321df3406ccf25b；freeze 为 3,540 B / 8bc4e6d71df96f9747a60b490ef3bdd941ce8013b7b88be9ab09a645645b39da。没有 import、AST、simplify、parser、SMT、H、Native、编译、模型或 Git 执行，没有读取工具控制载荷。

## 精确改动面

REVISION_03.patch 的 5 文件、15 hunk、270 增/7 删已从 R2 原全文逐行重构，均与新完整字节相等。新 coverage.py 是 235 行；machine.py 仅在 run 入口置 run_complete=False，并在原 pending 耗尽及最终 check_time 后置 True。proof 接同次 fault 四元组及新目标；receipt 增保存身份核对；entry 只增模块顺序和 source_revision=3。

binding、decode、reference、memory、bounds、qualification_cases 六文件不变。原 query_once、differences 和七目标元组逐字不变。现有 R2 f1 第二目标仍保留；本次只变 f1 第四目标，f3 不接入新变换。A–E 实际新增文件组为 454/459/430/422/128 行；复用文件另明确映射，不以不存在的远端副本冒充发布。

## 完整执行的守恒依据

记 R/M 为全部 Core/机器 return 与 abort 路径的并集，Cr/Cm 为全部 cutoff 并集，F 为完整 machine.faults 并集。核心结论是完整正常返回时：¬R↔Cr，¬M↔F∨Cm，从而原 D=¬R∨¬M 等价于 F∨Cr∨Cm。

该结论来自固定源的 live frontier 归纳。初态 true；条件分支以同一条件和其否定分流；checked shift 与 Core buffer 检查把坏分支保存为 abort，其余分支继续；机器 memory fault 保存被丢弃 guard，再将当前路径收窄或置 false。ret/ud2 保存终态，展开界保存整个 cutoff。只删除 simplify 为字面 False 的零路径。caps、类型/未知指令、escape 和时间错误抛出，不能进入正常完成出口。

State.fork 对 registers/flags/stack/stack_words 作复制，memory AST/visited 是不可变值，兄弟路径没有被就地覆盖。原 Executor.memory 的非法栈和 BufferMemory 的非法区域/权限/大小 fault 都进入 F；不能只取八个 byte 事件。ABI/index 仅登记义务，不裁剪路径。Core 的 outcome 丢弃 false guard、机器继续构造 false 终态均不改变并集。原 merge 的 coverage 确是完整 outcome guards 的 Or，不依赖 priority value/Array 合并次序。

run_complete 和 core_counts.complete 只用于连接这段固定控制流的正常返回事实；计数、九条终态、唯一 guard 本身不证明分割。新 helper 的 source pins 包括固定 Core merge、State.fork/Executor.memory、Leaf 栈门和当前 buffer 源。原 code/source 身份仍由完整入口前后绑定。

## 同次原对象与原 H

proof 在 f1 第二目标保存 (tuple(H), 原 F, 实际返回 F′, bounds 记录)，到第四目标直接传该四元组及本次 reference、observed、两份原 merge 和原 D。helper 不解析历史 F′，不读取 solver answer，也不添加 Not(F)。

helper 要求两个模型完整正常返回、observed is machine.outcomes、同一 theory、完整 terminal/fault/cutoff 列表及固定源。20 条 H 与 prior H 分别 .eq；另 4 次 .eq 将原 F 与全部 faults、原 R/M 与完整终态 Or、原 D 与两份原 coverage 连接。Cr/Cm 直接从全 cutoff 列表构造。非空列表、上限或身份失败是整体未完成，没有截断路径或缩小 u64 输入域。

R2 的同次原 H 下 F↔F′ 与守恒合成，得到 H⇒(D↔F′∨Cr∨Cm)。新 goal 原对象交原 query_once；原 query_once 仍核 solver.assertions 与 H+goal 的逐根结构同一，并保存实际脚本和独立结果。原 H 20 项及完整 Array/return/abort 对照、第六 cutoff/index 和第七独立字节规范均未删除。

## 保存记录、费用和失败

新 helper 成功路径正好 24 次结构相等、11 次 Boolean 构造、29 次 sexpr（9 根 + 20 H）。每根已返回文本≤64 KiB，总≤256 KiB；分别保留 started/returned、返回字节、时间及首错。没有新增 simplify/parser/check。序列化上限不冒称内部 printer 峰值分配测量；原进程内存上限仍有效。

保存原 D/F/F′、R/M、Cr/Cm、原 partition 和新 goal 的完整 sexpr/bytes/SHA；F/F′/H 必须与同次 bounds 记录完全相同。receipt 再核 29 根哈希、精确成功工作数、完整列表计数、当前 source identity、同 bounds query_join 和当前 coverage query_join。原独立 result 文件须与对应 proof row 完全一致。该 receipt 是保存身份核验，不声称可凭外来 JSON 重新证明守恒。

失败记录允许最后未启动 query 无脚本；只有完整 14 个主查询实际返回原预期、两主体 complete 及所有原门后，才进入完成状态。任何 helper/时间/身份/solver UNKNOWN 或收尾错误保持未完成与非零，后续案例 not_run；原 H1/UNKNOWN 记录不翻转。

## 入口、资格和最终化

入口 freeze 精确绑定 23 payload，其中 11 Python；新模块按 binding/decode/reference/memory/machine/bounds/coverage/proof/receipt 依赖顺序加载。完整原六业务输入、七继承源码、固定 selection/solver 与 1080 个 compiler 文件前后核验沿用。新 request 固定 R3 root、新 v3 key、该 freeze SHA 和原 selection SHA，无 installed 切换或重复旧 key。

B01–B10 与四指定 SAT 负例源码未变：预期主 14 + 负例 4 = 18 checks，6 SAT/12 UNSAT/0 UNKNOWN。全部完成仍须实际 39 原件和精确输出集合。原主 60 秒、负例 20 秒、外层 160 秒及 stdout 后门、H180 秒/512 MiB/CPU100%、每 query 1 MiB、metadata 每件 2 MiB、总输出 32 MiB/64 文件保持。新 helper 和 B03 工作归入这些原预算；原未逐次计量的 inherited identity 读取上界独列，未报零费用。

原 first_error/cleanup、proof 保存、源与输入首末、RESULT/MANIFEST/最终库存均保留。只有 Root 的实际 H0、完整持久终态、双 EOF、39 原件及独立 query/result 核验才能建立本轮有限完成。当前源码审阅不提供未来成功值。

## 范围限制

原 R2 卡在 coverage UNKNOWN 的实际证据已另作限定审阅归档；R3 不使用该历史部分 UNSAT 作新前件。f0、调用者整体循环、loader/权限、硬件 ISA、公开 lowering_refinement 与 whole affine 仍未闭合。前次已读原 source 和本次精确复用的范围明确保留；没有新运行任何科学或求解。
