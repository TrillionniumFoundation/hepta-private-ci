# 真实 checkpoint 的末行编辑与非线性端口研究

当前提交提供冻结的数据身份与执行代码，尚未完成98次真实完整前向。源码资格、标量检查和独立审查不作为模型实验结果；实际结果须另附终态与工件身份。

## 执行链

`feature_extractor` 使用原部署源码分别加载两个父模型，各运行32个构造、16个保护、1个开发输入。成功条件为2次载入、98次完整前向，产出三份私有NPZ和回执。

`freeze_cloud_run.py` 只接受实际成功终态，核对输入、代码、父模型、特征、head、准入和计数，生成不含私有数据的source，以及独立的四文件私有输入manifest。

`runner_body.py` 在正常私有CPU600路线运行等式与margin两种末行编辑，检查原矩阵、保存后FP32因子、batch-one PRICE/action路径、原范数判据和保护行为。收集`RESULT.json`与`PROPOSALS.npz`；候选不自动安装到生产。

保护既检查logit漂移，也检查PRICE和ACT argmax翻转。最终范数采用原norm_report的Python幂运算表达式；派生cap不能替代边界浮点语义。NLL从实际FP32 logits转FP64后使用log_softmax计算。

## 文件职责

| 文件 | 职责 |
|---|---|
| input_contract.py | 解析已核验的同一份NPZ字节，绑定输入、父模型、dtype/shape、token结构和mask |
| runner_body.py | 两父、两种末行方法及实际FP32后缀复核 |
| row_obstruction.py | 精确二进制有理数检查理想实数末行的必要范数条件 |
| freeze_cloud_run.py | 生成CPU600输入与source，不执行模型或申请资源 |
| nonlinear_first_layer.py | 第一层四行的独立研究候选，尚未加入当前六模块云runner |
| NONLINEAR_SUFFIX_AND_OBSTRUCTION_ZH.md | 必要条件、GELU界与后缀推导 |
| SCALAR_GELU_INVERSE_ZH.md | 保持rank-two的构造性反求及局部存在区间 |

bootstrap嵌入明确的六个源文件，包括同级protected_solver和margin_edit中的模块；缺依赖或运行失败也留下失败RESULT和有效空NPZ。

## 质量与成本

构造样本只反映构造目标；保护输入只证明这些观察上的保护。一个开发输入不读取标签，但它与历史已应用训练区间重叠。合格独立holdout为0，不能宣称泛化或交易收益。

解算时间、完整后缀时间、完整模型加载/特征提取、传输、资源申请与依赖准备分别计量。尚未测量传统训练基线、物理多节点速度或HIA原生性能。

已修正父包身份、原4/6 tensor mask、batch形状舍入、NPZ二次按路径读取、范数边界、近tie决策翻转和NLL下溢问题。非线性候选额外检查GELU与读出权重的保护误差放大界。具体实现缺口关闭不等于原目标全部闭合。

HCSN规则权重的既有结果见RECENT_HCSN_EVIDENCE_RECONCILIATION_ZH.md；恢复实验不能混作本轮真实Laya实验的计数或成本。
