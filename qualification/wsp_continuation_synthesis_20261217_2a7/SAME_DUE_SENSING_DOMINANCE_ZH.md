# 同一观测到达时刻的读取时序：一个可检验的支配条件

本推导针对已核对的Fit53 `joint-current-at-due-fixed-deadline-v1`，不涉及当前Laya PRICE+ACT，也不把新策略或新参数写入模型。本节只做源码与代数分析，未运行新Actor、solver或价值DP。

## 未来价格已在输入中

`joint_task.public_features`把legacy 36维公开特征、6个未来drive和prior_distance拼为43维。legacy部分明确包含全部6个slot的duration、reliability、read_price与read_delay。因此已经定位的同due费用错误不能归因于原始输入未提供未来价格或延迟。85维完整输入进一步包含33维mass与9维bank；48维hidden是否保留足够的比较结构，仍需要实际别名/共享head可实现性分析。

源码还明确规定：READ在完成边界观察当时的latent sign；可靠性由due−1索引决定；完成失败率是给定public failure_probability。Oracle后验和renewal Actor只以observation_tick、观测及可靠性重建mass，不使用完成记录的source_tick。source_tick仍记录在历史和缓存key中，不能仅凭字段存在就认定它改变了后验。

## 两个宏策略的比较

考虑起点t无pending、未broken、预算至少1。选两个时点t<k<u，满足t+delay[t]=k+delay[k]=u≤6。在实际read_delay∈{1,2}的合同下，这种有序时点对只能是k=t+1、u=t+2。比较两个明确限定的宏策略：

- Mₜ：在t执行READ，此后只WAIT到u。
- Mₖ：先WAIT到k，在k执行READ，此后只WAIT到u。

这里固定整个动作序列，不是只把当前READ替换为WAIT。假定沿这些前缀的WAIT/READ都合法，且没有其他观测、状态依赖的失败机制或动作对外生latent过程的反馈。

两条宏策略经历相同的外生时段、同一到达时刻、同一可靠性和同一失败率。可在同一latent路径、同一完成观测和同一失败随机量上耦合。到u时，两边的tick、elapsed、剩余budget、broken、pending以及可用观测完全相同；完成记录只可能在source_tick和已付charges上不同。

再假定u以后使用同一个对source_tick与charges不敏感的续行策略，终止收益只依赖共同的最终latent label和共同提交动作，任务效用为终止收益减累计费用。则两边u以后的动作、观测和终止收益在该耦合下相同。到u的latency费用相同，读取费仅差price[t]−price[k]。在实数费用模型下，逐条耦合轨迹都有

\[
U(M_k;\pi_{after\ u})-U(M_t;\pi_{after\ u})
=price[t]-price[k].
\]

因此price[k]<price[t]时，Mₖ严格支配Mₜ；反向价格顺序则反向支配。这是整组有条件操作的比较，不需要预测latent sign，也不需要选择更可信的law。只要两条law都满足相同的current-at-due与外生性假设，比较对两条law都成立。

## 哪部分与实际结构相符

在本次冻结的renewal Actor中，source_tick不参与mass/bank/public特征的数值计算；将W1[:,3]置零后，charges也不参与任何神经score。两条宏路径在u之后若满足上述其余等价条件，则该完整确定性Actor给出相同动作，包含原legal mask和first-maximum tie规则。

这没有证明原parent也忽略charges；它通常不忽略。也没有证明所有经过W1置零的checkpoint都保值；此前单独置零已经出现真实负例。此处只描述一个完整宏操作比较所需的续行不变性。

实际代码以binary64累计charges，并以相邻charges差作为一步费用。费用加法的舍入可能让实际差值与名义价格差相差若干ulp。因此部署前应在固定执行算术下直接核对两条宏路径的费用，或证明一个有效ε_round，使实际优势下界为price[t]−price[k]−ε_round。若验收真实终端utility，ε_round须覆盖u之后所有累计费用加法以及最终reward−charges减法，不能只核对到u的差值。不能把实数等式直接标成跨算术逐位证明。当前保存的三个坏例子已分别核对实际费用与终止收益，相关有理数结果在机制包中。

## 与已保存坏例子的关系

| 已曝光世界 | 读取时点与到达时点 | 已定位的额外费用 |
|---|---|---:|
| iid_20 | tick3、delay2与tick4、delay1均在tick5完成 | 提前读取多付0.09 |
| iid_57 | tick4、delay2与tick5、delay1均在tick6完成 | 相关分支提前读取多付0.09 |
| ood_10 | tick4、delay2与tick5、delay1均在tick6完成 | 延后读取反而多付0.17 |

这是机制包中既有结果的结构解释，未据这张表新拟合规则，也未把已曝光数据重新标为测试。其他坏例子包含不同的信息价值、失败路径和最后一次读取，不能用“少READ”统一处理。

## 编译到权重之前仍要做什么

此条件可以让Agent产生可审查的宏计划或附加解析特征，例如同一due下的可行价格比较。但一份共享196维head要同时选择相应动作、维持必要WAIT序列并保持其他根收益，仍须通过联合约束与原Actor验证。若只修改当前分数，导致中间提前提交、额外读取或不同repair，以上等式就不适用。

这支持一个明确的研究方向：先依据已知时间/价格结构排除有支配的完整计划，再把保留的计划编译成共享参数；无法编译时报告表示或参数族限制。它不是已经完成的宏策略部署，也不是对未知NDU、财富依赖效用或缺失状态的保证。
