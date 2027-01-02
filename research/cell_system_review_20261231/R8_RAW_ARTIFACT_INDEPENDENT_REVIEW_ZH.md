# R8 原始归档：独立字节、结构与保存代数核验

## 结论与对象

**完整原始归档核验通过，没有发现会改变已发表 R8 结论的字节、日志或保存代数不一致。** 本轮核验关闭的是此前只读摘要、尚未打开完整 ZIP 与日志的材料缺口；没有重新运行 stationary solver，也不构成独立 ODE 或理想 HX 函数的全域证明。

固定审计截止为 `93e72da7fca659448a74cb963feb500c9e3229e5`，原产物提交为 `197852604896e6f8cda258b6ba81b0c17035573b`。实际读取的是 `tools/hcsn/stationary_rate_edit_20261230_r8/run_v1/STATIONARY_RATE_R8_V1.zip`：

- 长度：6,534,664 字节。
- SHA256：`f57ae51bcf4e887640937ca42a256f5db497deefcbf37b8d1c2bb4cc9d8085c3`。
- Git blob：`b1fc3c218f51e246e7c43032dec06b358df53cc9`。

最初读取在网络传输中失败，留下的前缀单独保留。后续在原任务已确认终态后，以同一不可变 URL 读取剩余范围；HTTP 206 的 Content-Range 为 `3385961-6534663/6534664`。拼接前重新核对原前缀，拼接后核完整长度、SHA256 和 Git blob。未将 GitHub 文本工具转换后的内容作为二进制原件。

完整机器结果见 [R8_RAW_READONLY_RECHECK.json](r8_raw_readonly/R8_RAW_READONLY_RECHECK.json)，独立核验器见 [check_saved_r8.py](r8_raw_readonly/check_saved_r8.py)。机器结果的 `sources` 保留 12 份实际来源的固定提交、路径、长度、SHA256 与 Git blob；[fetch_r8_source_readback.py](r8_raw_readonly/fetch_r8_source_readback.py) 可按这些身份重新读取公开源码，逐字节核验后生成原核验器所需的 readback 输入，无须在审计目录再复制一套源码。

## 覆盖的原始材料

| 材料 | 实际核验 |
|---|---|
| ZIP / manifest | 31 个唯一 ZIP 成员；其中 30 项受 RAW_ARTIFACT_MANIFEST 覆盖，另 1 项为 manifest 自身。所有成员 CRC32、字节长度、SHA256 与精确成员集合通过，无漏项或多项。成员解压后共 12,235,802 字节。 |
| 冻结来源 | 12 份 SOURCE_SNAPSHOT 与 manifest、结果 before/after map、GitHub 实际源码字节一致，并独立重算各自 Git blob。科学材料、包装器和打包材料按其实际固定来源区分，未把全部文件误归到单一 science commit。 |
| INPUT_FIELD | 实际读取 6,858,811 字节，SHA256 为 `46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6`；157 个保存 patch 的节点衔接、覆盖、端点多项式和保存 maximum_error 对应一致。未再生成 FIELD 或评估 HX 原函数。 |
| 完整日志 | 读取 5,148,970 字节 gzip，完整解压 24,352,200 字节 JSONL；1253 个 sequence 连续，无截尾或遗漏事件。 |
| 实际字段 | 打开原 8 字节 F64 和 4 字节 F32 文件，核原 bytes_hex、SHA256、little-endian 解码的精确有理数及其实际日志输入关系。 |
| 执行与资源记录 | 核 source/resource handshake、同一 parent/worker 身份链、单次 science gate、退出码、计数与限制、时间顺序、摘要/stdout 投影和 worker 回收记录。属于已保存记录的一致性核验，未重新采样原运行的 OS 状态。 |

12 份实际来源 readback 中，8 份在 science commit `9927af0c2d28224a120741e2a7822b918aac02b0` 核对，2 份包装器材料在 `88fe80157f20927fdcfb7dced48869d983e82dea` 核对，2 份打包材料在固定审计截止核对；每份最终均与归档冻结哈希相等。较早 source commit 不包含较晚的包装/打包文件，不能用 404 把它们当作原实验缺失。

## 完整日志的精确关系

日志由 221 个 prepared_cell、2 个 field_prepared、7 次 solve_started、1006 个 step_completed、7 次 solve_completed 与 10 次 query 组成。实际步数为常数基线 64 步，加 6 次金融场计算各 157 步；其中 5 次用于原 root query，另 1 次核验实际写入的 F32 输入。

核验器只消费保存的数值，使用独立的多项式乘积、幂次点积和 Fraction 运算检查：

- 221 个 prepared cell 与原 FIELD 的几何、端点居中及保存多项式换基关系。
- 全部 1006 步的初始尾值、上一格到下一格的状态与误差衔接。
- 每步 R/Z 各 33 个系数，以及各 53 项完整 residual；共核对 106,636 个保存残差系数的恒等式。
- 64,384 个保存量化系数的最近网格条件及 ties-to-even 边界，全部向上舍入误差半径的网格/方向关系。
- residual 的 L1 和、误差传播、10 条查询的积分/状态值、包围区间、倒数 rate 与 binary64 返回舍入记录。
- 全部 query 与常数基线、5 条 root iteration、实际 F32 query 的精确映射。

这些检查没有把新的解作为对照，没有调用原 rate_core、prepare、solve 或 qualify。它们证明已保存的有限系数和记录满足所写代数关系，仍依赖原理论对这些残差包络、FIELD 误差及固定负漂移族的解释。

从完整事件重建的计数为：

| 项目 | 实际值 |
|---|---:|
| solves / queries | 7 / 10 |
| steps | 1006 |
| field_transform_terms | 51,051 |
| coefficient_rounds | 64,384 |
| recurrence_products | 929,544 |
| residual_products | 1,394,316 |

这些值与 RESULTS、每步计数和冻结预算一致。另 12 条非法输入记录均声明在计数变化前被拒绝，日志及 before/after count 对应；本轮没有再次调用那些非法输入。

## 二进制字段与原执行状态

| 原字段 | 实际字节 hex | 精确写入值 |
|---|---|---|
| TAIL_DRIFT_F64.bin | `e448a9c29ea2dbbf` | `-1944656781398585/4503599627370496` |
| TAIL_DRIFT_F32.bin | `f614ddbe` | `-7244411/16777216` |

F64 是最后一条已资格化 root query 的同一精确输入，没有为写文件重复求解；F32 是实际四字节解码后另作的原记录查询。归档保存的终态为 accepted=true、八项 checks=true，provider 为 **HeptaRuntime ROG CPU**。原 scientific 时间为 10.261038691009162 秒，worker 观察时间 10.279567875986686 秒，归档前 wrapper 时间 10.496776512998622 秒；它们的顺序和原 180/240 秒上限一致。

资源记录保留 parent 256 MiB、worker 768 MiB 的地址空间上限，两者使用同一逻辑 CPU；原 worker exit 0 且已回收。归档明确 `allocation_release_claimed=false`，因此不能据此声称 provider allocation 已释放。原长期 UNKNOWN 请求的外部状态也不是本 ZIP 能证明的事项，未因新结果而自动改判。

独立只读核验自身在 Mac 使用标准库完成，exit 0，耗时约 12.51 秒。这个时间是材料核验成本，不是新增 R8 科学执行或性能复测。

## 保留的解释边界

本次不将“保存代数一致”扩大为独立证明理想 HX 全域误差、ODE 模型真实性、耦合异步系统的普遍收缩，或学习/RSI 的收益。R8 的原成功仍限于冻结 FIELD、固定参数族与原 qualification；它不自动获得 HIA/native 验证或持久 Cell/Agentd 消费资格。

旧 source-only / scientific_runs=0 文档仍是各自冻结时点的历史记录。此次应追加真实原产物与本独立核验结果，不应改写那些历史文件以制造已经执行过的印象。

## 重建只读复核输入

在包含原 R8 归档的仓库根目录，选择尚不存在的输出文件和目录，执行：

```bash
python research/cell_system_review_20261231/r8_raw_readonly/fetch_r8_source_readback.py --identities research/cell_system_review_20261231/r8_raw_readonly/R8_RAW_READONLY_RECHECK.json --output /tmp/hepta-r8-source-readback.json
python research/cell_system_review_20261231/r8_raw_readonly/check_saved_r8.py --archive tools/hcsn/stationary_rate_edit_20261230_r8/run_v1/STATIONARY_RATE_R8_V1.zip --source-readback /tmp/hepta-r8-source-readback.json --output /tmp/hepta-r8-readonly-recheck
```

第一条命令读取 12 个不可变 Git 源文件并核对原身份，第二条仅检查归档与保存代数。它们不导入或运行原模型、求解器、资格程序，也不会覆盖已存在的复核产物。
