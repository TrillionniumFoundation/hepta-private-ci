# 用真实 HIA 读出驱动 Control / Decision Cell

**原生执行与冷重放各成功 100/100，单步动作或拒答正确 44/100，正式准入 0/5 项、0 个角色。** 测的是已冻结的 100 条单决策诊断，包含全部误动和漏动。无网页、手机或其他设备操作。全部模型、Cell 与证据回执保持 `DENY_ALL`。

## 接收路径

- `decision_port_sources.sha256` 固定 [hepta-private-ci 的原仓代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs)。逐字复制三个库的 97 份源文件及三个 Cargo.toml，另核验一份不参与编译的 `cell_test_support.rs`。用临时 Cargo 工作区和独立锁文件构建完整库目标。没有摘取函数或替换校验器，也未构建产品二进制和仓内其他服务。
- `CellDefinitionV1<SparseConfig>::bind_role` 将 `Control` 与 `Decision`、V2 描述、标准五指标画像、局部参数摘要、作用域和资源配置绑定。绑定只在临时本地文件内有效。所用参数是冻结的网页策略及其直接编写的母头和子头。未使大档 F32 参数场或 V11 参考权重作为本次决策头。
- `prepare_cell_step` 接收题面、段落与可见控件。编码器把 UTF-8 JSON 逐字节按 1/256 转 Q24，补零到 512 维，若超长即报错。Rust 经 `infer_cell_with_clock` 调度本地 `NeuronInferenceControlPort`，反解请求并逐字核对。端口只把这条观察交给冻结的 `Policy.propose`。评分标签、样本编号、预期动作和预计算分数不进入这一调用。
- 宿主处理语法和特征，[HIA Core v9](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8) Python VM 实际计算 53 次子头及 53 次母头。读出槽位为最多 4 个候选加 1 个拒答。子头整数分和母头预测同除 2048，保留 Q24 精度。47 条在 VM 前拒答的输入保留为全零通道。原门限为至少 100 分，差值至少 1，故原生正激活阈值设为 99 分。超过门限的并列最高分会令拒答槽多出一分，阻止原生按索引打破平局。多于 4 个控件时本适配器拒绝运行。
- 经 `build_neuron_feature_receipt_v1` 和 `verify_neuron_feature_receipt_v1`，再由原生 `decide_cell` 运行稀疏核选槽，`commit_cell_step` 将真实输出、耗时及检查点写入 `CellOwnerJournalV1`。单步诊断之间不延续激活，状态链和序号连续到第 100 步。原生槽位与策略点位、文本的对应关系由宿主逐条核对。文本由宿主提供，Rust 选择控件或拒答。
- 提交前 100 次 `role_evidence_digest` 均不能取证。提交后关闭并重开日志和独立文件见证存储，100 次 `enter_cell_step` 都返回原回执，每项角色证据摘要一致，未重新发起推理。每步还有过期、移除拒答槽、旧来源、篡改驱动通道、重用操作号修改观察的负控。换观察工件会改变取证摘要。错误族和以不同来源前沿重开原日志也被拒绝。这里是同一进程内的关闭重开，未模拟整机失电或独立可信见证者。

## 分母与接收结果

| 原版指标 | 本地可复算的观测 | 仍缺证据 |
|---|---|---|
| DecisionRegret，Q32 | 未填 | 反事实效用、基线以及同口径成本 |
| DecisionPropensity，Ppm | 所选项的策略概率均为 1,000,000 ppm，共 100/100，包含拒答 | 原版确定性 one-hot 策略无探索支持，不能据此推断其他选择的收益 |
| DecisionCoverage，Ppm | 51/100 次提案，510,000 ppm | 口径和未来窗口须由独立所有者冻结 |
| DecisionAbstention，Ppm | 49/100 次拒答，490,000 ppm。其中 47 次在 VM 前，2 次由 VM 判定 | 仍有大量漏动 |
| DecisionTaskSuccess，Ppm | 未填 | 真实执行终态、整任务边界和同一窗口分母 |

每个观察仅写入三项实测的诊断值，保留完整五项画像，未交给正式验收策略。原版 `CellRoleMetricReceiptV1.content_digest` 的首次缺项均为 `MissingMetric(DecisionRegret)`，原版 `check_role_metrics` 在冷重放上 100/100 次拒绝。宿主提供的两个本地模块标识无法证明独立性。实际缺少外部所有者、正式阈值和独立未来窗口。这里的单步正确率不能代替任务成功率。

50 条应动作中，20 条点位与文本全对，5 条动作错误，25 条漏动。50 条应拒答中，24 条拒答，26 条误动。使用同一批观测先按已发布 `propose_receipts.json` 重算一次诊断校准，随后发起 100 次实际原生执行。校准预跑不计入新增评测分母和上面的端口调用数。以原生置信度分十个等宽区间，按全部 100 条单步正确性计算样本内 ECE 为 545,472 ppm。以应拒答的 50 条计算 FAR 为 520,000 ppm。两个值分别触发原仓单元测试夹具的 50,000 和 20,000 ppm 上限，单独测试均拒绝配置。

**原仓未在该接口内设定统一生产阈值。** 为观测失败样本完整经过执行路径的行为，独立的影子配置将上述两项的可记录范围设为 Ppm 类型全域，仅供诊断。其他置信度、分布外、激活比例与饱和次数边界沿用夹具。校准工件绑定实测分箱，分布外字段绑定负例及其分数摘要。负例不能建立真实分布外真值。此配置没有通过上述夹具边界，不能用于生产。未改动正式门槛、服务配置或权限。

## 复现与资源口径

在 Linux CPU 上使用 Python、NumPy、Rust 1.101.0 和 Cargo 1.101.0，按 `interfaces.md` 放置经核验的 HIA v9 目录。令 `HEPTA_SOURCE` 指向上述固定 Rust 源根，`HEPTA_VM` 指向含 hepta 包的 v9 根。

```bash
src=tools/hcsn/grounded_stem_20261230
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$src/test_decision_port.py" -v
python -B "$src/decision_port.py" --source "$HEPTA_SOURCE" --vm "$HEPTA_VM" \
  --check "$src/decision_port_results.json"
```

复核比较诊断统计、输入输出摘要和所有确定性字段。每次新进程实际耗时进入原始证据摘要，`run_specific` 仅检查格式及分位次序。其 latency 为端口调用微秒，含进程间通信、宿主、VM、母头、跟踪与观测开销。queue 为原生宿主在持久录入期间的等待微秒，此同步端口没有独立工作队列。rss 为调用后 Python 进程驻留字节，transient 为 tracemalloc 记录的调用内 Python 峰值增量，state 为原生有界检查点字节。以上没有覆盖整个系统的峰值分配、写放大、并发负载和目标设备成本。运行时原始日志与见证文件在临时目录销毁，结果只保留汇总与摘要。
