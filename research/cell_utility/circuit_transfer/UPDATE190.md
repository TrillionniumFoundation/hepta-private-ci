# 两仓增量审计与原始结果复算

以 [04:16 UTC 核对](UPDATE182.md)为起点，在 2026-12-27 04:39 UTC 分页读取两仓可见分支，按各次返回版本固定。分页之间仓库可能前移。下表的提交和路径按分支相加，可能重复。每个变化分支的 Markdown 变更均取回原件，按 Git blob 标识核验。统计没有逐行覆盖历史代码，也没有重跑所有构建。

| 仓库 | 分支 / 不同提交位置 | 前移 | 比较提交 | 路径 | Markdown | 字节 |
|---|---:|---:|---:|---:|---:|---:|
| Hepta | 5,913 / 5,909 | 9 | 137 | 892 | 103 | 486,971 |
| Chain | 434 / 432 | 4 | 22 | 169 | 26 | 214,745 |

没有新增或删除分支。Hepta 主线从 0767cb0 前进到 [731ae66](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/731ae66ebe30e5b4591a149c1204d91d143eb571)，涉及 120 个路径。Chain 主线停在 [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。本轮写入两条独立研究分支。

## 主线上的提升意味着什么

[E6 七臂独立检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/731ae66ebe30e5b4591a149c1204d91d143eb571/research/wsp_continuation_20261226_29b5/model_fosd/audit/E6_Own_Law_FOSD_Audit_20261226_ZH.md)涉及 512 对分布内和分布外样本、14,336 份完整条件概率分布。由分项合计含辅助与参照的 Actor 调用为 63,400。对每一行的两端重新核对 ΔJ = Δ均值 − 0.25 Δ风险 − 0.01 Δ调用。以 e6 为父策略的合并估计如下。

| 增加条件计算图后的候选 | learned | independent |
|---|---:|---:|
| FOSD Direct | +0.004488210 | +0.004461489 |
| FOSD Adam | +0.001724116 | +0.001748309 |

42 个对照中有 26 个满足联合经验条件。上游给出的有限样本总体联合通过数为 0。这里核对了原始输出的计数、效用恒等式与资格字段，没有重新生成概率分布或训练权重。自身条件分布下的结构约束有用，仍须另证独立分布的总体收益。J 的调用项也不能覆盖全部辅助计算。上述两臂同时改变计算图，不能将收益完全归于权重编辑。

## HIA、路由与计时

- [MASSIVE 四端加边与撤回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8310906529bf55a88cc1aee886c9fffa6ae7cbbf/research/cell_routing_20261226/MASSIVE_EXCHANGE.md)的两个表示各有 1,120 次 HIA 原生调用，按端点核对每组 114 个秩贡献。[E5 单邻居选图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8310906529bf55a88cc1aee886c9fffa6ae7cbbf/research/cell_routing_20261226/MASSIVE_CIRCUIT.md)在开发集选出两对双向连接，在六种新语言答对 289/1,392，比固定环高 11，但同通信量的九张图里有七张更好。这是图选择的反例。四端属于同一所有者。
- [增量三角算子](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2cc53db07c53ad24db477ee5823e1c7b32b31e57/research/cell_utility/recheck/DESK_LINK_NATIVE.md)按报告合计 41,728 次到边、18,840 次反向匹配和 18,240 次三角计数。此处统计操作，不把三角形的出现当作学习收益。
- [独立复判与结算计时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07d7b9dba9076f539304cc3f53fa63e185f5aff1/research/seven_cell_robust_credit/SETTLE_TIMING_RESULTS.md)重算两种顺序下的最小、最大、中位、总工作时间和按时数。96 个位置均完成，四秒内串行 7/32、常驻 28/32、分组 30/32。完成和按时须分开，记录不足以承诺实网截止期。

## Chain 端的三个新约束

1. [四端联盟](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/577143872778f0109182c0876a4880e5065cbb74/qualification/cell-routing-20261226/COALITION.md)中各端多完成 13、41、17、7 条，总计 78。第一和第四端另组能得到 23，高于原分配的 20。若又要保住每端原始收益，共需至少 23 + 41 + 17 = 81。三单位缺口已经出现在通信免费时。
2. [资格去重](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8cbfab96dbe205de5dd97dff83a7a7dab288d556/qualification/trajectory-useful-learning/PUBLIC_ALLOWANCE.md)中六秒内 30 个肯定结果只覆盖 5 个不同测试位置。加入 15 个未判定结果，最多也只覆盖 6 个。不能按重复次数铸造价值。
3. [生产者交接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5624f6009770177e677576404e2d009b55d5a903/tests/experiments/v11_joint_service_lemma/README.md)给出有限截止期反例。即使满足间距的输出数不变，切换生产者后仍可能少完成一个按期判定。三项均为上游研究分析，未更改正式共识。

## 复核方法

[分支增量](snap190.json) · [分支指纹和计数](scan190.json) · [14 份原件](source190.json) · [复算程序](review190.py) · [输出](review190.json) · [测试](test_scan190.py)

AUDIT_STEPS 指向原件根目录。按清单四列的提交、路径、blob 和短名识别文件，置于 `recheck190/delta/<commit>/<path>`。第三方可直接按固定提交取回。另有两次分页清单时，SNAP_PAIR 指向含 `heads182-0.json`、`heads182-1.json`、`heads190-0.json`、`heads190-1.json` 的目录，每个文件是分支名到提交的 JSON 字典，0 为 Hepta，1 为 Chain。按分支增量中的 docs 放置 129 份文档。若没有两次清单，亦可沿用 [早期快照递推](scan_steps.py)。分支全表和运行临时文件未重复分发。

```sh
python3 -B review190.py "$AUDIT_STEPS"
python3 -B -m unittest -v test_scan190
```

独立设备复核了旧表指纹、差分递推、下一次分页表、文档字节和 14 份记录，并验证四种人为改动均被拒绝。未在该设备上重跑上游教师、节点或计时实验。
