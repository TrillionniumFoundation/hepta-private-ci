# Hepta Continuous Spiking Network — 2026-12-14

以 He–Xiong 滚续风险模型的价值与自由边界结构构造连续神经单元，并审计现有 Hepta 实现。本目录包含本轮新推导、实现、冻结实验、原始结果与独立复核。

**主报告：[REPORT_ZH.md](REPORT_ZH.md)。** 阅读入口包括：[数学审阅](REPORT_MATH_REVIEW_ZH.md)、[学习与成本审阅](learning/FINAL_SCIENTIFIC_REVIEW_ZH.md)、[运行时审计](RUNTIME_AUDIT_ZH.md)、[剩余研究问题与完成条件](BLOCKERS_ZH.md)。

## 本轮可以直接使用的内容

| 内容 | 入口 | 证据 |
|---|---|---|
| 三态双通道、完整边界运输及外围恢复力 | [confinement.py](confinement.py) | [域不变性与离散步长](CONFINEMENT_THEORY_ZH.md) |
| 四态因果边界接收与稳定通信 | [causal_network.py](causal_network.py) | [接收器推导](CAUSAL_DECODER_THEORY_ZH.md)、[唯一平衡](CAUSAL_EQUILIBRIUM_THEORY_ZH.md) |
| C1 饱和与实际六次 Newton 反解 | [smooth_receiver.py](smooth_receiver.py) | [一阶导数与范围](SMOOTH_RECEIVER_THEORY_ZH.md)、[独立高精度复核](learning/SMOOTH_RECEIVER_REVIEW_ZH.md) |
| 全静态映射保持的半衰期编辑 | [half_life_edit.py](half_life_edit.py) | [结构证明与案例](HALF_LIFE_EDIT_ZH.md) |
| 完整连接矩阵与速率的条件直接辨识 | [stage_operator_identification.py](learning/stage_operator_identification.py) | [推导与成本](STAGE_OPERATOR_IDENTIFICATION_ZH.md)、[原始观测](results/stage_operator_v1/) |
| 连续状态的实际 BP 与前向导数优化 | [smooth_learning_core.py](learning/smooth_learning_core.py) | [四态首轮](learning/SMOOTH_IDENTIFICATION_RESULT_ZH.md)、[128 步修复](learning/SMOOTH_ADAM_REPAIR_RESULT_ZH.md)、[三态前瞻比较](learning/PROSPECTIVE_CONFIRMATION_RESULT_ZH.md) |
| 首次发放时刻的实际离散伴随 | [event_time_learning.py](learning/event_time_learning.py) | [公式和冻结合同](FIRST_EVENT_LEARNING_THEORY_ZH.md)、[实际学习结果](FIRST_EVENT_LEARNING_RESULT_ZH.md) |
| HIA 定点外围恢复力原语 | [hia/README_ZH.md](hia/README_ZH.md) | 两次实际 native 运行及保留测量 |

这些模块的参数域、状态域、观测条件和数学身份各自固定。使用前应阅读对应协议；例如完整矩阵直接辨识需要内部实际 RK 阶段观测，半衰期公式编辑保留静态映射但会改变动态响应。

## 动力学研究

[双通道记忆解释](DYNAMIC_MEMORY_INTERPRETATION_ZH.md)给出风险变化与恢复态记忆的关系。[局部谱](CAUSAL_LINEARIZATION_ZH.md)与[严格 Hopf 结果](CAUSAL_HOPF_THEORY_ZH.md)区分亚临界局部周期与有限幅度发放。[非线性轨迹](NONLINEAR_SPIKING_RESULT_ZH.md)包含 30 个冻结案例和实际 SSPRK 窗口核对。

[不应期分析](REFRACTORY_SCOPE_ZH.md)给出幅度约束下无统一绝对不应期的显式反例，并提供再武装事件定义。[返回映射准备](CAUSAL_RETURN_PREPARATION_ZH.md)记录点态计算以及尚未完成的邻域包含问题；它没有被写成稳定周期存在性证明。

[返回映射后验界](CAUSAL_RETURN_POSTERIORI_ZH.md)进一步给出精确有理全域常数与具体残差/轨迹缺陷预算；[独立审阅](learning/RETURN_POSTERIORI_REVIEW_ZH.md)保留了公共返回分支与区间流尚未验证的范围。

[连续边界静态表达定理](STATIC_BOUNDARY_EXPRESSIVITY_ZH.md)从严格单调平衡与正边界斜率推出连续 sigmoid 子类的一致逼近能力，并将数学表达、数值误差、有限时间动力学和训练效率分别说明。

![四态场的有限轨迹与双脉冲实验](figures/causal_spiking_evidence.png)

## 审计与文献

完整初始 main 为 03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa，随后补审至 c88fb902634ee664a1598649d815648bb00eccfe。原树的全部 blob 已读取和筛查，增量通过完整 Git 树重建核对。逐行语义审计范围、历史分支选择与模型身份详见[全仓摘要](audit/inventory.json)及[增量报告](audit/MAIN_DELTA_REVIEW_ZH.md)。

[历史学习审计](audit/HISTORICAL_LEARNING_ZH.md)保留真实语音、图文和局部权重编辑的既有成绩与失败；[最新文献补查](learning/NEURIPS_2026_EDITING_UPDATE_ZH.md)把已发表方法、作者实际计算路径与 Hepta 的适用条件分开。

## 执行与重现

数值实现主要依赖 Python、NumPy、SciPy；独立 Torch 核验另依赖相应 Torch CPU/ROCm 环境。高精度数学审阅使用 mpmath，绘图使用 Matplotlib。各正式 payload 自带源码身份和数据/参数合同；provider 回执、科学状态与实际硬件分别保留。

在本目录下，以下入口可以读取已有结果或生成新的指定输出：

~~~bash
python -B theory/inward_bounds.py --output /tmp/hcsn_inward_bounds_replay.json
python -B verify_confinement.py --output /tmp/hcsn_confinement_replay.json
python -B learning/independent_review.py --help
python -B learning/torch_crosscheck.py --device cpu --output /tmp/hcsn_torch_cpu_replay.json
python -B audit/audit_main_delta.py
~~~

不要将重跑覆盖到原始实验文件。生成科学结果时以相应冻结协议和 manifest 为准；本地快速命令不代替 HeptaRuntime 正式执行身份。

发布分支为 [research/hcsn-boundary-flow-20261214-3a4a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/hcsn-boundary-flow-20261214-3a4a/research/hcsn_boundary_flow_20261214)。本轮没有修改生产默认模型和新 HIA 分支。代码、原始数据、失败记录与数学前提共同构成该研究结果。
