# 从三端编辑到分片撤回的总索引

这八轮研究接续[三端归属与重复登记](../student_teacher_crossrepeat/INDEX.md)和[早期跨任务结果](../student_teacher_crossaccounts/INDEX.md)。数据是公开 τ² 模拟协作轨迹和专门设计的合成状态。原编号包来自 114 个已反复使用的模拟任务。三个来源共 24 行，每来源两半批。不同教师、三折、方法口径和部署次序产生的重复机会不能当作独立真实用户。

**结论是有条件的。** 已经能在撤回消息正确到达后从活动证据精确移除本地分片，已知失效的报告先清再补。没有证据能保证未收到通知的离线副本、旧介质和衍生关系同步遗忘。完整冷重建相等只反映影子模型的状态和决定相同，未证明模型行动有益、授权有效、可真实执行或可结算。

## 许可先于可计算性

| 手头条件 | 不扩张许可的处理方式 | 仍有的限制 |
|---|---|---|
| 不准部分推断、来源不明、时序失去可信水位或字典可能变化 | 暂停。恢复许可和可信时序后，重新取齐当前有效包并冷核 | 未收到撤回不能被本地推断替代 |
| 已获完整且一致的三端目录和包 | 按分片分别记支持与否决，或按活动原行计数。先清失效行，再加新行 | 必须按实际可撤范围拆槽，同一端共用一对位会错删 |
| 已获部分推断许可，尚未收到某来源目录 | 隔离整个未确认来源的旧行。仅保留获准字典时，只提前确定不提醒 | 不能从未得到的目录读取活动位，不能保证任何正向提醒 |
| 只准保留一个唯一性标记，当前所有已知槽已确认 | 从相符的归属集合判最坏情况。可见关系减少，遇到歧义等待 | 只缺一槽时仍能还原约 93.29% 的归属，要求不能反推时也不得保留 |
| 可保留来源掩码，缺整个来源目录 | 该缺口上达到完整关联的覆盖 | 直接披露来源，不能用于未获准主体 |
| 可保留槽计数，只有一个活动槽缺内容 | 当前五槽全部确认时，从计数恢复缺失槽的键关系 | 实际可还原该键全部六槽归属，并不满足要求隐藏它的撤回 |
| 可保留完整的分片键集合，无权保留旧标签 | 结构固定时按最高可能层判断，其他情况保持暂停 | 更换一个未知键就能使本次所有额外判定分别出现反例 |

若关联许可先于字典许可被撤回，应立即停止用该关联及其等价可逆统计参与新判定。只有当无标签字典继续获准且仍准确时，才能回到第一档。此处验证的是模拟输入降级，未测试持久化擦除、权限服务或跨设备强制删除。

## 证据链

| 研究 | 原计划、结果及校验 | 核心边界 |
|---|---|---|
| 1. 单机加入与撤回 | [计划](../student_teacher_crossedits/PLAN.md) · [汇总](../student_teacher_crossedits/README.md) · [中断及更正](../student_teacher_crossedits/CORRECTION.md) · [复跑](../student_teacher_crossedits/repeats.json) | 101088 次变更后与冷建、三个线性梯度对照同判。首轮仅 16 查询显示全面优势，三个新进程只有两次重现，不支持替代深层 BP |
| 2. 固定预算拆端 | [计划](../student_teacher_crossshards/PLAN.md) · [实测](../student_teacher_crossshards/README.md) · [独立集合核对](../student_teacher_crossshards/audit.json) | 每来源一端分成两批却共用位，错 567720 个动作。每分片双位和独立计数都通过，小分片数和大分片数时间排名不同 |
| 3. 缺少撤回方向 | [计划](../student_teacher_crossnotice/PLAN.md) · [成本](../student_teacher_crossnotice/README.md) · [位集合核对](../student_teacher_crossnotice/audit.json) | 已知来源、两种半批时多一个逻辑位即可精确定位。原帧不加字节。按旧任务模拟成本，所有替代路径都未普遍通过逐任务保护 |
| 4. 三端重同步 | [计划](../student_teacher_crosssync/PLAN.md) · [实测](../student_teacher_crosssync/README.md) · [逐帧验证](../student_teacher_crosssync/audit.json) | 三个本地写者进程，六步放行与冷建相同，两步全部暂停。全量、按需、完整库存每轮 1620、1032、1040 字节 |
| 5. 空槽提示 | [计划](../student_teacher_crossvacancy/PLAN.md) · [费用与反例](../student_teacher_crossvacancy/README.md) · [核对](../student_teacher_crossvacancy/audit.json) | 原八步在强制执行指定丢包、无备用行和固定帧的条件下达到 920 字节。原位替换时需额外补取 |
| 6. 多端独立历史 | [计划](../student_teacher_crosshistory/PLAN.md) · [联合结果](../student_teacher_crosshistory/README.md) · [密集核对](../student_teacher_crosshistory/audit.json) | 24300 次整机交错和局部可加推导，独立数组复核 66430125 个联合构型。提示优于空槽需按可识别替换加权的丢目录比例低于热续 1/5、冷重启 1/6 |
| 7. 未收齐时的决定 | [计划](../student_teacher_crosscert/PLAN.md) · [证明与实测](../student_teacher_crosscert/README.md) · [全补全穷举](../student_teacher_crosscert/labels.json) | 仅字典可定 6451361 个不提醒。保留分片关系后可定 6685486 个不提醒与 251660 个提醒。联合作用在相同键上时，合成暂停构型仅有 37690145 个可定不提醒 |
| 8. 更少结构信息 | [计划](PLAN.md) · [汇总](README.md) · [最少排除事实](absence.json) · [独立校验](audit.json) | 20 种可见性均无提前决定错配。旧请求至少需 71143 项负事实只适用于逐条排除且预知请求集合，不能直接部署或当成任意编码最小位数 |

## 快速核查

从 `research/cell_utility` 执行。第一步只读取已归档文件，无需再打开轨迹。第二步只运行小型单测。完整重建按各目录说明从同一固定 τ² 来源开始。请将本机时间、单条时序实传字节和符号状态空间分别解释。

```bash
out=$(mktemp -d)
python3 -B -m neuro_joint.student_teacher_crossscope.check_index > "$out/index.json"
cmp "$out/index.json" neuro_joint/student_teacher_crossscope/index.json
python3 -B -m unittest $(find neuro_joint/student_teacher_cross{edits,shards,notice,sync,vacancy,history,cert,scope} -maxdepth 1 -name "test_*.py" | sort)
```

[索引程序](check_index.py)检查引用文件摘要、相对链接与各轮统计量的衔接，[索引结果](index.json)记录清单摘要。14 个小型单测通过。它们不替代原生重算、独立来源和未见任务评估。跨任务泛化、独立的真实任务收益、不同主体权限的维持和撤回、真正的远程删除仍待证实。
