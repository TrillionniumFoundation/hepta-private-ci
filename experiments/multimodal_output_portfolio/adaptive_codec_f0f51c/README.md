# Hepta 的全模态输出组合

**可以把生成建模为从初值出发、受信息和资源约束的随机控制过程。** 当前证据支持在小型、有限菜单上联合优化内容和交付。还没有证明这种训练能普遍胜过监督训练，或 Hepta 的物理演化优于参数量接近的直接循环。对真实请求，优先保住随时可交付的初稿，再判断一次新增观测或局部修订能带来多少净收益。

## 已经跑通的最小闭环

文字指令、声音、静帧和视频变化共同初始化八个边界。视觉内容和物理状态可以在固定的 64 字节里共同定价。真实录制上的[初值试验](continuation/RESULTS_ZH.md)说明，可见参考图带来相当大的影响。[相同预算](continuation/memory/RESULTS_ZH.md)下粗糙编码会在同一套背景上失去优势。用[整数位数分配](continuation/memory/rate/RESULTS_ZH.md)和[有偿格式选择](continuation/memory/hybrid/RESULTS_ZH.md)及[机会损失界](continuation/memory/hybrid/bound/RESULTS_ZH.md)后，相对把 64 字节全给八个边界的对照，IEO 和 RAVDESS 的 J 分别增加 0.013795、0.014733。这两套演员已在其他问题上使用过。

[原生 HIA](continuation/memory/hybrid/native/RESULTS_ZH.md)负责计分、选择和写包。10,392 条请求由独立进程交付，首轮 41,568 个文件全部与重排重启后的文件一致。接收端仍使用 PyTorch、共享变换表和媒体编解码库。生成范围为四种短句、固定相位的短时声音、32×32 静图和四帧视频。低分辨率预测与全模态大模型还有明确的能力差距。

[每次付款都允许失败](continuation/dynamic/RESULTS_ZH.md)后，17 至 65 字节的条件预约额度优先用于首次发图，即使让采购免费，也无法补偿预留字节的机会成本。超过 65 字节时，[低价下的动态采购](continuation/dynamic/frontier/RESULTS_ZH.md)使两组 J 相对立即交付分别提高 0.000605 和 0.000900。按原价结算同一策略则两组都亏损。[临界点](continuation/dynamic/barrier/RESULTS_ZH.md)区分重新求解和固定部署。以上结论有明确的生成器和计费范围。

[第二个 HIA 程序](continuation/dynamic/native/RESULTS_ZH.md)在每次到货或失败后分派下一动作。新进程重放 41,660 条路径，四种文件共 166,640 份。实际重放找到了延后发图且购买失败时的训练均图不一致，修复后四个分数逐项相等。可运行 [verify_dynamic.py](continuation/dynamic/verify_dynamic.py) 由聚合表重算控制证书和核对回执。

[把选择纳入训练](continuation/dynamic/learning/RESULTS_ZH.md)后，18 个模型共 288 次更新，12 项对照仅一项通过校正，没有形成优于强监督的跨语料证据。[交付误差分析](continuation/dynamic/learning/gap/RESULTS_ZH.md)显示，仅在规划时把文字换成真正交付的答案，已可恢复 72 个根中的 71 个最优分派。[三树证书](continuation/dynamic/learning/face/RESULTS_ZH.md)给出了不能只留两种选择的实例。

[单次请求实测](continuation/dynamic/learning/execution/RESULTS_ZH.md)处理了 31,176 单，实际还原 124,704 个文件。每种根分别维护余额，零初相时所有预约前缀都能支付。[保持单请求边际的储备证明](continuation/dynamic/learning/execution/FUNDING_ZH.md)表明，真实三树根的任意窗口最低需要 30 字节储备。实际文件试验采用零初相，分开统计随机初相模拟。

[单字计数器](continuation/dynamic/learning/execution/clock/RESULTS_ZH.md)在三个表的 3,758,096,384 个有效状态上全部通过，达到 16、32 和 30 字节的单根窗口界。对一批请求先做选择再算非线性效用会引入[额外的方差损失](continuation/dynamic/learning/execution/clock/PHASE_ZH.md)。资金有上限并不保证这个损失也最小。

[GRID 前瞻方案](grid/TRIAL_ZH.md)使用另一组说话人，分别检验跨请求资金配置、递归训练与 Hepta 演化。在满足条件独立性的多个候选上，[四头排序式](grid/choices/METHOD_ZH.md)可精确计算最差项和各头平均的联合期望。[Colab T4 实测](grid/choices/RESULTS_ZH.md)中每头 16 和 32 个候选加速，4 和 8 个时原枚举更快。

## 先读哪些结果

|想回答的问题|主要证据|适用边界|
|---|---|---|
|仓库里有哪些实现可用|[主线审计](AUDIT_ZH.md)、[全分支头内容核对](SNAPSHOT_ZH.md)|首次冻结含 5,902 个分支头，323,667 个不同文件对象全部读回核对，语义审查集中于与任务相关的代码|
|编码器怎样设置初值|[总体模型](PORTFOLIO_ZH.md)、[24 步恢复证明](initial/RECOVERY_ZH.md)|原接口五维瓶颈。限定反馈强度后，扩展的八个初始边界在固定驱动下可恢复|
|怎样训练、何时再计算|[两笔采购的递推和梯度](recourse/BELLMAN_ZH.md)、[按路径重放](recourse/REPLAY_ZH.md)|99 个终端动作，额外观测必须先购买，外部风险分格固定|
|真实内容质量怎样|[九句主试验](recourse/RESULTS_ZH.md)、[代理偏差](recourse/transfer/RESULTS_ZH.md)、[补充对照](recourse/SUPPLEMENTS_ZH.md)|28 位最终人物、2,714 个成对提示请求，三项预设判定均未通过|
|反馈是否值得付费|[进入价格](recourse/mixture/PRICE_ZH.md)、[字节一致性](recourse/revision/RESULTS_ZH.md)|原两位反馈对 Hepta E 无净增益。能够明确节省费用的是跳过无效采购和重复修订|
|初稿和精修怎样取舍|[中断模型](recourse/reserve/OUTAGE_ZH.md)、[288 次新更新](recourse/reserve/RESULTS_ZH.md)|新训练能部分补回中断损失。不能在付款后发生故障时套用同一结论|
|资金如何在任务间配置|[连续分派与界](recourse/hedge/METHOD_ZH.md)、[边际价格](recourse/hedge/PREMIUM_ZH.md)、[新人物表现](recourse/hedge/RESULTS_ZH.md)|42 个训练问题通过有理数核对。同样平均预算下，训练表最优策略在最终组没有可靠胜出|
|哪些费用应进入个人效用|[固定内容的分摊实验](recourse/hedge/POOL_ZH.md)|改变成本由谁承担会改变排序。没有据此改写原主试验|
|HIA 和 Rust 实际做了什么|[Rust 会话](recourse/native/RESULTS_ZH.md)、[HIA 分派](recourse/hedge/DELIVERY_ZH.md)、[精确投影](projection/PROJECTION_ZH.md)|覆盖动作选择、费用、状态、分派与媒体回读的不同组合，尚未整合为普通服务的全链路上线证据|
|计算能否加速|[输运化简](recourse/transport/SHORT_ZH.md)、[T4 实测](recourse/transport/PERFORMANCE_ZH.md)|仅对新初值后前 12 步、只取边界及其导数有效。未测得整模训练的同倍增益|

## 哪些增量没有迁移

- [纯初值训练](initial/RESULTS_ZH.md)与[真实声画](continuation/RESULTS_ZH.md)均未确立 H 相对保持边界或直接循环的可靠净优势。可恢复性证明只解释信息通道。
- [单个偏置的事件搜索](continuation/event/RESULTS_ZH.md)能改善训练人员得分。[服务持有的 HIA 写回与恢复](continuation/event/OWNER_ZH.md)可以执行候选，但留出人员表现没有给出采纳依据。
- [覆盖界](continuation/coverage/METHOD_ZH.md)保证付费分支的权重。[真实训练](continuation/coverage/RESULTS_ZH.md)中唯一通过八项探索比较的小差异在[另一语料](continuation/coverage/transfer/RESULTS_ZH.md)未复现。保留监督对照。
- [进入价格的整数证书](continuation/coverage/pricing/RESULTS_ZH.md)解释了为什么所有原价树都立即停止。半价政策能在实际降价时获益，若训练降价、交付仍按原价结算则损失。

## 三个层次的最优性

**内容生成。** 先按时间和来源编码文本、声音、静图和视频，确定初始物理状态、可见记忆、已完成前缀、模态义务和剩余资金。一个共同的向前演化过程给出各输出头的候选。把可见编码直连解码器和只传初始物理状态列为两种不同结构。前者在九句试验中实现，后者用只传八个边界、共享训练常量的 B 方案单独测试。每一次更新都须保留之前已经承诺的内容和时钟。

**请求内调度。** 对每个可见历史，比较立即交付、买入新增声音或画面、继续生成和部分修订的联合价值。先排除不满足预算、输出完整性和信息规则的动作，再用向后递推决定是否继续。训练可缓存按历史获得的联合结果，固定当前最优分支求价值余切，再重放对应祖先求内容梯度。改变离散答案、策略切换点和分布会影响可用性，最终核对真实交付。

**跨请求预算。** 在已知初态决定把多少份额分给各生成器及整棵采购树。每个请求只执行抽中的方案。对共同额度、个体上限与不中断时的经济回报分别记账。可分计算遵循等边际收益条件，离散动作则用树递推定价。使用两层递归的切平面得到可达值的全局上界，量化过的实际分派给出下界。这个全局性限于固定的生成器库、因果树、价格和经验分布。

[Merton 对应与 NDU 原文](PORTFOLIO_ZH.md)解释了预算影子价、协方差、规则选择和局部连续控制。上述实测采用特定的指数终端变换和两层二次递归。原始 NDU 还容许更一般的价值形成规则。没有将本实验的固定偏好当成所有 NDU 的唯一形式，也没有把局部连续解当成整个网络参数的全局最优解。

## 近期工程判断

1. 保留强监督初稿和逐项交付义务。先部署于可逆的研究通道，用相同文件、相同费用定义和独立评价判断改动。核对内容不变时节省的真实计算与仅减少的计费格数。
2. 将 HIA 用于可独立检查的计算和调度，保留主机持有预算、可见性和最终交付责任。紧凑的分派程序可以先于模型执行。原生验证仍需绑定输入语义、机器码和模型树清单。HIA 不自动解决分布变化、训练梯度或概率校准。
3. 分开检查连续代理、实际文件、模型采用和恢复后使用。现有[组件边界](recourse/scope/SCOPE_ZH.md)不能直接把整套生成器更新当成可采纳的单组件更新。普通任务的独立评估、正确拒绝、冷恢复、并发时限和开放词汇长序列质量尚需独立证据。

## 较早试验与增量审计

- [确定性修复](DOMINANCE_ZH.md)、[RAVDESS](speech/RESULTS_ZH.md)、[共享生成器](content/shared/RESULTS_ZH.md)、[两句 CREMA-D](external/RESULTS_ZH.md)和[端到端更新](envelope/RESULTS_ZH.md)说明哪些改进未能迁移。
- [合成动态控制](allocation_tree/GUARDED_ZH.md)、[T4 上的组合试验](allocation_tree/COLAB_ZH.md)、[信息分区](formation/RESULTS_ZH.md)和[有限混合](recourse/mixture/PRIVATE_ZH.md)用于分离信息时机、费用与随机化。
- 主线增量核对见[第一批](AUDIT_INCREMENT_ZH.md)、[第二批](AUDIT_INCREMENT2_ZH.md)、[WSP 18](recourse/MAIN_ZH.md)、[WSP 19](recourse/MAIN19_ZH.md)、[WSP 20](recourse/MAIN20_ZH.md)、[WSP 21](recourse/MAIN21_ZH.md)、[WSP 22](recourse/MAIN22_ZH.md)、[WSP 23](recourse/MAIN23_ZH.md)、[WSP 24](recourse/MAIN24_ZH.md)、[WSP 25](recourse/MAIN25_ZH.md)和[WSP 26](recourse/MAIN26_ZH.md)。分支研究绑定初始审计版本，不覆盖 main。原始录制、可识别特征、私有检查点和云账号凭据不包含在本目录。
