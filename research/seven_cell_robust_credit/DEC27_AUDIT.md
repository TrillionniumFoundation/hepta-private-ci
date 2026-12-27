# 12 月 27 日全分支复查与 HIA 登记核验

[上次截面](DEC26_TEXT.md) · [目录与筛选](dec27_census.json) · [正文](dec27_originals.json) · [逐树交集](dec27_combined.json) · [三树对比](dec27_cross.json) · [角色、内核与 HIA](dec27_roles.json)

**两棵根树含有全部七个指定 Rust 声明。330 个分支带有联合模块清单，其中 91 个也有角色枚举，零个同时含指定的 CellKernelV1 声明。** 这是按固定拼写和已核对内容得到的连通性线索。下一项工作是把有实际调用证明的 HIA 运算接入这些内核，明确单元、布局、时钟和故障处理。仅追加模块登记无法建立这条联系。

## 覆盖范围

两台主机各从 GitHub 取得当时 5929 个分支头，得到相同的提交多重集。保留 main 和本研究分支的位置，其余名称用索引代替。清单固定时研究分支是 ab5f48c7，本文以后的提交不属于该截面。与前一次相比，新增 34 个不同的头提交，12 个旧头提交不再位于当时的头集合。不能据此判断对应分支已经删除。

- 5925 个不同提交，5889 棵根树，102434 棵子树及根树合计，377914 个不同叶对象标识。目录与内容索引分别重建后逐字节相等。
- 按[后缀、类型和排除规则](tip_sources.py)实际读取 155159 个不同文本对象，共 2155484085 字节。就 main 和研究分支的普通 Rust 文件再补入 129 个因别名被排除的对象，2184542 字节。合计 155288 个，2157668627 字节。两机分别按对象重算 Git 标识和独立摘要，并比较正文回执。
- 正文主批中有 58932 个 Rust 对象，712 个 HIA 对象，其中 706 个有 HIA 程序标志，407 个有 V8 标志，202 个有 V9 标志。另读 53 份指定清单和相应 HIA 源码。出现在多批中的对象不重复相加。
- 目录审阅覆盖分支头所在树。正文范围按上述规则给出。不包含全部历史写入、所有非文本文件或所有可能的宏展开。下列编译与运行证据只归属于各自的具体版本。

## 工程接口

|检测点|命中的分支|职责|
|---|---:|---|
|CellRoleV1|1123|角色|
|CellKernelV1|3|单步执行|
|CellMemCreditOwnerV1|6|记忆结算|
|CellSplitPlanV1|1207|分化提案|
|AgentdLearningOwnerV1|5|持久学习状态|
|LearningIterationCoordinatorV1|2379|迭代编排|
|run_intelligence_with_learning|750|任务接入|

七个工程检测点与七类细胞是不同的分类。[主干](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a09f6a410113eea200c5d4651d1c61d8dc7e0fea)的 22068 条路径中有 6971 个 Rust、31 个 HIA 路径。只检出角色、分化提案、迭代和任务接入四项。

[研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ab5f48c72b68d21ca0d62d1a1f2d034a13e3ae30)和[集成分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/daa2c6ab73f9d89bf11d73fccb08154979c9ac23)均含七项及 intelligence_forecast_read 标志。两者的 intelligence_forecast_read.rs 字节相同，九个以 intelligence_forecast 开头的文件中有五个不同。限定在 codex-rs/hepta-agentd/src 下的 Rust 路径，同路径且模式和内容一致 51，内容或模式不同 130，仅研究树有 44，仅集成树有 1989。不能直接以一个目录覆盖另一个。

- 集成树的 [learning_iteration_ports.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/daa2c6ab73f9d89bf11d73fccb08154979c9ac23/codex-rs/hepta-agentd/src/learning_iteration_ports.rs)要求恢复时不重新运行，区分策略暂缓与评价 NoUpdate，并要求保持后仍有当前基线选择和使用记录。[路由器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/daa2c6ab73f9d89bf11d73fccb08154979c9ac23/codex-rs/hepta-agentd/src/learning_iteration_stage_router.rs)按阶段检查作用域和回执所有者。这是移植学习端口时要复用的契约。未在这棵大树上重新完成生产资格测试。
- 只有研究树检出指定 A 拟合和 B 比较。快照中没有指定的 AgentdForecastReadV1。后续[提交 70737659](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7073765951345df35b08aabfa24048806e3e3929)才加入 C 读取和实际消费的[测试与证据](FORECAST_USE_RUN.md)。用该树的全包结果说明集成树已通过会错误转移资格。
- 七份不同 Rust 内容中的角色声明主体一致，均有 11 项。两份内核声明主体也一致，含关联检查点类型、validate_runtime、validate_frontier、step。接口同名只提供移植起点。需要同输入前沿、同检查点、同错误与同费用的交叉运行验证。

## HIA 的可复用范围

53 份联合清单中有 5012 条登记、141 个不同模块名、156 个不同主源对象。4755 条为可选生产角色，257 条保留作对照。44 份清单明确历史资格不转移，其余 9 份无该字段。330 条明确给出联合树运行资格为假，其余未列，未发现为真的记录。所有 5012 条重新计算 Git 对象号，4743 条提供 SHA-256 的记录全部相符。按分支加权，18431 条主源码路径均与所登记对象一致，17255 个列明的构建路径都存在。去除重复根树后分别为 18243、17082。未验证每个构建脚本在当前目标条件下实际链接、额外文件的全套匹配、最终加载和运行性能。

七个名字在不同清单中的角色发生变化，含 intuition_assignment、intuition_distribution、intuition_request_admission、intuition_selection、inference_journal_budget、ndu_fixed 和 prompt_portfolio_step。13 个名字有多个源码版本。memory_cell_q12 的 41 次出现全为对照。其 dot、clip、logits 三个分拆模块各 41 次登记为可选。neuron_temporal_credit 和 neuron_plasticity 也各有 41 次可选登记。按模块名直接选择版本可能改动数值含义或用途。

在纳入联合试验前，按主源对象、调用约定和实际入口固定模块。PERC 保留传感器和前沿校验。MEM 逐段核对 Q12 的舍入与截断。PRED 和 CTRL 分开核对校准与决策。ACT 和 VERIFY 继续使用原持有者的权限、事件及账本。LEARN 先测时钟和资格迹，再比较权重变更。按[七类进度](CELL_STATUS.md)分别做单项干预，未通过的候选不给生产权限。

## 重放

[四段清单之一](dec27_heads0.txt) · [之二](dec27_heads1.txt) · [之三](dec27_heads2.txt) · [之四](dec27_heads3.txt) · [总程序](dec27_repeat.py) · [逐树交集](dec27_links.py) · [路径对比](dec27_cross.py) · [登记核对](dec27_roles.py)

TREES 要能本地读出清单中的提交和树。TEXT 还需有 source.ids 所列对象、两棵补读树的公开 Rust 文件、53 份 joint_module_roles.json 和其主源对象。只读 Git 对象即可，不执行所审分支代码。本次有一台主机两次直接抓取两个 HIA 对象失败，改从 GitHub 取回 token_budget、wire_digest 两个对应版本的 HIA 文本，按 Git 对象号和程序标志核对后补入审计专用仓库。另一台从 Git 直接获取。两台均从空索引开始，目录、正文、交集、三树比较与角色报告逐字节一致。

~~~bash
set -eo pipefail
TEMP="$(mktemp -d)"
python3 -B -S dec27_repeat.py census "$TREES" "$TEMP/index" | cmp - dec27_census.json
python3 -B -S dec27_repeat.py originals "$TEXT" "$TEMP/index" | cmp - dec27_originals.json
python3 -B -S dec27_repeat.py combined "$TREES" "$TEMP/index" | tee "$TEMP/dec27_combined.json" | cmp - dec27_combined.json
python3 -B -S dec27_cross.py "$TEXT" "$TEMP" | cmp - dec27_cross.json
python3 -B -S dec27_roles.py "$TEXT" "$TEMP/index" | cmp - dec27_roles.json
~~~
