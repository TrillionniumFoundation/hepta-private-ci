# 三个递归目标的固定两列族最优性：实际代数核验

ROOT 正常唯一运行最终 source 4ac47870d2a8e6890ee9a21ef946bff1126232f7；chunk a0d56a，exit 0，complete=true、established=true、16 roots / 6 two-column roots / 5 files / 56312 checks。输入固定、开发集未使用，没有模型、codec、数值求根、LP/DP、exp/log 或随机运行。

## 实际证明落点

六个双列根的第一步动作 law、根 STOP 质量和完整首次公开组 reach 均相同。三个 profile 下，每组 rhs 对 p 的导数在 p=1 非正，且每根至少一个正 reach 组严格负。因此，对 hidden J 与 first-continuation 揭示 J 两个已声明信息模型，根递归值均严格递减。十个单列根的概率参数无效。

| 策略域 | 输入索引（只作核验） | 原质量可行区间 [L,U] | 最小可行 u64 threshold |
|---|---:|---|---:|
| public_history | 1 | [45791/49018, 1] | 17232340321498920357 |
| public_history | 2 | [8163/13298, 1] | 11323565338674317179 |
| public_history | 3 | [1193/9357, 1] | 2351925369235384748 |
| actor_feature | 1 | [1786/2513, 1] | 13110181024928475602 |
| actor_feature | 2 | [47049/53192, 1] | 16316379566926618552 |
| actor_feature | 3 | [3511/4156, 1] | 15583859105580903688 |

六个 L 均与原精确混合解一致，ceil(2^64 L)/2^64 均与现有 dyadic64 控制器原字一致。此证明没有改策略或寻找较有利的 profile；它重证了三个新递归目标在当前固定两列族内的最优位置。

## 舍入差和失败率

由 K=q²(1+2α)Σ_g r_g C_g 得到连续两列族最优值至现有 dyadic 选择的八输入平均差界。public_history 的 mean、递归 mean−Var/4、implicit 分别不超过约 1.13442e−23、1.70500e−23、1.34716e−23；actor_feature 分别不超过约 1.39451e−23、2.09658e−23、1.65656e−23。完整 Fraction 保存在 RESULT，显示小数不作为严格判定。

在原完整来源合同下，p_eff(c)=epsilon(c)+(1−epsilon(c))p64(c)，任意 epsilon(c)∈[0,1] 都留在 [L,1] 内。单调性使全 A 为最差端点、成功 word 为最好端点；此前只评价了两个端点的空缺现在由实际满足的导数条件补足。

相对同 profile incumbent，任意输入条件失败率下的平均提升下界为：

| 策略域 | mean | 递归 mean−Var/4 | implicit |
|---|---:|---:|---:|
| public_history | 0.034470362849987 | 0.034704341764174 | 0.047020088637142 |
| actor_feature | 0.034455093677963 | 0.034688471286501 | 0.047007589719688 |

表采用 hidden J；全 A 与 incumbent 均为退化单列，其同一端点界也用于另一已声明信息模型。须保留相同 evaluator filtration；额外公开 error flag/word/J 会改变一般递归值，不能用相同终端 law 代替此条件。原费用位置不变，实际取票费用、物理失败、新停止时间和真实随机源独立性仍不由这次代数核验覆盖。

## 结论范围和原件

这里的最优性针对已冻结的一列/两列条件策略族。生成器仍为 677d，质量下限仍为 95899。它不代表全部 P50 策略、共享 NN 参数空间、新 583913 检查点或自然总体的最优性。已有控制器的整数动作行和部署状态均未变化。

最终五件原件共 102815 B：RESULT 70cdc192a8db428cfeb1748d09fa0daa8c813209、RECEIPT 4c063d8e8151eefd43add4a5966bcc9d06d10f9f、manifest 24c62b8b1e7e40e5bc09d9324ecafc0e6bb1e3d5、source 4ac47870…、INPUT e8e5e797…。已正常 Git 全字读回新结果。RECEIPT 的 CPU 0.207180819 s、wall 0.212692254 s、56300 checks 是出版前记录；正常 stdout 包含另 12 个出版检查。数学窄审先于唯一执行，最终 peer 的 Git 封存晚于执行通知，未被冒称为执行后的独立结果核验。
