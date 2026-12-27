# 真实观测驱动的三档 HCSN 权重编辑执行器

本文保留首次设计与对应资格的技术说明；后续三档训练、完整 latent、冻结测试及新增角色的当前状态见 [HCSN_Stem_Architecture_Audit_20261227_ZH.md](HCSN_Stem_Architecture_Audit_20261227_ZH.md)。复现命令以 [源码 README](../../tools/hcsn/rsi_stem_20261227/README.md) 为准。

`campaign_data.py` 和 `train_stem_campaign.py` 将完整模型实例、训练数据、权重编辑、对照评价和 checkpoint 接起来。它们不修改已冻结的 HCSN 核心和编辑算法，也不调用任何实盘下单或制品发布接口。

## 数据与目标

输入为已有研究导出的 `[N,24,8]` 事件窗口，保留 bid/ask/mid 相对首值、spread、间隔和年龄，以及仅在最后一个时点出现的 selected side/action-known。前 23 个时点不能看到未来动作；next-observation 目标必须逐项等于真实的下一观测，最后一个时点没有该监督。

每个模型有三个明确数值头：

| 头 | 宽度 | 来源 | 训练权重 |
|---|---:|---|---:|
| drive | 4 | 当前实际观测重建 | 0.15 |
| prediction | 4 | 下一次实际观测 | 1 |
| value | 1 | 已观测 selected-behavior 终值 USD；只在真实 mask 为真处使用 | 1 |

没有构造 action/RL、uncertainty、hazard 或其余角色的虚假标签。当前 Value 来源是历史 IB PAPER 行为终值，不能称为实盘收益、反事实动作价值或 policy-gradient 目标。drive/prediction 是四坐标的领域表示，不等于通用语义表示。

各列 mean/std 仅在 train split 拟合；最后两列指标保持原来的 ±1/0/1。输入标准化后限制到 [-8,8]，报告每个 split 的裁剪数量；目标用同一 train 标准化且不截断。Value 仅使用训练集中有 mask 的终值拟合均值方差。报告同时给出标准化和实际单位的 MSE、MAE、bias，避免把尺度变化当成质量提高。超出 Q24 导出范围的预测另行计数。

v3 数据有 6665 个窗口、74,072 个唯一 quote 时间戳；389 个 quote history 在终值监督与 observation-only 中重复。窗口、呈现次数和独立事件不是同一指标。报告记录实际 unique training records、终值记录数、呈现次数和 source-kind 分布。数据 manifest 保留重复比例及跨切分 timestamp 零交集证据。

## 完整模型参数数

输入 8 维、输出 4+4+1 维，四个 dense 矩阵加偏置均在各层参与前向。当前配置的实际模块参数计数为：

| 档位 | 层数 | 宽度 | 参数 |
|---|---:|---:|---:|
| 0.1B | 24 | 1024 | 100,780,041 |
| 0.5B | 30 | 2048 | 503,599,113 |
| 1B | 38 | 2560 | 996,582,409 |

`CORE_PRESETS` 的 tuple 顺序是 `(layers,width)`。执行器物化整个模型后再次断言参数数在目标 ±5% 内。`--tiny-width/--tiny-layers` 只用于执行器资格，报告将 `target_scale` 设为 false，绝不能混同目标模型训练。

## 实际启动与恢复

在已验证的 Pocket4 Torch 环境中，可用如下参数启动一档 16 步执行资格；仅改变 `--scale` 与独立输出目录即可运行另两档：

```bash
python train_stem_campaign.py \
  --scale 0.1B \
  --dataset /home/alex/hcsn_stem49878/data/stem_observed_combined_v3.npz \
  --output /home/alex/hcsn_stem49878/runs/stem_100m \
  --steps 16 --batch-size 2 --eval-batch-size 4 \
  --column-block 256 --blocks-per-step 2 \
  --dtype bfloat16 --device cuda --seed 49878 --eval-every 16 \
  --guard --guard-episodes 4 --terminal-fraction .5
```

`--steps` 表示累计 attempted steps，包含恢复前的步数。保持全部模型、数据、seed、编辑器、guard、采样参数不变，添加 `--resume <同一输出目录>/last.pt` 并增加 `--steps` 即可扩展。采样由 seed、step 和 pool epoch 决定，恢复不依赖不透明的随机状态。可选 terminal balancing 只用 mask 区分两个训练池，不读取标签数值进行选择。

`--arm all` 编辑 input/body/heads；`--arm head` 只编辑 heads；`--arm body` 只编辑 body，冻结 input 和 heads。三个 arm 都使用完整模型前向，适合检查主体编辑是否带来超出只编辑小头的收益。

启用 `--guard` 时，固定训练 replay 的逐头损失上限参与候选接受。reference 始终是同一个初始权重张量 hash，不在每步重估。checkpoint 保存 replay tensors、mask、合同、固定损失和可选教师输出，恢复用 `ReplayAcceptanceGuard.from_state_dict`；不会把恢复时模型偷换成新参考。guard 不是开发集或测试集。

## checkpoint 与证据

- `last.pt` 原子写入，包含 CPU tensors、模型/编辑器配置、trainer state、完整 guard state、source hashes、dataset hash、仅训练拟合的归一化、采样呈现统计和评价历史。
- `--save-best` 可保存按开发集综合损失选择的 `best.pt`。这使用的是开发集，不声称它是独立最终评价。
- `edits.jsonl` 记录每一步、实际 batch row indices、接受/回退、每头损失、实际列/偏置写入和耗时；每次恢复有独立 invocation marker。checkpoint 之外的未提交日志不会被解释成当前模型已保留的更新。
- `report.json` 包括设备、实际参数、accepted/rejected、峰值显存、baseline、全部净变化统计和 checkpoint SHA。

CPU 中保留同 seed、同 dtype 初始化的精确副本；最终逐个 tensor 与初值比较，记录真正净改变的参数元素、body/input/head/bias 分组以及初末 hash。被访问的列、至少有一个元素改变的列、累计重复写次数、最终净改变的参数元素分别报告。恢复必须重新得到同一初始化 hash，并且严格匹配原有 data、normalization、source 和训练合同；换 dataset 或从 no-guard 改 guard 不能静默继续原实验。

开发集在更新前和指定间隔评价。baseline 包括训练均值、下一观测 persistence，以及初始不编辑模型。当前重建还与直接复制当前观测对比。没有击败这些基线时，报告会明确返回 false，不会把训练 batch 改善当成任务优势。

只有传入 `--test`，才在该次训练循环停止后完整评价 retrospective test，且补充同一初始不编辑模型的 test baseline。最终 test 不做截断。历史语料与已曝光终值仍然不是 prospective/fresh blind test。

## 已通过的执行器资格

`qualify_campaign_runner.py` 用真实 54 条历史数据、明确标记的 2473 参数小模型验证：

- 先 4 步后恢复到 8 步，与直接 8 步的**每个参数 tensor 逐位完全相等**。
- trainer state、采样呈现计数、固定 guard reference 与 anchor manifest 完全相等。
- head-only 只改变 153 个 head 参数，input/body 均零变化。
- body-only 改变 1152 个 body 参数，input/head 均零变化。
- test 只出现在明确传入 `--test` 的停止训练之后。
- 三档 target architecture 的 meta 模块实际计数与上表一致。

该资格证明执行器、恢复和消融隔离的正确性。目标 GPU 模型的实际训练结果应取各自 run 的 checkpoint 和 report，不能引用这个小模型作为三档训练证据。
