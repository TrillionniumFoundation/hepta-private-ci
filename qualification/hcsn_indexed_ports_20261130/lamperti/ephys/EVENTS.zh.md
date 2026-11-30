# 真实尖峰时间与电压穿越能否由亚阈值精确扩散外推

在 12 个独立评分 donor 的 3,763 个前瞻 20ms 窗，观察到 **99 个 −40mV 首穿窗、69 个 Allen 官方 spike 窗**，后者均包含在前者内。由 1ms 亚阈值电压校准的完整扩散在这些窗的期望事件总数约 **5.75e−13**。通过在另外 12 位训练 donor 上改学事件时钟，仅用 4 个漂移系数能大幅矫正预期总量；每个具体窗的概率和时间预测仍劣于简单危险率模型。官方尖峰与电压阈值分别评价，二者不等同。

## 观察设计和目标

以每个入选恒流平台的起点为基准分出 20ms 不重叠的窗，只根据进入窗口时可用的信息确定风险集。过去 .2ms 电压均值在 [−85,−45]mV，过去 15ms 无官方尖峰；窗口处于同一个输入电流/相位格。未来的真实电压穿越或官方尖峰都保留，未发生者在 20ms 行政右删失。起点后的第一次 −40mV 上穿时刻用相邻采样点线性插值；−45mV 的次阈值单独复核。官方标签直接采用公开 NWB 的 analysis/spike_times 首个时间，未由电压阈值反推。每次都从实测的起始状态给一个首达预报，没有模拟自主的跨窗复位过程。1ms 财务方差形状、价格与尺度来自原亚阈值拟合，故从 −45mV 向 −40mV 的延伸属于真正的状态域外推。

主穿越协议、事件训练封存分别在 `9f3c8d226d754816c14d93dc930e4f085e21cf1f`、`4e84f8c1589473719e085be5208f850857bf48ed`。同维度基线协议为 `b43385d19fca71dec0a5cd7c02d9fd6cf03debef`。官方标签协议、其专门的训练封存为 `3be370c648afc3bbf640ad8d1d0ed937159b7d95`、`cfa3a7e0f9b9c8aa07759079661ca9482ed441dd`。这些是真实而已多次研究过的两组动物。本项提供前瞻窗口定义下的新预测目标，不计作又一批独立动物。

## 为什么事件读出仍可无 BP 训练

变换空间初始距壁 d>0、单位扩散、常漂移 μ=θᵀφ。击壁于 t 的密度是 d exp[−(d+μt)²/(2t)]/√(2πt³)，相应 NLL 对 μ 的导数为 d+μt，二阶导为 t。删失窗贡献 −log S(t;d,μ)。对存活端点白噪声位移 Y=Z_t−d，有 ∂²μ[−log S]=t−Varμ(Y | 未触壁)。固定 d、t 时，Y 的存活密度等于高斯乘一个单边因子 1−exp[−2d(Y+d)/t]，后者在其支持域上对数凹。于是存活密度至少具有 1/t 的强对数凹曲率，一维 Brascamp–Lieb 方差界给出 Var≤t。所有事件和删失窗相加仍凸，可用显式 4×4 Newton 学习漂移。也可将存活集合写成关于漂移和平移高斯路径的凸集合，用高斯边际对数凹性得到同一结论。[Brascamp 与 Lieb 原论文](https://doi.org/10.1016/0022-1236(76)90004-5)

对 −40mV 窗，训练 4,284 段，有 37 次电压上穿与 31 次官方尖峰。完整穿越模型七次 Newton 后梯度绝对值最大 5.65e−14，终点 Hessian 最小特征值 .01053；官方事件模型同一最小特征值 .00949。两个模型按各自目标拟合。参考 6 参数指数等待时间 GLM 的特征为 1、i、s、is、q、q²（q 为初始电压裕度中心化）；另用 4 参数 GLM 只看与金融漂移相同的 1、i、s、is。所有模型按 donor 等权。

## 实测预测

NLL 使用每位 donor 内的平均再等权汇总，越低越好。联合 NLL 指击壁密度或删失生存概率的对数评分，时间单位为 ms；二元 NLL 指是否在 20ms 内至少触达一次。预计次数按全部窗的预测概率相加，与 donor 等权的风险均值加权方式不同。

| 目标与指标 | 完整模型，用电压读出 | 完整模型，用事件重拟漂移 | 6 参数 GLM，用事件拟合 |
|---|---:|---:|---:|
| −40mV 首穿，实际 99，预计次数 | 5.75e−13 | 119.02 | 38.81 |
| −40mV 首穿，联合／二元 NLL | 3.77658 / 2.10525 | 1.59634 / .31571 | .17797 / .09255 |
| −40mV 首穿，Brier | .02838 | .03314 | .02509 |
| 官方 spike，实际 69，预计次数 | 5.75e−13 | 93.46 | 30.82 |
| 官方 spike，联合／二元 NLL | 2.92674 / 1.52121 | 1.46191 / .28973 | .12383 / .06789 |
| 官方 spike，Brier | .01860 | .02535 | .01703 |
| −45mV 首穿，实际 311，预计次数 | 132.48 | 304.10 | 228.95 |
| −45mV 首穿，联合／二元 NLL | 14.36675 / 1.39759 | 13.79987 / .94290 | .44463 / .18080 |

对于真实 −40mV 电压穿越，事件重拟完整模型减 GLM6 的二元 NLL 差为 +.22316 [.05662,.51189]，对不看初始电压的 GLM4 仍为 +.20159 [.03555,.48271]。对于官方 spike，完整模型减 GLM6 的联合 NLL 差为 +1.33807 [.08787,3.20278]、二元 NLL 差为 +.22184 [.04289,.53989]、Brier 差为 +.00832 [.00094,.01714]。99 次物理电压穿越里只有 69 个窗有官方标签，故完整计数不能替代时间预测或官方尖峰的鉴别力。对于 −45mV，预计总量 304.10 与实测 311 接近，但逐窗 NLL 依然明显较差。所有差异区间均由 4,000 次整动物成对重抽样得到。

模型内真实 −40mV 首穿的二元 NLL，完整减删 E 为 −.00470 [−.01606,.00254]，减删 P 为 +.01262 [−.05925,.11437]，未给出两条价形均有独立增益的证据。本项冻结从亚阈值训练得到的物理方差尺度；在新任务上重估方差或加入额外隐藏状态是不同假设。完整模型的可训练性并未保证其物理时间预报胜过经验危险率。

## 回放

输入压缩文件只保留已选择每窗的观测量与官方时间标签。每行依次为 x₀、标准化注流、相位、首穿或删失时间 ms、是否首穿、官方尖峰时间 ms（缺失为−1）和扫次号。每位动物的窗口归属和 NWB SHA 均可追溯。将 `--target official` 用于官方尖峰、略去该选项用于电压穿越。复现所需的固定财务组件和定价器路径与 PRICES.zh.md 相同。

```bash
work=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
gzip -dc landmark_train.json.gz > "$work/train.json"
gzip -dc landmark_held.json.gz > "$work/held.json"
git show 896a2432ce7170cdd6ee2c39be4b830d3f83ae61:qualification/hcsn-reference/hepta_spiking/pricing.py > "$work/pricing.py"
python landmark_fit.py --target official --pricing "$work/pricing.py" --pde-component ../independent/physical_backward.py --prices price_fitted.json --membrane convex_fit.json --data "$work/train.json" --output "$work/official-fit.json"
python landmark_fit.py --target official --pricing "$work/pricing.py" --pde-component ../independent/physical_backward.py --prices price_fitted.json --membrane convex_fit.json --data "$work/held.json" --frozen official_fitted.json --output "$work/official-replay.json"
python matched_hazard.py --train "$work/train.json" --held "$work/held.json" --scores landmark_scores.json --output "$work/matched-hazard.json"
```

原始数据来自 [Allen Cell Types Database](https://alleninstitute.github.io/AllenSDK/cell_types.html)。
