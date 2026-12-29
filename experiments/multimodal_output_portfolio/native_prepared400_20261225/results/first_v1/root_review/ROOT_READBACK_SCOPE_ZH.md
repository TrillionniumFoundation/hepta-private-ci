# Prepared400 原件独立复核

根审计读取四套首轮 ZIP 的每个 manifest 成员、十个公开结果副本和四个最终 Rust 文件。随后只读取已保存的 56 组原生 JSON、NumPy 数组、请求和 PNG，重新计算 53,368 个连续坐标误差，核对全部像素、token、路线、费用和执行次数。最大 scaled error 仍为 `3.798476924587045e-15`，七条路线各八例，六例工作量等于 39。

独立读回没有导入模型、调用 forward、运行 Rust、训练或重新执行资格。原始模型行为仍以 c777c163 首次执行原件为证据；本片进一步检查原件内部一致性，不能扩大原实验覆盖。

独立读取器第一次使用 `max(1, abs(reference))` 作归一化分母，而冻结比较器的定义为 `max(1, abs(reference), abs(actual))`。在 cold/case01/route00 的 logits 上，绝对误差完全一致，scaled error 的尾位分别为 `4.566562037314798e-16` 与 `4.566562037314796e-16`，故严格相等断言停止。读回冻结比较器后，仅修正独立读取器的这一分母，再完成上述检查；原资格、模型、数组和阈值均未改变。第一次读取器及定义纠正记录一并保存，避免把读取器错误写成模型资格失败或掩盖该步骤。

完整 448 行 tested→final 差异也已经根审读。四个最终文件只改变排版、等价闭包花括号位置、import 展开和 public export 顺序。原始 manifest 保持冻结，final 未重测。

`verify_retained_prepared400.py` 是本次工作目录布局的读取器。它读取同目录下的 Library 原件、`PUBLIC_RESULTS_HANDOFF.json`、`source/`、`native_gate_v1/` 和 `publication_results/`；这些路径在原交接中有明确位置。仓库的本目录保存执行过的读取器与输出，完整模型和原始数组按上层 Library receipt 取用。它不是新增模型资格入口。
