# 四例实际模型概率边界：预声明

本文件描述一次尚未执行的、固定输出头的实际模型实验。协议为 `pft-probability-real-model-20261220-v1`，机器可读定义在 `PROTOCOL.json`，数据选择在 `INPUT_SELECTION.json`。数学与参考实现已经通过合成数值审阅；这不替代下面的实际安装与完整 forward 验收。

## 固定输入和目标

只读取相邻 `../output_margin/INPUTS.npz`，不新增数据、不重新 tokenise。固定选择为：

| 原始 ID | 本次别名 | 含 EOS 的目标长度 | 来源 |
|---|---|---:|---|
| `case_00` | `exposed_legacy` | 2 | 已暴露的历史边界，目标 `[285, 0]` |
| `case_01` | `alice_offset1024_length9` | 9 | Alice token offset 1024，8 个自然延续 token 后接 EOS |
| `case_02` | `alice_offset1024_length17` | 17 | 同一 offset，16 个自然延续 token 后接 EOS |
| `case_03` | `alice_offset1024_length33` | 33 | 同一 offset，32 个自然延续 token 后接 EOS |

四例 prompt 长度均为 128，EOS ID 为 0。它们是固定暴露/公开文本构造，较长案例共享同一个 prompt 和延续前缀，不能称为四个独立泛化样本。归档中另外六个 offset 4096/8192 案例不参加此次概率实验。保护为同一 16 行历史面板，保留观察为同一 64 行 Alice 面板；保留观察不用于构造、调参或选择。

每例目标路径概率预先定为 0.95。若含 EOS 共 T 步，每步指定 `exp(log(0.95)/T)`；其余 token 保持相对于该真实前缀 parent 分布的相对 odds。可写参数是所有目标 token 的去重输出头行，度量为单位阵。

## 两个固定方法

第一个方法在同一硬保持空间求给定 log-odds 边界的零正则最小能量解。先检查原 H/P 残差；不通过预声明门时，两方法均记录拒绝且不安装，不能把不精确最小二乘结果称为精确边界。

第二个方法将参数能量预算固定为第一个数值解能量的 25%，求最小平方 log-odds 残差；共享同一个分解，按固定容差搜索乘子。它不是 KL/CE 的精确最优解。不得根据真实模型观察改变预算、尺度或候选。按固定案例序号交替安装方法顺序。

预算约束首先针对 F64 proposal。F32 安装舍入产生的实际参数增量能量另行计算，同时报告是否严格不超过同一个预算；若它略超预算，保留这个事实，不通过事后缩放掩盖。零正则解的能量和 F32 安装后的能量也分别报告。

## 实际执行和验收

模型为本地固定 checkpoint 的 Pythia-14m，CPU float32、eager attention、关闭 cache，backbone 完全冻结。每个 parent 和 installed teacher 路径都对**所有真实目标前缀**分别调用实际 backbone 与输出头，再对完整词表作 log-softmax；包含最终 EOS。即使 greedy 在第一步失败，完整 teacher 路径仍被评估。

Greedy 另从原 prompt 开始，只追加实际 argmax，在首次错误或 EOS 停止。完整词表 KL 使用构造的 q 和安装后的完整真实 logits 直接计算。安装后补集 logits 的数值漂移被纳入完整误差，不能用“补集精确不变”的理想分组诊断代替。

保护及保留面板同样走实际 forward。概率门是单步 log 概率误差不超过 `1e-5`、路径 log 概率误差不超过 `1e-4`、最大目标到实际完整词表 KL 不超过 `1e-8`，并披露浮点 KL 容差。另报告实际路径概率严格 `>=0.95` 的布尔值；“在数值容差内匹配”不被改写为严格下界。

保护门沿用既有设置：top1 不变、最大 logit 漂移不超过 `1e-5`、最大标签 NLL 变化不超过 `2e-5`。64 行保留面板没有事后接受阈值。每个方法的 `finally` 和外层 `finally` 均恢复整个父输出头，并以所有参数和 named buffers 的字节摘要核对恢复。任何完整性失败都使整个运行的 `complete` 为 false；`complete` 只表示协议完整执行，不表示每个方法成功。

## 入口和冻结

本 runner 复用相邻 margin runner 的公开 `digest` 与独占写入 `write_json`。其 `observation`、`panel`、`compare` 实际定义在 `main` 闭包中，无法直接导入；本 runner 使用明确等价的局部封装，并增加完整 teacher 概率评估。没有修改 margin helper。

`SOURCE_FREEZE.json` 在最终源码审阅和本地有限检查后生成，覆盖本目录源码/协议/审阅记录、继承的输入和 helper，以及本地 checkpoint 文件。所有摘要在 torch 导入和模型加载前验证。`--check-only` 只核对文件、模型字节及选定数组，不导入 torch、不加载模型：

```sh
/workspace/scratch/4864fb75520e/.venv-pft/bin/python run_model_experiment.py \
  --model /workspace/scratch/4864fb75520e/model_cache/pythia-14m \
  --check-only
```

冻结源码发布后，由主任务执行一次实际实验，输出目录必须不存在：

```sh
/workspace/scratch/4864fb75520e/.venv-pft/bin/python run_model_experiment.py \
  --model /workspace/scratch/4864fb75520e/model_cache/pythia-14m \
  --output model_results_v1
```

检查器的 finite receipt 不是上述 `model_results_v1/RESULTS.json`。候选 NPZ 保存 proposal、实际安装行、原父行、H/P、词表索引和边界；实际全词表观察的摘要与逐行概率/KL/漂移保存在 JSON。输出限额 32 MiB，过程预算 1200 秒；模型获取、加载、特征、求解、实际评估和恢复成本不能相互冒充。

## 可回答的问题

这次实验检验四个具体已知输入输出在冻结 readout 上能否达到预声明概率边界，并同时保留有限面板；另观察四分之一能量预算的概率损失。它不识别模型原权重，不证明一般非线性随机 FBSDE 逆解，不测量全模型训练、端到端 BP 加速、物理去中心化互操作或 HIA 原生执行。
