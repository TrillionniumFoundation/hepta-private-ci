# 第十四轮 · 哪些连接值得留下，什么能算有用工作

**增加参与者能让系统看到更多互补示范，也会增加互相矛盾的标签。** 我们看到了可复验的局部加速、跨进程合并和撤回。没有从数据量推出全局能力自发增长的依据。下一项关键验证是让新连接在未参与选择的任务上提高整段完成率，并让独立消费端确实使用该结果。以下所有“完整”都按各自测试定义，不代表真实用户完成了任务。

## 审计范围

[13:38 主线与二次目标](recheck/DEC26_1338.md)、[14:10 不可区分状态](recheck/DEC26_1410.md)、[14:45 稀有损失与两份归档](recheck/DEC26_1445.md)给出三次分支增量的文件、计算与限制。私库当前枚举 5,907 个分支，公库 434 个。两份公开 HIA 归档 20,217 块均已独立读回。独立性匹配仍至多 31/60。归档一致性、原生执行与独立验收分开计。

[第十五次固定快照](recheck/COVERAGE15.md)逐项核回 3,637 个研究子树用例。第十六次材料快照为 [e4428973](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e4428973c848c1dc48c048ec8277f053cb9515bf/research/cell_utility)，核对公开材料 477 份、私有材料 7,371 份。此后的实验单独记录，不能用更早的快照替新内容背书。

## 从用户许可到本地消费

显式许可只在宿主端生效。只接受已授权的可见动作和提前约定的投影，学生无代执行能力。相同可见输入下反转许可的[成对实验](budget159/stopping/nonlinear/folds/projection/routing/README.md)显示，学习任务类型不能推断用户许可。用户撤回时需要同时考虑原始示范、统计量、由数据选出的连接和已经发出的派生版本。

[54 次同库限时补交](generation/lexical/repair/handoff/cell/sdk/corrections/bounded/live/agreement/restart/rolling/budget/README.md)的初次及时答复 20，补交后 46，发送端完成 47，读端实际消费 48。超时当作没有发生会重复归因。对[24 对已消费的开发中断](generation/lexical/repair/handoff/cell/sdk/corrections/bounded/live/agreement/restart/rolling/direct/README.md)，在三方都停机且可读时核验终态，答复中位从 740.979 降至 9.930 毫秒。若马上要恢复持续服务，只有 13 对仍然更快。两路径补写量相同。

Chain 的[两步发布](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/aa28b7679883d2b2cb51038ab2c6f2c9999098fc)把合格的本地版本绑定到一次目录发布。[分段保留](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f704c43d979e7a893ac8f34ab9960c1d62a77593)在 32 次前进后只保留 52,296 字节。再以[单次原生回放](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bdcbea8da68410702cce159bdd1272b06c91a16c/qualification/trajectory-useful-learning/public_prefix.md)检查所有历史头和导出，冷读提交给原生加载器的日志量由 771,408 降至 46,752 字节，28 次进程退出与四组竞争结果保持一致。仍是同机隔离目录，没有跨故障域托管、独立持续服务或可支付的证明。

## 从动作预测到组织

|比较|主要结果|工程判断|
|---|---|---|
|[四条连接](budget159/stopping/nonlinear/folds/projection/connect/README.md)|零售比两步 BP 多对 44 次工具，少复现 3 条完整试次|不能只按单步收益新增连接|
|[冲突图](budget159/stopping/nonlinear/folds/projection/connect/alias/README.md)|同一两步查表策略即使知道答案，零售最多 595/1324 条全对。若先要求逐步最优，只剩 463 条|表征冲突需要更丰富的可见输入或明确的上下文|
|[三步](budget159/stopping/nonlinear/folds/projection/connect/longer/README.md)与[重加权](budget159/stopping/nonlinear/folds/projection/connect/worst/README.md)|三步零售全对 27→32，工具正确 5163→5116。给最差位置加权也损失工具命中|分别核对泛化、覆盖与计算|
|[九档历史](budget159/stopping/nonlinear/folds/projection/connect/decay/README.md)|每域枚举 59,049 种折间选法。航空零种满足全部条件，零售事后 13 种，预设规则未选中|航空不能靠调整这些历史权重过关|
|[合并写入](neuro_joint/relay/direct_flight_join/README.md)|748 个八进程组，在假设每次写入另收 32 字节等价成本下，双限方案净额由负变正。每场少 21 次写入，回执变慢|HIA 适合实现确定性记账和小算子，实际时延仍由传输、等待与启动共同决定|

## 准入和训练的两条边界

[相同 64 格观察](neuro_joint/student_teacher_overlap/README.md)判断有利切换是否足够多，在必须覆盖的两个困难分布上，任何检验都至少需要 944 期独立历史。这个数不能直接用于允许自适应来源的全族。[固定乘积上界](neuro_joint/student_teacher_round/README.md)在指定证明方法下需要 1,649 期。[逐期受限](neuro_joint/student_teacher_bellman/PLAN.md)时，最细一张已检表可在 [1,065 期](neuro_joint/student_teacher_bellman/verified_256.json)通过。只约束平均值时，粗表逐期门槛有[可实现反例](neuro_joint/student_teacher_bellman/forward.json)。这些是合成来源和特定误差目标下的结果。真实历史还必须有可验证来源与终局，复制同一条历史不算增加一期。

[二次算子复核](recheck/square1445.json)显示，同目标的直接求解有 CPU 时间优势。扩展到共享模型时，[三个方向任意有符号组合](budget159/stopping/nonlinear/folds/projection/locality/mix/README.md)若要保持 136 个受保护位置最多一个首选变化，受测 21,032 个动作位置都无法生成菜单词元。允许独立分支并明确启用条件后，[数值复算](budget159/stopping/nonlinear/folds/projection/connect/lift/refine/README.md)可以用 8 行回退改正两个单精度首选差异，检查本身有代价。建议保留可撤销的独立读出与同输入 BP 对照。当前没有证据说明直接编辑能替代完整基础模型训练，或新模型已经整合多位教师的长处。
