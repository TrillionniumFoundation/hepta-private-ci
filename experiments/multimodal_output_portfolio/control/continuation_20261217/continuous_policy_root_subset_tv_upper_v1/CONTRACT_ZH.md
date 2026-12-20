# 560 根子集 TV 单次求解合同

## 范围与唯一执行

本包保留原固定catalog、8 contexts、72节点、原32κ和共享box4实数115/90头类。原232E与3624F全部保留，追加560条根双动作子集±行，维度424变量/232E/4184F。原160alias及280root singleton不算新行。当前完整系统是否因此收紧、upper是否降低均不预填。

ROOT是唯一launcher。先全文审source/INPUT/预算/合同并核source+13输入，再使用PROCESS的唯一exec_command_request：CPython3.12.16，-I -B -u，stdin逐字等于INPUT；NumPy2.3.5、SciPy1.17.0。actual_one必须不存在。source遵守根AGENTS：无__future__。

最多1次HiGHS-ds，time_limit4.0、maxiter10000、presolveTrue、primal/dual feasibility tolerance1e-9、threads1、parallelFalse。整体沿用25CPU/40wall工作、28/43封装，CPU30/31、512MiB AS、1MiB单文件、64fd、core0、45秒alarm、单个允许CPU、nice≥15和全部BLAS/OpenMP环境1。CPU0/wall START在stdlib import后；实际runtime/limits保存。

## 输入与旧证据

13件固定输入：原ZIP、COUPLED_MATRIX、旧独立matrix REPORT/FINAL、正常variance-dual-transport LP_SYSTEM/ROOT_NORMAL、旧root-variance ROOT_NORMAL/RESULT/ROOT_FLOORS、新shared90 strict-real ROOT_NORMAL/RESULT、TV理论、TV适配源。全部由source FIXED和INPUT双重bytes/SHA绑定；源自身由INPUT固定，stdin按input_path逐字确认。工作末重读所有输入及source。

三个旧正常receipt必须绑定相应实际LP_SYSTEM、RESULT、ROOT_FLOORS。复用旧已证952个inner variance cut和8个rho；不重算1920/3600菜单，不新算R/inverse/exp/tanh/模型/候选。科学有效性来自已完整接收的原证据，几个布尔字段本身不是新证明。subset理论与适配源只读hash，不import。

## 完整重建

固定处理16archive members、72节点、584leaf，核原quality support、Q32 payoff、payload次序、公共组、context prior与checkpoint。8个root的128个F32字以整数dyadic重建28×16距离项，与原矩阵及独立audit的28个D/L逐项相等。所有原public/feature字节仍核对，但不输出巨大完整public history。

全部2344原E/F、3856旧LP行解析；原232E/2112F逐项有理保留。每context的九flow之和H_c须等于完整leaf总概率，rhs和为1。所有32quality从原leaf重建；数值预条件为(f−κH_c)/s，span=0的text取s=1。upper不加入δ/γ/P15。

560行按context对、双动作子集、sign=+1再−1固定顺序追加，四个系数为±1，RHS与旧singleton相同。原unit upper仍在3200+j，j=0…423。不能按结果删除inactive或失败的子集/context/方向。

## 完整对偶与bound

原finite binary64 marginal hex全部保存并转换为精确Fraction，z非负投影明确记录。quality回原尺度为z=z'/s及该context九flow的y+=κz；逐列核424个系数及objective恒等式。这是精确有理预条件系统与原尺度的等价，不宣称舍入后的binary64矩阵逐字等于原矩阵。

对完整4184行/424列计算d=Eᵀy−Fᵀz−c。epsilon_j=max(0,−d_j)加到原unit-upper的z。全部232y、4184z、424before/after残差及epsilon均保存；所有修复后列和z非负，bound增加量必须精确等于sum epsilon。HiGHS fun不是严谨bound，status success不是global optimum。status非0、缺失非有限marginal或异常均UNKNOWN，不重跑。

新dual覆盖sup_{P_TV}Vν。旧rho在整个原P统一有效，故Droot=(2/75)sum rho仍可用。只对implicit取min(旧U,B_TV−Droot)；root D只扣一次，inner D已在952cut中不能再扣，17/221184也不另加。mean/MV继续报告原upper；不平均三个profile。

严格接收的A/B/C区间全部保留，包括重复A=B和原C>A。对三profile×三角色全部报告[0,U−lo]与[U−hi,U−lo]；后者不是正的global gap下界。当前lower不重评、不替换来源，不声称Torch实际操作或Hamilton16/fine64执行类闭合。

## 输出、失败前缀与正常接收

固定八件：ADMISSION.json、LP_SYSTEM.json、NUMERICAL.json、LOWER.json、CERTIFICATES.json、RESULT.json、RECEIPT.json、MANIFEST.json。阶段完成就写文件，写前核1MiB帽、写后回读。未到达的阶段标PARTIAL_NOT_SCIENTIFIC_SUCCESS，封装失败保留已写原前缀和UNKNOWN_PUBLICATION_PREFIX，不造完成产物。

成功要求原进程exit0、COMPLETE_ROOT_SUBSET_TV_SINGLE_LP_AND_EXACT_DUAL、固定菜单全满、postimage通过、八件与manifest完整，并经ROOT独立完整字节接收。生成器自己的complete不是ROOT_NORMAL。counts.checks的RESULT/RECEIPT快照早于最终写入检查；科学菜单的固定计数必须相同。

失败保留原件，不自动重放、不加预算或精度、不删case；旧upper/lower继续有效。沿用旧bound必须标old_bound_fallback_without_new_solver_success。dual正常但未降低upper也如实报告。旧sibling320 v1输出帽失败与ROOT另立v2的正常结果均不改。

## 后继独立核验

actual正常后才能绑定独立checker的实际输入pins。checker不import producer，不求LP/R/模型；从原ZIP及已接收旧LP重建560行、保留全部旧行，独立解析NUMERICAL原hex，核quality尺度、全部424列/4184非负乘子修复及bound，再核八rho的Droot与全部9角色gap。不能提前把未知actual写成成功。
