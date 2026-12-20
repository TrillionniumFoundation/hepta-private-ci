# 静态源码和菜单核对

状态：SOURCE_PREPARED_NOT_EXECUTED。只做文本阅读、公式推导、文件 metadata 与不可变 Git 存取；没有执行/AST/compile/import 本源或任何科学候选。ROOT 须全文审后唯一启动；本记录不预填实际运行分数、时间、通过数或正常状态。

## 公式与枚举

源码逐字静态阅读完成。四个 h 共用同一个有理矩汇总函数；每 law 同时计算原始二阶矩差、中心方差和两两平方差方差，不把预期公式直接写成观察值。

每 h 的 law 数为 A2+B2+C1+条件2+E2=9；主 law7、条件2。原子槽位依次为5+5+4+4+4=22，四 h 共88。两两项每 h 为4+4+6+2+2=18，合计72。每 law 两项方差恒等式，合计72。原始矩4×88=352、绝对三阶88、中心方差88，与 CAPS 静态相符。

A 的 quartic 期望、B 的 signed 三阶和第四阶、C 的 total variance 分别由原子求和与独立手推闭式比较。C 保留随机 mark 内方差和 mark 均值差，两者各给1/32风险率；完整 residual 为 −3h²/64。D 不新建 law；固定/乘h/除h 三系数复用 C 的真实方差。E 两条 law 的原子概率逐一相同，逐点值有序但 CE 反序；没有调用 inverse。

## 语义和限制

D 的充分门失败没有被标记为“所有单独 law 都不单调”。E 通过具体 law 给真正反序反例。有限向量上 quartic/cubic 的计算，与论文式有界光滑 extension 的存在及渐近结论分开；后者由已冻结附录承担。

理论条件和原质量约束没有变更。没有实际 learned kernel、encoder、真实模态、global convergence 或 global optimality 结论；没有继承旧20例作为随机验证。

## 准入、预算与前缀

输入 schema/menu、原件全 SHA、相同 stdin 文件、解释器、原预算数值与完成后的 postimage 均逐项核。精确候选源与新输入尚未执行。资源设置只收紧继承限制；单核/nice15；工作10CPU/20wall、封存12CPU/24wall、128MiB、1MiB单文件、2MiB总输出，均沿用 CT2。

失败不自动重试或改菜单。主阶段 complete 和八件 publication complete 必须分别核；RESULT/RECEIPT 的 checks 为主阶段快照，不能与封存过程中继续增加的检查混淆。完整36条 law 和36条 case 的保存是正常门，未成功完成时仅保存真实前缀。
