# Compiled population 后续：三种子的完整实测结果

## 结论

**同式 C helper 降低了真实执行成本，令相同更新 CPU 预算完成更多优化；本轮分类质量随之有所改善，但仍明显落后于三个原参照。** 三个固定种子的平均 old/new development 准确率为 **23.7778% / 21.3889%**，相对第一轮完整 population 的 16.3333% / 12.9861% 提高 **7.4444 / 8.4028 个百分点**。原 leaky、LIF、小 Transformer 的对应均值分别为 83.1111%/76.2500%、84.6667%/77.6389%、77.5556%/67.7778%。这些较早测得的参照没有重跑或选取最好种子。

这是在已知第一轮负结果后冻结的实现后续，复用同一个 calibration/development 数据与同一实际 CPU allocation。它不是新的独立 test 或未知开发集检验。只替换已审查的 Bernoulli、reset 和 Thomas 同式 helper，保留原 304 参数模型、完整 active/age/q 状态、原初始化和批次序列、Adam、readout、网格与 30 process-CPU 秒入场规则。**它仍然使用反向传播；不是 WeightCode、无梯度训练或对 BP 的替代。** [后续协议](../TRAINING_PROTOCOL.json)、[复合科学身份](../SOURCE_MANIFEST.json) 与 [原轮结果](../../results/RESULTS.md) 保留这些边界。

## 每个种子与质量

| Seed | old_cal | new_cal | old_dev | new_dev | 相对原 population old_dev | 相对原 population new_dev |
|---|---:|---:|---:|---:|---:|---:|
| 271 | 22.3333% | 28.3333% | 22.6667% | 22.2917% | +6.6667 pp | +11.8750 pp |
| 577 | 32.6667% | 18.3333% | 28.6667% | 21.4583% | +15.0000 pp | +8.5417 pp |
| 911 | 22.0000% | 24.1667% | 20.0000% | 20.4167% | +0.6667 pp | +4.7917 pp |

三种子的 calibration 准确率均值为 old 25.6667%、new 23.6111%；development 均值为 old 23.7778%、new 21.3889%。对应 old/new development 交叉熵均值为 1.998622 与 2.008390，原轮为 2.237048 与 2.251176。所有种子最后已入账的候选全部保留，没有按 development 或训练损失选 checkpoint，没有因前一个种子质量而改变后续协议。

它改善了这个固定预算下的 endpoint，但还不能说明 population 已有充分任务表征、模型最优训练达到什么质量，或更长预算必然赶上参照。calibration 也只有约四分之一分类正确，当前失败并非仅表现为拟合好而泛化差。只跑更多步、改 feature 归一化、延长物理时程或换优化预条件器，均是需要新协议的问题。

## 实际时间与同预算含义

| Seed | 完成更新 | fit CPU 秒 | 四 panel 评分 CPU 秒 | 完整 parent CPU 秒 | 编译等 child CPU 秒 | 完整 total CPU 秒 | 完整 wall 秒 | 相对原 population 更新/CPU 比值 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 271 | 70 | 29.529431 | 11.069626 | 45.674430 | 0.160814 | 45.835244 | 46.398213 | 2.1130 |
| 577 | 69 | 29.487174 | 12.220310 | 46.588598 | 0.148376 | 46.736974 | 47.081630 | 2.0929 |
| 911 | 70 | 29.651787 | 12.098219 | 46.525154 | 0.159201 | 46.684355 | 47.010360 | 2.1165 |

合计 **209 次更新**，实际 fit CPU **88.668392 秒**；原 population 是 96 次更新、85.834670 CPU 秒。按更新数/实际 fit CPU 汇总的吞吐比为 **2.1075**。这是三次真实运行的描述性比值，不是先前本地合成完整 forward/reverse 的 3.64 倍，也不是同质量达到时间的 speedup。每个种子看到的原批次前缀相同，新的最后 endpoint 具有更多已完成更新；微小浮点运算次序差异仍存在。

四 panel 评分合计 **35.388155 CPU 秒**，原 population 为 88.040260 秒，描述性比值 **2.4878**。仅 fit+scoring 的小计比为 1.4016。这些都是明确的小计，不能冒称完整流水线时间。新三个单 arm 的完整 workflow 合计 **139.256574 CPU 秒、140.490203 wall 秒**，已经计入导入、源/输入/原生库核验、每 seed 新编译、所有实际校验、normalizer/model/setup、超预算试算、seal、评分及 final mesh；最后极小 clock receipt 和解释器最早启动等口径见原 `FULL_CLOCK`。外层 wrapper 另计完整 child tree 与 provider/包装时间。

**不能将新单 arm 的约 46 秒与原四 arm 一起运行的约 153 秒相除，宣称获得三倍完整训练加速。** 第一轮共同数值 gate、初始化和审计成本没有被人为分摊到基线。原参照的平均 fit+score CPU 小计约为 leaky 30.0209、LIF 30.2302、小 Transformer 30.0291 秒，同时开发集质量明显更高；但这些也是历史小计，不是新随机交错执行的完整端到端对照。

三份 fit 都没有提交超预算试算；完成更新数分别为 70、69、70，即约 2.87、2.83、2.87 个 calibration pass。native 为已有 cc 13.3.0 使用固定 no-fast-math/no-FMA-contraction flags 新建，编译子进程与 compiler-version query 已包含在完整 total CPU，不能再次叠加到已含后代的 wrapper child-tree CPU。

## 数值、参数与内存

三个种子的全部 304 参数均有变化。独立复算从原 seeded 初始化重新构造参数，逐组验证最终 checkpoint 的变化计数和 L2 范数，没有只依赖 fit 声明。全部初始 backend/联合梯度/mesh gate 通过，最后连续误差 gate 亦通过。

| Seed | 总 emission 相对 L2 | 最大边界差 | 归一化 C/h 特征 RMS 差 | logits RMS 差 | argmax 差 | 最大质量漂移 | gate |
|---|---:|---:|---:|---:|---:|---:|---|
| 271 | 0.00097548 | 0.00114200 | 0.00182987 | 0.00480218 | 1/16 | 8.66e-15 | pass |
| 577 | 0.00092743 | 0.00109918 | 0.00174314 | 0.00250325 | 0/16 | 1.11e-14 | pass |
| 911 | 0.00089984 | 0.00121018 | 0.00167529 | 0.00169464 | 0/16 | 1.2e-14 | pass |

271 的 1/16 argmax 差异明确保留。原 gate 控制连续误差，不要求所有分类离散 argmax 一致；它也不认证全部 development 样本的连续极限。

每个种子的首批 retained NumPy root-buffer tape 仍为 **190626336 字节**。这个 C helper 后端没有 ring buffer、状态压缩或显著的内存节省；完整 population 仍要保留密度与不应期年龄状态。该数值也不是进程 RSS/峰值。对于当前短六帧输入，状态与求解的计算密度仍明显高于参照；编译只改变常数，不能由此推出全模态大模型优势。

## 独立复算与原件

[INDEPENDENT_RECOUNT.json](INDEPENDENT_RECOUNT.json) 对完整三 seed 做 **288 项检查**，最大预测度量复算差为 **4.440892098500626e-16**。核验包括实际原二十源、额外三十三角色、声明的私有替换映射、实际取回的 `native/kernels.so` 字节、编译源/flags/version、normalizer、seal、全部四 panel 的 logits/y/speaker/record、预算入账、变化参数和 parent+child CPU。原生库 SHA 与 compilation/manifest/seal 三方一致。复算没有编译、时间轨迹 forward、拟合、选模或 test 读取；只为变化计数构造原 seeded 初始化，包括其固定 occupation solve。

[PROVENANCE.json](PROVENANCE.json) 列出公开的 **51 个科学原件**和三个完整原 ZIP 的 SHA。这些 JSON/NPZ 与云原件逐字节一致，无需修改科学身份字段。原生二进制和 provider/operator 回执保留在原始 artifact 中，不放进源码 tree；公开索引保留其完整身份。重跑 [recount_results.py](../recount_results.py) 的 native 校验需要原 artifact 的 `scientific/` 与同级 `native/kernels.so`，不能拿重新编译出的不同二进制冒充原件。

云执行投影由 [CLOUD_EXECUTION_RESULTS.json](../cloud/CLOUD_EXECUTION_RESULTS.json) 和 [执行说明](../cloud/CLOUD_EXECUTION_RESULTS.md) 单独记录：三种子按固定顺序，各一次正式 run、没有训练重试或换种子。所有科学源和输入身份在运行前后保持不变。

当前已支持的增量是：完整模型能训练；同式 native helpers 确实提高了这台 CPU 上的实际更新/评分效率；开发集准确率有所上升。当前仍未支持的是：优于参照的质量/训练成本、低内存、免 BP 训练、参数可识别性、严格无损有限标量闭包或全模态扩展优势。后续完整 step 融合已经独立立项为**合成实现验证**，不能事后改写这组三 seed 的质量或成本。
