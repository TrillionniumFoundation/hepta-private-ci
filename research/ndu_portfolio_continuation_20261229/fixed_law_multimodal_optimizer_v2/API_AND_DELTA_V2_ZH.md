# 最小API与接线 V2

活动namespace：science_repo/fixed_law_multimodal_optimizer_v2。
公共类型：Modality / JointLogLeaf / ChanceNode / PaidSupport / Problem。
公共函数：optimize(problem, *, tolerance:Fraction, max_evaluations<=8, operation_limit<=100000000, deadline_ns)；
evaluate_at(problem, *, mask, weights:tuple[Fraction,...], operation_limit, deadline_ns)。

Modality.predictions轴为 [context][model bundle][modality-local label]。
JointLogLeaf.contexts/outcomes轴为 [modality]，和Problem.modalities及eta逐项对应；每个叶代表完整配对情景。
eta不是概率行，不要求和等于1，只要求固定、非负且和<=1；不允许优化器修改。
PaidSupport.mask沿所有模态共享的Problem.model_ids轴；fees逐DAG节点，叶项必须0。
任务、law、fee、utility ID与完整declared_input进入结果；Evaluation同时保存model/modality轴、eta、相同weights及全部节点value/gradient。
ID不是来源签名；law_semantics是合同说明，不是证明已完成自然校准的布尔字段。

相对M9父源码只有四件活动差分：
1. contract.py：用Modality+JointLogLeaf完整联合输入替代单标签轴/单context leaf，增加utility绑定和明确的有界求和计量。
2. evaluation.py：多项非负η加权log与梯度，随后原chance backup逐字保持。
3. optimizer.py：仅新schema、utility字段和scope文字；选点、signed cut、全目录上界、共享预算及失败逻辑不变。
4. __init__.py：只导出新名义类型与两个入口。
五件活动依赖原字节：三个categorical256_ndu_interval_v1文件，以及control.py、interval_math.py。

新资格设计fixture模块可构造20个有限案例，但不构成完整保留/监督入口；本次没有构造案例或运行任何函数。
旧M9的fixtures与Decimal参考保存在完整父packet历史内，不导入新核心，也不把它们重标为joint-law资格。
无模型/训练/原概率桥调用；没有更改旧M4、M9、F64、Copy5或HCSN源码。
执行权限仍DENY_ALL；真实law/calibration/物理成本未建立。调用者必须另付实际预测取得与在线求解费用。
