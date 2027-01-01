# 原始完整 F32 图像到整数范数门

## 1. 量词与输入

固定原parent的三张实际F32有效权重 P_l；固定一个已保存scorer3 A候选，其余5个因子（包括B）原字不动。这里是总共6因子，其中可变A为1个；其余是5个。以原模型full_effective_weight在原CPU运行时产生并由同次norm_report实际消费的F32图像 E_l为候选。序列是scorer.1、scorer.3、act_head.2，形状分别(768,768)、(1,768)、(2,256)，长度589824、768、512。

本结论关于这个明确捕获域。不把理想B A实数乘法、scorer3因子A自身、child锚、另一次matmul或live GPU模型替换E/P。以固定官方source和无并发私人张量写入为前提；不是对任意可篡改解释器或竞争进程的认证。

## 2. 同图像捕获

原norm_report先读取每层parent.double()，再调用该层原full_effective_weight().double()并计算差平方。观察器只在原norm_report的直接子调用返回时观察原Tensor，不替换返回值、不重算effective。验证其函数code object、模块命名空间、receiver对象、层顺序、CPU/F32/contiguous/nograd形状。将该Tensor的原字导出，保留±0，不进行RN转换。

原父Tensor在原调用前后和候选安装/恢复后逐字相同；无需另一次父full_effective。捕获函数关闭profile后以finally恢复原A，再核6因子、base/bias、parent、A地址和原方法身份。只有完整恢复及原报告完成才允许建立same-image receipt。捕获异常/硬kill不能伪装恢复成功；生产状态从未开放写入，未知私人进程状态仍保留UNKNOWN。

这是一次新的原CPU范数调用及3次原有效矩阵计算。原nested F.linear forward从未调用，不能因此认定原推理与理想合并权重逐位等价。

## 3. 精确整数表示

对有限F32字w，符号s、指数e、小数f：
I(w)=(-1)^s f，若e=0；
I(w)=(-1)^s(2^23+f)2^(e-1)，若1<=e<=254。
其精确值为I(w)2^-149；±0均映成0，但原输入字节不被归一化。e=255拒绝。

|I|<2^277，所以|I(E)-I(P)|<2^278。N=591104<2^20，于是
S=sum(I(E)-I(P))² <2^576，D=sum I(P)²<2^574。
9个u64 limb的总宽576位足够。输入域须先实际核有限；fixture测试不能替代该门。

阈值是原Python binary64常量的精确有理数：
t_layer=5764607523034235/2^60，t_global=5764607523034235/2^61。
不得用十进制1/200或1/400代换，也不替换原CPU实现。
D>0时，精确相对范数<=t 当且仅当 S*2^(2q)<=D*k²。
最大lhs<2^698、rhs<2^680，12个u64共768位足够。D=0一律拒绝，和原父范数要求一致。

## 4. 页覆盖、加法与比较

page容量1024词。589824=576*1024，另768与512各一页，总578页。
每页输入header32B和n组(parent_u32,candidate_u32)共8nB，输出160B，分别保存n、9limb S、9limb D。

每个pair必须按层C-order offset精确覆盖一次；层名、起始word、n及原输入SHA进入持久receipt。连续offset、已见page数和完整输入hash约束阻止丢页、重复页或用旧缓存代替新调用。原生page以E²+P²±2|EP|实现；独立原Python参考以(I(E)-I(P))²实现，同输入160B必须精确相同。这是本次有限全数据验证，不是机器码全域refinement证明。

三层各一个merge接对应page records；global merge接所有578个page records，不是3个layer输出。每个merge以整数总n和pagecount核覆盖并形成精确cross-product，输出384B，status0仍需decision1或2。整阶段582个原生公开入口、578个独立Python page reference、4个merge reference；VM0/compiler0。

全域图像2*591104*4=4728832B。
page输入4747328B，page输出92480B；
4merge输入185088B，输出1536B。
全部native输入4932416B、mutable输出94016B。
其中6张完整图像通过原SDK正常path artifact捕获另计6次；SDK内部UUID/存储行为不称RNG0。

## 5. 两门保留与判定差异

原CPU实现包括double减法/平方/reduction、Python除法和**.5。因此其bool不必在边界与精确有理门一致。新接受条件严格为：
同图像与完整来源成立 AND original_norm_report.within_profile AND 三层exact PASS AND global exact PASS。
任何差异如实记录，不用容差强行相等，不改原报告，不以精确结果把旧CPU不合格候选升级。该合取仅是结构预算，质量门、原12门、ACT安全、NDU意义和新checkpoint资格仍独立。

## 6. SDK与原owner边界

已资格的page/merge共享映像从真实norm90成功store读取，原完整资格已归档；新的实例仍用原329f SDK、真实SQL、真实acquire_slot/invoke_lease/release_slot。旧released leases不复用，先读原generation/artifact/receipts，再新获取2个lease。原90fixture资格与本次582工作分账。

为正式path捕获新增6个同次生成图像，新的实例可由Root仅授权当前capture目录为唯一artifact root；这会明确产生新的artifact-profile root identity，不宣称与旧root相同。compiler/target/backend/implementation必须保持原字身份。旧context按原SDK仅检查compiler/target及installed identity；不改原SDK，不降低max_path_bytes8MiB或借用installed selfhost权限。若Root不授权这个新有限读根则阻断，不自动扩大旧实例。

本阶段对SDK borrowed snapshots的校验不修改live模型。私有factor先恢复，再计算native预算；仅原始输入/输出缓冲区在disposable原生子进程中使用。未来若把它挂接Scorer3AOwner.accept，必须独立加入复合门并单计patch/transition，不能把582称含已完成10事务。本源码先提供只读预算资格，不擅自执行接受或生产commit。

## 7. 范围与失败

90固定fixtures只提供指定成功/拒绝例输出证据。本次host exact比对是对被捕获591104词的补充覆盖，仍不证明任意编译输入正确。负例中NaN/Inf、错误字节长度/shape、缺页重页、零父范数、位宽溢出、epoch/lease不符、未知进程、原报告不合格或任何word mismatch均失败关闭。

实际实例路径、资格回执、具体candidate选择和Root执行许可由新的metadata/source review固定。源码交付未运行任何上述操作，不能据它填实际counts。成功计数和失败已完成下界/未返回范围分开；不重试或退休历史UNKNOWN。

## 8. 中间量、对齐和普通 SDK 参数边界

整数页核按符号把差平方写为 A²+B²±2AB。A、B 均小于2^277，所以每个平方小于2^554，两平方和与2AB均小于2^555；异号加和小于2^556。同号减法的被减数至少为2AB，因为(A−B)²非负。任何前缀至多591104项，9个u64容纳所有非负中间总和。比较的12个limb容纳左移122位和两次k乘法的完整非截断结果。此为整数算法的域证明；编译降级到机器码的全域正确性仍不由90例推出。

输入header为四个little-endian u64，后续交错F32字段以32+8i和36+8i定位；均4字节对齐。u64输出与merge记录起点均8字节对齐。原borrowed-byte wrapper提供owned mmap缓冲，源码不把用户指针传到live模型。

全局merge输入32+578×160=92512 B，正式ABI原max_buffer_bytes恰92512；页输入最大8224 B。invoke_lease的两个参数仍走原buffer验证和原8MiB JSON冻结，不使用过长source.text。最长bytes_hex为185024字符；原329f JSON preflight没有65536字符的通用string门，该65536门属于source.text工具schema。来源证明附原store、buffers与JSON preflight字节，未修改其限制。

## 9. 租约总账、失败和完成的含义

原329f普通invoke_lease不调用evaluate的累计execution_budgets扣账。每次调用保留原10000ms/256MiB子进程限额；本新owner另给600秒成功、608秒清理截止，外部610秒/1CPU/1GiB实际内存门。worker沿用已成功Torch路径的4GiB虚拟地址限额，并非4GiB实际内存许可。旧execution_budgets两行必须原字不变，不能将582费记入原90资格账，也不能宣称SDK累计ledger已自动覆盖该费用。

每次正常invoke产生一个真实原生子进程，共582；新的监督worker另1个。成功路径需582个真实runner完整终态和精确输出。原程序文件每次正常runner重写，已知总字节578×22000+4×30408=12837632；输入与输出缓冲另计，临时JSON/loader/系统缓存IO不冒称已穷尽。

原生子进程有原自己的PGID与PDEATHSIG。新outer对自己worker做WNOWAIT保留身份、单次killpg、reap，不把worker终态自动等同所有孙进程终态。失败时保留journal、SQL与已发lease并标需原host/cgroup观察，不自动重试或release未知调用。成功时两fresh lease确实释放、旧全部逻辑行保持、仅新增限定的profile/discovery/input/invocation-buffer与读/捕获请求等。完整关闭的SDK store再以原字复制到私有证据目录。

本源码的成功表示“此捕获域上原CPU预算门及精确整数比较已被完整评估”，不强迫数值门接受。原CPU拒绝时在SDK构造/捕获/引用/原生前返回已完成拒绝；精确门拒绝时仍完成全部582调用、释放两lease并保留拒绝，不选择另一个候选重跑。结果的old_and_new_budget_gates_pass才是两个结构门合取。

## 10. 与真正参数事务的接口

本轮选定A来自已经保存的candidate adapter。它没有执行一次新的native factor patch，也没有把scorer3原forward替换为有效矩阵推理。对私有receiver写入保存A后，原方法计算并捕获E，随后恢复父starting child的6个因子/base/bias/parent与A地址；完整checkpoint文件始终只读。恢复先于HIA预算调用，后续数值错误不能把私有候选留为生产状态。

未来事务要消费本证书，必须同时核选定adapter完整SHA、所有非A因子和原parent/base锚、同一次effective bytes、原profile版本、owner epoch/实际目标原字；只能把两个预算门作为原accept条件的额外合取。现有10个page/transition事务与这582个norm调用仍是两个隔离范围，不隐含串为一个已执行生产事务。任一输入/epoch变化使旧缓存无效；本稿不提供跨epoch证书复用许可。

## 11. 准备与实际执行分离

当前交付只完成文本生成、stdlib AST解析和逐字来源核验；没有新Torch导入、数据张量解码、norm调用、SDK构造、lease获取、VM、编译或native调用。执行config/source review/Root admission均需新生成并与实际文件身份匹配；false模板不提供许可。首次原SQL基线固定到已归档r4成功数据库，使用后库状态会正常增长；第二候选必须新封SQL custody与source/config审查，不能把原SQL SHA硬门绕过去。
