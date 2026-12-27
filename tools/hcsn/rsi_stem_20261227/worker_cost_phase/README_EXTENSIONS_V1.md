# 冻结四源后的执行扩展

原 `README.md` 与初始交付清单保留历史内容。本文件补充真实执行中增加的候选资格门和大尺度控制，不修改既有模型、原四源、归一化、候选网格或 100M 结果。

## 大尺度 matched step0 控制

`SCALE_CONTROLS_EXTENSION_V1.json` 在 500M/1B 开发结果出现前声明两组 matched control。各自以同尺度 selected64 父 checkpoint 中保存的原始 seed/config 重建 step0 主体，逐 tensor 对照原始初值哈希；输入层继续使用固定种子 4987801。

所有 transfer 和 initial 控制共用同一 plan、时间 fold、train-only 归一化及候选网格。initial 不加载 transfer 的已拟合头；每个 arm 拥有独立 cache、selection、patch 和材料化模型。它们用于区分主体编辑与固定随机表示的效果，不把参数规模或结果差异自动归因于预训练。

## TRAIN-only 候选可执行性门

500M transfer 首轮拟合在内部 fold3 的 cost `alpha=1e-6` 候选触发原 decoder 的 int64-ms 范围拒绝；当时没有 500M selection 或开发指标。`CANDIDATE_GATE_EXTENSION_V1.json` 固定了新增 `fit_admissible.py` 和 `run_segment_admissible.py` 的 SHA。

该扩展只处理原 decoder 的 `duration exceeds declared int64-ms scope` 与 `nonfinite head output` 两种错误。所有候选仍在每个训练 validation fold 尝试；任何一折非法就整项排除，不用残缺折分数排名，不删除对应另一头候选，不改变合法范围，不根据开发表现重新选择。最终全训练拟合/开发解码若再失败仍拒绝。其他异常原样传播。

`selection.fitting_extension` 和 report 同时绑定执行 helper 的 SHA、逐候选失败及策略；artifact 的 `lineage.selection_sha256` 和 `patch_sha256` 继续绑定实际选定权重。附加 execution_lineage receipt 将 artifact、selection、report、helper、协议和独立审查连接起来。原 artifact.phase_sources 保留四个基础数值模块，不能将其描述为此次实际执行的全部源码。

## 当前可复现命令

先按原 README 完成 prepare 和 metadata baseline。对 500M/1B 使用新 collector/controller；每次只用同一组参数续采集，已完整块按 SHA 校验后复用。

```bash
python run_segment_admissible.py \
  --output /path/worker_run --arm 0p5b_transfer \
  --parent /path/0p5b/best.pt --parent-sha256 PARENT_SHA256 \
  --model-source /path/frozen_campaign_sources --scale 0.5B \
  --device cuda --cpu-threads 2 --time-budget 150
```

重复同一命令至 `collection_complete`。controller 释放 GPU 后，仅在整个 cache 完成时调用 CPU fitter。`1b_transfer` 使用自己的父 SHA 与 `--scale 1B`；两个初始体分别使用 `--arm 0p5b_initial` / `1b_initial` 并附加 `--initial-body`，父文件仍是各自同尺度 selected64。

如果已有完整 cache 而尚无 selection，可独立调用：

```bash
python fit_admissible.py --output /path/worker_run \
  --arm 0p5b_transfer --cpu-threads 2
python phase.py materialize --output /path/worker_run \
  --arm 0p5b_transfer --device cuda --cpu-threads 2
```

selection 和 artifact 均拒绝覆盖。材料化仍由冻结 `phase.py` 执行，使用原完整开发数值资格门；没有自动 test。复现必须使用记录的 Python、Torch、设备、dtype、scan、batch 和冷状态 profile，换 profile 不自动继承数值资格。

## 前瞻评分隔离

独立 `worker_prospective_eval` 使用更早冻结的 100M transfer 和 metadata head，不适用大尺度新模型。它仅评分；结果不用于这六臂的 fit、候选、阈值、模型或 cohort 选择。原 evaluator 源、协议、数据三哈希及实际执行回执单独存档。其终端输出只包含报告路径/SHA，不输出未来性能数值。
