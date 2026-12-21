# 真实 actor 主资格 F 组：独立静态审核

本审核逐行读取 `path_worker.py` 321行、`outer.py` 123行，绑定作者清单 `6acde4b213ae3c860ce99d39ca9c8881632ed4c0cb32bd9e511d0f336332540e`。两源身份与清单相符，两个 Python 文件通过 AST 解析。**指定固定版本中未发现确定错误。**未修改作者源，未 import 候选、解码实际输入或 checkpoint、运行 Owner、发信号、编译、调用 native／模型。

这是静态实现审核，不是792条路径或18-profile资格已通过。完整冻结、发布对象预检、唯一实际执行、真实终态与原件仍须另行闭合。

## 前两行输入与前置阶段

first_rows 只允许 ZIP 内精确的 id.npy/x.npy 两成员。它读取 NPY v1/v2 头，要求固定 shape (1078,)/(1078,128)、C顺序、无 object dtype；id须小端i64，x须小端F32/F64。随后仅 read 2个id或256个x标量的字节，frombuffer/copy只解码这些前缀，最后x显式提升到F64，并要求id为1059/205。

这个“只解码两行”指数组标量解码范围，不宣称 ZIP 解压器内部只能读取／解压同样多的压缩字节。原文件全部字节由已审 D 组固定摘要检查；NPY剩余行不因身份哈希而被解释为数组。审核没有实际读取该数据文件。

catalog_gate 检查固定 plan、总freeze、全18 actor及每个actor恰有build/integer两项。每项通过已审 verify_stage 的实际wrapper退出、manifest完整集及ECHILD门，逐一核phase/actor/profile/source freeze；integer还绑定对应build并要求228/198/30、末尾身份不变。全部整数调用须共4104，再核fixture阶段；当前actor的build/integer才被交给NativeDot。末尾再次核catalog，不能只凭一个通过字段加载核。

load_pair 加载同seed冻结生成器，并明确记录所有实际解码的checkpoint数组，包括新路径不执行的旧actor层。此范围与“只读取两行开发输入”分别报告，没有将全部checkpoint解码隐去。每个actor单独冷加载；请求的MAC账本只统计实际策略Linear，冷装载墙钟另记。

## 实际观察与同一概率的 RNG 重放

ObservedGenerator 包装真正的 generator.linear，保存开始／完成、真实shape/dtype/MAC；check_path要求这些记录与rollout返回库存逐项相等，并核只调用route实际需要的一次T/I refiner。观察器从真实image_head返回值及实际image_refiner.2增量重建logits，最终用与固定sigmoid相同的公式比较终端image。审核读取了 frozen_generator 的实际 linear/sigmoid，顺序和算术一致。

ObservedNative 继承真正NativeDot，每次调用前后记录实际payload身份、完成状态和返回字节；不提供Python核替身。它保持C组对NativeDot的isinstance约束，实际调用数须等于trace的native费用记录。C组原有逐状态整数oracle、精确实数动作、旧F64 softmax及直接logit诊断继续执行；F组没有把这些额外诊断算成免费部署工作。

TrackedRNG 继承 NumPy Generator，调用真实super().choice并保存同一次使用的概率向量及选中token。每个请求重建规定PCG64种子，先核其状态与default_rng配方相同，再用保存的概率向量独立重放；token、选中概率、初态和终态均须一致。样本数必须为1+是否执行T，最终token必须是最后一次实际draw。由此检查实际greedy控制未额外消耗同一个categorical RNG；初始化种子及诊断重放的工作另有记录。

这些是待执行的观察检查；静态源码不能证明实际NumPy运行、输入dtype或平台响应已经通过。首次不符仍按协议失败保留，不为通过而修改fixture。

## 576责任、实际费用与STOP

check_path 独立从spent=5792及used=[false,false]回放，每一步先保留576，核physical菜单、physical或virtual18k的r、used/spent与trace；仅允许(native,F64)费用为(288,0)/(288,288)/(0,288)。支付实际费用后，只按真实action加对应3200/4928，末尾须等于policy_macs、全部Linear库存之和且不超过B。

route必须属于STOP/T/I/TI/IT；STOP只有末次决策允许，token和image须与该步前载荷相同。两refiner均已执行才强制结束，否则最后action必须STOP。初始STOP有一次决策，其余route两次；这与固定rollout循环一致，不补一个免费末尾actor调用。

所有B<6368请求须在任何已观察generator/native调用、rollout事件和RNG draw之前抛出准入拒绝，RNG状态不变。B≥6368的请求须完成实际路径核对。每profile的60请求、16拒绝、44实际路径都有写后计数；失败时部分观察原件保存，不能拿成功计数覆盖已尝试但失败的调用。

策略MAC、F64／dyadic／integer oracle诊断、独立RNG重放分别累计。计时含fsync和资格诊断，setup与各嵌套窗口分开；这不是部署延迟或速度提升结果。未访问的direct-F64域外分支仍须如实记零，不能由手工fixture推断实际路径覆盖。

## 整体源身份及最终收尾

outer先将规定线程环境只设置在自身及其后代，记录原值；核完整freeze后，用git cat-file逐blob比较HERE七源+freeze、NATIVE七源+freeze共16项。HERE.parents[3]实际为仓库根，路径解析正确；传入publication必须在本地Git对象中可读取，不以当前工作副本或另一个commit代替。

git子进程都在Owner.prepare之前完成。真正启动的是固定run_all.py，argv含明确freeze、publication及全新输出路径。整体仍执行已审Owner的WNOWAIT→自有group收尾→实际reap→adopted ECHILD顺序；任何非零、timeout、unexpected adopted或不完整收尾均为失败。

最终ECHILD之后，verify只调用已审字节哈希／JSON闭包，published_after也只逐文件复哈希，不再运行git或其他新子进程。随后核全部scientific文件、inner实际完成55stage及无not_started才产生整体通过。7200秒明确是owned run_all的等待窗口；preflight、grace和最终I/O不被伪称包含在绝对上限内。

原始stage、driver、outer三层终态仍分别保留。内层成功而outer最终写入或真实退出失败不能发布为整体通过；正式运行还须保存外部工具的实际进程退出。这一收尾逻辑不宣称任意逃组超时后代都能被安全终止。

审核目录保存两源原件、作者清单、前后哈希、依赖摘要与明确未执行范围，封存后停止写入。后继若改源，须按新摘要再审。
