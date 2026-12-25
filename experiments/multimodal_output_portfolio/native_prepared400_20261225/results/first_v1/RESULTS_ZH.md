# Prepared400 首次资格与复现范围

冻结源 `c777c1633d113741199349c795f5165fac7de94b`、manifest `da5cf32e601e1fdeeac229607d5699ff1eb65cdf627ff67972167d3ca32e65c2` 的首次资格通过。新增 owner 将一次 prepare 得到的真实 400 坐标 QVI carry 留在不可 Clone 的对象中，只读暴露 root15 和身份；finish 验证完整绑定、路线、声明测试次数及采样数后消费同一 carry。初态快照仅在请求验证后、owner 消费后返回。既有 cap38 接口不变；新 cap39 成功账本为 `3 + 16 × 路线深度 + caller_declared_root_tests`。本报告汇总已完成的首次执行，没有重新训练或重新选择。

## 实际覆盖与结果

| 项目 | 首次实际结果 |
|---|---|
| 新 Rust 测试 | 6 个执行，6 个通过；350 个旧测试按 filter 跳过 |
| 新 example | build 退出 0 |
| 原生矩阵 | 2 套既有 trained 权重 × 4 个固定合成输入 × 7 条完整路线，共 56 例，全部退出 0 |
| NumPy 独立参考 | 56 次 forward，56 例通过 |
| 连续数值比较 | 53,368 个坐标；最大 scaled error `3.798476924587045e-15` |
| 冻结容差 | `1e-10`，未因结果调整 |
| 精确离散比较 | 每例 64 个 u8 像素、categorical token、路线、绑定与整数费用全部一致 |
| 路线覆盖 | 7 条路线各 8 例；其中 6 例正好收费 39 单位 |
| 执行次数 | 参考 spy 每例 1 次初始化、0/16/32 ticks、1 次最终 head、0 次旧 actor |
| token 数值边界 | 最小参考 CDF 间隔 `0.048089105317166425`，最大 CDF 差 `1.1102230246251565e-15` |

两套权重是此前已资格的 cold/warm joint seed17 step240。四个输入是协议预先指定的合成观测。本轮没有数据集行、标签或目标访问，没有 optimizer update，没有重跑旧 72 probe 或 1024 replay。新增 Rust 测试覆盖七路线与声明次数、完整状态和实际执行 spy，以及模型/输入身份错配、坏输入、坏路线、坏次数/采样数、signed zero 身份和调用者随后修改原输入的情况。逐例结果及所有连续字段的误差见 [NUMPY_QUALIFICATION.json](NUMPY_QUALIFICATION.json)，汇总与测试命令见 [SUMMARY.json](SUMMARY.json)。

原生探针返回 64 个 u8 像素。档案中的 PNG 由 Python 根据这些原生 u8 编码并回读验证；这不表示 Rust 已实现 PNG 编码。所有原生 stdout/stderr、请求、模型字节、参考 NPZ、PNG、token 和逐例比较均保留，没有只保存成功摘要。

原生二进制 SHA256 为 `aefd23a4f14494b543ea545895b27704e1047ee4d06f14eaf3c01b4fd6be5cdc`。56 个新原生请求的 runner 耗时 `0.6099019469693303` 秒；NumPy 科学段 `1.1406151569999565` 秒，外层 `1.450413984000079` 秒。NumPy 环境为 Python 3.12.16 / NumPy 2.3.5 / Pillow 13.0.0，四项线程限制均为 1。这些是资格执行时间，不是受控硬件性能比较；原始外层命令、退出状态与输入快照见 [NUMPY_EXECUTION.json](NUMPY_EXECUTION.json)。

## 被测源码与 fix/fmt 后源码分开记录

scoped fix 和 fmt 均退出 0，之后没有重测。交接的 8 个 Rust 文件中，只有下列 4 个改变：

- `examples/hcsn_qvi_prepared400_probe.rs`
- `src/hcsn_qvi_prepared400.rs`
- `src/hcsn_qvi_prepared400_tests.rs`
- `src/lib.rs`

另 4 个文件逐字不变，已在 [TESTED_TO_FINAL_REVIEW.json](TESTED_TO_FINAL_REVIEW.json) 中列为发布时应排除的重复文件。独立审读完整 448 行 diff 后，变化属于排版、等价 closure 花括号位置、同一 import 展开/排列和同一 public export 排序；没有数值表达式、校验顺序、费用、fixture 或断言语义变化。此审读结论不是 token-identical 声明，也不能代替 final 字节的运行资格。最终 8 文件的逐字身份与被测身份并列保留在 [FINAL_SOURCE_MANIFEST.json](FINAL_SOURCE_MANIFEST.json)。

所有 6 测试、56 原生和 56 参考结果都绑定 c777 的被测字节，不能归属 fix/fmt 后的 4 文件。冻结 `SOURCE_MANIFEST.json` 保持不变：如果后续 HEAD 发布 final 字节却仍运行旧 `source_identity()`，身份检查应拒绝这种混用。复放本片和 Python 参考时，应材料化 c777 或已保留的精确源码闭包；原生完整依赖还须对照 `TESTED_SOURCE_MANIFEST.json` 与此前 350 资格的完整基线原件。124,923 字节的本片/参考 `SOURCE_CLOSURE.zip` 并不是整个 Rust 仓库快照。未来用 final 字节执行需要新的明确源码身份和正常门禁，不能改旧 manifest 冒称 final 已测试。

## 原件与恢复

| 原件档案 | 大小（字节） | SHA256 |
|---|---:|---|
| `hepta_prepared400_prepare_first_20261225.zip` | 182496 | `0942da5ce84607c140419d3f9dfc6143942b501d0eb9a0d45c8d1084fb0d6643` |
| `prepared400_native_first.original.zip` | 434866 | `5d0e6b91d1845d656d0c592ef9f2ff8be3ccbda728f8d43bb650bdeb8879e3d0` |
| `hepta_prepared400_numpy_first_20261225.zip` | 1358499 | `991004dbbbe848d4c94ec8f3342207efc2dd6882a7f1045aa2be316f56afbe0f` |
| `prepared400_final_source.original.zip` | 24716 | `e075aba29c8ab96eabaa7a3a2e29694117abec8d8e4614e86793bb8e871bd4d8` |

四套原件均已保存 Library。准确 ID 与版本分别见 [PREPARE_LIBRARY_RECEIPT.json](PREPARE_LIBRARY_RECEIPT.json)、[NATIVE_LIBRARY_RECEIPTS.json](NATIVE_LIBRARY_RECEIPTS.json) 和 [NUMPY_LIBRARY_RECEIPT.json](NUMPY_LIBRARY_RECEIPT.json)。NumPy 完整档案同时保存 source closure、请求包、完整原生 ZIP 及全部 56 组参考原件。原始 `qualification.json` 为 162,058 字节，SHA256 `af7886d04308b3282c92385a35c52032d0f89b90c12b13f10fd69982bf6f6091`，本目录的公开副本逐字相同。

最后写公开 handoff 元数据时，本地 exec 在 CreateProcess 前因 transport 断连被拒绝，没有创建目标文件。科学结果及四套原档在此之前已经完成并入 Library。环境恢复后只补写本报告与元数据，没有重新执行模型、原生请求或测试；这一传输拒绝不是科学失败或重跑。

## 此片尚未证明的范围

本次资格支持同一 carry 接线、有限矩阵下的数值一致与声明费用账本。它不证明效用提升、自然四模态泛化、全参数或全浮点输入的等价。`caller_declared_root_tests` 仍由调用者给出；本 owner 没有执行或证明那些外部 predicate。下一片需要让有界树 owner 自己执行每个受限比较并计数，而不是接收调用者声明。

本轮没有实际调用 HIA。不能把 Rust 比较、外部 callback 或费用公式称为 HIA 已执行，也不能把 cap39 owner 当成完整动态 NDU 最优控制。所有旧科学源、策略选择和负结果保持不变。
