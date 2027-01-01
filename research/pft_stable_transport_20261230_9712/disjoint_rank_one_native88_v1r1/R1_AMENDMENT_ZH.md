# 12 个独立 patch：协议 R1 修订

状态：仅源码与文本元数据；0 import、0 科学、0 模型、0 H/云派发、0 ref 更新。

保留原 V1 tree fafeb6566aa68f948370f13589ea2db1591a0c6e。独立审阅发现 V1 的 gate 区块仍描述旧 shared-W1 的 7776 B 布局、保护距离 /4 半径及重叠同补丁规则，和已经正确实现的新 Python/固定输入不一致。这是派发前合同错误，不是已执行失败。

R1 仅改 PROTOCOL_V1.json 与其 SOURCE_FREEZE 绑定：6528 B 是 12 条交错 544 B 记录，分别保留 512 B 原型 hidden、24 B 不解释的原系数、8 B 半径；18432 B 的绝对 12×3×128 patch bundle 单独加载。半径为已发表的 min(旧保护距离, 邻 teacher 距离)/16 向下取整，12 个常数原样加载。route 0 为父，1..12 为 cell index+1，多命中拒绝。科学门、原 token、输入字节、预算与全部 14 个其余文件逐字不变。

同一协议中，把旧 shared-gate 的 pre-new64 commit 和组合定理显式标为历史/基础来源；24960 B 明确仅指 factor+patch 两资产，并非全部输入。新 rank-one 几何和理论已有独立 blob 绑定，没有把旧规则冻结时间移植到新候选。

原 V1 独立 peer 覆盖 16 实际源与 4 说明/身份；其 44 KB 总差分未逐行全文复核的范围保留。本 R1 不增加资格或重跑任何旧过程。后续 transport 仍须按本最终 freeze 生成，审查唯一 marker、callback base85 插入、独立还原与原 16 源身份；本修订不构成执行准入。
