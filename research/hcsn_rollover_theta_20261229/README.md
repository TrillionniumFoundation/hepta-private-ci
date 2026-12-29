# HCSN：Rollover 自由边界、theta 记忆与直接读出构造

日期：2026-12-29。目标是把 He–Xiong 的首达／最优停止结构接入有恢复动力学的连续神经元，并审计 theta、parameter field、HIA 和当前 Cell 系统的实际能力。

交付入口：[实际提交清单](GIT_DELIVERY.json)、[78 个文件远端读回](REMOTE_FILE_VERIFICATION.json)、[计算与格式状态](COMPUTE_STATUS_ZH.md)。

**本轮已给出条件明确的 HX→renewal 单元、全局停止充分条件、任意共同输入下的状态收缩与输入增益证明、正谱记忆实现、实际 HX 特征的无梯度读出构造，以及保留原失败数据的独立正则化选择实验。** 多模态基础能力、任意层权重的直接求解和同质量训练成本优势仍有明确的验证缺口。

## 1. 审计范围与版本

全仓清点固定于 `26b5b860643ba82f8ce475b364257d4a92e355b2`：22,789 个文件条目；声明 UTF-8 后缀与大小范围内 19,777 个路径、18,902 个独立 blob 全部读取并校验 Git 身份。范围外 3,012 个路径完成元数据盘点，其中也有文本文件。主题索引共 3,132 个路径。此覆盖是固定树的清点、读取和索引，专项语义审阅另列，不将字节覆盖称为全仓正确性证明。

完整范围、SHA 与中断恢复记录见 [coverage](coverage/)，专项源码见 [HCSN_AUDITED_SOURCES.json](HCSN_AUDITED_SOURCES.json)。期间持续核对主干增量：可观测 readout API、合并式 QR readout、HIA/PFT R17 进展和 typed/mixed Cell 集成按固定提交记录，不回写初始扫描计数。

## 2. 本轮新增结果

| 项目 | 实际结果 | 完整依据 |
|---|---|---|
| HX 全局最优停止 | 正候选边界及两条现金流充分条件下，证明债券单调、股权全域非负、继续区严格正、停止区为零、停止区不等式、弱接缝与横截条件 | [数学推导](MATHEMATICS_ZH.md) |
| 非自治 renewal | `[0,1]^2` 不变；共同可测输入下收缩率至少 `1/2`；输入增益至多 2；条件梯度与时钟版本 | 同上；[数值核对](renewal_gain_check.json) |
| 实际 HX 特征 | 41 个 profiles 中 28 个满足本充分域、13 个标为域外；金融 oracle、160 个矩阵指数/Frechet 对照与 24-token 敏感度通过 | [hx_renewal](../../tools/hcsn/hx_renewal_20261229/) |
| theta 正记忆 | 显式容差和正模式；精确常值输入步；区分原卷积与单位 DC 低通；修订 4 的 42 项 CPU F64 检查通过 | [theta_memory](../../tools/hcsn/theta_memory_20261229/) |
| 实际浮点候选门 | 修复新原型将理想增量当实际候选的误用；大权重舍入与预算反例被拒绝 | [独立审阅](INDEPENDENT_REVIEW_20261229.md) |
| HX 特征 readout | PFT API 接到真实 HX 序列特征；完整概率复演误差约 `3.89e-16`；有限行保护、冲突/满秩拒绝与特征漂移检查 | [hx_readout](../../tools/hcsn/hx_readout_20261229/) |
| 正则化编辑 | 14 个固定候选，257 点验证选择，锁定后 1,024 点新留出；所选 MSE `2.03305e-14`，原无正则 MSE `1.27968e-2` | [实验](../../tools/hcsn/theta_edit_selection_20261229/)；[424 项复核](SELECTION_INDEPENDENT_REVIEW_20261229.md) |
| 长 duration 修复 | 原冻结流可能出现 `0*inf`；改用较慢衰减缩放并屏蔽未选 Taylor 分支；实际 Torch CPU 49/49 项通过 | [实现审计](IMPLEMENTATION_AUDIT_ZH.md)；[源绑定执行包](torch_qualification/) |

20261228 已有的金融 oracle、HAR 七臂训练、相位 continuation、二阶扫描与原 AtomicEditor 修复不计入本轮新增实验。

## 3. 模型身份

金融股权 `E` 满足 value matching / smooth pasting；有限期限首达概率 `F` 与贴现首达量 `G` 使用自己的边界数据。固定金融边界本身不随输入变化，当前实现通过安全距离 `x=log(V/b)` 及其 `E/F/G` 特征传递信息。

已测归一化通道为 `c=E/(E+b)`、`p=G`、`h=F`，状态方程为

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\tfrac34\left[\tfrac{3c+9p}{16}+\tfrac14ha-b_n\right].
\]

`b_n` 是神经读出状态，与金融停止边界 `b` 不同。`F` 被选作无量纲神经 rate；有限期限概率与物理瞬时 hazard 分别定义。事件计数为 `integral(h*a)`，可以大于 1。当前三角系统在常输入下趋于平衡。Call 的恢复极性必须由新的神经方程指定；数学稿给出 `c→1-c` 的可选反向读出推论，该推论没有改变已冻结模型。

先连接稳定 renewal 与固定正记忆，再在实际冻结特征上构造 readout，可以分别验证数值、状态界、可达性和任务质量。若加入同层反馈、运动边界、硬 reset 或改变 backbone，需要相应的新方程和导数；已知系数 affine scan 与固定特征逆问题各有适用范围。

## 4. 专项报告

- [MATHEMATICS_ZH.md](MATHEMATICS_ZH.md)：全局停止、收缩、条件梯度、时钟与组合增益。
- [IMPLEMENTATION_AUDIT_ZH.md](IMPLEMENTATION_AUDIT_ZH.md)：实际模型、历史 HAR 对照与长期数值修复。
- [THETA_PFT_AUDIT_ZH.md](THETA_PFT_AUDIT_ZH.md)：正记忆、生成元时间变换、状态闭合、PFT 与编辑。
- [THETA_MAIN_DELTA_ZH.md](THETA_MAIN_DELTA_ZH.md)：theta 新主干的正谱和离线历史压缩增量；四个直接依赖 blob 未变。
- [OBSERVABLE_READOUT_REVIEW_ZH.md](OBSERVABLE_READOUT_REVIEW_ZH.md)：固定特征、完整概率、prior 与不可识别自由度。
- [HIA_INTEGRATION_REQUIREMENTS.md](HIA_INTEGRATION_REQUIREMENTS.md)：发布后端、分支 profile、数值域与原生接入。
- [LATEST_PFT_HIA_ADDENDUM_ZH.md](LATEST_PFT_HIA_ADDENDUM_ZH.md)：本次审计期间 PFT/HIA 进展与保留的质量失败。
- [LATEST_CELL_DELTA_ZH.md](LATEST_CELL_DELTA_ZH.md)：当前 typed/mixed owner、角色绑定和量化长期记忆。
- [figures](figures/)：两幅数据图的可复现源码及来源；原失败与新选择结果分别保留。

## 5. 资源与执行

已完成的原语和推导检查使用本地 CPU；HX 与 theta 部分另在 ROG CPU 执行。按用户优先级先尝试 HeptaRuntime Colab/Kaggle：Colab planning 返回账户忙状态，Kaggle readiness 返回访问错误，本轮没有可归属的 GPU 执行结果，账户锁未被删除或绕过。

真实 Torch 长 duration 验证已在 Python 3.12.3 / Torch 2.9.1+cpu 环境通过 49 项检查，完整收据见 [torch_qualification](torch_qualification/)。这是使用冻结 SciPy 参考和独立 Torch 导数对照的改编验证。GitHub Actions [CPU 工作流](../../.github/workflows/hcsn-numerics.yml)固定为 Torch 2.7.1，保存快照时仍排队，未算通过。CPU 结果不直接继承为 CUDA、HIA 或 NPU 资格。

## 6. 剩余验收

| 问题 | 完成标准 |
|---|---|
| 动边界／reset 的完整模型 | 对选定边界、噪声和重置定义证明适定性、非爆炸及导数，并检查实际数值误差 |
| 解析核与 theta 的动态任务价值 | 按整条轨迹隔离数据，比较同状态预算的首达预测、长延迟与尾部误差 |
| 同质量训练和推理优势 | 固定 encoder、数据与预算，对 SNN、GRU、Transformer、现代 SSM 及通道消融计入全部成本 |
| 多层直接编辑 | 目标构造、表示变化后的重新观测、顺序保留、容量与新可达轨迹通过独立任务门 |
| 干细胞及普通宿主闭环 | 当前大 stem 的 full-width provider 接入 owner，先完成有真实来源、延迟和恢复的 PRED+MEM 任务 |
| HIA 生产实现 | 指定算术 profile 下的 HX 特殊函数、导数、长期误差、源/映像绑定与各设备实际运行 |

交付按实际推导、源码和执行结果记账。上述剩余事项继续保留，不以已知标量目标的成功、参数分配规模、定时提醒或未执行时长替代。
