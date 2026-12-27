# 第二十三轮　直接编辑、分组学习与真正有用的接入

[双仓进度与上游实测](recheck/DEC27_0152.md) · [前一轮](ROUND22.md) · [公开分组检查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a57eb72b9c811b165c6eff633b5d5830f9f564fe/qualification/trajectory-useful-learning/cohort_release.md)

**可以在小型动作选择器上学习和撤回。把这些更新作为可结算的跨用户训练贡献，还缺按接收者逐项核实的好处。** 本轮验证了真实 SDK、公开对话、不同模型的归档操作、分进程确认，以及原有开放权重实测的计时。真实用户内容、资金和生产共识均未接入。

## 权重和训练

[上游末层编辑复算](recheck/OPEN_COST.md)采用 64 条完整监督。直接法相对受限交叉熵 BP 的拟合约快 29 和 32 倍。但把记录中的状态提取、安装和 78 题执行加回去，SmolLM2 多花约 0.90 秒，还少对 5 题。Qwen3 少约 0.48 秒，两者都过 4 题，缺少逐题一致证据。这些是已存分项的组合估计。自由教师并没有提供同样的监督。

对已经评分的 ABCD 1,004 段，做以下诊断。原来六个八遍 BP 对照按列取最好，要求完整至少 200、真调用至少 1,389、误发至多 426。后续方案改变了表示，不能直接归因于优化算法。下表全是先确定的主法。

|方法|整段|真调用|误发|
|---|---:|---:|---:|
|[单遍计数](action_transfer/SPARSE.md)|166|1433|776|
|[跨来源二层](action_transfer/STACK.md)|188|1317|342|
|[训练留源定价](action_transfer/NESTED.md)|196|1435|555|
|[固定两人组](action_transfer/PAIR.md)|200|1375|421|
|[加上一轮客户词与长度](action_transfer/PREVIOUS.md)|193|1372|422|

* [条件分解](action_transfer/CONDITIONAL.md)改善类别排序不保证整段变好。[改变最后一层损失](action_transfer/MAJORIZE.md)在三种解析起点增加 46 至 49 段，但 64 次更新依然不及原 BP。[外推](action_transfer/ACCEL.md)能缩短计算，16 步却少对 4、6、3 段。利用零和性质少传 1/31 的迭代量，18 个检查点的预测不变。
* [双参数精确界](action_transfer/ENVELOPE.md)证明单遍计数在已存系数下只调词强度和门槛最多 181 段。[出错后继续枚举](action_transfer/FRONTIER.md)证明跨来源主模型即便挑到整段和真调用都达标，仍至少误发 437 次。固定组额外长度对照得到 201、1,381、418，仍缺 8 次真调用。
* 八个来源逐个留出的合计表若全送给同一参与者，单个来源统计可逐一确定。固定对减少了可见性，也使相应校准交换量从 120.14 MB 降到 48.11 MB。前提包括不额外下发全体计数。第二层需要重建受影响的特征。只减去被撤者原方程，读出最大偏差 0.104。组内对照并未证明隐私或既有副本已清除。

## 边使用边学习

[SDK 0.30.0](host/stream30/README.md)接入单次获准流，含真实协程重叠、64 种分批、重试与撤回。两种取消时均已完成两个本地工具，学习均未提交。默认只生成影子标签。[同事件循环](host/stream30/timing/README.md)中没有正确后续提示提前一毫秒。[独立线程](host/stream30/dispatch/README.md)中，144 项没有同时早于本次及无观察模型调用。[前摄](host/stream30/ahead/README.md)只在部分人工延迟下赶得上回复，三种标签全缓存的实际成本更低。未获授权时不能据此接管宿主或同步用户内容。

## 多教师、消费和回路

[整单建议](host/variants/whole/README.md)只答对六单、错六单，[等待前移](host/variants/defer/README.md)节省 22 次读取，计入旧助手查询后仍输给不查。[同域历史](neuro_joint/student_teacher_crossgatehistory/README.md)只在航空省钱。[逐户不亏约束](neuro_joint/student_teacher_crossaccounts/README.md)排除了 80 条规则中有正平均收益的随机混合。[历史后缀](neuro_joint/student_teacher_crosssuffix/README.md)与[最长匹配](neuro_joint/student_teacher_crosslongest/README.md)也没达标。[电信第三域](neuro_joint/student_teacher_crosstelecom/README.md)的两位教师正例不在既有训练正例支持范围。[增加八条域内示范](neuro_joint/student_teacher_crossfew/README.md)后九个比较仍无一超过所有同预算对照。已保留方法边界与序列化修正。

[重复写删减](neuro_joint/relay/direct_compose_prune/README.md)未触发。[早停](neuro_joint/relay/direct_compose_exit/README.md)、[按需询证](neuro_joint/relay/direct_compose_needed/README.md)、[公开差分](neuro_joint/relay/direct_compose_patch/README.md)与[延迟建表](neuro_joint/relay/direct_compose_lazy/README.md)都保留原选择，但准备成本依赖复用。[历史复用](neuro_joint/relay/direct_compose_history/README.md)要求连续任务。[零历史结构编码](neuro_joint/relay/direct_compose_schema/README.md)核对 295 帧的 14 种格式。[本机三进程](neuro_joint/relay/direct_compose_loop/README.md)与[三个托管运行环境](neuro_joint/relay/direct_compose_bridge/README.md)分别验收，后者只发送合成帧，不能代表直连吞吐。[32 组调度](neuro_joint/relay/direct_compose_wave/README.md)将零售 zlib 从 195 提到 447 组每秒，窗内第 95 百分位从 15.23 增至 88.84 毫秒。[单字节命令](neuro_joint/relay/direct_compose_byte/README.md)没有稳定速度优势。

上述结果不支持自动把活跃 Cell 数量、压缩量或录制次数折算成有用工作。后续需同输入对照、未用任务、独立使用方、可撤回的真实授权以及长期持续收益验证。自发形成可独立生成的新基础模型仍是未完成的研究目标。
