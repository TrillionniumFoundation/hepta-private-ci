# Anchored readout 修复：云端结果独立核验

日期：2026-12-08。来源：`cloud_results/anchored_validation/anchored_validation/`。本核验读取封存源码、训练日志、全部 checkpoint provenance，并在本地重新执行选中/最终 checkpoint 的 FP64 前向与四臂第一步。没有重跑训练，没有读取官方 test。

## 结果

**该单 seed、五 epoch 实验确实修复了先前复现的首步优化失稳，并使同一函数类开始有效学习。** live/frozen 原坐标的第一步 CE 分别升至约 40 / 1838；使用固定 anchor 并反传其分支后，两者首步 CE 都下降。到第 5 个 epoch，anchored 的 validation accuracy 为 60.47% / 60.13%，原坐标 final 为 9.57% / 10.43%。这仅是预注册的 validation-only mechanism pilot，不能推广成多 seed 泛化、官方 test 分数、FP32 可部署性或相对 Transformer/SNN 的优势。

### 同初始函数与同训练预算

| 项目 | live | frozen |
|---|---:|---:|
| 原/anchor 初始 validation logits 最大差（云端） | 2.78e-16 | 3.33e-16 |
| 可训练参数 | 206 | 198 |
| 每臂更新次数 | 120 | 120 |
| 原坐标 clipped updates | 120/120 | 120/120 |
| anchored clipped updates | 0/120 | 0/120 |

四臂共用 seed 85101、fit 5999 / validation 1495、同一 minibatch 顺序、Adam LR .01、相同 beta/epsilon 与全局 clip 5。初始化 hidden/readout 相同，anchor offset 按精确坐标关系补偿。尺度来自 fit-only 初始特征；anchor 是固定零 xy/dxy 加固定位置时钟，独立于样本和标签。其反向分支被实际计算，额外费用包含在训练计时内。

### 第一步的因果诊断

| 配置 | 初始 minibatch CE | 第一步后 CE | 梯度范数 |
|---|---:|---:|---:|
| live 原坐标 | 2.289655 | 39.991331 | 62.0488 |
| live anchored | 2.289655 | 2.250121 | 0.580322 |
| frozen 原坐标 | 2.330091 | 1837.966738 | 3382.1170 |
| frozen anchored | 2.330091 | 2.275216 | 0.812897 |

这些数字由本地首步重演核实，最大 CE 差 `6.39e-9`。本次更新只用于核验已记录的第一步，不是新增训练或重新选择结果。相比此前“几乎全部是样本共同 feature mean 漂移”的诊断，anchor 把该共同模式从 hidden/readout 坐标中显式扣除；同初始函数下首步不再恶化、clip 消失和后续 CE 持续下降，支持它是有效的坐标修复。

### 必须区分 selected 与 final

协议按 **最低 validation CE** 从 epochs 0–5 选择，第一项平局优先。

| 配置 | selected epoch | selected val CE | selected val accuracy | epoch 5 val accuracy |
|---|---:|---:|---:|---:|
| live 原坐标 | 0 | 2.289561 | 6.7559% | 9.5652% |
| live anchored | 5 | 1.168520 | 60.4682% | 60.4682% |
| frozen 原坐标 | 0 | 2.313267 | 9.9666% | 10.4348% |
| frozen anchored | 5 | 1.328393 | 60.1338% | 60.1338% |

frozen anchored 在 epoch 4 的 accuracy 为 61.6722%，但 CE 高于 epoch 5，因此不能用 epoch 4 的 accuracy 冒充按协议选中模型的结果。两条原坐标曲线均选回 epoch 0，不能将其 final accuracy 标成 selected accuracy。

## 独立核验范围与证据

`verify_anchor_cloud.py` 和 `ANCHOR_CLOUD_REPLAY.json` 保存完整方法及回执。本轮完成了：

- 云包 65 个文件逐一核对 bytes / SHA256；12 个源码、协议、上游数据文件同时与本地封存源和云 qualification hashes 相同。
- 从唯一的 `train` array 独立重建分层 split，确认 5999/1495、无交集且完整覆盖 7494 行；包中没有官方 test array。
- 全部 epoch 的 center / scale 保持不变；frozen 的 8 个 inactive initial-control 参数保持不变，optimizer 参数数目与协议一致。
- 每个 selected checkpoint 与最小 CE epoch 的参数逐项相同，selected/final 文件 hash 均匹配训练记录。
- 全 1495 个 validation 样本的 selected/final 前向重新执行。所有分类计数与云记录完全一致；最大 CE 差 `1.70e-9`，质量误差仍约 `1.11e-15`。
- 对训练后的两个 anchored selected 模型执行逆坐标映射，并用封存原模型计算前 64 个 validation 样本。logits 最大差 live `2.55e-12`、frozen `1.35e-10`，支持“函数类等价”在这些实际训练后参数上仍成立。

这份回执是 source-matched checkpoint replay，不是新增独立动力学 oracle；完整 anchor VJP 的独立 extended-precision 差分资格在此前封存 qualification 中，云端也已重新运行成功。

## 费用与精度限制

| 配置 | 五 epoch fit + validation 秒 |
|---|---:|
| live 原坐标 | 54.6026 |
| live anchored | 55.6046 |
| frozen 原坐标 | 29.2725 |
| frozen anchored | 29.3052 |

另有共享 fit-only 校准 live 5.5709 秒 / frozen 2.6968 秒、anchor offset 转换 0.0327 / 0.0114 秒、初始函数等价 preflight 2.8688 / 1.3543 秒，以及最终 fit-set 评估等费用。完整训练脚本为 196.892 秒，含 qualification 的云 launcher 为 202.666 秒。四臂在同一新协议下实际重跑，未借用之前 40-epoch 结果作为成本 baseline。单次固定执行顺序不足以估计精确 runtime overhead 或普遍加速比。

anchor 修复的是优化坐标；它没有消除 tiny feature scales。frozen 初始尺度仍为 `3.05e-9` 至 `1.67e-8`。在两种 FP64 runtime 间重新计算初始 anchored offset，最大差可达 `1.64e-8`，尽管本次分类与指标保持一致。这是已有 conditioning 风险的延续，不能因为 mass 守恒或 BP 正确就宣布 FP32 推理/训练已闭合。

## 下一步应验证的具体假设

本 pilot 的目标——“在不增加函数容量、同初始函数下消除已复现的首步失稳”——已获得直接证据。现在不需要用无目标长跑重复这一结论。后续若继续此支线，优先顺序应由具体问题决定：

1. 用选中 anchored checkpoint 的 **train/validation** 做真实全 FP32 与已知混合精度前向诊断，判断 anchor 的共同误差消去能否实际缓解 logits 误差；不能从原坐标的 FP32 结果代推。
2. 若要论证修复稳定性，预先固定少量新 seeds、相同短预算与 CE selection，再检验 first-step descent / clip 率 / val CE，而不是先看结果后追加 epoch。
3. live 与 frozen 在这个单 seed、五 epoch 的 accuracy 接近，尚不能支持动态 analytic pricing 有额外任务收益。需要专门的 matched ablation 才能回答。

以上是基于当前证据的后续假设，没有在本次核验中执行新训练、读取官方 test 或改变封存协议。
