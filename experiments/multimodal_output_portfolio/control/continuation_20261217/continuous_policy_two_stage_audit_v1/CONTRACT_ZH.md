# 两阶段共享头：固定原件的独立验算

PREPARED_NOT_EXECUTED。只读固定七件 actual、原 matrix/features/teacher、实际 SOURCE/INPUT 与正常终态；ROOT 唯一运行。此 checker 不导入搜索器或模型，不调用 SLSQP/DP/LP、exp/log、梯度、rank 或新采样。

独立数学核心没有复用搜索器的通用多项式展开：按 root STOP、root 非STOP、child 非STOP、child STOP 四种项，直接累加1+8+16个系数，重建完整32原质量和24normalized多项式。直接公式为 root u=qR；child u=qR_a*qC_b/2。

三起点从固定保存数据重建；三返回点从NUMERICAL的原binary64准确整数比恢复。两个阶段的P15 ray修补各自重新计算，不能信任保存的最终概率或数值success。随后每个候选重新构造360个occupancy，核232E、1800非质量F、32原κ与24个δ64；核scale/raw关系、所有保存值及flags，精确排序后固定index3。

P15与原115 box4的证明使用明确remaining两词，阶段预激活R,C及W16=R−C、W17=−差、b=C。源逐词核72个有限F32 feature和两个实际remaining值；Taylor有理界证明|R|,|C|<2，故box4。这个证明是实数构造；不计算权重、不授予actual F32、fine-ticket、Hamilton或NDU改进。

七原件完整manifest size/SHA/Git核；正常request/terminal/source/INPUT/ADMISSION绑定，完整normal0、entered/returned三次与六候选一致。callback trace长度和与库返回nit之和分别保存，不强迫两种迭代口径相同。原资源及时间仅作为已保存记录引用。

I/O与限额沿已成功的独立根耦合checker：CPython3.12.16 -I -S -B -u，CPU工作18/封存19秒、RLIMIT20/21秒，墙25/27秒、28秒默认alarm，AS256MiB、FSIZE1MiB、NOFILE64、1CPU affinity、nice≥15。不是cgroup/外部watchdog。显式Fraction包装≤500000，归一4096bit/临时8192bit。输入14件895774B，单件≤1MiB、总≤4MiB。

输出仅REPORT/FINAL/MANIFEST三件，每件≤1MiB、合计≤2MiB；创建/完整写/fsync/原字读回，输入最后重新全SHA。保留primary失败原因，出版失败为UNKNOWN_PUBLICATION_PREFIX。当前checker未运行，结果与检查数不预填。
