# Dense/shared 同目标训练轨迹与实际成本对照：源码候选

当前只有设计与源码；没有导入候选、读取训练数组、执行资格或训练。已有共享图资格 `fa71c67c61f57515b15ff844db4c22d0ef4c49b4` 实际退出 0，覆盖三初值、两个既有训练输入及 324 梯度/216 差分对照；它不是 600 步轨迹或训练吞吐证明。本方案另需审阅、冻结、预发布、源回读和新的运行授权。

## 1. 逐项保留旧目标

旧 `joint_low_cost_training_20261221/model.py` 的 `objective(static=False, greedy=False)` 先算 `quality=sum(mass*leaf_quality)`、`macs=sum(mass*costs)`，然后 `utility=quality−5e−6*macs`；旧 `train.py` 使用 `loss=−outcome['utility'].mean()`。没有 CE、熵项、H、TV 或下界奖励。

本候选 dense 分支调用同一冻结 `JointLowCost.objective`；只在本模型实例的方法边界观察已返回 Linear 调用和 actor 概率，finally 恢复实例属性。shared 分支直接调用字节不改的 `shared_complete`，唯一更新损失仍为 `−shared['stochastic']['utility'].mean()`。两者都先求质量和期望费用、再相减。共享资格的 `dense_reference.summary` 采用逐叶相减后求和，实数等价，但本轮 dense 更新不用该替代求和。

H、TV、greedy 期望和 lower 只保存为辅助值，不加到损失。shared 原函数计算辅助值的时间计入前向；dense 从已经返回的 tree/actions 派生它们，不重复调用生成器。两分支检查、辅助算术及布局并非同一实现，时间比较针对这两份完整执行路径，不能把所有用时变化归因于单一共享操作。

## 2. 任意当前参数处的结构等式

设当前参数为 ω，编码器输出 h，图像 head logits 为 l，初始图像 x₀=σ(l)。图像 refiner 仅读取 `c(h,j,x₀)=(h,onehot(j),x₀)`，不读取早先 token i、T 概率、confidence、已用通道、预算或费用。T 只更换 token，不改变 h、l 或 x₀。因此每个当前参数、合法输入及 i,j 都满足

\[
x_{TI}(i,j;\omega)=\sigma\{l(\omega)+R_I(c(h(\omega),j,x_0(\omega));\omega)\}=x_I(j;\omega).
\]

条件是相同参数版本、确定性函数与输入，没有 dropout、状态更新、随机图像、路径位置/时间或其他隐藏上下文。当前模型没有批归一化状态；不同批布局在实数语义下逐行实现同函数。shared 必须重算当前参数的 live 表，不 detach、不跨更新缓存。源码或上下文变化时须重新证明。

共享节点 u(ω) 的反向伴随等于所有使用处之和：`∇ωJ=Σuses(∂J/∂u_use)∇ωu+其他路径`。原重复节点各 Jacobian 相同，所以共享前后实数目标及可微分支内完整 18 张量梯度相同。encoder、图像、confidence→actor 的链不断；全部 100 个 post-T actor 状态和 320 条历史保留。图像子表达式相等不意味着控制状态可合并。

同初值、batch、参数组顺序与 Adam 超参数下，同一实数梯度给出同一矩状态、偏差修正与下一参数，按更新次数归纳得到实数 Adam 轨迹相同。这来自结构等式，不能用初始化处有限数值相等替代。

实际浮点仍有不同：旧模型用 softmax，冻结 shared 用 exp(log_softmax)；矩阵批布局与反向累加顺序也不同。confidence 排序边界须另看，初始误差不能推出 600 步上界。本轮不改概率公式、精度或 epsilon 追求逐位一致。

## 3. 固定六 fit 与成本

三个 seed 1103/2207/3301，各 dense_joint/shared_joint，共六个新 fit、3,600 次更新。各自重载同一既有 generator/actor，优化器状态为空；固定 mean/scale 和部署费用，不覆盖旧四臂或采样三臂结果。每 seed 共用原 `default_rng(seed+1200000).integers(1078,size=(600,64))` 批次；类别抽样为零。

float64、600×64，theta lr=1e−4、phi lr=1e−3；Adam betas=(0.9,0.999)、eps=1e−8、weight_decay=0，foreach/fused/amsgrad 均 false。先 theta 参数组，再 alpha/beta；18 梯度存在且有限、18 Adam step 同步。没有额外热身更新、重启、早停、clip 或 checkpoint 选择。

每 fit 初末各一次全 1,078 行训练集诊断、batch64，共12次/204个诊断 batch。实际返回 Linear 调用分别计 generator 与 actor。静态前向预算如下，执行时仍要与真实调用核对：

| 范围 | Dense 三 fit | Shared 三 fit | 合计 |
| --- | ---: | ---: | ---: |
| 每输入前向 Linear MAC | 646,432 | 153,632 | 不适用 |
| 更新前向 MAC | 74,468,966,400 | 17,698,406,400 | 92,167,372,800 |
| 初末诊断前向 MAC | 4,181,122,176 | 993,691,776 | 5,174,813,952 |
| 总前向 MAC | 78,650,088,576 | 18,692,098,176 | 97,342,186,752 |

反向 MAC 未知，保持 null。训练 MAC 不加入部署路径的目标费用。激活、概率、排序、优化器、哈希和持久化不在 Linear MAC 内，真实时间另记。

## 4. 完整轨迹与数值判读

每 fit 保存 step0…600 的完整 18 张量参数、600 次完整损失梯度、实际 batch、参数/梯度摘要、18 Adam 时钟、初末 checkpoint 和最终优化器状态。参数长度 14,471，float64 每向量115,768 B；参数与梯度序列每 fit 净数据约139 MB，六 fit约834 MB，全部保留 ROG 独立目录，按 fit 串行归档。

随后只读保存轨迹，逐 seed/step/张量计算 dense−shared 的最大绝对差、L2、相对尺度与逐字节相同。梯度来自各自当前参数；轨迹分离后的梯度差混合状态漂移与求值差，不能称作同点梯度错误。

不设未经论证的参数漂移等价阈值。逐位相同是精确事实，其余参数差全量报告；效用和梯度另外列既有资格 `2e−10` 与 `2e−9+2e−8|reference|` 诊断带，仅引用原协议，不是本轮拟合或长期稳定性定理。超带次数/首位置全保留，不放宽、不删 seed、不选 checkpoint。有限不等价不是执行失败或自动重试理由；非有限、源变更、调用/预算不符、缺梯度或 I/O 失败按首失败停止。

初末完整训练目标不等于泛化表现。此阶段不打开 validation/test，不重新生成旧基线，不用开发结果选择方法。

## 5. 时钟和执行边界

六 fit 串行，固定1103 dense→shared、2207 shared→dense、3301 dense→shared；不插入模型热身。记录冷启动、缓存、顺序和外部干扰，不假设机器完全隔离。运行前由根任务将本任务其他 ROG CPU 科学作业错开，不改其他任务控制。

前向、反向、Adam、检查/摘要、轨迹写入/fsync、全训练诊断、最终哈希/manifest分别计真实 wall/CPU，并保留全部工作在内的完整 fit wall/CPU。用时变化不由 MAC 推导；反向时间不反推 MAC。重叠或系统干扰只限制解释，不重跑挑时间。

独立执行外层保存真实 child wait、上游终态、完整输出和 ECHILD，内部 passed 不能替代 OS 退出。首失败留存，不改冻结源自动补跑。不可重建源/原件存 workspace 或 ROG；/tmp 只作可恢复缓存。候选没有新训练执行授权。
