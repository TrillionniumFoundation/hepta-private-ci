# 哪些在线更新值得保留

2026-12-26 UTC · [双仓核对](recheck/DEC26_0407.md) · [前轮结果](ROUND6.md) · [公开链评测](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/aaf54b508a610df69e59f32c12862918cd6d12e5/qualification/trajectory-useful-learning/public_fit_scatter.md)

**当前最有证据支持的做法是保留各端独立学到的候选，在请求方用同预算的强对照决定是否改用新结果。** 在八端模拟中，这比每次把全部来源重新合为一个头表现更好。适用前提是有可用于选择的拟合环境模型。部署到其他任务时，应单独验证接收端如何获得反馈、谁承担审核成本、什么情况下继续用原策略。

## 用户授权到模型消费

1. [同一 SDK 会话](neuro_joint/student_teacher_dual/README.md)把动作结构学习和参数位置建议分开授权。只读许可范围内可见事件，先预测，再观察教师结果。使用真实 SDK 的本机脚本和公开任务回放，未接入私人会话。生产接入仍需目标宿主控制的授权导出、实际在线消费、失败和撤回记录。
2. [按贡献者撤回](neuro_joint/student_teacher_withdraw/README.md)保留来源归属。[20 个设备进程](neuro_joint/student_teacher_dynamic/README.md)先后加入、撤回。[独立消费进程](neuro_joint/student_teacher_publish/README.md)在 40 个版本对旧档案作 216,800 次检查，未送达、确认丢失和重启均能恢复。它们共用一台机器和旧评估集。逐次复算一致验证的是更新逻辑。216,800 次不是新增的独立使用者。
3. [九字节记录](neuro_joint/student_teacher_factor/README.md)可恢复已声明的规则统计，适合需要删除订单位置但仍要撤回的实验。压缩后 8,197 字节，原始位置为 5,357 字节。它仍可能透露某些目标特征，不承诺匿名性。训练前应明确获准保留什么。
4. [订单目标任务](neuro_joint/student_teacher_objective/README.md)在第一份合法清单后停止读取教师操作。学生可在本机模拟器读取至多三笔订单。三个来源合并后在 396 次试验中完整命中 162 次，强规则命中 240 次。[只改选](neuro_joint/student_teacher_residual/README.md)保住原有命中并增加 10 次，联合修改停止规则却丢掉 17 次。不能据此声称融合模型学到了所有教师的长处。

## 哪一端增加了效用

[固定共同头](budget159/shared/README.md)和[分布筛选](budget159/dominance/README.md)给出可写回的 E6 修改。[遍历全部组合](budget159/coalition/README.md)时，八端相对原模型的独立效用 J 增加 .001223，但 1,024 条加入边中 483 条使 J 下降。共同训练目标的下降只在 505 条边上给对方向。对固定来源，不同位置的贡献也能变号。

[保留现行决策](budget159/admission/README.md)换用另外 4,096 个配置，以等权加入顺序复核。J 是期望收益减去四分之一的混合尾损失和百分之一的任务调用。独立分布未用于选树。

| 候选如何产生和比较 | 独立 J | 调用期望 | 尾损失 |
|---|---:|---:|---:|
| 每次合并，只与原模型比较 | −.238330 | 2.867724 | 1.164017 |
| 每次合并，与正在服务的树比较 | −.237397 | 2.857875 | 1.162214 |
| 仅新增端提议，与正在服务的树比较 | −.235799 | 2.840176 | 1.158642 |

以上两套面板都只衡量生成器内的任务。J 尚未计入建立整棵树、网络传输和独立核验的人机成本。对[另一分支的记忆写入](recheck/observations_0407.json)，只根据第一次效果判定贡献方向会有 228/682 次相反。建议记录模型与输入范围、时间、原策略、变更及撤回依赖，等待独立下游结果，再按预先约定的时间窗与费用核对。同一模拟结果不能反复充当新的使用证明。

## 回路、算子和新模型

| 研究问题 | 可复验结论 | 未闭合的条件 |
|---|---|---|
| 分布式回路 | [历史方向子空间](neuro_joint/relay/direct_krylov/README.md)的 24 组训练差都缩小，外部 Brier 只有 15 组改善。[舍入界](neuro_joint/relay/direct_envelope/README.md)能省去一次逐端损失回传 | 如实报告的假设、跨设备传输延迟、独立消费和新任务仍需验证 |
| 分工与组织 | [服务分头](neuro_joint/cohort/wide/README.md)未通过。改成四类动作后，[层级组头](neuro_joint/cohort/growth/README.md)在未见服务上胜过全局适配，自由选节点仍略好 | 生长与剪枝有实际记录，未证明局部拓扑约束带来独立增益，不能从预设树外推到自发组织 |
| HIA | [真实归档](hia_online/rn64/learn/README.md)比较 5,120 项行为一致。[共用一次分解](hia_online/rn64/reuse/README.md)的单次内层加速中位为 2.805 倍。[稀疏整数更新](neuro_joint/relay/direct_native/README.md)有两次主机对照 | 对固定算子有助于复算、界限和回滚。相对自身旧内核的改善无法证明优于 NumPy 或 C |
| 直接编辑 | [活跃集直接解](budget159/active/README.md)对新面板 82 项必要修改全部通过，Adam 也通过。[语言模型](neuron_write/semantic/README.md)同门改写直接解 221/288，Adam 264/288，两者误改近邻 132/288 | 局部读出或受限目标能免反传。完整模型须在同质量、同输入及全部成本下证明收益 |
| 链上接收 | [367 个分支的匹配](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0dbde45a9cad527759686c7a4f587a4b9c8dba64/qualification/trajectory-useful-learning/public_fit_next.md)仍至多 31/60。新专家三分区均未过 | 至少缺 29 份新文件，实际还要审查独立性。没有生产结算或权限变更 |

目前各实验有不同的任务、模型和评分器。下一层验证需要让同一个独立学生在无教师调用的条件下完成多领域任务，比较同样本量单教师、合并模型和等成本选择，检查长期遗忘、贡献撤回和真实部署成本。仅由数量更大的局部模型、路由树或使用计数，推不出新的通用基础模型。
