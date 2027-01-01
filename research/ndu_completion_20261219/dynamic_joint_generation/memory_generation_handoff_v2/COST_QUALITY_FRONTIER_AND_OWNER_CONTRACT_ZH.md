# 费用—质量前沿与可实际摊销的模型检查
## 范围

本稿接立即 STOP 证明 62a5e310907f3fc844106c8b7c2c1c27363567e2，不改变当前八路资格、原声明单价、参数、H target、时钟或源文件。它区分三件事：原合同下精确的收益条件；一个新生命周期真正可以减少的工作；新生命周期尚需实现、审阅和实测的义务。后两者不是已经执行的优化。

固定输入、checkpoint 和确定 mask/address 时，每动作 p=1，原 F(Y)=Y。本稿不据此宣称 stochastic portfolio 已有风险收益。仍要求完整合法成功路径；失败终值另外定义。每个 episode 显式选择原 SOURCE 或 PROFILE H target，整程固定。

## 1. 单步精确前沿

当前状态的额外费用前质量为 q，STOP 费用 s；某确定动作后直接 STOP 的质量为 q'、STOP 费用 s'，动作费用 c，原 tick charge tau=1/64。

G=q-s，Q=H^-1(q'-s'-c-tau)。

因为 H 严格递增，继续严格改善当且仅当

c < q'-s'-tau-H(q-s)。

定义负值域的 clock allowance

D_H(v)=v-H(v)=(a-1)|v|-b logcosh(v)，v<=0。

则同一条件为

q'-q > c+tau+(s'-s)-D_H(q-s)。

这不是数值近似。它把真正的输出质量改善、动作支出、STOP 支出变化与原 H 的经济时钟效应分开。对 m=a-b>1：

(m-1)|v| <= D_H(v) <= (a-1)|v|。

这里没有更改时间单位，也没有把 H 当成简单减价。即使输出完全不变，较小的 c+tau 仍可能被 D_H 抵消；那是原时钟对负值的效果，不能被报告为 decoder 质量提升。

部署 actor 不能为检验此式而访问未见 target。训练 teacher 可以使用真实 q、q'；部署端须使用已验证 critic/模型的值带和误差桥。严格区间比较可用 action RHS 下界超过 H(G 上界) 作为充分条件；若带重叠就保持未定，不从点预测制造改进。

## 2. 整个有限域的停止前沿

假设每个节点 q in [q_min,q_max]、STOP fee 恒为 s，所有成功 continue c>=c_min。令

T(s)=q_max-s-tau-H(q_min-s)。

若 c_min>T(s)，则按剩余 tick 归纳，全有限合法树中立即 STOP 严格最优。若只取等号，则得到弱支配。证明与原 STOP 附注相同：子节点最优值不超过 q_max-s，任一 continue RHS 小于 H(q_min-s)。

用 H(v) in [a v,m v] 可得完全有理的边界：

q_max-m q_min+(m-1)s-tau
 <= T(s) <=
q_max-a q_min+(a-1)s-tau。

因此，若 c_min 大于右端，无需新 H 求逆或模型运行即可给停止证书。若 c_min 不大于 T(s)，仅表示这个最坏盒证书不再排除 continuation；并不保证当前模型能达到 q_max、当前状态恰为 q_min，或低费用动作能实现这两个端点。真实动作仍须满足第 1 节的同一事件条件。

若 STOP 费用变化，使用 G_min=q_min-s_max、G_max=q_max-s_min，充分条件变为 c_min>G_max-tau-H(G_min)。它保留所有费用，不以“平均 STOP 费”替代全域界。

## 3. 质量尺度只作诊断，不能事后改评分造收益

为诊断量纲，可把完整原质量（连同其固定偏置）形式上写成 lambda*q，lambda>0；费用单位保持不变。这是另一个明确效用合同，不是当前实验可调的动作或超参数，也不建议用已消费 test 选择 lambda。原合同是 lambda=1。

对 q_min=-7/4、q_max=-1/4：

T_lambda(s)=-lambda/4-s-tau-H(-7lambda/4-s)，

且

(m-1)s+(7m-1)lambda/4-tau
 <= T_lambda(s) <=
(a-1)s+(7a-1)lambda/4-tau。

导数 dT_lambda/dlambda=[7H'(-s-7lambda/4)-1]/4>0。给定真实费用，存在收益可能性所需的尺度前沿可用这两个有理线性界夹住，或由既有严格 H 前向区间收紧。没有在本稿执行求根。

对当前 s=S、c_min=2S+1/128，一条完全有理的停止充分条件为

lambda < 4[(3-a)S+3/128]/(7a-1)。

只使用两个 target 共同的 a<33/32，可得更粗但统一的充分条件

lambda <= (252S+3)/199 = 1766103/101888。

边界处因 a 严格小于该有理上界，仍保留严格余量。原 lambda=1 远在停止域内。这只是说明当前声明支出远大于质量范围，不授权改变 lambda、费用、H 或质量偏置。

非线性 H 不具有任意平移不变性，所以调整负分数的常数偏置也会改变 clock allowance；不能用“评分等价”掩盖目标改变。如果后继加入真正随机 law，扩大质量尺度还须重新检验同 law 的 signed density 或 beta*D<=1；当前 p=1 的论证不能覆盖该风险前件。

## 4. 重复完整参数扫描占了哪些真实工作

源头是 context_input_bank.InputBankContextStream._run：每个已准入操作前后各扫描完整参数和四个 fast states。MemoryGenerationStream.verify_frozen、generate_from_memory、stop_outputs 均通过它。MemoryGenerationEpisode.tick_fixed 又在选中动作前后分别验证两个模态。

两模态完整参数 P=3583104 B。一次双模态 verify 或 STOP 中的参数复制加 hash 读取单位为

K=4P=14332416，

state 复制加 hash 读取单位为

J_state=8192。

所以 S=(K+J_state)/2^20。K/2^20=27993/2048 是每个此类操作中真正重复执行的参数检查账单，J_state/2^20=1/128。

以下是按原 source counters 作的代数分解，单位均为 2^-20。右栏只减掉“假如新实现确实不再执行的逐操作完整参数扫描项”，保留原 state 检查、forward、decoder、复制、输出与 mask fee；不包含新 epoch admission/close、廉价所有权检查、观察、存储或外部费用，绝不能作为已实现的新账单。

| 成功操作 | 当前原 units | 去掉重复参数扫描后的其余原 units |
| --- | ---: | ---: |
| 两模态 STOP | 14340608 | 8192 |
| 00 continue | 28689408 | 24576 |
| image 单次地址 continue | 31907714 | 129410 |
| speech 单次地址 continue | 40304642 | 420866 |
| image+speech continue | 43531140 | 533892 |

image 的单 stream generate 完成费是 3210114 units，其中参数扫描 3113472，其余 96642。speech 对应 11607042、11218944、388098。表中 continue 还含两轮双模态 verify 与原 mask extra；原 r=-1/64 尚须在 backup 中单列。

这张表没有减少一个 MAC、decoder 输出长度、地址读取或真实返回值。它定位的是可由所有权设计改变的复制/hash 工作，不是用理论 MAC 忽略实际开销。

## 5. 当前代码为什么不能直接删扫描

现有模型从 caller 传入，stream 持有公开 self.model/self.head；多个 stream 可以指向相同模块。资格用外层 hook 观察真实返回，部分证据还保留 Tensor 引用。代码面向单线程可信调用，但并没有构造一个可证明没有外部可变别名的模型所有权边界。

_current_versions 检查 id、_version、flags、dtype 和 device；它不能单独替代完整内容比较。某些不受合同约束的写路径或模块/配置替换，不应被假设一定以这些 metadata 的变化被捕获。因此不能把 _check_parameters 改成只看版本号，同时声称保留了原来可接受外部 model 引用的语义。

同样，no_grad 只影响 autograd，不使参数不可写；“没有 optimizer”也不证明没有其他写路径。只缓存上次 SHA 或用一个 private 命名字段，不构成这种边界。本稿不主张防御恶意反射或外部内存注入；它要求一个明确、可审的可信程序所有权合同。

## 6. 最小可实现的新 single-owner epoch

可在独立新 plant 路径实现 OwnedCheckpointEpoch 与 OwnedGenerationEpisode，原两 port 和八路资格不改。此处是具体接点及验收义务，尚无执行。

### 6.1 模型只由 owner 构造与恢复

owner 从固定原容器/配置原字构造形状、恢复完整 48 张量，并在允许任何 generation 之前完成一次全值身份、配置、活动 flags 与 source 准入。模型、head、buffers、module 字典和参数 Tensor 不交给 caller、selector 或通用 callback；不从 caller 接受已经带外部别名的 model 对象。

外部只持一个非反射安全意义的 episode 能力标识和不可变 bytes 观察，不能获得 raw model/state Tensor。模型 checkpoint 不能在 episode 内更新；训练和下一 checkpoint 的启用发生在 epoch 完整终结之后。这一版仅推理，不偷偷改变原 flags、48 state 或 decoder。

### 6.2 把无写性质接到真实调用图

已读固定 HCSNBlock.forward、one_step/flow、renewal_scan sequential、_Backbone._forward_blocks 和两个 model.decode：它们以算术、Linear、Tanh、Sigmoid 生成新结果；固定 sequential 路径不原地修改输入 states，也不向参数赋值。model.decode 仍为 decoder(2*latent-1)，不是改输出模型。

新的 owner 只允许这些已固定方法；禁止注册/替换模块、权重加载、optimizer、可变 hook、未审 callback 和跨 episode 的借用 Tensor。源/config/方法身份在 admission 绑定；每个合法执行步骤仍验证 owner phase、episode、checkpoint 绑定、no_grad、预算/地址/STOP 与错误状态。

在“唯一 owner、已列无写调用集、无可变 Tensor 外泄”的合同下，参数恒定可按调用归纳证明。完整初检与末检保留，用于发现违约和保留证据；不会将仅末检通过冒称敌手环境中的不可变性证明。

### 6.3 状态和输出生命周期先保持原门

首版可只摊销参数检查，继续逐操作保留四 state 的完整前后字节检查、memory address 消费、finite/range/shape、predecessor 未变、返回值保存、UNKNOWN 部分提交、poison、STOP 一次消费与真实费用计数。

observable/actor_observation 继续输出不可变 memory/state/output words，经济 tick、剩余预算、可用动作及原价格不能被隐藏。暂不再削减 state guard，避免将两个独立改动叠在一次资格中。

若要后来摊销 state 检查，必须另外证明 fast state 从不外泄可变别名、每个新状态只由该已审运算创建、所有 histories 与返回句柄的消费次序一致；不能从参数不可变推得状态不可变。

### 6.4 最后全检与公开输出的关系

完成或失败时保存真实已执行前缀。成功 publish 最终输出前必须结束唯一 epoch 并完成末次完整 48 值比较；若末检失败，不得把 provisional 结果标为成功、不得归零已花费用。对终端输出型接口，这可以通过 close-before-publish 实现。

若业务要在 epoch 结束之前对外流式播放或发布输出，就已产生不能撤销的效果；该设计不自动提供回滚或完整性保证，必须另定义在线发布合同。当前 handoff8 没有这个流式外部副作用。

### 6.5 新费用必须来自实际工作

一次完整 48 扫描分别复制和 hash P 字节，共 2P units。初检加末检是 4P=14332416 units；它们仍要收费，不能因为不再按动作重复就省略。

低成本 phase/identity/flags 检查、owner 访问、记录、缓存、存储、实际后核及资格观察也要有新明确工作项与价格。第 4 节右栏只是保留工作小计；完整新账单等于该小计加所有新项，并按实际执行记录核对。

如果一个模型 epoch 服务 N 个实际 episode，才可以在保持总账精确的前提下讨论分配初末检查费。不能用预想未来流量摊薄本次任务；共享 invoice 必须唯一、分配和为实际全费且不依赖 target 或候选输赢。

## 7. 末检查费不能自动从 STOP 挪到 setup

这是新成本接合中的独立义务。

若初检发生在 setup、末检按完成时实际收费，则末检费 K/2 必须留在终值/close 支出中。此时新的 s 包括 state STOP fee、末检 fee 及其他实际 close 成本；必须用该 s 和新 c 重新代入第 1–2 节。不能把它从终值删掉，或者只在“比较动作”时忽略。

若业务真实采用共同预付的 epoch completion invoice，才可按那个独立、固定、已验证的经济合同在 setup 支付。仅因为金额与动作无关，不代表可以在多层非线性 H 中自由搬移支付时间；这种搬移通常改变目标。共同外层 setup 保持排序的命题只适用于原本就在该位置的同一笔合同。

摊销后 00 的费用可能很小，而延后一个原负值账单可能通过 D_H 带来“改善”。这必须标为时间/成本位置效果，不得称输出质量收益。若暂不计新 close 项、仅按第 4 节原剩余计数保留 state guards，则 00+tick 的费用为 5/128，STOP fee=1/128；利用 a-1<1/48，可证其 clock allowance 不超过 75/2048<80/2048=5/128，所以这个特定局部小计模型下 00 仍不改进。加上真实末检支出后必须重新判断，不能沿用该局部结论。

## 8. 可核验的下一步

先完成已经冻结的 handoff8，接受真实父字、全部开始/返回/失败前缀和成本计数。它验证功能，不为新 owner 或删减 guard 提供自动资格。

新的 epoch 候选应以同一原 checkpoint、同一父状态、同一固定成功 mask/address 历史做逐输出/状态字比较；另覆盖 owner 重入、外部句柄、变更 checkpoint/配置、close 失败、poison 后再入、provisional 输出不得提前 publish。完整保留故障原字与实际初末扫描，不能从最后 SHA 推断中间所有行为。

对性能/成本效果，用真正的新实际计数与旧计数比较，包含初末扫描和 observer 额外工作；不要只报告 dense MAC。对 NDU 收益，用同一原 H target、真实时钟、合法完整费用位置、可见信息与质量评价；只有严格真实值差才能称改善，预测误差或分支不确定性仍接原误差界。

当前完成的是一个有明确源码依据的实施方向和收益前沿。原真实单位、费用、质量盒和执行菜单没有改变；不存在新模型效果、运行成绩或已关闭所有 blocker 的声明。
