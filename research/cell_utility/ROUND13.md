# 第十三轮 · 直接编辑能做什么，贡献回执能证明什么

**近期值得部署到隔离试验的是独立读出、显式启停和可恢复的本地处理。** 原模型共用权重直接改写、仅凭回执分配报酬、按用户数自动开通多端训练，都还缺少足够证据。本文汇总到 12 月 26 日 13:04 UTC 的分支审计及其后研究。分支索引、实际执行的程序和数学上界分别计量。

## 两仓变动

[错误定价与供方证明](recheck/DEC26_1211.md)、[整数分配与公开模型](recheck/DEC26_1238.md)、[主线风险目标](recheck/DEC26_1304.md)逐轮列出新证据、正文和文件覆盖。Hepta 5,907 个分支，Chain 432 个。Hepta 更新了固定任务上的风险验收界。Chain 的公开资格材料仍只能在独立位置约束下覆盖 31/60。新增的容量计算以输入块预先核验为前提。没有证据表明线上用户轨迹已完成授权接入、共同训练、独立验收与实际消费结算。

[第十四次固定快照](recheck/COVERAGE14.md)中逐名核回 3,197 个单元测试。两个版本的同名编译包分进程运行。测试快照早于以下部分研究，覆盖不代表两仓所有分支通过。

## 为什么更快的训练仍不能推出可替代反传

1. [循环五折](budget159/stopping/nonlinear/folds/README.md)按任务分开训练、选步和测试。主方案在航空有两折较慢，零售在 mini 上退步。只给读出加一步历史的对照在零售从 22 增至 32 条完整匹配，但逐折只有两折同时满足质量条件，航空整条匹配净少 3 条。
2. [离线最优上界](budget159/stopping/nonlinear/folds/ceiling/README.md)即使看到正确答案，当前观测最多复现航空 200/431、零售 381/1,324。保留全部投影历史后为 347、997。[按四位教师分流](budget159/stopping/nonlinear/folds/ceiling/modes/README.md)后为 395、1,168。事后为每条示范选两路可达 408、1,219，这个选择依赖未来。按整条示范价值的 1/32 计一次提问，[实际学习的提问窗口](budget159/stopping/nonlinear/folds/ceiling/questions/pricing/README.md)未胜航空固定第二步或零售不问。
3. [真实小模型](budget159/stopping/nonlinear/folds/projection/README.md)在受限菜单上有正确动作，放回 512 词元后原方案全失。[秩一改动](budget159/stopping/nonlinear/folds/projection/shift/README.md)恢复输出菜单，[原始 C 前向](budget159/stopping/nonlinear/folds/projection/shift/native/README.md)复跑 42,064 次。它没有修正菜单内误判。
4. [等长换码](budget159/stopping/nonlinear/folds/projection/variation/README.md)让零售直接解的正确工具数从 364 增至 3,442。直接从原始位读出为 4,566。只把拟合和校准计时，换码直接解在两次零售实验约 0.48 至 0.58 秒，BP 约 8.0 至 11.3 秒。前者在未保护的原模型位置每折改变至少 119/136 个首选词元。编码与验证另计。
5. [整数证书](budget159/stopping/nonlinear/folds/projection/locality/RANK.md)证明在这个模型上若要求完整保留全部 200 个指定位置的分布，单一共享末层矩阵的任何非零修改都不行。只要求首选一致、按输入启停以及联合修改更多层仍需另验。

## 回路、归因与消费

|问题|当前结果|条件|
|---|---|---|
|稀疏同步|[变化量编码](neuro_joint/relay/direct_flight_rank/README.md)和[合并确认](neuro_joint/relay/direct_flight_fused/README.md)在同机 8 个进程的 576 轮中，从 88,036 降至 36,898 应用字节|固定有序连接。只用[任务时钟](neuro_joint/relay/direct_flight_mux/README.md)可能误计尚未安装的消息|
|已有变化能否延迟|[推迟冗余更新](neuro_joint/relay/direct_flight_defer/README.md)在 136 个部署上保持终态和动作|每天重置，需补发。另一个协议下的节省不能叠加|
|能否按成交归因|[同记录两种情况](neuro_joint/relay/direct_flight_evidence/README.md)中，某端贡献可能为一次或半次。仅凭记录最坏至少误差 1/4|额外询证须付费，未公开替代端影响分配|
|是否重试|[八种资格的 256 个组合](neuro_joint/student_teacher_masks/README.md)将目标切换概率的证正门槛从约 96.74% 降至 78.39%|固定工程价格和旧模拟分差。没有外部切换概率保证时保底为关闭|
|消费后未收到确认|[双进程重启](generation/lexical/repair/handoff/cell/sdk/corrections/bounded/live/agreement/restart/README.md)恢复 618 个结果，含 16 个已应用但未确认的结果|18 份开发短流、指定断点、单写者和可读数据库。未验证真实外部工具的执行次数|

HIA 已能表达部分整数更新与归因内核。这里的接口计量、数据库提交和网络协议仍依赖宿主。回路效率的证据来自固定程序、公开示范和可控模拟。仍需要未参与设计的任务、真实授权的数据源、独立消费验证和跨用户规模曲线，才能评估是否自发形成能超越强教师的通用组织。
