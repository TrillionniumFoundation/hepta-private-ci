# 第十二轮，训练更快以后能否保住旧能力、改善新任务

12 月 26 日 UTC · [第十一轮](ROUND11.md) · [固定研究快照 3,059 项](recheck/COVERAGE13.md) · [变更复算 10:47](recheck/DEC26_1047.md) · [11:15](recheck/DEC26_1115.md) · [11:46](recheck/DEC26_1146.md)

**可在小型动作路由器上做快速直接更新。能否把更新交给下一个用户，仍须单独验证。** 同一批模拟数据中，在线观察到的提升常常无法迁移，增加可用的读出路径也容易让开发集选择失准。完成计数、真实轨迹前缀上的动作预测、参数写入、实际收益与结算资格分别核算。

## 审计范围

最近快照有 5,907 个 Hepta 分支与 431 个 Chain 分支。自 11:15 起，两仓除本研究分支之外共核对 771 个变动正文。主线仍为 da9e4800 和 660e56dd。核对目录树和定位候选已经覆盖这批引用，未声称逐行理解所有历史实现。[Chain 独立复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/7670a9107733b086d82b8fe0e29b807c711f9971)覆盖 304,960 个路径与对象组合，独立位置上限仍为 31/60。另一项 384 次序贯判断共观察 177,328 次，核准支付 0 次。没有更改主线、真实许可、共识或支付状态。

## 权重编辑与联合反传

从[八份公开模拟轨迹重训](budget159/stopping/nonlinear/REPLAY.md)。复建 78 个参考张量，摘要逐一相同。旧源为 Claude 与 GPT，mini 提供新增记录，o4 只作外部评分。动作指标先按任务等权。时间为共享 CPU 上单线程 BLAS，所有速度比限于给定训练，不含远程调用。评分材料已暴露。

|条件|航空|零售|边界|
|---|---|---|---|
|[从 64 个输入位选 64 个交互](budget159/stopping/nonlinear/README.md)|训练快 3.42 倍，含准备省 5.91%，三项都高于反传|训练快 21.61 倍，含准备省 53.23%，三项都低于反传|旧组、新增源和外部源需同时不降|
|[逐项重算联合损失降幅](budget159/stopping/nonlinear/greedy/README.md)|训练速度和三项质量达标|旧组与 o4 提高，mini 降 1.32 个百分点|训练目标下降不能保证所有教师都受益|
|[分端归并和撤回](budget159/stopping/nonlinear/weighted/README.md)|任务和来源都等权仍未达标|同样未达标|单端逐行重算检验汇总和撤回，不能防止其他副本留存|
|[一步记忆加步号](budget159/stopping/nonlinear/memory/README.md)|同输入训练快 7.80 倍，完整 0/95|同输入训练快 16.09 倍，完整 9/267|均赢扩维反传，均未保住原逐步法的平均前缀覆盖率|

[完整路径核验](budget159/stopping/nonlinear/paths/README.md)显示单步动作命中与连续完成有明显差距。所有比较都在示范给出的状态上预测。新动作带来的状态转移还需要实际工具服务或封闭模拟器验证。

## 多源在线学习

- [按授权与结果逐试次更新](budget159/stopping/nonlinear/stream/README.md)。航空接受 58 次、587 行，零售 178 次、2,158 行。逐次递推和累计解 Q24 全部吻合。拒绝重复处理。撤回全部新增任务后复原旧参数。全量替换后，12 种条件都出现来源指标回退。
- [统一缩小权重改动](budget159/stopping/nonlinear/stream/mixture/README.md)。只有航空全许可记忆模型提前选中可迁移比例。旧组、mini、o4 比旧读出提高 0.610、2.019、2.858 个百分点。穷尽含并列点的所有比例，仍有四组无解。
- [按旧首选分流](budget159/stopping/nonlinear/stream/mixture/split/README.md)。12 组中 11 组有可行点，普通开发选择只命中 2 组，保守选择命中 5 组。保守选择中只有部分许可的零售交互模型在逐一删去任意评分题后仍保住各来源。增加自由度主要改变了事后可达性，两个全许可记忆主比较均失败。
- [复算教师边际贡献](recheck/DEC26_1115.md)。三源相较事后最强单源，航空低 0.309010、零售高 0.010903 个百分点。来源之间有覆盖和冲突，还没有多教师基础模型能综合现有模型全部优势的证据。

## 外部智能体与有用工作

[压缩观测](generation/lexical/repair/handoff/cell/sdk/quotient/README.md)后，已见 40 项预测中从 34 提高到 37。[十组此前未评分的设备组合](generation/lexical/repair/handoff/cell/sdk/transfer/README.md)中两种表示都为 68/70。用本机离线 SDK 进入工具检查终态后，出现三组关键对照。

|试验|已验证的结果|收益来自哪里|
|---|---|---|
|[64 项速度任务](generation/lexical/repair/handoff/cell/sdk/outcome/README.md)|两种模型与规则均过 64 项|宿主按相同审批条件执行，模型提议变化没有改善终态|
|[明确给定数量](generation/lexical/repair/handoff/cell/sdk/quantity/README.md)|直接录入与模仿均过 160 次，各用 2,520 次工具|模仿冷启动另需 506 次工具|
|[改变检查次序](generation/lexical/repair/handoff/cell/sdk/itinerary/README.md)|9 项原测试询问 36 → 9，工具 129 → 102|合并检查与复用必要操作的回执。扩展 218 项中按地点改次序再省 6 次，手写同样做到|

因此必须先扣除接口本身带来的收益。由合成策略和公开示范得到的增量不能直接发奖励。这一批没有接入个人会话、外发私有轨迹或真实扣费。

## 回路、组织与 HIA

- [昨天反馈选同步周期](neuro_joint/relay/direct_flight_period/README.md)、[全时域上限](neuro_joint/relay/direct_flight_oracle/README.md)、[共同状态](neuro_joint/relay/direct_flight_implicit/README.md)、[日内历史](neuro_joint/relay/direct_flight_midday/README.md)、[改变到达顺序](neuro_joint/relay/direct_flight_arrival/README.md)与[角色交换](neuro_joint/relay/direct_flight_exchange/README.md)把时序、信息量和角色差异分离。[遗漏来源](neuro_joint/relay/direct_flight_bound/README.md)与[精确求解](neuro_joint/relay/direct_flight_exact/README.md)在 34 个部署中算出暂缓同步的命中上限。两组原顺序均无提升空间，角色轮换后的 16 个重排平均只多 0.75 次。
- [付费补查](neuro_joint/relay/direct_flight_retry/README.md)后加入[每端每日一次上限](neuro_joint/relay/direct_flight_retry_order/README.md)，在 128 种新顺序和分配组合中均胜不补查。但继续[核对已成功中转的价格](neuro_joint/relay/direct_flight_purchase/README.md)未超过先遇先查，用[旧价共享](neuro_joint/relay/direct_flight_fare/README.md)指导反向核价也未达标。价格均为模拟假设。
- HIA 可执行[256 路更新](neuro_joint/relay/direct_flight_hia/README.md)和[实际补查判断](neuro_joint/relay/direct_flight_trigger/README.md)。后者每组运行 4,032 个八端批次，原生程序与 C 和 Python 的动作、费用与状态相同。工具仍由宿主执行。没有稳定端到端加速。
- [第三路输入复算](recheck/DEC26_1146.md)在人工环境中分开验证发现支持与组合局部变换。组合在正例多完成 1,025 和 2,298 项，在反例额外收益为零。尚未在开放任务证明并发扩大后自动组织成可持续的多层回路。

## 合作开关

[两种新模拟分布](neuro_joint/student_teacher_duo/README.md)各 6,144 个面板，在预定独立分布下合作平均收益为正，仍有个体退步。[扰动](neuro_joint/student_teacher_pollution/README.md)、[二次验证](neuro_joint/student_teacher_recheck/README.md)、[按时刻选择](neuro_joint/student_teacher_adaptive/README.md)和[确定性菜单界](neuro_joint/student_teacher_discrete/README.md)表明资源最优可能[只剩 0.0029 ppm 额外余量](neuro_joint/student_teacher_margin/README.md)。[只在信号模糊时再验证](neuro_joint/student_teacher_ambiguous/README.md)改善了指定资源下界，已用另一套整数计算重建全部 144 个上界。旧面板上的重算不构成新用户获益证据。验证依赖输入律、有效期限与独立性，尚不能批准在真实环境自动开通。
