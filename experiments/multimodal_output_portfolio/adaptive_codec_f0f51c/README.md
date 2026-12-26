# Hepta 的全模态输出组合

**可以把生成建模为从初值出发、受信息和资源约束的随机控制过程。** 当前证据支持在小型、有限菜单上联合优化内容和交付。还没有证明这种训练能普遍胜过监督训练，或 Hepta 的物理演化优于参数量接近的直接循环。对真实请求，优先保住随时可交付的初稿，再判断一次新增观测或局部修订能带来多少净收益。

[训练、推理与采用建议](DECISION_ZH.md) · [最新分支复查](REVIEW_2142_ZH.md) · [研发时间线](WORKLOG_ZH.md) · [单命令复算八项检查](grid/feedback2/REPRODUCE_ZH.md)

## 末批决策

1. 先保留静态 S。它可以根据输入决定是否采购和修改。到货后还能改选输出头的 D 在[第七批](grid/feedback2/LAST_ZH.md)相对 S 的 J 高 0.00010746，预定的单侧下界仍为负。去掉两层递归风险后全部 96 个分组动作相同。[三模型启用比例的连续域核对](grid/feedback2/MIXING_ZH.md)排除了靠调整固定混合比例通过原判据的可能。
2. [仅在低能量和低参考分差时增加购买的 K](grid/feedback2/CONDITIONAL_RESULTS_ZH.md)使增益非正的重抽权重从 7.06% 降为 2.99%。这是利用已评估录制做的探索。若追求最差 5% 的平均相对收益，[整数证据](grid/feedback2/TAIL_BOUND_ZH.md)显示，给定本批总量，五个新增购买概率全部为零是唯一最优解。
3. [三种策略的实际交付](grid/feedback2/CONDITIONAL_LIVE_ZH.md)共 47,916 次，191,664 份文件，冷读 47,916 次，无新增收费或渲染。[缺失录制](grid/feedback2/LAST_MISSING_ZH.md)和[定价及偏好](grid/feedback2/SENSITIVITY_ZH.md)另有敏感性核对。真实文件来自同一批 12 名说话人，保留对外部用户与开放式生成的验证要求。

## 从训练到下一任务，怎样判断是否值得采用

**建议保留强监督生成器，把额外观测和局部改写交给可单独替换的控制器。** 先按题型配置预算，允许付费后在不同输出头间改选。控制器、生成权重、定价数据和效用偏好应各有自己的对照。仅凭整套系统相对立即停止的分数，无法确定哪一个环节带来了提升。

GRID 的输入包括文字问题、前 0.8 秒声音、视频和同一录制中的静帧。每条交付由接收器解码为一句含目标词的文字、32×32 静帧、0.6 秒单声道 PCM 和 15 帧小视频。文字只有两种问法，每种四个可答词。图像与视频有关联，音频分衡量频带误差。尚未验证独立任意图文、语音可懂度或开放词汇长视频生成。所有人物重抽都把一个人的题目放在一起，同 12 人换录制不能当作新增独立用户。

| 要区分的作用 | 实证结果 | 可核对记录 |
|---|---|---|
| 付费观测的分配 | 首批将声音给颜色题，J 比立即交付高 0.002026，比同总额均匀购买高 0.001037。固定题型规则就得到相同分派 | [方案](grid/TRIAL_ZH.md)、[主结果](grid/evaluation/RESULTS_ZH.md)、[真实服务](grid/evaluation/LIVE_ZH.md) |
| 递归训练与强监督 | 相同初值、相同分派时，递归版本两批分别低约 0.000051、0.000095。384 次训练更新中，按硬选词复算有 95 次下降 | [跨机重训](grid/training/ENDPOINTS_ZH.md)、[复测](grid/revision/RESULTS_ZH.md)、[交付](grid/revision/DELIVERY_ZH.md) |
| 编辑文字末层 | 改动 520 个参数的普通拟合已获得大部分增益，递归加权相对它低 0.00000303。缺失录制会影响有些判定 | [增益拆分](grid/credit/RESULTS_ZH.md)、[缺失界](grid/credit/MISSING_ZH.md)、[实付](grid/credit/SERVICE_ZH.md) |
| 训练后是否真的使用 | 隔离宿主在 B 上选出 3 个普通再拟合，另 3 个递归加权候选保留父模型。六条均恢复并用于 C。C 上获选者与父模型各答对 430、433 次，共同分母 576 | [宿主](grid/iteration/HOST_ZH.md)、[独立 B](grid/iteration/EXAM_ZH.md)、[C 与签名复核](grid/iteration/RESULTS_ZH.md)、[选择敏感性](grid/iteration/SENSITIVITY_ZH.md) |
| 新任务 A 的边际贡献 | 与只用历史重新拟合相比，加入 A 的两项估计均未通过。历史再拟合的全部改善不能归给新经验 | [第五批成对复核](grid/feedback2/EFFECT_ZH.md) |
| 购买后多看一个信号 | 第五批联合信号没胜过单独参考词变化。第六批 D 较强静态 S 高 0.000094，区间仍跨零。换历史估价产生的变化更大 | [可见历史与联合求解](grid/feedback2/METHOD_ZH.md)、[第五批](grid/feedback2/RESULTS_ZH.md)、[第六批](grid/feedback2/REPEAT_ZH.md)、[分支支持](grid/feedback2/GUARD_ZH.md) |
| 风险偏好会不会改变动作 | 合并估价时，全部 24 个问题在二次风险强度 0 到 2 上可以保持原选择。一般递增凹偏好中，11 个问题无需限制边际比率。另有可构造的严格改进 | [二次区间](grid/feedback2/QUADRATIC_ZH.md)、[精确边际界](grid/feedback2/MARGINALS_ZH.md)、[替代偏好](grid/feedback2/RAMP_FIT_ZH.md) |

列中 J 差只在同一行约定的任务和费用下相减。第一批只对新增观测收费。后续控制实验对购买和修改均收费，单题最多两份，购买失败仍付费并停止。字母 S 在文字训练表示普通再拟合，在控制器比较表示静态分派。查看[单独复算入口](grid/feedback2/PORTABLE_ZH.md)即可在没有原媒体的环境里复核按人重抽和筛选。

## HIA 已经承担的工作

- [源码重建](grid/native/REBUILD_ZH.md)和[双信号分派](grid/feedback2/HIA_ZH.md)覆盖规则编号、余额、到货、失败、后续动作与停止。443,016 个枚举输入都与独立解释相符。限额下的 16 客户端小试只包含普通短请求。
- [文字区间门](grid/credit/WORDS_ZH.md)允许在无法区分时回退。单样本含打包的中位耗时 9.464 微秒，NumPy 为 1.636 微秒。看重的是可核查的边界，当前[实测](grid/credit/COST_ZH.md)不支持以此替换批量数值实现来提速。
- [第五批](grid/feedback2/LIVE_ZH.md)与[第六批](grid/feedback2/REPEAT_LIVE_ZH.md)真实交付分别为 36,600 和 27,450 条。每次只走一条付费路径，冷读没有新增扣费或渲染。神经训练、媒体编码、账本事务与服务凭据仍有宿主依赖。
- [独立供应进程与第二笔支付](grid/feedback2/SETTLEMENT_ZH.md)测试提交前后退出、回复丢失和并发重试。两个本地数据库各自保存提交，恢复后 112 个文件均与正常路径相符。

[阅读清单](reading_index_v1.json)给出截至 [8c22e271](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8c22e2717d5802cfe1a673a6fc532e4dd6d57747) 的 102 项入口文件版本，含 101 份说明和一个复核程序。全部从远端按提交回读并核验 Git 对象标识，共 411,184 字节。后续结果按各自提交单列。

## 初值、字节分配与早期闭环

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
3. 分开检查连续代理、实际文件、模型采用和恢复后使用。现有[组件边界](recourse/scope/SCOPE_ZH.md)不能直接把整套生成器更新当成可采纳的单组件更新。隔离研究宿主已有评估、拒绝、采用和冷恢复记录。生产 Agentd 的身份、普通任务接入、独立授权、跨机持久性与开放词汇长序列质量仍待验证。

## 较早试验与增量审计

- [确定性修复](DOMINANCE_ZH.md)、[RAVDESS](speech/RESULTS_ZH.md)、[共享生成器](content/shared/RESULTS_ZH.md)、[两句 CREMA-D](external/RESULTS_ZH.md)和[端到端更新](envelope/RESULTS_ZH.md)说明哪些改进未能迁移。
- [合成动态控制](allocation_tree/GUARDED_ZH.md)、[T4 上的组合试验](allocation_tree/COLAB_ZH.md)、[信息分区](formation/RESULTS_ZH.md)和[有限混合](recourse/mixture/PRIVATE_ZH.md)用于分离信息时机、费用与随机化。
- 主线增量核对见[第一批](AUDIT_INCREMENT_ZH.md)、[第二批](AUDIT_INCREMENT2_ZH.md)、[WSP 18](recourse/MAIN_ZH.md)、[WSP 19](recourse/MAIN19_ZH.md)、[WSP 20](recourse/MAIN20_ZH.md)、[WSP 21](recourse/MAIN21_ZH.md)、[WSP 22](recourse/MAIN22_ZH.md)、[WSP 23](recourse/MAIN23_ZH.md)、[WSP 24](recourse/MAIN24_ZH.md)、[WSP 25](recourse/MAIN25_ZH.md)、[WSP 26](recourse/MAIN26_ZH.md)、[10:48 分支内容快照](HEADS_1048_ZH.md)、[两批主线增量](recourse/MAIN_1558_ZH.md)和[20:25 分支复查](recourse/HEADS_2025_ZH.md)。分支研究绑定初始审计版本，不覆盖 main。原始录制、可识别特征、私有检查点和云账号凭据不包含在本目录。
