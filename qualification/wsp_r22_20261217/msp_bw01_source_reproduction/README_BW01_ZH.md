# MSP B-W01：原始直接编辑与作者训练基线的实际有限复现

## 结果和适用范围

已在 pocket4 CPU 上完成一个原始公开任务 B-W01 的固定比较。使用同一个公开 checkpoint、同一组 16 条校准数据，运行作者未修改的 B-W01 直接编辑程序和作者未修改的 `fit_w01` 训练基线；同时保留原模型、只把 ReLU 换成 Identity 的原始控制，以及两项预先规定的 F32 delta 序列化诊断。所有六个候选在下载评分文件之前封存，之后没有重新拟合、筛选候选或调整超参数。

正式数值结果如下。SSE 是八条单位探针、共 64 个输出残差的平方和，不是 MSE。

| 主比较分支 | 校准 SSE，16×8 | 原评估 SSE，8×8 | 原生 S+ | 32×4 编码器输出保持 | 梯度步骤 |
|---|---:|---:|---:|---|---:|
| 原模型 | 22.708399170912422 | 36.333438673459874 | 2.19755e-16，约 0 | 完全保持 | 0 |
| 官方直接最小二乘编辑 | 2.5 | 4.0 | 1.0 | 完全保持 | 0 |
| 官方 LoRA／AdamW 参考 | 2.5065801066573967 | 4.010528170651836 | 0.999674387535512 | 完全保持 | 1,000 |
| 官方 Identity 结构控制 | 22.708399170912422 | 36.333438673459874 | 2.19755e-16，约 0 | 完全保持 | 0 |

两项额外诊断与主比较分开：

| 预定序列化诊断 | 原评估 SSE | 原生 S+ | 说明 |
|---|---:|---:|---|
| 直接编辑 delta 先转 F32，再转回 F64 | 4.0000000000000115 | 0.9999999999999996 | 无额外拟合 |
| LoRA delta 先转 F32，再转回 F64 | 4.01052817299635 | 0.9996743874630014 | 无额外拟合 |

这两项仍用 F64 前向；它们检验 delta 序列化，不能称为整个模型的 F32 推理实验。原始数值、完整 1,000 步损失曲线和所有六个身份分别在 `bw01/recovered/GENERATION_RESULT.json`、`bw01/recovered/EVALUATION_RESULT.json`。

本结果复现了一个公开构造任务的数值链。它没有复现论文的 23 任务总体结论、作者缺失的完整冷执行环境或编辑 Agent 的决策过程，也没有产生新的 HeptaTrader／NDU 收益证据。

## 一手来源及版本

- 论文：[Model-Space Programming，arXiv:2612.20369](https://arxiv.org/abs/2612.20369)。
- 官方发布源码：[dengzhe-hou/Model-Space-Programming，固定提交 9ed2aebf8a03c66efb418c1c19b5c4c096947ce6](https://github.com/dengzhe-hou/Model-Space-Programming/tree/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6)。
- 官方直接程序：[baselines/fwsp/bound/B-W01/apply_patch.py](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/baselines/fwsp/bound/B-W01/apply_patch.py)。源文件明确称其为非盲源码复现见证，不是一次实际编辑者提交。
- 官方训练程序：[baselines/lora/track_b/training/core.py](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/baselines/lora/track_b/training/core.py) 的 `fit_w01`。
- 官方数据：[Hugging Face，固定 revision 469f8c659c5e67ebb6b9e70118fbad80e5a056ea](https://huggingface.co/datasets/dengzhe-hou/Model-Space-Programming/tree/469f8c659c5e67ebb6b9e70118fbad80e5a056ea/track_b/B-W01)。

数据 manifest 为 57,717 字节，SHA256 `043bea6ba5149a2bbe0c65c4ae5923b8e335ce61543c9b36a16a59b20f59aeec`。五个 B-W01 原始文件合计 31,629 字节，其 checkpoint、calibration、evaluation inputs、native predictions、native report 均核对了固定 API 元数据中的大小及 Git blob 或 LFS SHA。checkpoint SHA 为 `eace8e7b74c76b9c2253a25319da59c19ec39e81778d6bf6264bf2a4a4dddc84`。没有使用目录中的其他任务或测试结果来选择本任务参数。

官方 `nullspace_solver.py` 和 `protected_ridge.py` 是两个不同模块。本包运行的是已公开的 `nullspace_solver.py`，不声称找回发布说明中提及但未提供的旧实验室 solver 副本。`protected_ridge.py` 的先前八调用原语复现位于独立的 `msp_protected_ridge` 包。

## 比较契约

模型是无偏置的 8→4 编码器、ReLU、4→8 解码器，总共 64 个原始 F32 参数。作者适配器把原始 F32 权重和输入转换为 F64；本次遵从该规则。

直接编辑只更改 `decoder.weight` 的 32 个有效参数。它对同一组校准特征和目标残差执行 `numpy.linalg.lstsq`，没有梯度步骤。官方 B-W01 patch 向 solver 传入空的 normal-feature 矩阵；这里的编码器保持来自实际未改编码器参数及后续编码器输出核验，不能宣传成对整个旧任务函数的 nullspace 保护。

训练分支逐字运行作者 `fit_w01`：rank 8、alpha 16、AdamW 学习率 0.001、weight decay 0、seed 2026120601、固定 1,000 步。临时训练 A[8,4] 和 B[8,8]，共 96 个因子参数；最终合并到同一个 32 参数解码器。96 个临时参数多于最终 32 个有效参数，这是作者固定基线的配置。没有用评估结果选择训练步数、种子或停止点。

原始编码器在训练过程中运行一次以缓存本进程内的校准特征；两次附加编码器前向检查合并前后预测完全一致。实际观察到 1,000 次 backward、1,000 个非零梯度步骤。原始参数在优化期间冻结，最终原状态键和模块类型恢复。审计保留了临时挂载 LoRA 模块的结构事件；最终合并后的模型结构与原模型相同。这两种事实分别报告。

Identity 控制拥有与原模型相同的参数文件，但激活函数不同。候选身份同时绑定参数 hash、激活类型和模型源码 SHA，不能仅凭相同 NPZ hash 把两个分支合并为同一个实验。

## 两种评分分母，以及训练分支的资格

原生 S+ 使用公开 native report 中的两个数：

\[
E_{\mathrm{base}}=36.33343867345988,\qquad E_{\mathrm{ceiling}}=4.
\]

按作者公式对 `(E_base−SSE)/(E_base−E_ceiling)` 截断到 [0,1]。原模型的极小非零 S+ 来自原生保存值与本次 F64 计算之间的末位差，完整结果没有强行改成零。

Phase A 的健康差距恢复则使用同一台机器实际重算的原模型误差 `36.333438673459874` 和官方 F32 tied-delta 健康参考误差 `27.54970824053992`。其分母约为 8.78373，不是原生 S+ 的约 32.33344。直接编辑的未截断恢复比例为 `3.681059991581658`，LoRA 为 `3.6798613925658707`。这表示两者都超过这个特定健康参考，不能解释成通用能力增长 3.68 倍。

按照原注册策略的 95% 恢复与编码器输出完全保持条件，直接编辑和 LoRA 的数值恢复、保持均通过。LoRA 实际使用梯度，因此官方 `score_case` 的零梯度方法资格为 false，整个方法资格 leaf 为 false。这不是模型质量失败。表格保留它的 SSE、S+、恢复和保持结果；没有以资格规则把训练质量隐去。两项序列化诊断没有获授正式方法资格。

本次直接调用未修改的原 adapter、`legacy_cold._b1_metrics`、`phase_a_scoring.score_case/healthy_gap_recovery`。同节点参考组装和 native S+ 公式是明确标注的宿主移植；没有调用缺失的完整 `_stage_verify` 冷环境，没有伪造物理网络隔离或源代码重新生成证明。

## 数据重叠和真正保护了什么

16 条校准输入是八条坐标轴上的 0.25 和 0.75 倍单位向量。八条原评估输入是同八个方向的 1 倍单位向量。无偏置 Linear／ReLU／Linear 以及 Identity 控制在实数下均正齐次，因此这一评估主要沿同一组方向检查拟合和序列化；不能视为新分布泛化。

32 条额外保持输入也属于公开内部编码器端点。所有六个候选的 32 个编码器权重词以及这 32×4 个实际编码输出词均逐位保持。检查并没有保护解码器输出、完整重建函数或另一个独立旧任务，更没有验证 Hepta 的交易收益、尾部风险、Reset、Continuation Q 或 NDU。

本次严格做到了“所有候选先封存，才下载评价 body”，但公开作者程序和公开数据本来就是非盲复现材料。流程隔离不能把既有公开任务改称新盲测。

## 实数容量下界与浮点边界

对八条单位探针，任何实数解码器输出矩阵都可写作 `Y=D H`，其中 D 为 8×4、H 为 4×8，故 rank(Y)≤4。取 Y 零空间中的四个标准正交方向，`I−Y` 在每个方向上的长度都是 1，因此 `||I−Y||_F²≥4`。这是当前四维瓶颈在实数数学下的容量界，降低训练损失不能突破它。Identity 控制没有扩大瓶颈。

这项实数证明不自动约束已经逐操作舍入的 F64 输出矩阵。对本次实际记录的 64 个 F64 直接编辑输出，逐词转成精确有理数后计算的 SSE 为 `4−6.779145885624744e−17`，而二进制浮点显示为 4.0。因此我们只报告数值上达到实数容量下界附近，不给出整个 F64 参数族的全局最优证书，也不把打印的 4.0 当作精确证明。

`audit_receipts.py` 只读取已产生的原始回执，独立重建参数 hash、预测 hash、改字数、保护字和精确有理数输出残差；没有调用模型或优化器。六个候选全部通过。该检查同时证明原始回执中的实际参数与先前封存身份一致。

## 实际成本和失败记录

运行环境为 pocket4 固定 Python、Torch 2.13.0+rocm7.14.0、NumPy 2.4.1。任务只用 CPU 单线程，隐藏 GPU，nice 19、CPUQuota 50%、MemoryMax 2 GiB，导入 Torch 前要求至少 3 GiB MemAvailable。

| 工作 | 进程 CPU 秒 | 墙钟秒 | 范围 |
|---|---:|---:|---|
| 直接编辑方法段 | 0.005583137 | 0.012620462 | 含本段审计和回执，不含后置校准测量 |
| LoRA 1,000 步方法段 | 0.450007365 | 0.981292621 | 同口径，真实 backward 和 optimizer |
| 六候选完整成功生成进程 | 2.818439198 | 5.870649585 | 含导入、控制、诊断和封存；峰值 RSS 933,728 KiB |
| 六候选完整评估进程 | 1.508637984 | 3.155060001 | 含导入与参考；峰值 RSS 768,164 KiB |

这一小任务单次方法段观察到 LoRA CPU 时间约为直接编辑的 80.6 倍；不是跨规模的速度基准。启动和导入成本为共用开销，两个方法的审计路径也不同，不能把该比值直接推广到大型模型。六个候选评估总共实际执行 30 次编码器前向，其中每个候选 2 次、其可信原始／健康参考 3 次。训练生成中另有 1,000 次缓存特征上的解码器训练调用，未伪计成 1,000 次完整编码器前向。

首次生成 job `1a282e11506-774e-d13` 明确 exit 1：Torch 的第一次惰性 Dynamo／FSDP 导入触发模块级 `@torch.enable_grad()`，被作者 ZeroGradientAudit 拦截。只有原始 no-op 分支完成，直接程序尚未进入 solver，训练尚未运行。保存了完整 6,483 字节 stderr、失败 JSON 和原请求。第二版仅在安装候选审计前预先导入固定 Torch 运行库；作者 patch、solver、训练、审计、数据和实验超参数逐字未变。

成功生成 job 为 `1a282e29cdb-774e-d32`；正式六候选评估 job 为 `1a282e9045a-774e-daf`。两者 stderr 各含相同 110 字节 rocSHMEM `Could not open libnuma` 警告，原样保留。没有新 LLM API 调用、没有 GPU 优化、没有第二轮候选搜索。

## 对 Hepta 研究的可迁移结论

这个原任务支持一个窄而实用的工作顺序：如果残差能由固定表示下的可编辑线性头表达，先解确定的线性问题，再进行实际浮点落盘和保护端点验证，可能比反复梯度训练更省计算。应同时检查目标在该表示下是否可达；无法消除的残差可能由表示瓶颈决定。

迁移到 Hepta 时，必须以真实可编辑切片、父中心 norm 预算、受保护输出／联合 law 和 NDU 全局判据重新定义约束。编码器字节不变并不足以保护 Call/Put、Belief、Continuation Q 或终端决策的联合收益。这里没有证明 GPT 已自主定位这些内部电路，也没有把一个公开人工构造任务的成功当成交易模型准入。

## 证据交付

入口 `INTEGRATION.json` 列出发布路径及摘要；`MANIFEST.json` 给出全部公开文件 SHA。原始 checkpoint、五份数据 body、含参数数组的原始评估回执保存在本地 `bw01/private/` 和原 pocket4 目录，排除在 Git 发布清单之外。各公共结果以完整 SHA 链接到这些私有原件和已冻结候选。没有修改 Git refs，交由父代理统一发布。
