# Dec9 Colab 当前源码复现：保存数据独立审计

## 判定与范围

**保存的数值证据通过独立核验；原 Colab provider 执行仍为 failed。** 原科学 worker 有真实退出0及回收记录；内层 owner 是同一外层进程调用的函数，它返回0并写出完成终态，不是另一个进程独立退出0。外层随后打印 failed_finalization，不能把保存数据审计的成功改写成原 provider 的成功。

本审计从已收集的原始17,147,815字节ZIP读取保存数据，没有重新导入模型、加载checkpoint、运行forward、训练、拟合或应用RNG。实际完成的范围是26个外包成员、1700个内包成员及完整manifest的CRC/SHA，324个head的648个NPY数组、106,920个F32词，972个预测向量及5,241,996组预测—标签比对，54个预定验证选择，以及9个case的选择封存时序。[完整独审](INDEPENDENT_ACTUAL_REVIEW.json)、[核验器源码](source/check_saved_arrays_v2.py)与[公开核验投影](EXTENDED_SAVED_ONLY_AUDIT.public.json)保留精确结果。

## 实际模型质量

下表是每种条件下3个原始训练seed的测试正确数合并比率。分母为每个seed相同的10,000测试样本、合计30,000次预测；这不构成30,000个彼此独立的新样本。每列仍使用事先按validation选择的候选，没有根据test重新选优。显示值由精确正确数求百分比；原Torch产生的F32 accuracy和F64 balanced accuracy另外逐值保留。

| 条件 | 原checkpoint | 全head解析编辑 | 单行解析编辑 | 全head Adam | 单行 Adam | bias-only原规则 |
|---|---:|---:|---:|---:|---:|---:|
| BASE | 94.7067% | 94.7667% | 94.6967% | 94.7400% | 94.7167% | 94.7067% |
| BIAS | 93.3533% | 93.7800% | 94.0167% | 93.9133% | 94.6133% | 94.7400% |
| US1 | 87.3600% | 91.4900% | 91.7567% | 88.7133% | 92.5500% | 87.3600% |

US1中，单行解析编辑相对原模型改善4.3967个百分点，全head解析编辑改善4.1300个百分点；单行Adam改善5.1900个百分点，且在三个seed均高于本轮选中的单行解析候选。全headAdam仅改善1.3533个百分点。这说明“在哪些参数上修改”确实影响结果，但不支持直接编辑普遍优于梯度训练。

BIAS中，固定bias-outlier规则在每个BIAS checkpoint只改1个bias词，三个seed分别增加139、128、149个测试正确数；平均提高1.3867个百分点，达到94.7400%。它在BASE和US1均没有改变任何词，预测也保持不变。这是一个具体缺陷类型与参数位置匹配的成功案例。它是原作者固定median/MAD规则，并不代表GPT仅凭原始参数就理解了任意任务语义。单行定位则来自200个有标签repair样本的最差类别recall，未提供故障行答案。

BASE的收益很小并有负例：单行解析编辑合计少3个测试正确数；3003_BASE的单行解析候选少8个、单行Adam少7个。原source/ridge/pinv三槽基线在3003_BASE也少4个。所有负例保留，未追加挑选或重跑。这个较小基线在BASE/BIAS/US1的合并准确率分别是94.7667%、93.8333%、91.4900%；它与扩展grid不是同一选择菜单。

### 逐seed配对结果

每格为测试正确数，括号是相对同一source的差值，每行分母10,000。完整balanced accuracy、原F32 accuracy、各候选支持大小和validation retention见全部固定候选表。

| case | source | 全head解析 | 单行解析 | 全head Adam | 单行 Adam | bias-only |
|---|---:|---:|---:|---:|---:|---:|
| 1001_BASE | 9434 | 9437 (+3) | 9433 (-1) | 9441 (+7) | 9436 (+2) | 9434 (+0) |
| 1001_BIAS | 9298 | 9337 (+39) | 9366 (+68) | 9369 (+71) | 9424 (+126) | 9437 (+139) |
| 1001_US1 | 8618 | 9115 (+497) | 9142 (+524) | 8783 (+165) | 9210 (+592) | 8618 (+0) |
| 2002_BASE | 9485 | 9499 (+14) | 9491 (+6) | 9488 (+3) | 9493 (+8) | 9485 (+0) |
| 2002_BIAS | 9363 | 9415 (+52) | 9423 (+60) | 9428 (+65) | 9479 (+116) | 9491 (+128) |
| 2002_US1 | 8825 | 9178 (+353) | 9188 (+363) | 8959 (+134) | 9295 (+470) | 8825 (+0) |
| 3003_BASE | 9493 | 9494 (+1) | 9485 (-8) | 9493 (+0) | 9486 (-7) | 9493 (+0) |
| 3003_BIAS | 9345 | 9382 (+37) | 9416 (+71) | 9377 (+32) | 9481 (+136) | 9494 (+149) |
| 3003_US1 | 8765 | 9154 (+389) | 9197 (+432) | 8872 (+107) | 9260 (+495) | 8765 (+0) |

[全部324个固定候选](ALL_324_FIXED_CANDIDATES.csv)包括source、bias-only、ridge/pinv的4种固定强度及Adam全部预定快照；[全部54个验证选择](ALL_54_VALIDATION_SELECTIONS.csv)包括原source/ridge/pinv基线，保留选中tag、fallback和逐seed测试差值。[机器可读配对汇总](PAIRED_QUALITY_SUMMARY.json)不含新显著性检验或事后test选择。

## 原比较的真实边界

- 三个训练seed为1001、2002、3003；BASE、BIAS、US1是同seed的配对条件，不能写成9个独立训练seed。
- 使用原公开MNIST划分：repair200、validation5979、test10000。validation此前已经用于源checkpoint的最佳epoch选择，本轮再次用于编辑候选选择，不能称为新holdout。
- 每个条件36槽：source1、bias-only1、解析全head8与单行8、Adam全head9与单行9。所有9个case的候选与选择先完整封存，之后才语义解码test标签。
- 解析规则固定margin3、ridge_factor1、pinv_rtol=1e-5、强度0.25/0.5/0.75/1；全head允许320个权重，单行允许32个权重。bias与hidden保持原字。bias-only作为另外的1词基线。
- Adam固定lr0.001、每轨迹1000epoch、batch50，全部200个repair样本按原生成器重排。保存epoch1/2/5/10/20/50/100/300/1000，完整跑完后才按validation选择；没有early-stop省掉后续费用。
- 解析方向和Adam损失不同，候选菜单、验证查询数和计算成本也不同。此结果是固定当前源码协议的复现，不是等计算量、等墙钟或所有超参数下BP最优的比较。
- 源函数按原固定commit的AST节点复用，但缺失的历史panel/config/selfcheck没有被重建。实际环境为Colab Python3.13.18、Torch2.14.1+cpu、NumPy2.4.6，不冒充此前ROG环境或作者历史运行环境。

因此，这一独立公开基准说明“针对可识别的参数缺陷直接修复”可以奏效，也显示局部BP仍然是强对照。它不证明HeptaTrader收益、NDU、First-Passage/Reset或线上决策已经改善。

## 计算与计时：原实验和本次审计分账

原科学记录包含18条完整Adam轨迹、18,000次原generator epoch返回；据原函数每epoch四个batch，完成72,000次head训练forward、72,000次backward和72,000次optimizer step。这些是由完整返回与原源码推导的次数，不伪称逐底层调用探针。另有9次directions返回所覆盖的18次solve、18次pinv，包括原基线parity计算。

324候选均实际评估repair/validation/test：972次原metric调用、5508个metric batch forward。捕获钩子增加5508次argmax和有限值检查，没有增加forward。6个noop bias槽没有被省略；324份head归档有318个不同的SHA。原记录还明确972个metric模型构造器加27个源码推导的生成侧构造器，总计999；初始化RNG抽取数未知，不能写成整个实验RNG为0。

worker结果写入前的墙钟前缀为116.266526422秒，process CPU前缀111.756473821秒；worker终态写入前为116.351512990秒。owner终态前墙钟127.049580669秒，输出声明的含终态收尾区间127.611625063秒，process CPU前缀17.987995790秒。18段互不重叠的Adam intent→return区间合计84.093224148秒，含generator、9次快照持久化及事件记录，不是纯优化器CPU；剩余时间也不能全部称为直接编辑时间。上述嵌套前缀不能相加，完整provider分配/传输/收集端到端总耗时未测得。

本次独立保存数组核验实际工具墙钟6.974094956秒，核验器含fsync的自身前缀5.609045316秒；无模型调用。其他输入绑定与文本汇总的实际收据在[审计尝试账](AUDIT_ATTEMPTS.json)单列。首次本地读取因17MB传输尚未完成，停在文件尺寸门、数组解码0；输入绑定reader的初稿误把inf.files的2968项当成总2983项，已保留失败，另版按原combine_descriptors加入配置、授权和source_members，完整通过；这些均不是原科学失败或科学重试。

## 输入、原件与独立性

[输入与授权绑定审查](INPUT_AUTHORITY_BINDING_REVIEW.v2.json)核对33份原公开输入、13个冻结文件及18份source_bundle副本，原root/review/config/source/input-freeze相互绑定一致。原运行合并闭包为2983文件、647,564,713字节；其中51份在归档中的source/data/元数据原件可独立再散列，其余2932份外部runtime文件仅由当时的原生产者pre/post收据和元数据支持，不能冒充释放后的新运行时全镜像核验。

324个head的维度、finite、词级写集合均已独立解码检查；比较的parent是每个case保存的source-head。9个原.pt文件只按原字哈希核验，没有加载模型。hidden状态不变依靠冻结生产源码及其真实断言，不是本审计重新抽取hidden。54次选择的metric独立重算，F64 update-L2 tie-breaker保留原报告值，没有再调用框架norm内核。

原RESULT中的“independent_audit_not_yet_performed=true”是生产时的历史字段，未被改写；本文件与独立review提供后置审计证据。原17MB ZIP已保存Library，精确身份、内部RESULT/manifest/worker/owner摘要均在review中。

## 外层失败定位与最小修复

确认的源码缺口是：cloud_entry直接调用导入的owner，owner把同一父进程累计CPU限额降为20/21秒；外层之后继续做完整目录散列、外包、readback和summary。没有为这一收尾保留独立的剩余CPU预算。finalization日志使用同一个handler并丢弃signum，且没有保存末次CPU/阶段，因此“CPU耗尽”是有源码和近20秒前缀支持的解释，不能称为实测SIGXCPU，也不能假定首次异常一定只在某一行发生。

原外包完整性已由本审计独立确认；原export函数是否最终成功返回没有单独终态证明。最后日志明确为failed_finalization，provider failed继续有效。

最小修复优先保持原预算：先按原规则筛选真正入包文件，再计算其SHA；大小检查用有界lstat库存，不再为了求总字节数重复读取全目录。保留完整内包、CRC/SHA、fsync和真实外部终态，并保存首异常阶段/信号与后续收尾异常。另设owner进程是另一份需重新审核进程树、Popen白名单、CPU/AS继承和清理责任的合同，不能绕过当前一子进程guard。

见[修复方案](FINALIZATION_FIX_PROPOSAL.json)、[保持预算的小补丁方向](FINALIZATION_FIX_REFINEMENT_ZH.md)及[进程边界](FINALIZATION_CONTRACT_BOUNDARY_ZH.md)。**没有为了修复外层收尾而重跑任何数值工作，也没有授权新科学执行。**
