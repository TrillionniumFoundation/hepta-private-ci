# HX wire 原报告的同条件对照与失败项

审计日期：2026-12-21。全部数据固定于 **f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1**。本轮读取协议、实现说明和结果报告，**未重跑这些训练，以下均为原报告数据**。

第一轮 GPU 使用旧 HX 双首达风险构造；第二轮 A/B 使用额外合约约束下的新债损失。它们与 main 的 HCSNQ001 40-active/8-age 概率律不同。下列速度和质量不能迁移成当前 QVI 的测量。[原模型身份说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/ROUND2_ZH.md)。

## 同条件比较

| 任务、协议 | HX / 双通道 | 对照 | 关键限制或失败 |
|---|---|---|---|
| Digits，同Colab T4，1078/359/360 train/val/test，三种子，30epoch、batch48、Adam、valCE选轮 | 逐步HX83.33%，完整训练评估墙钟8.134s | tanh83.24%/1.997s；LIF75%/3.895s；窄TF82.22%/1.837s；宽TF86.67%/1.792s | 不胜宽TF。逐步HX时间含逐时分派，不能据此断言最优实现速度。[1] |
| 同一HX、同输入、Digits seed13，融合CUDA vs逐步PyTorch | 1.417s vs8.095s，选中epoch和360个测试预测逐一相同 | 同轮宽TF1.923s、307命中；HX303命中 | 相同网络BP实现提速；不是用编辑取代BP，未达宽TF同等accuracy；另有一次性编译加载.975s。[1] |
| HAR，同步加速度+陀螺仪，官方按人7352/2947窗，128步，同T4、三种子、15epoch435更新、mean+last读出 | HX82.43%，按人81.48%，.885s，566参数 | 泄漏82.69%/.904s；LIF76.60%/24.483s；窄TF79.79%/1.407s；宽TF84.81%/2.717s | HX低于宽TF；与泄漏差区间跨0。LIF逐步而HX融合，时间差有实现因素。[2] |
| HAR追加探索：统一均值/标准差/相邻绝对差三组时间统计并重训 | HX87.94%，1.057s | 泄漏85.48%/1.046s；窄TF84.29%/1.398s；宽TF86.46%/2.745s | HX相对宽TF按人差+1.33百分点，区间[-2.42,4.87]跨0；已看相同test后追加。仅改读出就使HX提高5.51百分点。[2] |
| Flickr8k，2999train/1000test，T4、三种子，同图库双向R@1/5/10平均mR | BP HX2.928%，3.373s | 切线2.881%/3.362s；泄漏2.941%/3.385s；attention3.382%/3.746s；去panic3.480%/3.622s；frozenHX+CCA1.546%/.143s | 金融形状无稳定独有收益；去panic更好。直接解更快但质量更低。[3] |
| 小图文库，160train/64test照片，每图5句，同A/B合同对照、25epoch | A/B债损BP mR9.306%/9.045% | A/B切线9.392%/9.010%；泄漏10.660%；attention11.128%；LIF8.854% | A/B整组置换单侧p=.0614/.1042，未达原报告5%阈值；不能与1000图库数值直接相减。[4] |
| 真实笔迹速度+笔压，1429train/1429test，24帧、12epoch、单一书写者 | A债损BP mR3.227%，B2.465% | A切线3.515%；attention2.679%；泄漏2.267%；LIF1.279% | A胜attention点估计，但B不胜；A没有稳定优于同合同切线/双首达。单书写者和时长线索限制泛化。[4] |
| RAVDESS 24人184片段，六折按人，20epoch、batch64、三种子，同NumPy CPU | A债损时序交换51.04%，同遍配对50.61%；顺序训练CPU .429s | 切线50.22%/50.95%，.198s；LIF58.33%/50%，.143s；attention56.86%/49.39%，.293s | 真正同遍配对接近随机。独立预测每模态早晚后相乘也有66.67%，换另一遍音轨不变，不能解释为精确唇音同步。[5] |
| Tiny Shakespeare，所有模型264513参数，5epoch，每种子同4997120目标位置，三种子、128步、AdamW、val选模 | HX2.56156 BPC，训练墙钟5.217s | 泄漏2.52415/5.251s；attention2.95337/5.395s | HX胜此attention15/15文本组，但输泄漏15/15。保留残差与FFN、只换时序混合器，不是全网只传边界的大模型证明。[6] |

上述accuracy、mR、BPC是不同指标，不能跨任务相减。相同训练预算也不自动等于相同参数量、相同最优实现或相同任务质量。

## 同质量所需时间与能耗

同T4 Digits原能耗研究报告：

| 口径 | 融合HX | 窄attention | 宽attention |
|---|---:|---:|---:|
| 固定30epoch，每次拟合秒 | 1.3939 | 1.8925 | 1.9458 |
| 固定30epoch，test accuracy | 83.33% | 82.22% | 86.67% |
| 首次valCE≤.45，每次拟合秒 | .8127 | .8529 | .3294 |
| 首次valCE≤.45，test accuracy | 80.56% | 78.70% | 82.41% |

固定epoch时HX较快，首次验证达标时宽attention较快。原能耗gate因两个窗口过短/边界问题未通过，J/fit保留空；另有weak_training_signal限制。不能据此声称节能。[7]

## 直接解和编辑的边界

HAR监督方向HX直接解86.43%/.163s，原轴方向87.11%/.155s；BP HX87.94%/1.057s。监督直接解约快6.48倍、低1.52百分点，峰值463.82MiB vs BP16.84MiB，约27.5倍。没有验证集确定相同目标首次命中。无BP组最高accuracy来自原轴泄漏88.33%，不是金融形状。[2]

同合同A的2401参数字符模型，一步Fisher为3.525657 BPC/墙钟2.286s；同样统计初值交给BP，一轮3.45138/3.086s，五轮3.36109/18.176s。低BPC更好，不能将不同质量和初始化混成等质量加速。[8]

固定特征岭头的720次行增删、144次增列、144次删列验证系数对全量解最大差4.78e-12。但row_seconds只计行编辑，不含特征生成和列编辑。其精确性依赖冻结特征、固定目标/正则和非奇异更新后的正规矩阵，不能据此取代隐藏表示学习。[4]

## HIA

ROUND2原报告将固定通道、状态更新、局部导数、反向和动量编译成可回放算术。Q27合同A在[0,1.6]通道误差记录≤3.96e-7，4950更新、9000测试判别与FP64同类；16单元训练仍由C++调度，另有2单元全HIA内循环。原报告明确没有显示训练加速。其作用是精度约束、固定执行语义和跨实现复核；这些不是本轮重跑结果。[9]

## 可用结论

已有工作证明可实现、可微、可通过连续边界传信号，并有固定宽度流式推理和融合核的工程潜力。尚无多模态、同质量、同预算下普遍胜过SNN/Transformer的证据，也没有权重编辑普遍替代全网BP的证据。

连续消息携带阈下状态，不能自动获得事件硬件的静默跳算。有限状态不等价于任意长无损键值记忆；反向训练仍需存储或重算轨迹；低维JVP仍使用导数。

## 固定来源

来源完整副本、Git blob、读取范围均在 HCSN_Branch_Deep_Sources_20261221.json 与 HCSN_Branch_Result_Sources_20261221.json。

1. [GPU_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/GPU_ZH.md)，blob c02fe138317c669c97c2b2df1bb40edf135783fe。
2. [HAR_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/HAR_ZH.md)，blob bc8768aec3f134d548ff0ac20fa30e8dd817fefc。
3. [paired_image/RESULT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/paired_image/RESULT_ZH.md)，blob 12ceb183441e64be1d8ba15f09da8b2c3a722c0e。
4. [vision_debt/README_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/vision_debt/README_ZH.md)，blob 05a493b8c107a3e811208e00d3306bec89d5e816。
5. [video_debt/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/video_debt/README.md)，blob 8096023975219cd0ad44de32bb88667cfd51e03c。
6. [language/GPU_TABLES.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/language/GPU_TABLES.md)，blob d2277777729cb3add2345751368dec35c0c67d84；[PROTOCOL.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/language/PROTOCOL.md)，blob c1233bf42f77ca9924d91ab1b13e27b5b9952a45。
7. [power/RESULT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/power/RESULT_ZH.md)，blob 3287c31e587b53f0a141be45f2d850bb6450b987。
8. [debt_lm/TABLES.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/debt_lm/TABLES.md)，blob 03a6b02baca654ec37c16f0aadc2b00d70aff048。
9. [ROUND2_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/ROUND2_ZH.md)，blob 9b09956d43c737ad752e5844b8d6cce57622955d；只引用原HIA总结，未在本轮重跑。
