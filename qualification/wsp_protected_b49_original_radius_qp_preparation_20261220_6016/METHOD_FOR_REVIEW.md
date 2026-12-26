# Protected2271：保留原 R4 的单次 Belief49 凸二次规划准备

状态：仅冻结方法、源码和输入；本文件不授权数值执行。新科学身份为
wsp601614-belief49-protected2271-qp-20261220-v1。所有 venue 合计最多一次 solver、一个 F32 候选，0 Actor、0 新标签、0 训练、0 DP。旧 private singleunit / joint 的 unknown 状态不变，旧 protected LP 已完成的失败也不重跑。

## 1. 这个问题与已执行 LP 的精确关系

原固定集合 S 是 SAME50 与 BP4 在共同平台 2288 行中的全部原正确行的并集：50 + 2267 - 46 = 2271，合计 7515 个目标竞争比较；17 行原不正确且不属于 SAME50，仍保留身份但不进入本次约束。历史 Fresh128 的 901 行已经暴露，不是新 OOS。本次不重新筛选，不从损伤最大的若干行择样。

旧 protected LP 完整结果 RESULT.json（b7ad3938…25376）证明了该一次程序的实际终态，不是全域数学排除：它得到 2271 个各自非空的概率区间及 2271 个不同的 H 行，唯一 HiGHS 调用数值报告当前内域不可行，没有候选。完整原件存于 Hepta_Protected_B49_2271_Local_Actual_Complete_20261220.private.zip（08f530fa…90b75）。

此次保留原 BP4、R、H、S、目标和合法动作所导出的全部 logit 区间。直接消费原 INNER_ROWS.jsonl 的 L80/U80、RN32_reserve、z0，以及原 INNER_PROTOCOL_SUMMARY.json。2914 个已保存 N24/80 位 logit 包含区间逐 SHA 绑定，只读取及检查尺寸/宽度，不再次计算 log、sigmoid 或 atanh 级数。原 LP_LITERAL_INPUT.npz 前 4542 行、前 49 列与 rhs 原字被复用，运行时逐行对照确切 H/区间的原浮点转换。旧 u、t 列、Linf 目标和保守线性球项不进入新 QP。

## 2. 原参数域与凸 QP

记 b0 为 BP4 的 Belief49，r 为原 R 的 Belief49，delta=b-b0，d0=b0-r。49 坐标包括 bias。Q147 固定，令 C_Q=||Q_BP4-Q_R||²。原完整头域严格是

C_Q + ||b-r||² <= 16，且 |delta_j| <= 1/2。

原输入的完整 checkpoint、原域 source/proof 和全 196 个参数都绑定。不能只检查 B49 到 BP4，不能遗漏固定 Q 消耗，也不能省略 bias。

对每行保存的 h=(H48,1)，旧数学已给定存储后的充分区间 L_s <= h·b_hat <= U_s，且区间包含原 MU=2^-16 正余量并与 [-700,700] 相交。设 epsilon_j 为原 F32 坐标误差界，E_s=sum |h_j| epsilon_j。优化中保留

L_s+E_s <= h·(b0+delta) <= U_s-E_s。

以 A delta <= beta 记上述 4542 行，加 98 条 +/-delta_j<=1/2，共 4640 条。新的连续参考问题为

min_delta  (1/2)||delta+d0||²
s.t. A delta <= beta。

目标 Hessian 为 I，约束凸且闭，盒有界；非空时有唯一连续最小点。求得最小距离后，将 C_Q 加回即可检查原 R4。没有把原球扩大，也没有降低任一状态的 logit margin。旧 LP 中

2 d0·delta + eta sum u <= 16 - (C_Q+||d0||²) - E_norm

使用 delta_j² <= eta|delta_j|，可能丢弃原球内可行点。新问题不再使用这个不等式。

这不是对原 LP 的重跑：可行参考多面体不再被旧保守球截断，目标由最小 Linf 改为最小到原 R 的平方距离。除这个明确的规划变化，状态、参数、eta、RN32 行、数值精度及最终质量门都固定。

## 3. F32 存储与接受条件

完全复用 exact_numeric.py 的 direct rational-to-binary32 ties-to-even。唯一 solver 返回向量先作为 F64 原字解析为 Fraction，和 b0 精确相加后只舍入一次。允许变化的 checkpoint 字节仅 [17384,17576) 与 [17588,17592)，其余所有字节保持原 BP4。

对连续盒，epsilon_j=rn32_error_bound(|b0_j|+1/2) 与原 LP 相同。原保存的统一范数余量

E_norm=sum_j [2(|d0_j|+1/2)epsilon_j+epsilon_j²]

仍逐项核对。若原始 QP 向量精确满足所有线性行，且 C_Q+||delta+d0||²+E_norm<=16，则可推出舍入后的半径通过。这个充分条件可以记录，但不是唯一接受办法。

独立后验始终直接检查存储后的真实 F32 候选：

- 全 checkpoint 非 B 字不变，Q147 与 body 不变；
- 完整 196 维到原 R 的精确平方距离 <=16；
- 每个已存 B 坐标相对 BP4 的绝对改动 <=1/2；
- 全 2271 行精确 h·b_hat 都在原 [L_s,U_s]，并位于 [-700,700]。

原始向量的微小线性残差或 solver 超时本身不否定一个通过这些独立条件的候选；反之 solver success 也不能替代任何后验。舍入前 eta 边界可能因 RN32 跨出半步，所以存储后的 eta 必须再核，不假设自动通过。未通过的唯一候选仍完整保留，绝不继续调整。

这些是固定 Q/保存 H 的理想实数参考条件。实际 Actor 的 dot/clip/exp/sigmoid、全部 2288 动作保护、NDU 与价值 law、OOS 都没有在本任务执行或获得资格。候选成功后必须另冻结原实际头门。新的候选不能继承旧 b980 候选仅 SAME50 通过的事实。

## 4. 数值提出器与实际依赖

只接受两组已实际观察到的 proposer 版本：本地 Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0，或先前正常 Colab 成功任务的 Python 3.13.18 / NumPy 2.4.6 / SciPy 1.16.3。threadpoolctl 实际版本记录并核其 loaded-libc cache 和 inventory API；线程池必须真实为1。每一组四份 SciPy Python 关键源都有独立 pins，本地原字直接读取，1.16.3 从 scipy/scipy 官方 v1.16.3 tag 获取完整原字。新云运行仍需实际版本/源码通过，旧profile不宣称新runtime已复原。只读发现本地 OSQP、Clarabel、CVXOPT、qpsolvers 不存在；不安装依赖，不换求解器重试。

调用 scipy.optimize.minimize(method="SLSQP") 一次。SLSQP 是一般序列二次规划算法；此处送入它的是一个凸 QP，不把 SLSQP 数值 success 当成精确凸优化证明。初点 delta=0 对应原 BP4，不使用失败或旧候选 warm-start。设置固定 maxiter=100、ftol=1e-10、disp=False，明确提供：

f(delta)=0.5*(delta+d0_float)·(delta+d0_float)
jac(delta)=delta+d0_float
c(delta)=beta_float-A_float@delta
jac_c(delta)=-A_float。

显式梯度是这个有限二次目标和线性约束的解析导数，没有神经网络 backward、Adam 更新或训练 loss。不得把“0 神经网络梯度训练”说成优化器完全不用导数。提议器使用固定原浮点矩阵，精确后验则用原有理数 A、beta、d0，不用其浮点近似作为数学证书。d0 是否可被 F64 精确表示会实际记录。

98 个盒约束作为普通 inequality 提供，而非 SciPy Bounds，因该版本返回的 multipliers 不包含 Bounds 的乘子。两版本 _slsqp_py.py、_minimize.py、_optimize.py、_lib/_util.py 逐 SHA 冻结。官方版本文档：
https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.minimize-slsqp.html

已静读关键实际源：1.16.3 直接 callback(np.copy(x))，1.17.0 经 wrapper 支持中间结果且会捕获 StopIteration。为避免混同两者，统一用 callback(xk)，超时抛自定义 QPBudgetStop（RuntimeError 子类），两版本都向外传播并被本程序保存为唯一调用失败；不从该未返回的内部迭代提取候选。正常返回时两版本提供 multipliers，但其数值来自 QP 子问题，不能直接升级为精确 KKT。
官方 1.16.3 原源：https://github.com/scipy/scipy/blob/v1.16.3/scipy/optimize/_slsqp_py.py

## 5. 可核的精确对偶下界与 KKT

若唯一返回结果含全部 4640 个有限乘子 mu，固定地令 lambda_i=max(0,mu_i)，以 Fraction 解释每个保存的 F64 位字；没有新 solver、活动集搜索或阈值网格。这是一份额外对偶候选，不改变模型参数候选。

对于 A delta<=beta，lambda>=0，拉格朗日函数为

L=0.5||delta+d0||² + lambda·(A delta-beta)。

令 v=A^T lambda，精确对偶下界为

g(lambda)=-lambda·beta-v·d0-0.5||v||²。

它对每个满足同一精确线性域的 delta 都是目标下界，即使返回向量不满足原始约束、乘子不满足互补性，或者 solver 数值报告失败。程序用精确有理数累计全部 4640 行、v 的49坐标、lambda·beta。

只有同时精确验证 primal feasibility、delta+d0+A^Tlambda=0、所有 lambda_i(beta_i-a_i·delta)=0，才可标记“固定 reserved-inner 连续 QP 的 KKT 已证”；严格凸性随后给出该连续问题唯一最小点。不会声称存储后的 F32 离散候选最优。

如果 2g(lambda)>16-C_Q，可以精确排除“本次 RN32-reserved 充分线性内域与连续原 R4 的交”。这仍不排除全部原标签可行域、所有 F32 可行候选或真实 FP Actor：该内域含 MU/logit包含/RN32留量收紧。本程序的 ideal_protected_B49_excluded 在普通数值失败、KKT失败和这个局部对偶下界情况下都保持 false；actual_FP_exclusion_admitted 恒 false。唯一特殊先验是固定 Q147 自身若已超原 R4，可直接判原固定 Q 域无解，且不调 solver。

## 6. 冻结计算与停止预算

所有 venue 合计一个科学子进程、一次 minimize、至多一个返回向量的 F32 checkpoint、49 次 direct RN32。不得保存各迭代候选并挑最好。callback 只保存调用序号和时间，不读取或保存中间候选、重新计算 objective 或模型。

计数单列：

- 2914 个旧 logit enclosure 读取，0 新 enclosure/log/sigmoid/atanh；
- 2271 个原 baseline exact logit、2271 个行 RN32 reserve 核对；
- 4542 个原浮点线性行字节核验；
- solver 真实 objective、objective jac、constraint、constraint jac 进入与完成次数分别记录；
- caps 为 objective 2000、objective jac 202、constraint 2004、constraint jac 202；超额进入会记录为拒绝，没有执行该次运算；
- 最多 101 个 callback 记录，超过时停止；
- 有返回点时 2271 个 raw delta 精确点积、4640 条原始约束、最多4640条精确对偶累计；
- 一个存储后候选的2271个精确 logit，最多3次完整196维范数账本，0 actual FP head/argmax/训练/DP。

开始 solver 前总 CPU<10s/wall<15s。solver callback 与函数入口均检查 solver CPU18s/wall25s，以及 worker CPU30s/wall45s；callback 和函数入口超时统一抛 QPBudgetStop，保留异常且不从未返回内部状态挑候选。它们是协作式检查，单次 native SLSQP 调用可能跨过阈值，绝不称 API 硬时限。整个 worker 另有 CPU40s/wall55s 检查。

科学进程的硬 CPU soft45/hard46、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、one affinity、nice15，由封套在导入科学源前施加。父 supervisor 的 wall60 门负责终止进程组；普通OS调度/终止存在完成延迟，并非 cgroup 总额。父进程在 spawn 后另施CPU10/11、AS512MiB等限制；RUSAGE_CHILDREN只记已回收子进程实际账本，不声称硬 aggregate CPU。

预估仅说明规模，不声称未测得的耗时：49变量、4640行，实际 SciPy 源的工作 buffer 为746016个F64（约5.97MB）；另有若干约1.82MB稠密矩阵。固定进程预算才是执行门，没有为了成功自动提高额度。

## 7. 来源、运输与失败保全

12数据文件加 worker/helper/method/protocol 共16，单件<=4MiB、完整<=8MiB，符合普通 v14 private input 尺寸；不内联绕262144 cap。LP literal 3,755,356B是最大数据件。输入通过原 supervisor 完整输出 pins、原 INTENT/协议 SHA 以及已完成 RESULT 串接，所有新数据只是旧字节复制和原回执封装。

当前普通 private-stage 的新 phase release 已注册，root 正推进最小正常 private-input probe；在该结果出具前，本文件不宣称完整 stage→科学终态资格。优先准备16文件普通云输入，并等待root根据该新probe选择唯一场地；不把 inline 成功视为 private-stage 资格。同时保留待审 local amendment，不预先执行本地，不接触旧 unknown 请求。若 root 选择本地，则一次性 workspace durable claim 与 /tmp execution root 同时 create-only，另一 venue 不允许再执行。

沿已审 threadpoolctl 的 RTLD_NOLOAD libc cache 路径做真实线程清点；不禁用 threadpool_info，不绕线程门。profile 使用 os.uname 的现有字段，不调用 platform.platform 的外部 processor 探测。Python audit 保留并拒绝所有额外进程、网络与 SDK；新拒绝事件附有界调用栈，不能反推旧 LP 只记录事件名的具体成因。原旧 subprocess.Popen 拒绝仍保留且没有重跑。

科学输出每件<=4MiB，总<=8MiB，RESULT预留128KiB；父 entry 在 worker 完结后尽量把实际输出全集及SHA清单收入固定 OUTPUTS.zip，单ZIP<=4MiB，并留固定 ENTRY_RESULT。失败、超时、unknown 不重跑、不改参数；父终态、输出全集、原始文件与Library归档才能支持完成声明。

## 8. 与匹配传统训练的边界

独立 Adam CE 对照由 WSP 分支准备：同 BP4、同原保护 S、同固定Q与B49、同完整 R4 和 eta、同原标签/合法mask、同最终F32质量门。两边优化目标不同：此处找有限充分 logit 域内到R的最近连续点；CE 是梯度损失最小化。不能把其各自优化器成功指标直接互比，也不能把旧 matched161/T、另一 R3/Joint19633 或历史 fresh 的结果当这组对照。两边最终按同一保护质量、原域约束、实际模型验证与完整资源成本报告；新增范围或候选选择必须另行冻结。
