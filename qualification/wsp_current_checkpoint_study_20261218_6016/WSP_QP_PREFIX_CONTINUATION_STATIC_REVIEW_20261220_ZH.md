# protected2271 QP 前缀续接：独立源码静审

审阅者：wsp_resume20。范围为完整 REVISION_WORKER.diff、restore_completed_prefix 的新增全文及完整 local_supervisor.py、资源差异；没有 import、调用任何目标函数、数值解码、H/endpoint 计算、solver 或模型。此记录不替代根准入，也不构成执行结果复验。

被审 worker 为 38258 字节、SHA `97aac9f13845a1ea6b991469c027dc7eca2ba69e6c2953311ea42f7e9b78f73d`。它将首次失败的九件完整 UTF-8 原件嵌入协议，逐 bytes/SHA 检查；原协议、原 worker、同 12 数据 pins、原数值 helper 和 proposer profiles 被显式绑定。原 supervisor 的 stopped、exit2、无 timeout、source unchanged，与 worker 的确切 libc.fegetround AttributeError 和原 counts 一起构成前缀边界。QP、candidate 和 model 计数必须均为 0，因此没有把已调用 solver 的状态假作首次 QP。

恢复过程从固定原 checkpoints 重新做 IEEE/Fraction 字词解码，核 B49 原点/中心与保存 geometry 一致，并从同 SHA INNER_ROWS 恢复原顺序、z0 和 reserve。它不调用旧 validate，因而不重做 2271 个基线点积、2271 个 storage-error 行、2914 个 endpoint 或完整 norm。保存几何及 reserve 的数学可靠性继承原已完成、已 pin 的前缀；这份静审没有重新证明这些原数值。重复解码的 109008 个 H 字、392 个参数字单独写入 PREFIX_RESTORATION，不能把“0 新点积”说成“0 CPU 工作”。

COUNTS 在恢复完成后继承旧 counts；最终另报 this_process_counts 及前后两次 worker/child/supervisor 实际成本。若恢复未完成，结果明确只含本进程计数且 prior 成本不可用，未虚构完整累计。恢复后的 QP 矩阵构造/profile 检查是原前次尚未进入的首次工作；原唯一返回向量/一次 RN32/原资格范围没有被前缀设计扩大。

资源边界显式承认两个科学进程，但全部进程累计最多一次 QP、一份候选；旧原 supervisor 与 durable claim 必须停止且已观察 CPU/wall 均小于 2 秒。新 child CPU43/44、wall58，以及 worker CPU38/wall53、pre-QP CPU8/wall13，均按保守 2 秒扣除。原 solver callback 18CPU/25wall 未扩展。supervisor 报实际累计，不把 reaped-child RUSAGE 称为 kernel aggregate quota。终止 grace、输出封包、前后源核对仍会增加观测到的 supervisor wall；“58秒”是新 child 监督阈值，不应表述为两个 supervisor 含所有清理阶段严格60秒。

fenv 只把原不可用的 libc.fegetround 改为 libm.so.6 导出符号，声明 FE_TONEAREST 不等于全局 DAZ/FTZ 资格。QP 仍为有解析 jac 的数值优化；它不是零导数工作，也不是实际 FP head/NDU/新 OOS 质量证明。

## 末点和对偶公式的纯数学复核

后续静读了完整 `posterior` 与 `calculate`。写原条件为 $A\delta\le b$、$d_0=B_0-R_B$，目标 $f(\delta)=\tfrac12\|\delta+d_0\|^2$。逐行下界对应 $-h_s\delta\le z_{0s}-L_s-\rho_s$，上界对应 $h_s\delta\le U_s-\rho_s-z_{0s}$，盒约束分别为 $\pm\delta_j\le 1/2$。因此源码的 `at` 确为 $A^T\lambda$，`lb` 为 $\lambda^Tb$。

任意 $\lambda\ge0$ 都给弱对偶下界

$$g(\lambda)=-\lambda^Tb-(A^T\lambda)^Td_0-\tfrac12\|A^T\lambda\|^2.$$

这是对 $\delta$ 完全平方后的全空间最小值；不要求 solver 成功、原返回点可行或 KKT 成立。把保存的有限浮点 multiplier 一次逐项取 $\max(0,\lambda_i)$ 后，用确切有理数重新组成这个下界是合法的。若严格 $2g>r_B^2$，能排除的是**这套固定 reserve/MU 线性内域**与原 B 球的交，不能升级为整个原 B49 域、所有 F32 点或 actual FP 动作不可能。公式的正负号和上下两行权重方向与源码一致。

末点采用独立实际 RN32 后的原 F32 参数字，重新核完整 196 范数、原 eta 盒和全部 2271 个理想区间。直接末点门不依赖未舍入点可行、RN32 reserve 真能覆盖或对偶最优性；所以 reserve 实测是否通过作为单列诊断并不代替末点门。若 eta 超过 1/2 即使只有一格也必须拒绝，不能在已经冻结的单返回点预算里默默投影或更换候选。QP 的原 reserve/MU 内域与 Adam 的 CE/原球盒数值轨迹也不应称为同一优化问题；可比较共同最终域、保护/实际质量和总成本。

在上述范围内未发现新的源码数学问题。此处没有重放任何数值，也没有独立计算实际 dual 大小、候选间隔或质量计数。实际终态、数值结果和后续质量采用必须由原唯一执行的完整回执决定；本记录不授权重跑或扩预算。
