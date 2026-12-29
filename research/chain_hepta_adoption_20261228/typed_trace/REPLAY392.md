# P392 · 上游更新后的六个固定集成键

本轮沿用 P389 的上游两库源，重新生成非测试形态的 neuron 静态 Rust 库并编译四个原有集成二进制。没有挂入 P390 或其他研究扩展。仅计入以下具名正向用例。

| 原集成目标 | 登记数 | 复演用例 |
|---|---:|---|
| hcsn_pen_phase | 4 | `constant_drive_matches_independent_analytic_hit_and_reset_solution`、`evaluates_real_raw_traces_against_frozen_scalar_outputs` |
| hcsn_shadow_readout | 7 | `scores_48_real_frozen_rows_against_cold_pytorch` |
| hcsn_qvi_golden | 4 | `exact_full_law_golden_parity`、`reset_uses_new_frame_and_age_is_full_fifo` |
| hcsn_qvi_trained_predictions | 1 | `frozen_actual_training_predictions_are_measured_after_native_export` |

本次选择与 P374 恢复后的范围完全相同。旧投影贡献 9 项，受限补件目录提供 14 项，另有 1 份恢复的 Pen 入口源码。合计 4 个测试源码和 20 件不同的内嵌文件，22 次编译引用。逐一核对原 Git 标识、四个测试二进制的源输入清单和上游登记。P374 第一次取材不全的记录仍参与离线复核。训练后的固定模型只执行已有开发向量前向对照，不重训、不选模、不增加独立样本。

## 复核

在已有扁平目录执行。需要 P370 与 P374 的旧运行回执和标准库复核程序，包括 `integration.json`、`restored.json`、`verify_more.py` 与 `qvi.json`，以及 P389 的标准程序、计划及 `native389.json`。无需原始样本、Rust 工具链或主机。

```sh
python3 -ISBO replay392.py --verify native392.json | cmp - native392_output.json
```

驱动逐目标比对全部以固定格式打印的聚合量。只有两个已训练 QVI 版本的 `seconds` 作为计时单独剔除，保留实际耗时。数字方向、误差及命中数仍按原先的标准独立核验。单个测试键在旧版和当前版出现两次，只能各归于对应源码版本。

原生重放需要授权主机的 P389 私有输入与原有 P374 的 `supplement/`、`hcsn_pen_phase.rs`、`fixture_ids.json`、`resupply.py`，由 `extend.py` 创建独立、单 CPU、禁网的临时工作区。调用 `python3 -ISBO replay392.py "$P196" "$P321/target321" >native392_repeat.json`。重跑的时间和回执摘要可以不同。只凭这些正常功能记录不能判断完整工作区 CI、真实宿主、在线学习或跨主机部署是否通过。
