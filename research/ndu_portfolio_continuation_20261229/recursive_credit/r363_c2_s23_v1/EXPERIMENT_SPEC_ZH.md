# 固定下一实验：C2-S23-v1

## 状态与唯一入口

SOURCE_ONLY。候选 QUALIFY_C2_S23.py 尚未导入或执行。当前已执行的仅是独立 AST/文本检查及 5 项有限有理常数核对，共 30 项静态检查。Root 全文审核后再通过正常 HeptaRuntime Colab/Kaggle 执行；不在审阅阶段进行试跑、预热、模型执行或求根。

候选为单文件标准库程序，完整嵌入已实际保存的 R362 C2 原始行，运行不需要网络取数、外部 package 或另一份训练文件。R362 原候选、采纳理论和原科学输出保持不改。

## 数据与固定参数

输入 C2 行：18183 B / be8ac2cb36157900d65c4f80403546d1b44daff1c14a5efb96c358bedaf7c1a2。来源为实际 CERTIFICATES.jsonl 的 C2 完整行；独立静态程序已逐字比对。

所有 actual root/terminal critic 权重冻结，critic training=0。
物理 theta 从 0 开始，两场景分别独立作固定实际位移 +1/16。
NDU参数 delta=rho=1，beta=lambda=1/4，原 STOP=-1，原唯一 continue cost=0。
实际 encoder 为 E(x,theta)=x+2theta，条件两 outcome 各 1/2。
实际 terminal boundary 为 -1/2+y/4+theta/8。

A 完整输入支持 {0}、权重 1，复用已实际资格的原点误差球。
B 完整输入支持 {-1/64,+1/64}、权重各 1/2，逐输入完整总体 residual 重资格后才加权。这是新的目标输入分布，不能当作 R362 原训练分布已覆盖它。

## 段资格与 gate

两场景保持同一原始 encoder/transition/boundary/NDU 目标，单步前后不改变其输入分布。完整矩形 |x|<=1/64、|theta|<=1/16 上，终端值合法，固定 STOP 相对唯一 continue 的 gap 有严格正下界；终端层无 continuation。

真目标 whole-segment curvature 取 LJ=25/512。该值来自完整 encoder 链的解析二阶导数，绝不是 critic ridge Hessian。
basepoint 的 gbar、Etheta 与 scope identity 匹配后形成：
gbar*actual_delta - Etheta*abs(actual_delta) - LJ*actual_delta^2/2。
严格正才实施物理参数变化。

两份 basepoint 资格均在所有 root true-objective comparison 前完成。真目标只在 proposal 形成后用于比较前后值和保存 NDU interval，不参与新训练、调整 teacher、选步或误差球。

## 完整成功路径的精确调用计划

| 项目 | 固定数 |
|---|---:|
| B frozen-population backups | 2 |
| true-objective comparison points | 6 |
| sqrt / inverse | 各 8 |
| inverse 固定步骤 | 768 |
| finite encoder 映射计算 | 8 |
| transition outcome | 16 |
| actual terminal boundary 值 | 16 |
| frozen terminal / root 值 | 4 / 2 |
| physical theta 更新 | 2 |
| critic training / coefficient updates | 0 / 0 |
| AD / 新鲜采样 | 0 / 0 |
| certificate rows | 4 |
| update trace rows | 4 |
| comparison rows | 2 |
| negative rows | 14 |

有限 forward 映射有真实调用计数，不能称为 0F。没有大模型 tensor forward/backward 或新的训练优化，但该有限物理参数变化必须确实进入 encoder、transition 和 boundary 的前后计算。

## 固定 14 负对照

1. 漏 encoder 项：将 root 参数系数和 EG 错当完整梯度。
2. 更新后沿用 theta=0 证书：STALE_PARAMETER_CERTIFICATE。
3. 固定位移 -1/16：S23_NONPOSITIVE，不实施。
4. 位移 +1/8：SEGMENT_DOMAIN，不实施。
5. 未知 whole-segment LJ：UNKNOWN_SEGMENT_LJ。
6. 冻结后改 root critic：FROZEN_IDENTITY_CHANGED。
7. B 只覆盖一个输入：MISSING_INITIAL_INPUT。
8. 两端 raw>0 而内部 raw<0 的固定二次反例。
9. 单点 j''(0)=0 却有限步变坏的 j(t)=t-512t^3 反例。
10. theta 实际未变却声称有步长：ACTUAL_DISPLACEMENT_MISMATCH。
11. encoder Jacobian 误差未知：UNKNOWN_ENCODER_CHAIN。
12. 保存 optimization normal 很小，真实完整 credit 误差仍非零。
13. 改 cost 为 1/2 后路径跨 STOP，旧 whole-segment 分支无资格。
14. 条件 law 改成 (3/4,1/4)：FROZEN_LAW_CHANGED。

所有负对照保留原件。它们不得使两次正例以外的 physical theta 再变化。

## 成功/失败判据和回执

完整成功状态只能是 FINITE_C2_S23_MENU_PASS，且每个比较的实际目标差区间下端不小于严格正 S23 下界，精确计数全部吻合。

任何 branch、value-box、domain、frozen identity、S23、interval、actual-gain、计数或资源前件失败，输出 FAILED_OR_INCOMPLETE 与首个错误及完成 prefix。不得改步长、重训、重采样、回退为 oracle label 或追加 solver 重试后覆盖失败。

输出为四个 JSONL：CERTIFICATES、UPDATE_TRACE、COMPARISONS、NEGATIVE_CASES；另有 STARTED、RESULT、FAILURE、WORK、FINAL_RECEIPT 五个 JSON。stdout/stderr 由正常资源路径收集。完整科学文件 9 个，加两项日志共 11 个应收原件。

受限预算：有理原语最多 2000000，整数上限 32768 bit，128-bit 数值区间，33项既有级数核心，inverse 96 固定步/次，单文件 4 MiB，总输出 8 MiB；science 480 s、finalization 570 s、外层 600 s、1 thread，继承且不更改系统限制。

这些是已封源码的静态计划。新实际结果、资源分配/停止/释放、成本与时间均必须由后续正常运行回执提供，当前没有这些新回执。
