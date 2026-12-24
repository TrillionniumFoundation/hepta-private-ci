# 同一 flat image 的有限调用片资格合同
本包只测试三个固定 CALL 窗口的条件化接线，保持原 d3 image、R2 checker、已执行叶子证据及现装运行时字节不变。当前为 SOURCE ONLY；Root 审阅、正常发布和实际派发前，没有本包资格结果。
## 输入与可信前提
输入是原六件 affine 产物、R2 七件来源、R2 实际全部 33 件资格原件、实际 d3 1080 件编译来源及固定 Z3 selection。三个窗口只在固定 image 上解码 MOV/LEA/E8，既不编译，也不执行 Native；fixture 只改变内存中的受限抽象模型。
新 receipt 显式要求完整 text 在执行期间不可变、代码区与 caller/child 可写栈分离、有效初始化栈、源 SSA 已在固定槽、callee 返回/中止及 frame 合同、无并发或异步硬件故障。代码文件 SHA 不证明实际映射满足这些条件。
R2 的 15 个原查询与各 result 都完整按 hash 回读，保存 18 例实际完成和原 H 身份。API 不查询 H；原 H0/双流由 Root 已独立核验。A 批记录的是其封存时尚未收到原结果的历史状态，B 批与本合同绑定后收到的实际证据。
## 18 个固定案例及独立预期
Q01 保存叶子全证据闭合；Q02–Q04 分别由三片各五个实际 Solver.check 推导；Q05 新 query 字节 custody。每片预期依次 SAT、UNSAT、UNSAT、UNSAT、UNSAT。
Q06 改叶子原件一字节；Q07 CALL 目标偏移一字节；Q08 截断 E8；Q09 未准入内存编码；Q10 live source/destination 槽重叠。这五项分别要求确切原校验拒绝，超时或别的错误不算预期通过。
Q11 让第一个机器实参改读第二输入；Q12 让调用后读错 result 槽；Q13 让 abstract abort 分支错误写输出；Q14 改写入栈 return address。每项必须实际得到对应差异公式 SAT，保存完整 SMT 与 result；这里只是有意错误的条件接线模型，不是改造或执行原 image。
Q15 删不可变/分离前提；Q16 提升 whole-affine 标志；Q17 改 query 字节；Q18 少一个义务，均要求确切 custody 拒绝。所有预期独立写在源码和本合同，不以 producer 的 passed 字段作为 oracle。
成功恰好 18 cases、19 次新 Solver.check，其中主证明 3 SAT/12 UNSAT，四反例 4 SAT；没有新叶子查询、Native、HIA 编译或神经模型调用。partial/unknown/错误中止不得补成拒绝通过。
## 时间、内存与费用窗口
请求 H 180 s、内存 512 MiB、CPU 100%；入口自身 160 s（包含收尾）、主证明总 60 s、四反例共同 20 s。源码、已返回计数、查询和失败时间均保留；时间上限是拒绝边界，不是保证完成。
直接复用原 R2 read/write_json/compiler_snapshot/inventory 函数；只在其模块内存中设置新 RUN/STARTED，不调用原 main、不修改原源码或旧结果。没有新增子进程 owner、网络、安装或新模型输入。
原 io.read 累计预留帽 256 MiB，含两次完整 1080 编译来源扫描（各自 80 MiB 帽）、新旧源码、六输入、33 证据、custody 读取与最终两遍库存；触帽真实失败，不自动放大。
独立 checker 来源扫描每遍最多 5 MiB，共两遍；solver identity 最多三遍，各 binding 4 MiB/library 128 MiB。入口 bootstrap 独立最多 19059 B。因此这些 API 合计保守上界小于 663 MiB；Python/OS loader 的隐式读取不伪报成已由这组函数实测。
主 query 目录沿用 18 MiB/40 文件、每文件 1 MiB；四反例各 query 至多 256 KiB、result 至多 1 MiB、独立同样 18 MiB 底层帽。实际布局上界 18+5+6=29 MiB，最终实际库存仍要求不超过 32 MiB/64 文件。
单片只处理 7/9/11 条 caller 指令，实参最多 3，word read/write 帽分别 32/16；child-private havoc 不等于读取或执行 4096 字节的 callee。记录的 symbolic instruction/byte 操作不混作真实 CPU、Native 或模型成本。
## 完整结果与失败
成功最终恰有 41 个普通单链接文件：主 15 组 query/result、反例 4 组 query/result、CALL_PROOF、RESULT、OUTPUT_MANIFEST。manifest 除自己外逐件登记；两件 metadata 写完后再次核实际完整库存，stdout flush 后再核截止。
RESULT 内 tracked_io_before_metadata 与 elapsed_before_metadata 是较早快照；最后 stdout 给最终计数和总库存，两窗口不相加。Root 必须另保存原 H 实际退出、两流完整 EOF、durable/terminal_confirmed；单独 RESULT.passed 不能代替 H0。
首错保留，finally 的来源/流保存失败追加 cleanup_errors 并取消通过；若收尾前已经过期，尝试有界失败 RESULT 后直接非零，不继续算法。bootstrap 前失败保留最小结果，不能声明完整库存。
预算耗尽、SIGKILL、外部中断或写失败可能仅留下 partial；不自动重试、不删失败、不更换 key。SOURCE_FREEZE、全部新源、R2 七源、1080 编译来源、原 selection、六输入和 33 旧证据均首末比对。
成功范围仅是固定 Python Core/x86 模型和已绑定 solver 下的条件调用片性质；caller 可达性/循环、全三缓冲 affine、真实硬件 ISA、公共 image admission 和生产采用仍未证明。
