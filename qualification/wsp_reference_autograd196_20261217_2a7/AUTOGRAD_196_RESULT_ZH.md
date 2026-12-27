# 196 参数真实反传对照：更高根收益与更大编辑量的权衡

日期：2026-12-17（America/New_York）。源码、协议与输入身份先发布到 [3ba4879e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3ba4879ecb6b810ebee04a8aa0ab92e43df46249)，9 个远端 blob 全部核验后才执行。

## 实测结论

**同一参数族、同一设计信息下，固定 2048 步 autograd 终点保住了全部 reference 状态值，并提高了两个根的价值；它的参数改动更大，因此被预注册的最小修改门禁拒绝。** 这不是 BP 模型质量失败，也不能据此声称解析编辑全面优于传统训练。

| 结果 | Improved reference | 解析 v2 | Raw BP，固定2048步 |
|---|---:|---:|---:|
| 相对 parent 的 head 修改范数 | .1059177985 | **.0863963041** | .1959418435 |
| 含共同 W1 删除的总修改范数 | .5041802037 | **.5004432227** | .5304453825 |
| 原 Actor fixed-witness 违约 | 0 / 31,888 | 0 / 31,888 | 0 / 31,888 |
| 参数球、Belief trust、实际 safe-set | 通过 | 通过 | 通过 |
| 每 law 相对 reference 的退步状态 | 0 | 0 | 0 |
| 每 law 相对 reference 的改善状态 | 0 | 46 | **340** |
| 每 law 相对 reference 的改善 / 退步根 | 0 / 0 | 0 / 0 | **2 / 0** |
| Independent law 平均根增量 | 0 | 0 | **+.008703246973** |
| Learned law 平均根增量 | 0 | 0 | **+.007890719585** |
| 预注册最小修改门禁 | 通过 | 通过 | 拒绝：head 范数大于 reference |

33 个根中其余 31 个与 reference 相同。相对更早的原始 parent，v2 的平均根增量为 .04697042645 / .04594129714，BP 为 .05567367342 / .05383201673（分别 independent / learned law）。这些是固定设计规律下的价值单位，不是实际交易盈利。

直接比较 BP 与 v2 的全部保存状态值后，**每 law 有 306 个状态 BP 更好、5 个状态 BP 更差、13,141 个相同**。两个根 BP 更好，其他根相同。因此，BP 没有逐状态支配 v2；两者的内部状态与改动量存在真实取舍。所有退步于 v2 的 BP 状态仍不低于共同 reference。两套 law 与重复状态也不能当成独立统计样本。

## 比较的目标和参数族

本轮不是完整 backbone 重训，而是固定 encoder 后的 Q147 + Belief49 真实 neural-head autograd。两方法共用 33 个既有设计世界、13,452 状态、8,202 个 hidden+mask 组、19,943 个组级比较；core、W1/b1 固定，共同删除 W1 charges 第3列。

优化目标是

\[
\min_\theta \frac12\|\theta-\theta_{parent}\|^2,
\qquad q_w(h;\theta)-q_u(h;\theta)\ge m_{wu},
\]

其中 witness 属于完整 reference Bellman 安全集，u 是合法 unsafe 动作；u<w 时 m=2^-20，否则 m=0，以尊重实际 first-argmax。head 半径4围绕 parent，Belief logit 信赖域1围绕 improved reference。

v2 使用可认证的保守凸二次内近似；BP 对实际 `1-2*sigmoid(z)` / `2*sigmoid(z)-1` 分数求 autograd。两者不是同一固定 QCQP，所以 BP 范数不能用于反驳 v2 的该凸问题最优 gap。另一方面，当前目标只要求保住 reference，再缩小改动量，**并没有把继续提高根价值作为目标**。v2 没有新增根收益与它已求准最小修改问题可以同时成立。

BP 使用同一 improved reference 初值，一条确定性全批量轨迹：Adam lr=.001、betas=(.9,.999)、eps=1e-8、无 weight decay；8×256 步，rho=[1,10,100,1000,10000,100000,1000000,1000000]。不等式增广拉格朗日为

\[
L_\rho=\tfrac12\|\theta-\theta_{parent}\|^2+
\tfrac1{2\rho}\sum_i\left[\max(0,\lambda_i+\rho c_i)^2-\lambda_i^2\right],
\quad c_i=m_i-q_w+q_u.
\]

每256步更新非负乘子，Adam 状态连续保留。两项区域约束通过 reference 射线截断处理；本次实际截断0步。只取预定2048终点，不按测试或完整价值选择 checkpoint。其目标值为 .01919660302，明显高于 reference 和 v2；它达到了可行性，却没有达到预注册的压缩目标。这一个固定配方不能否定更充分优化的梯度方法。

## 读取隔离与真实执行

训练代码只解析4个 train 角色输入，完整读取日志可审计。v2 的 checkpoint 只在 BP 候选字节及 hash 冻结之后被验证进程读取；训练不读取 v2 参数、C/k、未见世界或新的随机数。这是冻结源码和角色 API 约束，不是 OS 沙箱保证。

实际完成 2048 次训练反传、2089 次训练与记录的批量 head forward；独立导数校验另有14次 Torch head forward、1次 NumPy head forward和1次反传。随后在同一 NumPy 运行环境调用三模型的原 Actor 共 **40,356 次**，做198次完整精确 Fraction DP、80,712次状态更新。所有33世界的 q、动作、belief、logit、mass、bank与全部两law状态值均保存。

最终原 Actor fixed-witness 条件另外逐个物理状态检查，三模型均为31,888比较、0违约；它与更宽的“另一个 safe 动作获胜仍可接受”的价值门禁分列。reference 在同平台得到的全部精确状态值与原存值完全相同，输入身份执行前后未变。

另一个研究Agent随后以独立程序复核保存证据，没有import本次验证器或原value core：重新检查40,356个first-legal-argmax、95,664个fixed-witness比较、80,712条Bellman直接代入和80,712次状态比较，重建8,202组共同safe集合，并以Fraction独立核对三个head的范数/trust及reference逐字回滚，全部通过。耗时8.627秒，新增Actor、训练、solver、world均为0；该审核不算新质量实验。源码及结果在 `independent_review/`。

训练内部耗时8.7669秒，验证内部15.8071秒，总科学墙钟25.3461秒；峰值子进程RSS约294,264KiB。原解析 v2 单次求解为3.6408秒，但其完整过程还包括构建、区间/精确证书与一次 Actor 回放；本轮又有三模型回放。两套总工作内容不同，不能把两个单独时间相除作为完整流程加速比。

实际软件为 Python3.12.16、NumPy2.3.5、Torch2.9.1+cpu、threadpoolctl3.6.0。所有 BLAS/OpenMP 与 Torch 都单CPU线程，F64、round-to-nearest。

## 原始候选、回滚与失败保全

Raw BP 是162,023B gzip checkpoint，SHA256：

`5a4cdf9a5117e12dc6699fdd59f4d6e609d3aab3be7abadf30aca49ec4d0da50`。

它没有通过“head 范数不超过 reference”这一预注册条件，因此 gated checkpoint 恢复为原 reference 的完整字节，SHA256：

`b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870`。

两者分开保全，回滚没有遮盖 raw BP 的价值改善。后续新世界对照应使用已冻结的 raw 身份，不能拿回滚后的 reference 代替 BP。当前结果不声称 F32 转换后保持，也不声称 native 执行或生产发布成功。

资源优先路径已记录：此前80run实际使用 HeptaRuntime Colab；本实验私有输入6.41MB，当前 Colab v13 的 source 上限262KB且不支持 private-input-manifest。父任务授权固定本地CPU。最初环境缺 Torch 在科学 claim 前退出；随后共享/tmp曾满，已清除本任务可重建 wheel、保留SHA，再在独立target安装。`/var/tmp` 实际解析为 `/tmp`，没有将它虚报为新增容量。系统 Python 未修改，所有环境失败与安装记录保全；科学尝试只有一次。

## 对 NDU 优化方向的含义

这组证据要求把最小参数修改与最大端到端价值明确分开。一个可执行的后续方向是：先明确要保留的根/状态价值，再在该约束下压缩编辑；或者报告 value–edit-size 的多个可行方案。若利用 BP 找到的新策略来构造后续解析编辑目标，应完整计入这次训练发现成本，不能宣称全程无梯度。

### 两个固定候选的描述性切换阈值

只读取保存的精确状态值与参数范数，考虑

\[
J_\lambda(\theta)=\min_\ell\operatorname{mean}_{33\ roots}
\big[V^\ell_\theta-V^\ell_{parent}\big]
-\frac\lambda2\|\theta-\theta_{parent}\|^2.
\]

两个候选的较低平均增益均来自 learned law：v2=.04594129714378623，BP=.05383201672913362；对应平方范数惩罚为 .003732160683044415 与 .019196603018650896。因此

\[
J_\lambda(BP)-J_\lambda(v2)
=.007890719585347388-.01546444233560648\lambda,
\qquad \lambda_*\approx\mathbf{.5102492164996606}.
\]

在非负lambda范围内，lambda低于该值时此标量目标偏好raw BP，高于该值时偏好v2，相等时两者同分。完整有理数计算存于 `PARETO_THRESHOLD.json`。共同的 W1 删除惩罚若计入，也会在这两个候选之差中抵消，因此切换点不变。

这只描述同一固定参数化中的两个已有候选，不是全部方法的全局Pareto前沿；没有选择lambda、重算模型、修改原门禁或按新测试调参。robust根均值也不能消除BP相对v2那5个退步状态；逐状态保留要求仍须独立表达。

当前所有结果只来自已经暴露的设计33世界。固定候选之后的新世界评估、连续显著性账本、F32存储和实际算术语义仍需各自验证；本报告没有读取新的测试数据。

主要证据：`PROTOCOL_FROZEN.json`、`GIT_FREEZE_RECEIPT.json`、`output/RESULT.json`、`output/train/RESULT.json`、`output/train/DERIVATIVE_CHECK.json`、`output/train/READ_LEDGER.json`、`output/verification/RESULT.json`、`PAIRWISE_POSTHOC_REVIEW.json`。完整私有包保存全部原始预测和状态值；公开发布只包含源码、协议、身份和结果统计。
