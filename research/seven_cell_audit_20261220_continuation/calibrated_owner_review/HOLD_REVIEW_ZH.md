# 校准候选完整 HOLD 路径：独立只读复核

## 结论与边界

**PASS。此前仅有源码分支、尚未实际贯通的“被选候选拒绝 → owner HOLD → 旧新请求 → 冷恢复 → exact replay”功能缺口，已在本轮预声明夹具中完成真实执行和离线复核。**

候选没有部署；当前 source、training generation 和 population logical epoch 保持原值。原两批观察完整保留，训练状态没有清零。新进程恢复后，旧、新请求均继续使用 source。复核读取已封存 JSON、NPZ 和只读 SQLite，没有导入科学模型实现，没有执行模型前向，也没有生成新标签。

结论限定为 Python 研究 `CellOwner` / `PopulationPolicy` / `PopulationSessions` 的有限功能证据。运行涉及一个 VERIFY 校准读出、一个固定真实 MEM/GRU 组合和六个冻结占位；Rust Agentd 接入、动态 source 变更后的重校准、七类学习能力及 RSI 仍需要各自的实现和验证。

## 预声明与来源

本轮 `fixture-hold` 在生成输入和评价标签前固定：source seed `8261221`、input seed `8261222`、被选候选 alpha `0.0`，两个任务各 64 行。原 `fixture`、`import` 和全部准入阈值保持不变。它是一项明确的拒绝功能夹具，没有选择研究 case、重拟合 alpha 或修改旧确认工件。

运行固定源 commit 为 `a64a63b6da255c360b6cd820fe24ac91dcb60ea5`，独立冻结树含 104 个源文件。外部 source freeze pin：

`8f9224e73bbb7ec4d1573a777631ad2399c19e98ba661dad251209366656c5a9`

四阶段及其启动记录通过 root 外部 pin 绑定；完整 pin 清单为 `ROOT_ALL_STAGE_PINS.json`，SHA256：

`f69c03a33b78dbbd523edc812fabc650f1b88b35e2a7bfddef2752e70600fd8b`

| 阶段 | 结果工件 SHA256 |
|---|---|
| prepare / INDEX | `d00ae2e392b23c20357490571c1a3a0948d0ec0a40ef962e2f63e9a6a1bb4064` |
| 独立 EVAL | `1280c636e57d8e011d60175a5493b1a42966e68d8978ba95de606f64841961db` |
| 实际 owner HOLD | `4d158f37201b6a1aa20d8bacacf51b40c9caa3e62f50a3d114e9c21e99a35e56` |
| 冷恢复与重放 | `669438d7f3034fc4fe48fba91ce7b1cc5ba56105c7168a473cf7998a0e8e9b3c` |

新启动器 `launch_hold_stage.py` 独立于旧 `record_stage.py`。每次仅启动一个指定阶段，检查外部输入 pin、HOLD 模式和完整源闭包，结束时再次核对源及输入工件；保留 argv、子进程 PID、退出码、日志、墙钟和 `RUSAGE_CHILDREN` CPU。其 SHA256 为 `9e0137ab37cc3a2acc4da53aa220d0208a61be093a46b545f2223b41af3ab5df`。本轮四次独立调用均首次成功；所有科学运行均由 root 执行。

## 实际拒绝与保留状态

离线重算平均 NLL：source 为 `1.0124600636213832`；候选与 uniform 均为 `0.6931471805599453`。alpha 为零使概率均匀。虽然该值改善了本夹具的 source NLL，但无法满足原门槛中“严格优于 uniform”的条件，因此独立 EVAL 拒绝它，原 `owner.adopt` 随后实际拒绝精确绑定的 Qualification。程序没有把评价改写为 HOLD。

candidate 和 uniform 的零 head 参数相同，但 artifact ID、bundle 和完整身份不同。实际当前 source 身份始终为：

`454ae0520fedec9c8d51b235c1a424c6c3e60f44c3e4c615a71dd88829c8617e`

被拒绝 candidate 身份为 `038b7f10ef075d8f027217b6d9beb6d5398701b649f5727d208a02a960c628eb`；独立 uniform 身份为 `d9666ff96bd6addd05be2923f704e08bedf90dd67e29356580980b854de04425`。两者均未进入任何活跃 cell 或部署历史。

| 项目 | 实际核验结果 |
|---|---|
| 采纳结果 | `accepted=false`、`status=HOLD`、无 transition checkpoint |
| 当前版本 | source 身份保持；logical epoch `0`、training generation `0` |
| 原训练状态 | sequence `2`、steps `2`、observations `128`，没有重置 |
| 原观察消费 | `population_consumed` 为零行；原两个 batch 均未消费 |
| 冷恢复后未消费集合 | 原两批 + old warm + old cold + new cold，精确五批 |
| 旧请求状态 | 冷恢复前已保留 warm；执行后 steps `2`、observations `4` |
| 新请求状态 | 从零状态执行，随后 steps `1`、observations `2` |
| 请求版本与数值 | 旧新绑定均为 source；cold logits 与 warm source 相符 |
| owner 持久化 | 恰好五个 committed intents 和五个 attempts；没有额外重放 intent |

六次实际拒绝均保留独立记录：缺少独立准入、错配评价 digest、uniform 不合格、被选候选 HOLD、同 step 不同输入、loader 为旧请求替换候选。每次拒绝的前后状态摘要和实际 source 调用成本一致。

三份完整 exact replay 回执分别来自 old warm、old cold、new cold。它们逐字段等于原回执，状态摘要和 source 成本均保持不变。冷恢复的依据包括四个独立 subprocess 的 argv、启动/退出记录、外部 pin 顺序，以及实际恢复的非零旧请求状态；进程 PID 无需在不同命名空间中全局唯一。

## 本轮实际成本

新标签仅由 EVAL 阶段生成，共 **128 个**。以下行数为实际组合模型处理行数；EVAL 同时运行 source、candidate、uniform，所以重复计算按实际调用计入。MEM/GRU 即使在零 alpha profile 下也真实前向。

| 阶段 | 组合模型行数 | MEM/GRU 算子调用 | source + 局部 head dense MAC | 启动器墙钟（秒） | 科学子进程 CPU（秒） |
|---|---:|---:|---:|---:|---:|
| prepare | 128 | 4 | 162,048 | 1.157599 | 0.905448 |
| EVAL | 384 | 12 | 486,144 | 0.567615 | 0.492449 |
| admit / HOLD | 2 | 2 | 2,532 | 0.764807 | 0.633714 |
| cold / replay | 4 | 4 | 5,064 | 0.718114 | 0.614458 |
| 合计 | 518 | **22** | **655,788** | **3.208135** | **2.646069** |

MAC 包括真实 1→2 局部 head 的零权重列，共 1,036 MAC；source 部分为 654,752 MAC。它不计散列、数据校验、非线性或硬件能耗。墙钟覆盖启动器的前后校验和子进程启动/执行/退出；CPU 为单个科学子进程的 `RUSAGE_CHILDREN` 差值。启动环境中的 OpenBLAS、OMP、MKL 线程设置均为 `1`。离线复核用时约 0.845 秒，未计入上述科学运行成本。

## 独立复核工件

机器结果：`HOLD_REVIEW_v1.json`，SHA256 `b6fc1914711fb841b806822de41701cc7ff60c73c33bdf0e7c9a0b87176336a5`。只读打开前后的 SQLite SHA256 一致，为 `e83c03ea390cf5fdfdef65828229385d14f54a7b073a10bf28089694eb586973`。

复核器分成 `review_hold_retained.py`（391 行）与 `hold_owner_readonly.py`（274 行），均经 Ruff 检查和格式检查；没有导入生产/科学 owner 实现。实际复核命令、退出码和日志 SHA 保存在 `CHECKER_EXECUTION.json`。完整脚本 SHA 已写入机器结果，首次读取正式结果即通过。

HIA 审阅者对最终启动器进行了独立只读复核，确认 HOLD 模式限定、前后完整源闭包与输入 pin 核对、失败记录、单个子进程 CPU 差值和线程环境设置；没有另跑科学阶段。

工具准备阶段出现的 Ruff 首次失败记录均保留：launcher 的导入顺序/UTC 别名等检查，以及 reviewer 的字典迭代风格检查。修正后全部通过；它们没有运行科学阶段、没有生成标签，也没有覆盖任何科学结果。此前 source-ready 阶段 CLI help 漏设 `PYTHONPATH` 的记录亦继续保留。
