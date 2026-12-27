# 从训练支持到三端归属的证据索引

这份清单接续[早期跨方案索引](../student_teacher_crossaccounts/INDEX.md)，涵盖同一批公开合成轨迹上的六轮研究。只讨论结构化学生对下一助手首动作的模仿。一次机会发生在助手工具批全部结果返回时。操作或转交漏报损失 4，误报损失 1。净省指每次机会相对静默的假定损失差。未经独立授权的真实用户和服务均未接入，没有外部付款。以下数值不能作为用户效用或模型能力的独立样本估计。

| 证据层 | 预案、例外与复核 | 已经知道什么 |
| --- | --- | --- |
| 六层训练支持 | [预案](../student_teacher_crosssuffix/PLAN.md) · [结果](../student_teacher_crosssuffix/README.md) · [204 项精确核验](../student_teacher_crosssuffix/audit.json) | 在固定 k=1 三教师配置，S4 有训练正例且要求逐户无损时，两域上限约 0.012723 和 0.000071。上限使用目标真值，不能直接部署 |
| 实际最长匹配 | [预案](../student_teacher_crosslongest/PLAN.md) · [训练与对照](../student_teacher_crosslongest/README.md) · [区间](../student_teacher_crosslongest/intervals.json) · [独立核验](../student_teacher_crosslongest/bounds_verify.json) | 每端八条示范，同域支持且最长层全为正例的规则，航空省 0.085180，零售损 0.004012。零售在指定支持条件下任一固定长度均无逐户保护下的正解，适用条件不能扩大到任意自适应策略 |
| 第三域完全无监督 | [原预案](../student_teacher_crosstelecom/PLAN.md) · [助手尝试非服务方法更正](../student_teacher_crosstelecom/AMENDMENT.md) · [结果](../student_teacher_crosstelecom/README.md) · [支持上界](../student_teacher_crosstelecom/SUPPORT.md) · [独立证书](../student_teacher_crosstelecom/witness.json) | 936 个旧训练表仅有 8 种正例粗键，与电信 GPT、Claude 正例集合没有交集。要求粗键正例支持的策略不可能召回。o4 有少量正收益但输给同预算旧对照 |
| 第三域少量示范 | [整意图与故障原子隔离](../student_teacher_crossfew/PLAN.md) · [字节回读更正](../student_teacher_crossfew/MEASURE.md) · [结果](../student_teacher_crossfew/README.md) · [74880 个字段核验](../student_teacher_crossfew/audit.json) | 以一端电信替换航空后，九格中三格节省、一格超过同预算两域方案、零格超过所有同额基准。该检验是档案再训练，彩信折只有两条可用训练任务 |
| 谁补足谁、谁抵消谁 | [预案](../student_teacher_crosscoalition/PLAN.md) · [真实进程管道](../student_teacher_crosscoalition/transfer.json) · [结果](../student_teacher_crosscoalition/README.md) · [独立重建](../student_teacher_crosscoalition/audit.json) | 单一部署对全部八个子集比较，同一端退出不补足标签。航空最后加入在九格均省，四格逐任务无损。电信最后加入在两格省，零格逐任务无损。三进程 101088 次变更和冷重建一致 |
| 重复登记和分摊 | [预案](PLAN.md) · [公式与结果](README.md) · [独立整数核算](audit.json) | 幂等预测不保证按份分摊幂等。在 2052 个任务与角色组合中，211 个存在重复后分摊上升。按固定原报告标记归并通过 131328 个合成对照，不能据此确认身份或数据独立 |

## 分母与费用

早期两域按账户内机会平均，然后账户等权。电信按同一任务键的四试次机会平均，再对任务等权。模型分组内部按配对、位置和教师排列平均。电信三目标教师在同 114 个任务上的 10166 次机会按两种方法类型口径重复，派生 20332 个计分事件。意图分成服务 29、移动数据 36、彩信 49 项，不能称为 20332 次独立用户试验。先前的 k 为相对目标的异域端数，完全无电信示范时 m 为零售端数，后续 A、R、T 分别表示航空、零售、电信端。

八条示范是每端的训练额。为了从公开档案选出这些标签，要读取更多候选试次。三进程一次完整三端加入的平均载荷 517.71 字节，含请求回执 559.71 字节，再含移除为 601.71 字节。这个数字不包括将档案切片放入端内的准备工作。全套实测管道含放置、六次序、移除、清空和启停共 12021071 字节。任务收益与通信费是两种单位，没有价格换算不能宣称扣费后仍有利润。

## 快速核对与剩余问题

从 research/cell_utility 使用 Python 3.11 或更新版本运行以下本机检查。首项只需仓库内已封的证据。第二项测试包含短生命周期子进程。完整档案重算需各目录 README 所列固定 τ² 来源和依赖。

```bash
set -eu
out=$(mktemp -d)
python3 -B -m neuro_joint.student_teacher_crossrepeat.chain > "$out/chain.json"
cmp "$out/chain.json" neuro_joint/student_teacher_crossrepeat/chain.json
python3 -B -m unittest $(find neuro_joint/student_teacher_cross{suffix,longest,telecom,few,coalition,repeat} -maxdepth 1 -name "test_*.py" | sort)
```

[快速检查程序](chain.py)复核 53 个引用文件的摘要，交叉核对两套电信目标标签、受测任务和机会数量、三端来源、96 个已知子集的节省以及重复登记的原始分摊。[输出](chain.json)保留汇总摘要。此检查用于发现文件错配，不能替代独立原档复算。合并运行 33 项测试通过，包括故意提供不相符的模型文件和已跟随新局部摘要的错误基线。

最直接的缺口有三项。其一，现有证据不能保证新任务或新用户获益，需要录制前锁定且实际未见的来源。其二，减少误报可能牺牲正确提示，当前手段没有同时通过逐任务和最强同额基准。其三，结构码、可重复的进程通信和逻辑移除无法证明跨端独立性、端侧删除或实际效用。没有这些外部证据，就不能从此处推出真实结算、规模化正收益或基础模型形成。
