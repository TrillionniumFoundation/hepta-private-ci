# 两仓当前 main / 研究分支有界增量核对

## 结论与固定观察窗口

本轮通过现有 GitHub connector 只读三个明确 ref、固定 commit/tree、compare 及相关文件；未扫描 branches、克隆仓库、下载模型/大证据包、运行训练或测试、修改 ref/source。

| 对象 | 原冻结 pin | 本轮结束观察 |
|---|---|---|
| Hepta main | d636347fce6be76881ec890a65a1e9b12fea583e | 06cb7eee504efe93169ab68fc1e5e504a3ab2c67 |
| Chain main | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 相同 |
| Chain feature/chain-trace-useful-learning-20261214 | 7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f | 相同 |

读取窗口先观察 Hepta main742126b00649e92b631fc098c0577c237d334f9e，结束又增加06cb一个直接子提交。本轮固定06cb停止追逐活动main。工具UTC记录分别为2026-12-22 11:03:34和11:06:22，指读取事件，不据此改写用户日程日期。

d636→7421：ahead137/behind0；7421→06cb：ahead1/behind0且确为直接parent，合计新增138提交。第一compare仅返回300文件、too_large=null，**不能当完整文件增量**。

三份完整非递归根树均56项、truncated=false，仅research/tools子树变化。其余path/type/mode/SHA相等。尤其codex-rs始终：

```
72e4b67887554cc41f7750496b1edd9687cde22c
```

根AGENTS、scripts、依赖/构建入口等未变。最新main没有引入需要中断当前精确codex门槛的新生产代码。这不表示研究分支C6/C7已合入main，也不把main研究结果当生产训练集成。Chain两个ref在窗口开始/结束均保持冻结pin，没有新source delta可改变此前受限learner/router定位。

## 完整根级与目录级差异

| 子树 | d636 | 06cb |
|---|---|---|
| research | aeec7fd06c19bf3d1ba8f0978c0a37374f85486b | 87e7dd08b70146f249df4e6aee589e030c5d66fc |
| tools | 6b375d00dd6383609cb9b15c96e03b35baabf374 | 0d9ee8e7406c2697f1ab2ebbf6a620a6f1bc6faa |

7421 research顶层84→120项：36新目录、4旧目录变化，无删除，完整名称/pins见RESEARCH_DIRECTORY_DELTA.json。06cb单提交再新增wsp_scan_grammar300_20261222_a467的40文件，compare未达到300上限。本轮未递归下载全部research，故不编造总leaf增量数。

tools六项只有hcsn改变；hcsn35项只有四子目录改变。四组完整非递归子树的变化项全是blob，没有新增变化子树，因此其完整leaf增量可精确确定为14文件：7修改源码+7新增测试。HCSN原结果/模型/协议文件在这个增量中未变。

## HCSN实际源码变化

七个修改文件均读取固定前后完整原字，审阅全部changed hunks；本轮没有运行新增测试。

| 位置 | 实际变化 |
|---|---|
| feedback_edit/feedback_parent.py | 保存指标的CE改在平移后坐标相减，新增saved-metrics测试。 |
| qvi_sensitivity/training_common.rs | 同一CE重排，梯度表达不变，另拆分import；新增CE测试。 |
| reflected_comparison/audit_direct_common.py及direct_targets.rs | Python/Rust同步CE重排；新增两份CE测试。 |
| reflected_comparison/build_package.py | 默认SIGCHLD、独占waiter、waitid/WNOWAIT保留leader身份；完成组终止后唯一reap，清理未确认不报成功；新增生命周期测试。 |
| reflected_network/data.rs及audit_saved_results.py | 同步CE重排；审计输出不得写入immutable bundle、目标独占创建；新增两份测试。 |

新CE为log(sum(exp(logit−max)))−(label_logit−max)，数学上同一softmax CE，目的是避免大共同偏置先加后减吞掉小log-sum项。没有据此推断旧所有结果错误或重算旧结果。编译清理有明确平台/独占进程契约，不能凭源码差异称所有平台已验证。

旧科学实验重放仍须选择原executed archive和精确pins，不能用新training_common冒充旧源。这里的所有修改都在tools/hcsn，不改变codex-rs生产或已冻结运行源。

## 七份新增关键报告的范围核对

以下只读固定仓库报告；没有独立解包大模型证据、复跑science或确认原所有数值。完整原文、Git blob和SHA见SOURCE_MANIFEST.json。新增研究远多于这七份，不声称全面科学复核138提交。

1. **1024确认读回：** 主编辑相对E6的own/independent均值点增量约+0.001909/+0.001964，但MC扩展近似区间均跨零，pooled尾部风险和调用数上升、逐根有负例。原报告区分先混合完整PMF再CVaR与平均单世界CVaR；数据已用，不可再次选模后称新确认。
2. **actual reachable safe ray：** 177个已曝光own-law世界上放宽不可达状态约束，固定q147方向的最终可行集合和载荷仍与旧结果同一；原生产器身份复用后76,984状态动作全部与父相同。新支持区间计算不等于新模型训练/收益测量，147变化字也不等于能力改善。
3. **exact pooled NDU：** 两开发世界、两转移律、12系数组合的自由策略参照，部分系数最优为立即STOP。标量目标提高可能不完成任务；其扩展状态容量大于共享147参数head。原文明确0模型forward/梯度/权重编辑，不是生产learner修复。
4. **F32成本owner v6：** 隔离的HIA每页原字CAS/非有限检查，加Python/SQLite全事务预算与unknown持久保留。报告明确0模型forward/训练/新质量采纳、未改默认路由。可借鉴资源记账，但不能继承为本codex已集成能力或PoUW模型质量证明。
5. **WSP toolkit机制：** 已给定目标/支持下的小夹具、9CLI/9MCP和合成消融。反向补丁能通过保护门却损害任务，保护可行不等于收益；低方差子空间也不等于严格零空间。不支持无需质量验证的普遍BP替代。
6. **WSP台账：** 区分工具采用率、PASS执行核验状态和任务成功；本项目没有重做论文全部模型运行，不能以接口成功率替代质量。
7. **结束观察grammar300：** 两条真实300步Adam加固定语法监督后，报告选中模型历史新组合2556/2568、旧952/1000（父旧996）。既有WSP重放2563/2568、旧996，先验、定位、发现/查询成本不同。BP改757862个F32坐标，684测试输入与拟合重合，剩余也属历史曝光测试；正向结果支持目标信息的重要性且保留遗忘代价。新增相同257支持集消融在06cb只有协议/运行身份，原文未纳入其未完成结果。

前六份固定7421，第七份固定06cb，完整URL在SOURCE_MANIFEST。它们应补入研究讨论，但不变成已集成在线训练/自动Circuit/链上useful-work质量采纳。

## 可判定结论与未做事项

- **生产集成：** 结束观察06cb的codex main与d636完整子树相同。保持当前精确源码和实际门槛，不需因这些main研究提交作废或中断。
- **Chain：** main59bd、研究7ee原字commit身份未变。本轮没有链侧learner/router新功能或训练接线。
- **研究：** 新正负结果值得更新综合结论；隔离HIA事务、参数字变化、自由策略参照和工具调用率均不能代替模型质量采纳。
- **范围：** ref/tree、具体source delta和选择性报告审阅；无新训练/性能比较/密码分析。没有读取凭据或更换连接身份。

## 原始证据

metadata/保留原始connector ref回执、compare、commit/tree JSON；HCSN_COMPLETE_LEAF_DELTA.json保留14路径；HCSN_SOURCE_DIFF.patch为七改文件的原字差分；snapshots/保留21份固定原文。目录manifest排除自身和外部tar，归档逐成员复核。

固定链接：

- https://github.com/TrillionniumFoundation/hepta-private-ci/commit/06cb7eee504efe93169ab68fc1e5e504a3ab2c67
- https://github.com/TrillionniumFoundation/hepta-private-ci/compare/d636347fce6be76881ec890a65a1e9b12fea583e...742126b00649e92b631fc098c0577c237d334f9e
- https://github.com/TrillionniumFoundation/hepta-private-ci/compare/742126b00649e92b631fc098c0577c237d334f9e...06cb7eee504efe93169ab68fc1e5e504a3ab2c67
- https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88
- https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f
