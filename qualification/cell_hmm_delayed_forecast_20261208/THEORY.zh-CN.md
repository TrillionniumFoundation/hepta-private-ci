# 延迟反馈下的真正未来预测：冻结前方法与边界

状态：FROZEN。冻结时尚未 import/构造 Model，尚未抽取本轮数据 RNG，尚未运行 campaign。
原始核固定为 #8223 的 `bbf3...`，候选核及导数/优化器 adapter 固定为 #8227 的 `b7cad...`；精确身份见 PREIMAGE.json。
本研究只有一个合成 HMM 任务族、两个训练初始化及数据流重复，不把 episode 或初始化称为多个任务族。

## 1. 预测的是未来 Z9

每个 episode 独立从 Z1~Bernoulli(1/2) 开始。
隐状态每步以 q=1/8 翻转；当时的二元观测以 η=1/4 独立翻转，模型输入编码成 x_t=2Y_t−1∈{-1,+1}。
实际先生成 Y_t，再生成 Z_(t+1)，重复 t=1..8；不会生成或暴露 Y9。
唯一目标是 Z9，绝非 Z8 或 Y8。代码的 `latent[:,0]` 是 Z1，`latent[:,8]` 是 Z9。
硬标签映射为 class0 iff Z9=0、class1 iff Z9=1；allowed 为 [1,2] bool one-hot，权重 [1]，action [1,1] 全零。
每次实际 source loss 的 mask/weights、每次 head 的 action 都被计数器核对。

观测后 belief b_t=P(Z_t=1|Y_1:t)。预测先验 a_t=q+(1−2q)b_(t−1)，首步 a_1=1/2。
对当前观察的似然 λ_t=P(Y_t|Z_t=1)，Bayes 更新为 b_t=a_t λ_t/[a_t λ_t+(1−a_t)(1−λ_t)]。
真正未来概率是 p9=q+(1−2q)b8。仅最后观测的标尺使用相同 stationary prior，因此 Y8=1 时 p9=11/16，Y8=0 时 p9=5/16。
它们都额外应用从 Z8 到 Z9 的转移，不能用当前 posterior 代替未来预测。

简单检查：观察 (1,1) 后 b2=33/38，但 P(Z3=1|1,1)=59/76，两者不同。
root 独立从 joint 分布枚举了全部 256 个八步观察历史；本实现按上述 filter 递推，其实际使用的每条历史必须逐 Fraction 等于独立表。
独立 oracle 的五份原件一并保留，不重新运行其枚举脚本；campaign 的解析预测调用与状态更新另计成本。

## 2. 记忆有严格信息价值，但不保证神经模型已经学会

完整历史标尺与只看末观测标尺的期望 log-loss 差，是条件互信息/条件 Bernoulli KL 的期望，非负。
q、η 严格位于 (0,1/2)，同一个末观测可以对应不同的过去，因此在此固定任务上严格大于零。
独立精确 oracle 给出 Bayes NLL 0.5787123362730974、memoryless 0.6210863745552452，理想差 0.04237403828214772 nats。
这两个标尺知道生成参数 q/η；它们是任务结构上限和有限记忆参照，不是与神经模型匹配训练信息/参数预算的已训练竞争模型。

初拟每次 64 个独立评估 episode，其理想两标尺 paired 均值 SD 约 0.0359583，差距仅约 1.18 个 SD。
因此在任何 Model 或数据 RNG 执行前，唯一修正是评估增加到 512/重复；训练、噪声、转移率、长度、seed、学习率均不改变。
该修改来自固定配置的解析精度计算，不是查看模型结果后追加样本。
512 仍不能保证只有 32 次训练更新的神经模型学到优势；支持不足时收益推断保持 NULL，不增 seed/更新或重选配置。

## 3. 三条真实算子路径

全部使用原始小型 diag-SSM：input=1、action=1、classes=2、hidden=3，总计 32 参数。
初始化完全沿用原源码，三个 decay 概率是 [0.5,0.74,0.98]；学习率 .003、clip 5 沿用默认值，无扫参。
三臂同一重复内共享初始化数值、全部轨迹、标签、episode 顺序和优化器更新次数。

1. `bptt_replay`：原 bbf3 Model 对已提交旧 episode 的完整八步 history，在当前 θ 上实际调用 loss_and_grads/fit_step。
2. `trace_replay`：对同一旧 history、当前 θ 建立新的精确 diagonal 导数 trace；标签已释放后才 freeze/teach，并通过 #8227 唯一真实 optimizer tail 产生独立候选。
3. `stale_trace`：预测时在不可变旧 θ 副本上维护 h/E；标签释放后才 freeze/teach，明确把旧 θ 梯度交给当前 optimizer 状态。这是另一种异步更新算法，不将它伪装为当前固定参数目标的完整梯度。

每个 episode 的 latent 初态和 Model h/E 都重新开始；参数、m/v、steps 跨 episode 保留。
每次更新都真实 save/load；trace consumer 本身仍不安装母对象，实验 harness 在核对载入结果后明确更换自己的下一训练状态。
这里没有注册生产 PRED owner、调用生产 adoption 或签 EVAL。
最后另起一个 Python 进程，真实 load 六个最终 checkpoint，只核完整状态身份；不做预测或训练。

## 4. 前两臂为何应等价

同一固定 θ、h0=0、同一 history/action/one-hot target 下，diagonal forward eligibility 与原 BPTT 给出相同实数梯度。
初始 θ/m/v/steps 相同，参数迭代顺序、学习率和裁剪相同，两个真实优化器尾段相同。
按更新序号归纳，前两臂每次更新后的训练状态相同，因而下一次实际预测也相同。
源码 SHA/算法标签可以不同，不能要求来源身份本身相等。
实际浮点加法次序可异，故预先设置 atol=5e−12、rtol=5e−11；这只是本次数值验收门，不是全域浮点误差定理。
逐更新比较 64 对真实 BPTT 返回梯度与 trace raw proposal（2048 个坐标），并比较全部 p/m/v/steps 和预测 logits。
不新增 finite-difference sweep；本轮问题是使用已验证算子的时间语义与学习生命周期。

## 5. 标签可见性与迟到更新

逻辑 tick e 先保存该 episode 三个神经预测及两个解析预测，再释放 episode e−4 的标签；之后按固定三臂顺序更新。
32 个训练 episode 后只 flush 四个剩余标签，不产生新观察。
旧 episode 的重放只能使用原预测保存的八步 history，不拼入后来 episode 或未发生的观测。
forecast 提交时重算 history digest；release 后存下完整 canonical ReleasedLabel，重放再次核对 episode、正文值、释放 tick、证据 ID 与 history。

预测时绝不向 learner 提供未来 label、mask 或 body digest。
二元标签只有两个候选值，提前提供真实 target hash 也可能泄漏答案。
stale trace 只保存“running”状态；target 真正释放后才冻结教学 ticket。
current replay 创建全新的当前参数目标，另记 forecast→replay 关联；不把 forecast digest 冒充旧目标 ticket，不把旧 proposal 改标签。

标签 j 到达前已完成 j 次更新；它当时被预测时，已完成 max(0,j−4) 次更新。
因此 stale 的实际梯度年龄应为 min(j,4)：每重复 age 0/1/2/3 各一次，age 4 为 28 次。
这是由时间轴推出的验收条件，不是收益门。

八项时间/绑定拒绝各执行两次：未来观测、过早标签、变更 forecast history、当前预测尚未全部提交、变更 replay history、已释放标签值被改、释放 tick 被改、评估预测尚未封存。
每项必须预定 code、零原 Model 调用、三 learner 状态不变；失败保留，不调整门限或再执行。

控制层可以持有生成的 latent，但 learner 仅接收观测 View 和 release 队列输出，不接收生成 seed、未来 latent 或完整 dataset。
标签文件只在该重复的 learner 工作结束后写出；评估标签先等待所有五个预测 archive 完成，才返回给评分程序。
这是审计过的同进程实验可见性纪律，不是对恶意代码的操作系统隔离，也不是可信外部数据 custody/授权。

## 6. 不混淆模型调用、状态行和总成本

训练仍为 2重复×3臂×32更新=192 个物理 optimizer step。
每步 save/load，所以有 192 个同进程恢复；最后六个第二进程 load，使 Model 总构造数为 204，不能只报六个初始模型。
原源码的 checkpoint load 会先真实初始化模型再覆盖参数；这部分随机初始化和分配成本照计。
512 个 eval 以一批输入每个模型：六次 forward、48 次 _step 方法调用，处理 3072 个预测行、24576 个 recurrent 状态行。
全 campaign 的 named _step 调用为 2608，按 batch 行计算为 27136 个状态行；完整表见 PLAN。

计划精确计 2244 次 trace.identity、580 次完整 transition identity、9296 次 trace.digest；仅重复核源文件这一项就是 33,767,712 个 hash 输入字节。
另外保留全源码 Python frame 计数、scalar gate/生命周期调用、实际参数序列化与 hash 字节、候选创建、保存/加载 payload 尺寸、原始梯度与 before/after arrays。
完整 learner.predict/update/predict_evaluation 的外层 wall/process_time 包含前后 full_state/hash/序列化/目录与记录写入；核心 audit.scope 只作嵌套诊断。
control、commit、label release、oracle 另计；总体 wrapper 保留 CPU/RSS/wall。
嵌套 inclusive 时间不可相加，固定臂顺序及审计开销也不支持严谨的性能排序。

CPU 单线程、已安装 NumPy、180秒上限、0 GPU/外部 encoder/依赖下载/自动重试；一个固定 campaign。
source 及输出包须在执行前后实际检查尺寸，普通 Colab 的单文件 32MiB profile 不改；计划收集上限16MiB。

## 7. 正确性门与收益统计分开

等价、无提前标签、目标 Z9 正确、版本/原件身份、预算及恢复分别验收。
不会以“trace 赢了原 BPTT”作为成功，因为相同目标下前两臂本来应当等价。
收益只报告预先指定的 prequential/独立 eval NLL、配对差和条件于已训练模型的样本 SE；不会据两个初始化推断任务总体优势。
prequential 行随参数更新而相关，不作为 iid 泛化样本。eval 是新独立生成 episode，但观察历史可能与训练重复；有限256历史空间的碰撞不会被过滤，也不自动构成泄漏。
保留一个任务族/两重复的限界、NULL 推断及全部负结果；不推导七类必要、一般 agent 优势或 RSI。

附录的 Bayes log-odds 一维充分状态可证明 κ≤.75、状态有界，并有两个参数的精确 eligibility。
那是已知 HMM 结构的 oracle；当前 diag-SSM 的固定线性状态递推并不因此自动等价，永久 MEM 与其他认知内核也不被强制收缩。
