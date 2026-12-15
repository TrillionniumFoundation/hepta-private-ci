# 4+4完整law分类器的FP32部署诊断

## 目的与执行范围

本目录针对封存的 `qualification/hcsn_implicit_control_20261208/classifier.py`。
原实现明确使用FP64。冻结value场的初始跨样本特征标准差约`1e−9`到`1e−8`，
因此概率质量守恒误差很小，也不能保证归一化后的分类logit稳定。

`primal.py`重新实现完整primal：Scharfetter–Gummel rates、Thomas band solve、
再生分母和Call/event field、active/age probability、boundary/control递推、
feature归约、减中心/除尺度、矩阵head，全路径以NumPy FP32执行。
43–44类中间数组逐类检查dtype并拒绝任何意外FP64提升。它没有调用生产FP64
forward，也不是将权重quantize以后仍用FP64计算。只在运行结束后将输出转成
FP64计算误差报告；这部分是诊断而非被宣称的FP32推理。

同一端口可切换成FP64，用来验证公式和运算顺序。4个moving/current×live/frozen
组合，随机3×16输入，对原FP64实现的logit、feature、state、boundary及value field
均逐元素相同。该有限检查不替代整个部署后端的资格验证。

## 误差放大界

令完整law和price求出的最后feature为行向量`phi`，固定标准化中心`c`、尺度
`s>0`、readout矩阵`W`，logits为

\[
z=(\phi-c)D^{-1}W+b,\qquad D=\operatorname{diag}(s).
\]

固定head时，feature误差`e`满足

\[
|\Delta z_j|\le\sum_k |e_k|\frac{|W_{kj}|}{s_k},\qquad
\|\Delta z\|_\infty\le
\|e\|_\infty\max_j\sum_k\frac{|W_{kj}|}{s_k}.
\]

这里最大列和明确给出输入行向量的L∞到输出L∞放大率。每特征的实测误差
代入第一式，比单个统一误差界更紧。

`diagnose.py`还分别计算center、readout/scale、offset量化及FP32 head运算误差。
设`A=D⁻¹W`，`A32`由FP32保存的参数用FP64解释为实数商，则严格代数分解为

\[
\begin{aligned}
z_{32}-z_{64}={}&(\phi_{32}-\phi_{64})A
-(c_{32}-c)A\\
&+(\phi_{32}-c_{32})(A_{32}-A)+(b_{32}-b)\\
&+e_{\mathrm{head},32}+e_{\mathrm{reference},64}.
\end{aligned}
\]

两项head arithmetic error都单独测量，避免把浮点matmul当成精确实数乘法。
逐项取绝对值形成每样本、每logit上界。如果FP64最大类与第二大类margin
大于两倍该样本最大logit误差界，则argmax保证不变。报告同时保存这一充分
条件覆盖多少样本，不能把未获证样本都当成必然错误。

## 本轮初始化诊断，不是已训练质量

`prepare.py`没有优化器，也没有读取官方test数组。它复现训练协议的fit划分，
在每seed的前256个fit样本上确定固定center/scale，再对随后256个fit样本
比较同一初始化网络的FP64和真正FP32结果。所有参数、预测和feature均保留于
`initial_train_diagnostic/`。

| 定价模式 | seed | max logit差 | 最大feature误差/scale | head放大率 | 初始化argmax变化 |
|---|---:|---:|---:|---:|---:|
| live | 85101 | .09494 | .7559 | 1.599e5 | 17.19% |
| live | 85102 | .12965 | 1.2639 | 4.478e5 | 15.23% |
| live | 85103 | .08450 | .8314 | 1.953e5 | 15.63% |
| frozen | 85101 | 13.05491 | 87.6020 | 7.754e7 | 98.44% |
| frozen | 85102 | 10.89925 | 58.3429 | 1.487e8 | 87.11% |
| frozen | 85103 | 6.87253 | 47.2935 | 6.909e7 | 99.61% |

这些argmax是随机初始化网络上的类别，不能解读为训练后test accuracy损失。
该结果证明的是当前数值表达存在实质精度放大风险。训练会改变参数和feature，
必须在每个封存selected checkpoint上重新测量，不能把本表外推成最终效果。

上述六次forward的FP32质量和误差仅`3.58e−7`到`4.77e−7`。它是按执行路径的
FP32求和诊断的最大步误差；并非向外舍入区间证书。小mass error与大logit偏移
可以同时存在。原FP64 `1e−9`质量门不能直接作为FP32部署认证，也不能悄悄放宽
后仍宣称原契约通过。这里单独报告诊断门`mass≤1e−4`、negative mass≥`−1e−7`，
并记录原FP64门是否会通过；诊断门只帮助继续收集误差，不构成生产验收。

## 等待封存模型后执行

`diagnose.py`接受原始selected NPZ。默认只读取官方train数组。若指定test，必须
提供原训练的`PRETEST_SEAL.json`，且checkpoint字节hash匹配；诊断不做训练、
调参、模型选择或替换原结果。输出须是新目录。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python diagnose.py \
  --checkpoint /absolute/results/frozen_85101_selected.npz \
  --pricing frozen --split test \
  --pretest-seal /absolute/results/PRETEST_SEAL.json \
  --output /absolute/new_fp32_diagnostic/frozen_85101
```

`REPORT.json`给出FP64/FP32 accuracy、argmax偏移、每层最终state/value误差、
mass与再生分母、head敏感度分解、dtype审计计数和源码hash。
`PREDICTIONS.npz`保存两种精度的全部预测和feature，便于重复核查。

完整云端结果回来后，`batch_selected.py`可一次处理3seed×live/frozen。
它在读取test前额外核对完整9候选pretest seal、已完成结果、训练source及data hash；
随后对所有预定精度模式报告CE、accuracy变化和相对云端FP64原logits的重放误差，
不从测试集选新checkpoint或重训：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python batch_selected.py \
  --results /absolute/completed_training/results \
  --output /absolute/new_precision_diagnostic
```

复现未训练诊断时另建新输出目录：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python prepare.py --output /absolute/new_initial_diagnostic
```

## 能由结果支持的工程决定

现阶段应把FP64研究结果与FP32部署结论分开。若selected模型仍有显著偏移，
需要重新设计数值表达、保留关键value/state归约精度，或训练时明确纳入目标精度。
仅重新标定FP32中心最多移除常量偏移，不能恢复已经被FP32状态传播舍入掉的
样本差异；单独提高normalization floor也会改变已训练函数，不是免费修复。
混合精度、残差状态表达或重新训练都需要各自报告成本与质量。

本诊断为CPU NumPy语义；GPU kernel、TF32、BF16和混合精度有各自误差来源，
不能将其数值或速度直接外推。

## 分阶段混合精度：哪些改动足够、哪些不够

`mixed.py`与`mixed_diagnose.py`追加一个明确的精度分配阶梯。每个混合模式
都保留同一已选checkpoint原来的FP64 center/scale，不重新校准。标准化计算
采用FP64，最后head矩阵乘法执行FP32。下表仍来自相同未训练初始化及fit-only
256个诊断样本；范围覆盖3seed。

| 精度分配 | live最大logit差范围 | frozen最大logit差范围 | frozen初始化argmax变化 |
|---|---:|---:|---:|
| 全FP32 | .0845–.1297 | 6.87–13.05 | 87.1%–99.6% |
| FP32动态，仅末端feature归约与原标准化FP64 | .0843–.1253 | 4.02–11.68 | 74.6%–99.6% |
| 再将最后一次price求解改FP64 | .0181–.0502 | 3.82–9.44 | 58.2%–98.0% |
| 全程law/rate/solve/price FP64，控制器FP32 | .000867–.002509 | .0197–.0411 | 5.9%–9.0% |
| 动态全FP64，hidden参数与输入先量化FP32 | .000083–.000158 | .00411–.00807 | 2.3%–2.7% |
| 原hidden参数和动态FP64，输入及head FP32 | ≤7.03e−8 | ≤6.90e−8 | 0% |
| 原hidden参数、输入及动态FP64，仅head FP32 | ≤6.97e−8 | ≤5.99e−8 | 0% |

数值记录位于`mixed_initial_train_diagnostic/`。只有最终feature归约或price
恢复高精度不能恢复此前动态中丢失的信息。即使动态算子都FP64，敏感参数先
量化也会造成可见偏移。保留敏感core及原参数FP64、让输入与head用FP32，
在本初始化诊断中将最大logit差降到约`7e−8`。这提供一个明确的混合基线，
并不证明它已经是训练后模型的最少FP64配置；最终应根据封存模型实际margin
与测试预测重新决定。

混合诊断还把最终FP32存储state转为FP64求和，独立记录质量误差。它与执行
路径自身的质量归约值分别报告，不将高精度误差计算冒充FP32推理阶段。
报告中的耗时含重复字段计算等未优化诊断开销，不用于宣称混合精度加速。

对封存模型运行相同阶梯：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python mixed_diagnose.py \
  --checkpoint /absolute/results/frozen_85101_selected.npz \
  --pricing frozen --split test \
  --pretest-seal /absolute/results/PRETEST_SEAL.json \
  --output /absolute/new_mixed_diagnostic/frozen_85101
```

## 可搬迁目录和历史留痕

若本目录位于`<qualification>/repo_audit/fp32/`，且`<qualification>/classifier.py`
存在，代码自动采用该目录作为reference；当前scratch研究布局也自动支持。
几何与数据路径均相对这个reference，不依赖固定workspace绝对路径。CLI还能
显式指定`--reference-root`和`--data`。

这项目录解析变更不改变任何数值公式。原源码和旧诊断放在`history/`，
`history/RELOCATION_RECEIPT.json`记录新旧源码及重运行结果hash；当前标准目录
已重运行，纯FP32关键数值逐项与变更前一致。
