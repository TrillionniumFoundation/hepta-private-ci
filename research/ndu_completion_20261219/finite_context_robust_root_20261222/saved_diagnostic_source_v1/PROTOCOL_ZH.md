# 原保存三候选的有限 context 稳健诊断

## 固定输入与目标

只诊断已完成 staged 原运行的 7103/k4、8207/k5、9301/k4。原 H 为 1a2a70903b1-d253-199f6；原 MANIFEST 的完整字节 SHA、原 outer RESULT、三 trial 及全部 96 trace 均固定在 INPUT_PLAN。三个候选先前的接受记录不改。本包没有执行诊断；Root 发布并审阅具体请求后唯一派发。

每 seed 使用同一 512 个已反复曝光的训练 context，N=512、eta=5，epsilon=1/N 仅由 N 固定。新分布集合为 mu=(511/512)*uniform512+(1/512)*nu，nu 为该支持上的任意概率分布。不读取 USPS，不声称新 holdout 或新输入域保证，也不按观察的最坏索引再次拟合候选。

root 目标是 -(1/5)log(sum_x mu_x*m_a,x)，m 是保存的完整联合 q+ 叶奖励 exponential moment。原 mean conditional CE 仅原样旁列，不能替代 root。该诊断不重新计算任何 exp/log、模型、梯度、LP、数组或叶奖励。

## 保存值和数学

依次读取每 seed 的16个 cheap TRACE 与16个 CE_TRACE，逐行确认 seed/index/ID、完成与恢复字段，以及两端 reward/numerator payload 的原 SHA 关联。每文件32行和真实 EOF；合计1536 cheap行、1536 CE行。输入只有99件已选保存文件，不读取13个旧cheap拒绝的trace来补CE。

两端 quality/reward/correct/pixel/MAC 的保存确切 dyadic 均值与 pair差相互核对，再核512均值等于原 SUMMARY。moment只解析原160位包围区间。先复核原 uniform moment 的下向 floor/上向 ceil 聚合，不再执行对数。源已核实际 staged字段，cheap trace的 root_mixture_row_moments 本来为null，真实 moment只在 CE_TRACE中。

对每个 simplex 顶点j，先按确切有理数形成两端 moment 区间：
L_a,j=[511*sum_x(lo_a,x)+512*lo_a,j]/(512^2*2^160)，U同理。
比率下界rL_j=L_1,j/U_0,j，上界rU_j=U_1,j/L_0,j；所有分母须严格正。线性分式在该有限凸包上的最大值由顶点达到，故 r*=max_mu M1/M0 被 [max rL_j,max rU_j] 包围。

最坏root增益 -log(r*)/5 的确切有理下界为 (1-max rU_j)/5，上界为 (1/r_L-1)/5，其中 r_L=max rL_j。使用 log x<=x-1 与 log x>=1-1/x；这些是保守包围，不称已求精确对数。严格root门：rUmax<1为true；rLmax>=1为false；否则null/interval_unresolved。

对 adverse差 d=(-DeltaQuality,DeltaPixel,DeltaMAC)，支持函数严格等于 [511*mean(d)+max(d)]/512；三个硬门分别要求该值<=0。费用不抵消质量或像素门。原 reward差仅作保存均值复核，不从 quality-浮点费率*MAC重新构造。每seed四门独立，不以pooled结论替代。

保存512个ratio区间、上包络最大索引、下界见证及所有可能真实最坏context的ID。上包络索引不冒称已经确定唯一最坏context。原全部 SUMMARY negative_rows/counts、old mean/conditionalCE/root区间及接受结果随每seed原样保留。新的稳健门false或null仍可有诊断H0；H0表示计算完成，不改旧接受。

## 最薄入口与资源

单进程 run_saved_robust.py；复用已审 e96_qual_owner_io.py 的有界字节Book、strict JSON、save/inventory。三个gzip行/EOF/close函数从 baseline core revision02逐字复用；不引入模型/NPZ路径、不建立第二套Owner。原模块原件不改。Book本次独立cap为768MiB读、800次；其中已选99文件单遍257323735B，两遍514647470B，另包括固定stdlib/source/原parent闭包前后字节。

固定 Python3.14.4，-I -S -B；复用158文件的原stdlib字节清单，全部前后SHA核。系统runtime文件允许其本次自然nlink，先读实际值并要求前后相同；研究源码/输入仍single-link，不假造硬链。该合同明确是runtime字节与本次链接稳定性，不声称复用了别处硬链元数据profile。

gzip数据总量上限6GiB，96流单独最多96B sentinel；每行16MiB、每卷128MiB、固定32行。API返还字节先记再判定；正常 EOF 读到0B。相同首错保持，close失败单列。Fraction输入/返回均4096位、最多200000返回/500000调用，比较/GCD/JSON不冒称逐条登记；实际CPU/墙钟另报。

请求H360s/CPU100%/512MiB；入口300s cooperative门。输出最多8MiB/16普通文件；完整成功恰3个seed JSON+RESULT+MANIFEST=5件。原文件不改，输出新root/run_v1不存在才创建；不换key自动重跑。无subprocess、无HIA/Native/网络/安装或Git行为。

完成同时要求99原保存件、源码及158 runtime前后身份同一、96gzip全闭合/EOF、原parent实际child0/ECHILD及全部旧保存值核对。新的H终态与完整双EOF由Root正常收取，入口不能自称观察到外部H。

异常保留首错、已完成seed、active行数、实际读字节、streams、Fraction/CPU/墙钟；未完成seed四门保持null。首次helper加载前失败由原H stdout/退出保存，不能伪造完整结果文件。RESULT中的费用/时间是写RESULT前窗口；最终stdout另给含RESULT/MANIFEST的实际文件数/总字节/耗时，二者不相加。最终写入或期限失败返回非零；不凭较早complete字段单独准入。

## 源码阶段

只完成源码与字节封存；没有调用入口、Fraction诊断、gzip解压、AST、原模型或旧科学。原ROBUST_ROOT_CONTRACT revision02与原科学文件SHA作为来源绑定；未来执行请求使用本包SOURCE_FREEZE实际SHA。数学与后继实验的发布、执行和资源收尾均由Root负责。
