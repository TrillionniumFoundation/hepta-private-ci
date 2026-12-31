# a37ba1f7 source dual gap：独立静态审阅

## 结论与边界

固定审阅提交为 `a37ba1f7efaf38a2def20e82a9307803f1d27209`，仓库 `TrillionniumFoundation/hepta-private-ci`，目录 `research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/source_dual_gap_v1/`。九份文件一次批量读取后完整静态审阅，逐份 Git blob SHA 与本地 SHA256 已核。提交接口列出的改动路径也正好为这九项。任务给出的 parent 短 SHA 为 `7a3547b0`；本次简化 commit 响应没有 parent 字段，不补造完整 parent 身份。

**物理 ridge 下界、精确可行性条件、非零等式反例与小规模 KKT oracle 的数学均未发现阻断错误。** 472 对、232/240 分类和 2132 断言的公开计数与固定源码相符。它闭合的是固定物理二次目标的下界检查方法和一份公开小例资格记录，尚未闭合真实 checkpoint 参数来源、实际候选可行性、native 模型质量或多主机性能。

**λ>0 是本 ridge 核及距离界的硬前提。不能将它直接套到根线程已冻结的新 KL λ=0 构造。** 目标函数不同，而且这里的分母2λ/λ及强凸参数必须为正；即使另有Hessian正定条件，也需另外证明相应强凸常数，不能把0代入当前公式。

外层存在两项具体静态风险：R1，晚观察终态和 timeout 标志没有完整进入成功门；R2，Popen 后的 identity/start-receipt 操作位于 cleanup try 之前，可能缺终态与成本回执。这些不能被反过来写成原次短运行实际超时或失败。原 private PROCESS_START/PROCESS_STATUS、原 stdout/stderr、任何外层 wait4 回执本次均未取得或阅读。

审阅只读：0 源导入、0 资格重放、0 模型、0 科学数组文件读取、0 solver 调用、0 HIA/native、0 Git 写入。

## 1. 九份已读原件

| 文件 | 字节 / 行 | SHA256 |
|---|---:|---|
| MANIFEST.json | 1270 / 43 | 55541123acd2fe3471c9c30ecc79915e16c012036aa38c5418f6e48bee2512d7 |
| OBSERVED_RESULTS_ZH.md | 2907 / 27 | 3f17725017e1295738217100a9cfd30fea0a518479c255657eb7306463d94aa8 |
| PROTOCOL.json | 1664 / 50 | e91885303ba0e33f71ea274a7ff32dc442ea21377a0a8833324d7f42cdd5fedd |
| PUBLIC_FILES.txt | 156 / 9 | 40cba45a8e23832560ca6b7c64e143d6b8aa7c2be5c60ab36e8b1a104e9205fa |
| RESULT.json | 3037 / 1 | 7221b1cbc561e4230b6f4b5f7960100e50c809367264deb56c29f25f3becab89 |
| THEORY_ZH.md | 5470 / 82 | e317527e2e9f94d81a37e76000d8a25efa11dd00e56f49b11bef374e3be805b5 |
| check_source_dual_gap.py | 10169 / 202 | 83190425e1d9515aa65973f3ed0a37f1b1172375ec62f27f98308988c24fe6fa |
| run_source_once.py | 6516 / 132 | 0d852df427eee33400e33013faa1119bf8e71668ef60a0ddbdcbef98b6767669 |
| source_dual_gap.py | 5267 / 123 | fe6fa88b100beb73e01f8efa24f188802a2e0ee59da951b3c6d9cb96d2fdefda |

固定来源：[原提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a37ba1f7efaf38a2def20e82a9307803f1d27209)。每文件 URL 与 Git blob SHA 保存在独立身份清单。这是逐份全文审阅，不是把目录枚举当作源码审计。

## 2. 物理下界的独立推导

源码 h 的各行表示理论中各列特征 h_i 的转置。对

\[
J(x)=\frac12\sum_i w_i(h_i^T x-r_i)^2+\frac\lambda2\|x-p\|^2
\]

要求 w≥0、λ>0；保护集合为 |Kᵀy|≤ε，可选 ||y||²≤R²，ε/R²非负。可行集合闭、凸、含零，J 因 λ 项强凸且 coercive，故最优点存在且唯一。

令 g=∇J(x)，e=g+Kν，s=Σ ε_j|ν_j|。对任意 y，由 λ 强凸，

\[
J(y)+\nu^T K^T y-s
\ge J(x)+\nu^T K^T x-s+e^T(y-x)+\frac\lambda2\|y-x\|^2.
\]

对右侧的 y−x 完成平方，得

\[
L=J(x)+\nu^T K^T x-s-\frac{\|e\|^2}{2\lambda}.
\]

保护可行时 νᵀKᵀy≤s，故 J(y)≥L。下界对任何供检 x 成立，即使 x 不可行。忽略球约束仅扩大下界所用松弛域，因此仍适用于带球问题；候选的球可行性不能省略。

只有 x 本身属于实际保护盒与球的交集，才有 J(x)−J(x*)≤J(x)−L。最优点在闭凸集合上的变分不等式加上强凸性，给出 ||x−x*||²≤2[J(x)−J(x*)]/λ。源码96–115行先核 exact_feasible，再返回gap/distance；不可行保持None，没有负差裁零。

不要求 K 满秩、不假定 B 正交，也没有把 fl(HᵀB) 当精确 HᵀB。它确实使用解析梯度；没有神经网络反向传播不等于消除了数学上的梯度/伴随。

### Fenchel 等价式

u=w⊙(Hᵀx−r)，q=Hu+Kν，则e=q+λ(x−p)。展开平方使λ||x−p||²/2抵消，并利用νᵀKᵀx−qᵀx=−uᵀHᵀx，得到

\[
L=-u^Tr-\frac12\sum_{w_i>0}u_i^2/w_i
  +q^Tp-\|q\|^2/(2\lambda)-s.
\]

w_i=0时u_i=0，跳过相应共轭项合法。checker的独立Fenchel函数只对sum项除以2，没有把−uᵀr同时折半。核心不除以w，覆盖零权重。

## 3. 非零严格等式

标量J(x)=x²−3x+9/2、K=1、ε=0，x=δ=2^-80、ν=3时，g=2δ−3、e=2δ，所以L=9/2−δ²、J−L=2δ²−3δ<0。δ不可行，负差不是可行解gap；源码和公开RESULT均保留不可行/null gap，未截零。

显式把ε改为δ后，support增加3δ，gap变为2δ²；这是另一个问题，不是原等式自动放宽。球边界例也检查“盒可行、球不可行”。理论的K=η、x=1例说明小的||Kᵀx||不等于靠近等式集合；残差转距离必须另有秩/条件数依据。


## 4. 实现合同和位宽

核心只接收 exact Fraction，输入必须为 dyadic；分子位宽不超过256位，分母为2的幂且不超过2^256。维度为d∈[1,768]、n∈[0,224]、s∈[0,112]，逐项检查shape、λ>0、w/ε/R²非负。精确计算物理目标、梯度、保护值、支持函数和可行性，不使用浮点容差。球条件只影响供检候选是否可行，不影响松弛下界的正确性。

C1是限额表述差异，不是已证明的数值错误。THEORY第74行写中间分母≤2^4096；bounded实际检查denominator.bit_length()≤4097。一般有理数的后者可接受2^4096+1这样的分母。输入dyadic检查没有这个歧义。这里没有证明上述分母可从合法assess输入到达，也不声称原472对违反了任何限额。未来应把文字改为实际位宽定义，或把helper改成直接整数上界。二者须另版留痕，不能改原结果。

source_dot_multiplications=2d(n+s)只登记四次源矩阵向量运算的系数乘法；768/224/112时为516096。它不包括其余标量乘法、输入检查、Fraction内部交叉乘法临时位宽、最大公约数/约分、分配或I/O成本。位宽门检查已规范化的有理值，不能解释为所有Python中间整数都不超过同一个上界。

当前核不取得checkpoint，不证明H/K/p/x/ν的外部来源或decoder质量。将其用于真实候选时，仍须绑定原始物理特征、候选写入值、保护容差和λ；本轮没有执行这一步。

## 5. 独立小型oracle与计数

checker自行组装Q=Σwᵢhᵢhᵢᵀ+λI、b=Σwᵢrᵢhᵢ+λp及目标常数，用独立有理高斯消元求各约束面的KKT系统。它枚举每列状态−1/0/1，分别检查全部保护、驻点和非零盒宽的乘子符号。ε=0的等式乘子不强制单一符号；奇异面明确跳过。任一满足这些条件的面已是SPD目标的全局最优点，所有接受面得到同一点/值是额外一致性检查。它没有调用assess的梯度来构造oracle。

独立手算核对公开最优点：scalar_box为x=1、J=5/2；scalar_equality为0、9/2；box_2d为(1/2,1/40)、459/640，其梯度为(−87/80,0)，第一维上界乘子87/80；mixed_3d为(1/2,−1/12,−1/2)、13/24，梯度为(11/12,0,11/12)，等式乘子−11/12。重复等式例为(−1/4,1/4)、19/8。无数据及零权重例的公开最优点均为各自prior、目标0。这些是静态代数复核，没有运行checker。

固定网格为(−1/2,0,1/2)^d；仅当oracle最优点为dyadic且不在网格内时追加。乘子网格为(−2,0,2)^s。因此：

| 问题 | 候选数 × 乘子数 | 总对数 | 可行 | 不可行 |
|---|---:|---:|---:|---:|
| scalar_box | 4 × 3 | 12 | 12 | 0 |
| scalar_equality | 3 × 3 | 9 | 3 | 6 |
| box_2d | 9 × 9 | 81 | 81 | 0 |
| mixed_3d | 27 × 9 | 243 | 63 | 180 |
| dependent_equalities | 10 × 9 | 90 | 36 | 54 |
| no_data_no_protection | 10 × 1 | 10 | 10 | 0 |
| zero_weight_zero_protection | 9 × 3 | 27 | 27 | 0 |
| 合计 |  | 472 | 232 | 240 |

明确登记的精确断言为3×472+2×232+240+4+2×4=2132。该计数包括额外边界及极端输入断言，不等于整个程序所有need/oracle内部检查。assess调用总数为472+4+2+16=494，其中16为预期拒绝。协议base上界490、总上界512与该固定循环一致。472不是实际checkpoint或768维优化器的运行次数。

## 6. 实际证据和成本口径

本次读到的是公开RESULT及OBSERVED正文，不是原私有进程回执。两层必须分开：

| 项目 | 数值 | 已读证据及限定 |
|---|---:|---|
| 入口CPU | 0.127917599 s | RESULT.cost.entry_cpu_seconds |
| 入口wall | 0.12871767299657222 s | RESULT.cost.entry_wall_seconds |
| RSS | 13,631,488 B | RESULT.cost.max_rss_bytes，入口结束时读取RUSAGE_SELF峰值 |
| 完整子进程CPU | 0.219179 s | 只在OBSERVED正文；原PROCESS_STATUS未取得 |
| supervisor wall | 0.261323716004 s | 只在OBSERVED正文；原PROCESS_STATUS未取得 |
| exit0、无timeout、空stderr、源码前后同 | 作者报告 | 只在OBSERVED正文，未独立读取原日志/进程回执 |
| CPU20/25、wall40 | 事前上限 | PROTOCOL和runner静态配置，不是测得成本 |

checker入口计时在imports之后开始、run()结束后取数；其后的源码hash、JSON序列化/写入/fsync、stdout和进程退出不在入口CPU/wall内。RSS包含此前启动/导入的峰值，但不是独立外层终态wait4的完整峰值回执。

公开runner使用waitid(WNOWAIT)+Popen.wait，并用RUSAGE_CHILDREN前后差计算子CPU；它没有显式调用os.wait4。在已知唯一子进程已回收的正常路径，该差可表示该子进程CPU；未确认回收路径只能解释为已经回收子进程的观测差，不能冒充未知作业完整成本。supervisor wall从前置协议/源hash后、日志open/Popen前开始，到reap/日志关闭后取数；不包括后续源码复核、结果读取、终态序列化写出及退出。

本审阅未运行任何受审程序，因此没有追加资格CPU或模型成本，也没有拿本地文件hash工作的耗时充当数学算法性能。


## 7. 外层R1/R2与修订边界

### R1：晚终态没有完整进入成功条件

run_source_once.py第82–86行先查看waitid终态并break，再检查40秒。若父进程较晚获得调度，观察到exit0时已经超过40秒，程序仍可成功。第128行成功条件也没有检查timed_out；超时分支与自然exit0竞争时，timed_out=true仍可能配合exit0/result/source-match返回0。

这是未来需要修正的实际控制流条件，不是原次0.261秒运行超时的证据。修订应在观察前后记录同一monotonic截止时间，明确区分“时限内观察到终态”“迟到观察”“超时清理”，并将任何timeout/late标志列入最终成功拒绝门。不要根据最终有结果文件反推时限内完成。

### R2：已创建子进程后的异常没有全部进入owned cleanup

第64行Popen返回后，第67–76行读取identity、检查session并写PROCESS_START；cleanup try到第78行才开始。因此/proc读取、身份拒绝或create-only回执写入失败可跳过owned-child cleanup、reap和最终成本记录。PDEATHSIG是辅助防护，不能替代已观察到的终态和完整子CPU证据。

修订应在得到Popen句柄后立即进入覆盖所有后续阶段的try/finally，保持身份绑定后才能向group发送信号的规则。未知身份时不得猜PGID；应以已持有的直接子进程归属和被审阅的cleanup接口处理，无法确认则保留unknown。完整子CPU/RSS在未确认终态/回收时应为null，另列实际观测到的局部usage。源码后读、JSON读取和最终写出失败也须保留尽可能独立的失败/清理记录，不能覆盖原异常或变为成功。

以上修订仅供后续新调用独立冻结。原run_source_once.py、原协议、RESULT和OBSERVED均保持原字节。本次不增加、执行或重放失败控制，也不以新包装器回跑旧472项。小型失败/迟到观察控制的实际准入由根线程另行决定。

## 8. 原私有回执可定位性

这九份公开文件没有给出PROCESS_START.private.json、PROCESS_STATUS.private.json、原stdout/stderr的精确SHA或Library文件名/ID。源码只把逻辑输出设为ROOT/qualification_attempt1；这不是本审阅已观察到的原执行主机绝对位置。不能据此猜私有路径、声称原回执已保存于某个Library包，或用公开RESULT替代它。

PROTOCOL.supervisor_original_sha256=5169287d7af376310648ef9bf73b88ae537b7d9857314dea462bf756f7dabc98是上游supervisor源身份，不是PROCESS或wait4回执身份。根线程若取得作者交接的真实locator，可再独立核原OS成本；当前该证据仍缺。

## 9. 审阅判定

接受范围：λ>0的物理二次下界、供检点精确可行时的gap/距离界、不可行差为负时保持null、零权重与退化保护的数学语义；独立小型oracle源码及公开472/2132/494计数一致性。

保留范围：C1中间分母文字与helper位门差异；R1晚终态成功门与R2早期异常清理/成本缺口；原私有终态和日志未读；真实checkpoint来源、实际高维候选、native质量、HIA或去中心化性能未执行。本方法不恢复未知的大模型权重，不证明FBSDE端点足以识别参数，也不构成根线程新KL λ=0方法的后验最优性界。

交付保留九原件、一次Git读取原响应和精确阅读身份。公开清单仅包含报告、身份/元数据核验及这些已公开的固定源；Git原响应另置完整存档。后续operator方案与本次接受范围分开，不改写原运行历史。

