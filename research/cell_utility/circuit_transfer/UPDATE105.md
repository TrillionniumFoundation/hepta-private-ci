# 23:30 UTC 的两仓复核

2026-12-26，接 [23:00](UPDATE99.md)。以分支头为单位，[本轮记录](snap105.json)与[重建](scan105.json)核对一致。两仓主干不变，未增删分支。分页期间仍有并行写入，统计按分支累加。

| 仓库 | 分支 / 不同头 | 移动 | 提交 | 变更路径 | 新增或更新 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5,910 / 5,906 | 8 | 196 | 1,000 | 116 |
| Chain | 434 / 432 | 4 | 15 | 814 | 47 |

Chain 两个比较各只返回 300 项。[补取 Git 树](scan_tree.py)沿发生改变的子目录递归，对 99、20 个树对象重新编码核对，按文件路径计得到 451、351 项。移名按两路径算。共核对 163 份文档的 Git 对象身份，2,969,259 字节。另用[十五份 JSON](source105.json)[复算](review105.py)下述计数和关系，见[输出](review105.json)。这里没有重跑他方的原始工作负载。

## 同一 SDK 的另一组学生

[另一分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/128da0035c06f036cb8089b93cbd2bc2cb5ffd3a/research/cell_routing_20261226/SDK_STUDENT.md)直接复用[本分支适配器](AGENT_SDK.md)。重加原 491 次运行并核对版本。对方有 80 次教学和 720 次学生运行，本分支[学生](SDK_STUDENT.md)有 600 次。四种共同的来源组合，两种难度，六个可比较策略中两种在空状态省略，共 44 个对照位置。**正确数与工具调用总数分别 44/44 相等**。比较的是汇总计数，不能推出参数、动作顺序或代码实现相同。

24 个重命名双射的另外一次数值回放在组合题上有 120 个位置。唯一最高策略完成 0 个，固定打破并列、集合匹配、岭和共轭梯度均为 120，三个 ReLU 为 89、96、93。固定顺序会利用任务允许工具互换的条件。重复运行不能增加独立用户数。在另一个精确校验表中，320 步 × 15 输入 × 4 输出，秩一更新有四个判定变化，与精确平分次数相同，直接解及最终分数按 Q24 舍入的错误计数均为零。没有从这些汇总数重新推导每个有理数解。

## 新工具和旧工具如何连接

三次初始化 41、83、127。[锚定读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67ff7913ffc6949f3a76ca1a2bd71370bbcd63de/research/cell_utility/ticket/ANCHOR.md)对 1,238 个新动作均零命中。[改派](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67ff7913ffc6949f3a76ca1a2bd71370bbcd63de/research/cell_utility/ticket/GUARD.md)和[逐段可行区间](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67ff7913ffc6949f3a76ca1a2bd71370bbcd63de/research/cell_utility/ticket/OVERLAY.md)的旧段、混合段和总数完全相符。[反馈专用头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67ff7913ffc6949f3a76ca1a2bd71370bbcd63de/research/cell_utility/ticket/RECURRENT.md)以历史中是否已选择过新工具区分路径。

| 初始化 | 预知需新工具时排对 | 实际改派命中 | 旧段损失 | 混合段全对 / 可选头上界 | 专用头 / BP 混合段全对 | 专用头 / BP 全部对话全对 |
|---|---:|---:|---:|---:|---:|---:|
| 41 | 1,162 | 233 | 21 | 7 / 108 | 39 / 6 | 1,084 / 1,128 |
| 83 | 1,160 | 215 | 45 | 10 / 108 | 66 / 16 | 1,163 / 1,163 |
| 127 | 1,162 | 270 | 26 | 9 / 113 | 52 / 9 | 1,140 / 1,154 |

改派只在 586 个混合段中最多恢复 108 至 113 段，即使能逐位置挑选既有两个头。反馈专用头增加了混合段成功数，但在 4,700 段的总数上差 −44、0、−14。旧能力和新任务必须分开计价。

## 系统进度

* [物理 Cell 的历史记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3538ca3c7a2e6544c618456e1bb91143a8cc0782/qualification/cell-meta-network/README.md)复原 32 次试验、16,384 行。两种自适应设置各 2,048 行都在主机上做完。存在两台可用设备不等于实际分配工作。[两个执行目标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91f6b3d16fce40cc0e9d2aa84bf1b3f5c8776235/research/seven_cell_robust_credit/PRICE_DUAL.md)按每组单独选权重，两个面板上限 21/30、24/30。第一批即使事后选择，第一期仍多损失 126,687。
* [原生集成](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/feedd24b47a26e1565ed5877b25714f728cca8bb/hia/qualification/integrated-node-worker-x64-20261226/README.md)六组归档共 49 个成员，记录 4,685 个输入，六组比较均为相同字节。目录 993 个步骤、7 个所有权用例及四组 worker 编译运行状态通过。另有 ARM 原生诊断修复后的六项通过。整节点和整 worker 的资格字段都为假。
* [加入时限](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8a83aefb26848e76ea5748a295770d30157d61b8/tests/experiments/v10b_quota_entry/README.md)逐项从 16 份记录对两个时窗重算。按计划放行起算，四分之一 CPU 份额的八项全部迟到，改为接收端空闲时起算全变及时。完整份额的八项均未迟到。六秒和八秒结果一致。效用评估应保留原始调度时刻。

沿用 AUDIT_STEPS 下的输入布局，增加 recheck105，delta 下按提交与路径放入文件。用包含两个比较端对应树对象的 Chain 工作副本在空的目标位置复建树证明。启用全部数据的十五项测试通过，包含篡改树条目、修改正确数和迟到时间的拒绝测试。

~~~sh
python3 -B scan_tree.py snap105.json "$CHAIN_REPO" "$AUDIT_STEPS/recheck105"
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105
python3 -B review105.py "$AUDIT_STEPS"
SCAN82="$AUDIT_STEPS/recheck82" SCAN88="$AUDIT_STEPS/recheck88" python3 -B -m unittest test_scan105 test_scan99 test_scan94 test_scan88
~~~
