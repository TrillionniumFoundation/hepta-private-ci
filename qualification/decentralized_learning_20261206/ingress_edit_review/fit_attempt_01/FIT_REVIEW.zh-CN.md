# Ingress 隐藏权重实验：fit 存储证据独立审计

## 结论与身份

**14,004 项独立检查全部通过。** 覆盖 6 个 seed、288 个搜索候选、6 个原始 hidden baseline、18 次 method selection、36 项中心有限差分门槛、12 项 cut-source 反事实控制，以及 `CANDIDATES.json` 绑定的全部 333 个文件。

冻结研究源 commit：`4b5dc247e6e5eebe2e39fb84a876ed8f48a21012`。原模型与物理后端上游 commit：`951e6f06b6b5a0595a3714df7767426f8e71c546`。六个研究源 SHA256、七个上游文件的 SHA256 和 Git blob SHA1 均由本次审计核对。

审计仅读取 `fit_attempt_01`、冻结源码和指定原始上游文件。没有调用模型 forward、adjoint、head solver 或原实验模块，没有重拟合或改变任何选择，没有读取 fresh 数据。脚本自身 SHA256、candidate seal、FIT.json 与外围资源回执身份都写入完整 JSON。

## 独立复算了什么

原始随机初始化、FP32 起始量化、输入归属、两条 source→sink 边、自反馈图以及开发集生成均按冻结公式独立重建。每一个保存的 hidden 参数精确匹配允许编辑：A content gain、B content gain 和两个 source bias 的共同 shift；其余全部参数未变。三个自由度最多改变四个标量。

所有候选共同使用 baseline 训练特征计算的 query 分组 mean/scale。审计从保存的 baseline FP64 训练特征独立重算这些统计，核对每个候选使用的中心与尺度逐位相同。没有重新估计 normalizer。

所有 294 个已存解均按固定 λ=1e-6、仅六个 slope 受惩罚的目标检查。审计用保存的权重计算梯度 stationarity、目标值、训练 MSE、增强矩阵奇异谱与秩，没有求解另一组权重。所有增强矩阵秩为 8；最大归一化 stationarity 为 **4.879559683e-11**，低于原门槛 1e-7。所有 FP32 head 精确等于保存 FP64 head 的 cast。

所有 294 份 validation 设计矩阵和点积独立重建，与保存的预测 **全部 bitwise 相同**。同时执行标准 FP32 点积误差包络检查，而不以包络通过替代逐位结果。保存的 prediction 到 combined/A/B MSE 的转换全部精确一致。

program16 的笛卡尔积、random16 的独立 RNG draws 和 adjoint16 的 Adam moment/variance、bias correction、步长和 projection 均精确重建。Adam 只使用已保存的 previous_gradient 重放更新，不重新求导。每个候选的 retention eligibility、严格 `<` first minimum、baseline fallback、所选 artifact 与 hash 全部匹配。18 个 method 均各用了 16 次 validation 候选观察。

## 梯度与 runtime qualification 的证据边界

36 项有限差分记录的 `abs(analytic - finite_difference)`、固定误差容忍式和通过状态均独立复核；最大绝对误差为 **8.535128307e-8**。原实验未保存每个 ±step 的两份 objective 数值，所以此次审计没有从两端样本重新计算中心差分，更没有独立重跑物理导数。这里确认已存 qualification 记录内部一致、全部满足预先门槛。

六个 seed 的原始 Network32 和研究 stride=1 runtime 在各自八个开发 episode 上，保存的完整最终状态均 **bitwise 相同**，最大差异均为 0；强于原定 2e-5 门槛，但不将这 48 个 episode 的结果扩大为所有输入的数值等价证明。12 项 cut-source 控制中，切断对应 cross edge 后翻转相应 source content，保存的 sink 28 维状态逐位不变。所有这些状态均有限、非负到原容忍范围，概率质量误差符合原门槛。

候选的 drive min/max 和 saturation fraction 只做了合法范围与有限性检查。完整逐步 drive tape 没有保存，不能声称独立复算了这三项诊断。

## 开发 validation 结果，不是 fresh 结果

下表先计算每个模板的 combined MSE，再等权平均。这些数值用于选择候选，同一 validation 已被每个方法观察 16 次；它们不能作为独立泛化证据。

| 方法 | 先前 3 个模板 | 新增 3 个模板 | 全部 6 个模板 | 平均方法执行秒数 |
|---|---:|---:|---:|---:|
| frozen | 2.055482 | 0.843286 | 1.449384 | 0.131382 |
| program16 | 0.019381 | 0.376838 | 0.198110 | 2.343387 |
| random16 | 0.017315 | 0.099694 | 0.058505 | 2.199755 |
| adjoint16 | 0.041297 | 0.085819 | 0.063558 | 5.231675 |

三种方法在全部六个模板上均选到低于各自 frozen combined validation MSE 的候选，但 program16 的跨模板表现并不占优，65323 上尤其弱。其 selected combined MSE 为 1.030438，random16 为 0.266739，adjoint16 为 0.209014。不能只展示最早三个已知模板来宣称结构程序普遍超过 BP；也不能用 development 表格提前宣称任何 fresh 胜者。

## 精度与可读性是实质限制

baseline 的训练特征尺度很小，多个 query 分支的三个尺度均触发 1e-6 floor。65203 baseline 的 FP64 训练 MSE 约 0.02133，但 FP32 validation MSE 约 5.50460。不同数据集与不同计算精度同时变化，本证据不能将差距单独归因于其中一项。

保存权重给出的线性读出对原始特征的局部敏感性 `sum(abs(slope / scale))` 可达到很高值：65203 baseline 约 1.4146e8。该值描述任意逐坐标扰动的最坏方向放大，并不证明真实 backend 误差恰沿此方向。它说明必须测量同输入的 FP64/FP32 部署偏差，才能区分“信息保存改善”“summary 可读性改善”和“数值精度稳定性改善”。当前同精度部署、同 normalizer 和同选择规则的 arm 间比较仍有效，但不能把训练与部署的差异仅称为无关紧要的精度细节。

全部搜索候选最大 |head weight| 约 370.303870。正 ridge 与小 stationarity 保证保存解的优化一致性，不自动保证物理特征扰动、状态量化或陈旧消息下的鲁棒性。

## 成本核对

| 每模板每方法 | FP64 forward | FP32 validation forward | backward | head solve |
|---|---:|---:|---:|---:|
| program16 | 16 | 16 | 0 | 16 |
| random16 | 16 | 16 | 0 | 16 |
| adjoint16 | 32 | 16 | 16 | 32 |

全 fit（包含六个 baseline、normalizer 计算、qualification 和 runtime controls）为 474 次 FP64 forward、324 次研究 FP32 forward、6 次原 Network32 reference forward；对应 53,184、19,056、48 个 episode；102 次 backward、468 次 head solve。记录与冻结代码的预期计数完全一致。

完整进程 wall 为 **65.127324447 秒**（包含 imports），CPU user+system 为 **64.956706 秒**。imports 后内部 wall 为 64.757899132 秒。方法内成本不包括共同 qualification、开发、失败方案、文献检索或人工构造 program family 的成本。

本实验公平控制的是 representation、head、可编辑子空间、候选 validation 数量与 selection rule。它没有控制等算力或等 wall time；16 步 Adam 也不是充分调参 BP 的性能上限。有限程序与随机搜索在这一指定子空间省去 backward，不能据此宣称普遍取代 BP 或获得 foundation model 的训练时间优势。

## 审计文件与复跑

`audit_ingress_fit.py` 接收 `--fit`、`--sources`、`--upstream`、`--outer` 和全新 `--output` 目录。只使用 NumPy 的数组运算与奇异值计算，不求解 head。输出 `INGRESS_FIT_AUDIT.json`、`candidate_diagnostics.csv`、`selected.csv`、`gradient_checks.csv`。完整 JSON 保留每项检查及上述范围限制。

下一步独立 fresh 审计只应读取已经冻结并运行完成的评价结果，核对同一 candidate seal、192 份 method/distribution/stride 记录、所有保存预测的指标与状态门槛，且不修改任何已选候选。
