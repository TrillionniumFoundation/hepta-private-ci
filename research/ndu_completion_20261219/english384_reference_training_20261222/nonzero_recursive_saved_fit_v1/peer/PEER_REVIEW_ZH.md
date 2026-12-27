# 非零递归 saved-fit 独立源码审阅

审阅者：nonzero_peer_v3。固定对象为 DELIVERY_INDEX blob cc54bb1108f951cc90c643eb30973127c58837df，25433 B，SHA256 e85967c2d707134a3fb8113b5e2ed4dfb00f5bdcff9b50d713712e69fc28198d。

**结论：未发现阻止执行这一次已冻结有限目录实验的确定源码错误。** 此结论适用于一次原64 fit样本的非零 teacher、固定200步稳定 critic 拟合、8个typed head、320行量化读出和有限策略审计。实际数值运行、输出完备性、资源可用性及是否改善质量仍须由原H结果决定。

本审阅没有运行候选Python、NumPy拟合、teacher、量化reader、H、VM、solver或旧资格实验，也没有修改普通refs。新增操作只有固定Git原件读取、数据结构/字节接合、精确文本差分重构和审阅原件保存。

## 1. 范围与来源

53个payload共3216100 B，加DELIVERY_MANIFEST及索引共55件，已各自完整读取并核验字节数/SHA256。manifest与索引的payload列表完全相同；SOURCE_BUNDLE内27件运行源、618433 B与逐件原文相同。此全字节核对不等同逐行语义审查每一份材料化辅助文件。

语义审查重点为非零operator、saved bridge、adapter、稳定fitter、原critic_fit与整数reader、head exporter、目标/系数量化误差计算、entry、Fraction消费者、MiniLmEpoch导入接合及相关目标/预算/输出合同。既有底层文件读取与映射引擎沿用冻结父源；Root继续负责材料化器、实际主机文件及最终执行准入。

独立重构结果：entry相对明确父源18 hunks、+71/−39；adapter为7 hunks、+221/−19；分页消费者FIX01为1 hunk、+33/−13，三项均正向得到完整新原文、反向得到完整父原文。

## 2. 非零目标的数学含义

冻结算子为
\[
\Phi_P(y)=y+a_Py(y+4),\qquad a_P=(4-P_L-P_R)/256.
\]
对每个真实P坐标在[-1,1]、y在[-4,0]，
\[
1/128\le a_P\le3/128,\quad
29/32\le\Phi'_P(y)\le35/32.
\]
端点固定且导数为正，因此该区间保持不变并保序。每次Refine恰应用一次映射；当前源码没有使用任意时间细分或连续流的半群性质。

**该映射的二阶导数为2a_P>0。它是凸的有限continuation profile，不能据此称为Merton式风险厌恶效用、CRRA目标或一般连续NDU求解器。** 固定的真实P由原保存状态给出，本轮没有优化encoder、task head或P参数。

recursive_catalogue按照完整已观察prefix/refine文本、相应完整384特征、顺序history和明确边界状态分组。所有组来自同一64原子的均匀根law。细化边按原子重数继承条件概率，计算的是逐子组Phi后再期望，没有把Phi(E[V])混同为E[Phi(V)]，也没有逐节点更换根law。P在同一history可重构且不被P0替换。

## 3. 目标单位、拟合与整数读出

bridge的target_rows已经是Q*/64；adapter没有把它再次作为未缩放值传给父函数。它读取teacher的公共未缩放有理Q*，逐896个合法槽核Q*/64与bridge结果相等，再交给原critic_fit，在该函数内按原算序转换为F64并除64一次。非法动作仍由mask排除。

320×800设计保留两路384及32个control。adapter逐256000个F64特征word、1280个mask/target槽比对原设计；合法列计数为[320,128,128,320]。teacher_rounding_certificate计算实际(n/d)/64转换与精确有理Q*之间的有限表误差，未把浮点转换说成精确有理运算。

调用明确传入joined_fit，再委托冻结english_critic_conditioned.fit_matrix，未落回原不稳定默认fitter。200步固定；每一步四列实际F64系数上的dyadic目标都不增后才共同提交。Lipschitz上界包含bias坐标，ridge只罚W；L1投影使用真正Euclidean阈值规则，L2采用向内可行近似。代码没有把实际投影与浮点梯度归为理想实数PGD，也没有由非增性声称全局数值收敛。

8个HEAD与实际量化model系数逐一相等。后续320行调用原critic_projections/critic_scores，保留Q24舍入、±1/16 clip、utility_scale64以及“合法最大值唯一才选，否则Abstain”的原规则。动作表显式传给audited_actor，因此没有意外采用其默认最低索引argmax。

## 4. 误差传播证明与双输出风险

令s为固定可见组，qhat为实际Q32 reader输出除Q32，Q*为精确有限目录目标。代码计算
\[
\delta_s=\max_{a\in A(s)}|\widehat Q_s(a)-Q_s^*(a)|,\qquad
\alpha_s=\max_{a\in A(s)}\widehat Q_s(a)-\widehat Q_s(\widehat a_s).
\]
Abstain即使不是并列最大之一仍是合法动作，此时alpha会如实为正。代码没有把该偏差静默设零。

设a*为Q*最大动作，则
\[
V_s^*-Q_s^*(\widehat a_s)
\le \widehat Q_s(a^*)-\widehat Q_s(\widehat a_s)+2\delta_s
\le2\delta_s+\alpha_s.
\]
对被选中的Refine，保序性与L_s=1+4a_s给出
\[
0\le V_s^*-V_s^\pi
\le2\delta_s+\alpha_s+
L_s\sum_{s'}p(s'|s,\widehat a_s)(V_{s'}^*-V_{s'}^\pi).
\]
终止动作没有子项。按剩余rank=2−|history|归纳得到实现中的E_s递推，再用原根组重数/64求根上界。代码另算精确oracle−policy并检查它在[0,E_root]内；baseline-relative lower bound由同一精确值相减得到。

这里delta直接对最终量化、clip后的实际分数计算，已经包含拟合/目标转换/整数读出的综合偏差。独立系数量化界不会被再次加到delta上。

两路风险各自使用原两位标签，终止时计算条件错误概率，Refine时按同一条件核传播，未用scalar utility反推风险。质量门要求严格递归价值增益且两个风险差均不为正；质量为负仍是可保留的科学结果。

## 5. 表示差距必须与优化差距区分

teacher的信息分组包含完整已观察历史；实际critic仅接收当前两路384和32controls。后者不完整保存已被替换的prefix特征/文本，也没有任意完整历史函数类。因此oracle与当前critic函数类之间可能存在表示或记忆压缩差距。有限实测delta能够覆盖这种差距，但不能把delta全部解释为优化器未收敛。

本轮审计只覆盖固定fit目录，不产生未见状态、总体分布、CAL/TEST或全模态泛化界。未来若扩展表示或再训练，须另固定输入可见性与新实验合同。

## 6. 原cheap baseline仍未进入非零菜单

冻结比较对象是共同计入decision/P费用的固定L→R→Emit程序，原零critic、零P调用的cheap完整程序没有进入该菜单；beats_original_cheap_baseline字段为null是准确的。

原f0同输出费用差5/4096不能机械平移到非零递归根价值：Phi是非线性的，并依赖true P。要将零P调用程序纳入非零比较，必须明确它的真实P演化和每个Phi时点如何与共同目标连接。当前审阅不为该尚未定义的连接预填成功。

## 7. 输入和运行时接合

SAVED_INPUTS的270条pin、3385870 B与冻结原OUTPUT_MANIFEST逐项一致。另独立读取正常提交中的fit.outcomes.jsonl、FIT_TASK_SCORES.json、DATA_MANIFEST.json：64个唯一ID、两位0/1 outcome、task-score支持一致，manifest标签pin一致；只核数据形状和来源，没有据此计算新teacher或质量值。

Fraction三原件来自Root正常提交11c32083aee44949a287bb1afeb5555dbb2d53bb。独立接合9页的连续offset、hex/text、末页EOF和空stderr，恢复143816 B完整原stdout。最终44个loaded文件中34个与原182清单相同，额外10个281398 B与观察、AUTH预填的Root-approved map完全相同；after/final文件记录相等。原182清单没有被替换；这次观察本身只读取loaded集合。

entry先核本地冻结源和三原件，通过消费者形成182+10清单，再由MiniLmEpoch.preflight全量读取该清单及本地源，然后才导入含Fraction的adapter和数值库。before/after新epoch仍须实际完成，观察H0不代替科学运行资格。

## 8. 执行后必须判读的结果

一次新teacher/fit/readout/audit及40件输出合同保持。旧12/60、8/37及原13都不重放。H600、work540、final580、3GiB、CPU200及原读写/空闲空间限制未降低；逻辑空闲tmpfs不表示RAM已预留。

最终采用条件仍是原H0、完整持久双流与双EOF、summary、manifest和全部原输出共同闭合。entry保留first error、partial fit/export/readout/audit及late-output失败；早写RESULT.passed=true不能覆盖之后的失败。此次peer结论不证明新运行会成功、不证明质量改善，也不授予自动生产采用。

## 9. 关键固定原件

| 文件/函数 | Git blob |
|---|---|
| english_pair_recursive.py | 9eba7447c4560f59cad159891e8945fe5d06cea5 |
| english_recursive_saved_bridge.py | 4953784c3f23a693b508f1bba4ea1f4cdb40e0bb |
| refit_recursive_critic.py | 338345bff06056641cb84c1b9cd7095a6adffe88 |
| english_critic_conditioned.py | 88fea676f01da443eaa4f05d80158474e028b721 |
| english_pair_reference.py / critic_fit | a9ff8ae53ab5f0810d46d86fa5069b03a964a2df |
| english_pair_fit.py / integer reader | adef4898506466d96e14e4b4e5393aa9f29d66eb |
| minilm_start.py | 8a0358dfd6f41c6092b334456caa5591521efec3 |
| recursive_runtime.py FIX01 | 77895760484ac2b1c6c34ec1d187ae2598ffd605 |
| SOURCE_FREEZE.json | ff785acdd34e03c89647c51f2ca41404874352b1 |

全部53 payload的完整bytes/SHA256以固定DELIVERY_INDEX及DELIVERY_MANIFEST为准；本次审阅的机械接合摘要与尚未证明的范围见同行JSON原件。
