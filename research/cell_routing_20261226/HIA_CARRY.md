# 两阶段预算的真实 HIA 调用与余额传递

[预先固定的 20 个计划](HIA_CARRY_PLAN.md)全部对上。先执行首笔，再把返回值用于四种互斥选择。原生函数本身无状态。两个二进制版本各自跑过 20 次首笔和 80 次后续调用。每个版本的完整实参、返回值相同，因而只存一份公共记录。只有 6 个首笔会改变余额，15 个计划的四种后续支出并非完全相同。不能把 80 个后续测试解释为 80 笔真实订单。

## 证据边界

* 固定主线 9198f5a 的[原始 HIA](../../experiments/multimodal_output_portfolio/hia_budget_guard_20261229/budget_guard.hia)、[策略案例](../../experiments/multimodal_output_portfolio/ndu_budget_rounding_20261229/results_rog_v1/results)和[服务构建标识](../../experiments/multimodal_output_portfolio/hia_budget_guard_20261229/NATIVE_BUILD_V2.json)。授权运行端从原服务的构建回执与留存物读取字节。核对回执、输入 core、u32 签名和 ELF 导出后才加载。无需生成新候选或更改采纳状态。
* f33d8da 的 boot/native-compiler 对原输入返回 2，没有生成对象。改变模块名、函数名以及同时改名的探测也未生成对象。最终直接使用该版本的 hepta.hia_program_native 和系统链接器，两次从相同原文独立重建，均生成 f16d5116…。留存版为 e907d3d6…，两版共享库字节不同，目标文件摘要均为 1cdde17d…，完整身份见 [carry_results.json](carry_results.json)。未把留存版本之前的精化回执移转给本机产物。
* 宿主在传入原生接口前检查精确整数、维度、非负、u32 上界及总支出，拒绝 bool 和超支。对合法请求，非负支出使每个前缀和都不超过预算，无加法溢出。首笔返回 R 后，强制 R + 首笔支出 = B，后期只收 R 及四项支出，同样强制余额守恒。因此每个分支的累计支出不超过 B。这里的冻结对象只能表示一次分支计算，单独调用 late 并不提供互斥提交或重启恢复。
* 对每个二进制，穷举五元 0…7 输入，792 组合法值的返回全部正确，31,976 组超支在宿主拒绝。另有 6 个合法边界和 35 个拒绝测试。未把拒绝计作 native trap，也未用该穷举推断全部 u32 机器码行为。
* 去掉预制期望值、将 80 个后期预算置空，传给路由的输入保持不变。原生首笔从 7 增至 12，初始预算 24 不变，四个分支各少 5。首笔错误返回 16 被截住，后续调用为零。两个合法桩余额 6 和 13 只验证参数转发。

## 复核与重跑

从本目录执行。只复核记录时需要 Python 3.10+ 标准库，不需要 native 服务。两种解释器模式的 [carry_verified.json](carry_verified.json) 字节一致。检查器按顺序逐项扣除重建 100 个事件，另核对脚本摘要与干预值。它不能独立证明已执行过 ELF。

```bash
src=../../experiments/multimodal_output_portfolio/hia_budget_guard_20261229
plans=../../experiments/multimodal_output_portfolio/ndu_budget_rounding_20261229/results_rog_v1/results
python3 -ISB carry_check.py "$plans/HIA_WORKLOAD.json" "$plans/HIA_CASE_MAP.json" "$src/budget_guard.hia" | cmp - carry_verified.json
```

重跑需要 Linux x86-64、系统链接器和干净的工具源码 f33d8da316de8fdf27b504371f1a5310997ff548。以已有服务的 CONTEXT_REQUEST_V2 目录摘要、NATIVE_BUILD_V2 的 build_receipt 与 native_artifact 读取回执原字节和严格 Base64 内容，分别由 RECEIPT 和 ENCODED 指向本机文件。产物及回执不随本提交分发。新链接器可能改变文件字节，重跑保留独立结果。最初的旧数值环境在额外导入 NumPy 时缺少扩展，记录复核用系统 Python 隔离模式重新通过。

```bash
out=$(mktemp -d)
python3 -B carry_trial.py "$TOOL_REPO" "$src/budget_guard.hia" "$plans/HIA_WORKLOAD.json" "$plans/HIA_CASE_MAP.json" "$RECEIPT" "$ENCODED" "$out/carry_results.json"
```

本结果只验证隔离主机的预算数据流。没有外部使用、订单、资金操作、生产模型采纳、收益判断或浮点训练。
