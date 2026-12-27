# 03:03 UTC 分支变动与八件独立复核材料

2026 年 12 月 27 日 03:03:05 至 03:03:15 UTC 读取两仓可见分支头。以 [02:32 完整快照](UPDATE155.md)为基准，Hepta 主干前进一次，Chain 不变。Hepta 这一提交已在 [02:55 主干核对](UPDATE159.md)中分析。自那次单独核对起两条主干均未再前进，截止本快照。

| 仓库 | 可见分支 | 移动 | 新增或删除 | 分支比较提交数 | 变动路径数 | 变动 Markdown |
|---|---:|---:|---:|---:|---:|---:|
| [Hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0767cb0774c4ef2829f6b432d2f503ae95d9851e) | 5,913 | 10 | 0 | 238 | 1,497 | 127 |
| [Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) | 434 | 4 | 0 | 24 | 258 | 34 |

提交与路径按分支分别计算，可能重叠。对 [rewrite/hia-native](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/29ef593359e5c599b98c268f579448d175172e23) 的截断比较补读 151 个树对象，校正为 606 个路径、两份 Markdown。按内容对象核对变更文档共 1,257,178 字节。分支扫描覆盖全部可见分支头，收据深查选择与本课题有关的八份。没有重跑上游权重或生产网络。

## 回路表现来自哪里

- [训练空间与决策](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02efcff2e3a9ce37b68ad48e409a76ad2d477bcc/research/cell_routing_20261226/PROJECT_SPAN.md)中，四端 31 维等长投影的完整训练，从单端、两端到全部合并分别通过 77、144、199 个合成工具任务，分母均为 512。第一步有两个端按目标等权计的成绩下降。未做等长化时依次通过 28、47、105。复核六个条件乘三个阶段共 9,216 次 SDK 选择、11,878 次工具调用，与分端记录相同。作者另报告 63 维等长为 261，八组中两组净损，属已见面板后验结果。不能把表示改动算进共识或归并算法的收益。
- [宽模型复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/51eceea033e2efd29962b7c74eca49d17138781f/research/cell_utility/recheck/WIDE.md)有 18,432 组动作一致。八份定向应用数据合计 23,235 字节，加一次性字典为 31,953 字节。含协调进程的总输入输出为 195,081 字节。三种口径不能互换，端内复现没有解决私有特征传输问题。
- [三端撤回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/51eceea033e2efd29962b7c74eca49d17138781f/research/cell_utility/neuro_joint/student_teacher_crosssync/README.md)的 2,808 个部署各八阶段。三种同步方案各有 22,587,552 个请求组合可输出、7,529,184 个暂停。其中 107,669 个在本机状态不完整时会产生错误差异。主动推送、拉取和先报持有集分别记录 4,548,960、2,897,856、2,920,320 字节。复用的是 114 个模拟任务，组合数不能当作独立用户数。

## HIA 和权重更新

[从局部 HJB 系数到原生选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3e0292ff13a2c1f8f78a136c6395aae7cf5e556/research/ndu_portfolio_20261226/hia/COEFFICIENT_BRIDGE_ZH.md)有 105 组输入乘 17 个选择，共 1,785 次精确比对。102 组允许送入 HIA，1,734 次缩放比对，原生调用的 102 个选择覆盖全部 17 个位置并匹配参照。两组非半正定、一组超出接口范围，在原生调用前拒绝。结论只涉及有限网格上的运算。它不能证明训练时间优势。

[Qwen3.5-0.8B 干预](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8334e43a3b26c8fa99803a4b0f314fa300b05514/research/wsp-3331bda-20261226/qwen_counter/README.zh.md)的 40 题关闭思考时，原件 22 题正确，各个单层和双层方案都是 21。开启思考，四组在 16、64、128 预算均没有结束。此处复核记录的终态计数和第一步命中，未把截断解释成模型在更长预算上的最终能力。

## Chain 上的累积预测和执行速度

[迁移面板](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/24c6f417b8d46b0668c04e839418bfa333708f66/tests/experiments/v10b_transfer_guard/README.md)覆盖 29 份文件、390 行。匹配单模型只用当前输入为 22.082%，按文件累加为 18.423%，校准保护为 21.638%。逐文件预知两者谁优也只有 24.155%。换用原已拟合参照并做累积则为 60.591%。所有结果均来自已见开发材料。校准缩小了退步，未支持切换默认版本。

[版本切换计时](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/24c6f417b8d46b0668c04e839418bfa333708f66/tests/experiments/v10b_single_checkpoints/README.md)的 60 份进程记录按五个片段、两种次序、两种间隔与三种方法重新合计。固定间隔所需迁移读取从 3,664 到 1,288，变间隔从 3,522 到 1,236。按边界保存检查点相较逐行投影的端到端用时分别降 4.7%、7.9%、6.3%、14.6%。一次固定间隔里，先求和再投影的简单方法还快约 41 毫秒。这里只能判断该环境下的迁移工作量和局部耗时，不能推算链吞吐。

[分支对照](snap161.json) · [内容索引](source161.json) · [独立算术](review161.py) · [复算结果](review161.json) · [变异测试](test_scan161.py)。重建需按[既有快照方法](UPDATE155.md)准备原件与分支列表，按 88、94、99、105、110、115、124、130、133、139、145、155、161 依次回放。在已设置 AUDIT_STEPS 的环境运行 `python3 -B -m unittest test_scan161`。
