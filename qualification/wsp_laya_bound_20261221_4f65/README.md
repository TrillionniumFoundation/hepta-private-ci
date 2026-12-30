# pocket4 Laya：实际 checkpoint 与条件 PRICE 联合界

本目录记录 2026-12-21（纽约时间）完成的真实 pocket4 只读检查与已保存向量诊断。新增结果是 scorer.1 与 scorer.3 联合变化的必要条件界；单层 readout、F32 误差模型与历史直接编辑/梯度对照属于核验和复用。所有 32 行均为已经曝光的训练行，不能视为泛化测试。

## 主要结果

实际 checkpoint 是 Laya multilingual / mmBERT，六个可编辑 LoRA 因子属于 scorer.1、scorer.3、act_head.2。它没有经过证据确认的 First-Passage、Reset、Call/Put、Belief、Continuation Q 或 NDU 同名模块映射。观察窗口内 trainer/evaluator 为资源守护进程，没有发现实际训练 worker；source readiness 和资源 admission 都未通过。

原始 PRICE head 在保存的 32 行上为 1/32。保留 scorer.1 仅能改变前四行的真实约束后，**在声明的名义实数 effective 增量球、保存 anchor 及误差条件下**，联合两层的必要条件仍排除 31/31 个错误行。仅逐层预算最小负余量为 0.09387097765885356，全局预算为 0.11993704745720307。第一层可变通道对应的父读出范数仅约 0.00599027。

这项计算没有运行模型前向、GELU、梯度或权重求解器，产生 0 个候选、0 个新标签。另一代理独立核验 149 个原件条目的 SHA/长度、3 个源码身份、32 行 join、精确平方范数以及全部 256 个区间。结果只证明所声明的条件界；不覆盖任意 F32 因子、任意计算核、其它编辑位置或全模型能力。

## 文件入口

| 文件 | 内容 |
|---|---|
| [Pocket4_Actual_Weights_Diagnosis_20261221_ZH.md](Pocket4_Actual_Weights_Diagnosis_20261221_ZH.md) | 中文完整报告，实际模型、时间和来源映射 |
| [JOINT_SCORER_BOUND_METHOD_ZH.md](JOINT_SCORER_BOUND_METHOD_ZH.md) | 计算前固定的数学方法及条件范围 |
| [joint_scorer_necessary_bound.py](joint_scorer_necessary_bound.py) | 原字、精确有理数及向上平方根界计算 |
| [joint_scorer_necessary_bound.json](joint_scorer_necessary_bound.json) | 逐行证书及完整限制 |
| [independent_review/review_joint_bound.py](independent_review/review_joint_bound.py) | 独立 IEEE/Fraction 复核脚本 |
| [independent_review/review_joint_bound.json](independent_review/review_joint_bound.json) | 独立审查回执 |
| [frozen_readout_reachability.json](frozen_readout_reachability.json) | 旧固定 h3 单层诊断及 CPU 重算误差 |
| [conditional_fp32_readout_bound.json](conditional_fp32_readout_bound.json) | 固定 B 的单层条件 F32 误差模型 |
| [PUBLICATION_INDEX.json](PUBLICATION_INDEX.json) | 文件身份、Library 原件和来源索引 |

单层 NumPy 诊断另执行了 32 行保存向量的嵌套线性重算；该运算不是新 encoder 或 native checkpoint 调用。联合界及独立复核则没有此类线性前向执行。原 24 臂直接编辑/梯度对照和 72 行 CPU 资格均来自历史证据，本轮没有重跑或估计未记录的逐臂速度。

## 原件与复核

完整私包：[Pocket4_Laya_WeightSpace_Bounds_20261221_4f65.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e9157833e7548191b9ab735102c0e2cf_8da960a3c0b48191a74898256d846263&account_id=personal)。大小 6,448,022 字节；SHA256 为 `724c4264ec3c739abcf42a0161c6d7b2bc66dd396782e58df93d5624923f1d38`；191 个归档项全部核验。私包含完整输入、源码身份、采集回执、冻结脚本、证明与审查。

独立中文报告：[Pocket4_Actual_Weights_Diagnosis_20261221_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-916adb4a51188191a348a40b0edfd05b_8da960a3c0b48191a74898256d846263&account_id=personal)。该版本仅更新发布链接、明确第二包 43 个原件/片段加 1 个 manifest 的计数并增加发布索引；私包仍保留打包时报告。数学方法、脚本、结果和独立审查原字未改。

公开目录不含原权重、隐藏向量、原数据集或 live 配置。持有私包者在新的临时工作目录解包，先用 `PRIVATE_PACKAGE_MANIFEST.json` 验证所有成员。`actual_laya/` 有 106 个原件加 manifest，`scorer1_inputs/` 有 43 个原件/片段加 manifest。冻结脚本依赖这些真实输入；缺少它们时不提供或伪造替代数据。

复核建议在解包副本中进行，保留原包和原结果文件。联合脚本只需 Python 标准库，两个单层脚本另外依赖 NumPy。`joint_scorer_necessary_bound.py` 按自身目录寻找输入并写同名 JSON；两个单层脚本接受 `--inputs actual_laya --output <new-result.json>`。独立审查脚本保留原执行时的绝对 ROOT。若工作目录不同，可用 `importlib.util.spec_from_file_location` 导入冻结文件，再仅设置模块的 `ROOT` 指向解包副本后调用 `main()`；这不改变脚本原字，审查输出写到该副本的 `independent_review/`。本次发布没有再次执行这些计算。

## 适用边界

- 单层 F32 界要求固定 B、有限舍入运算、无溢出及声明的有效增量半径；它没有独立证明实际计算核的统一运算合同。
- 联合两层界的 E 与 δv 锚定精确未合并的 base+BA；保存的 F32 merged 权重只作预算分母。已有 rounded-merged admission 不会自动覆盖这个名义球。
- 捕获 h3 与理想 GELU 的差以 ε 显式保留，候选 native margin 算术误差以 τ 保留。本次只给容忍量，没有把 ε=0 或 τ=0 宣称为所有候选的实测事实。
- 全局紧化另采用源码推导的 ACT 零 B 父参考；FEATURES 没有独立捕获 parent ACT effective。仅逐层排除不依赖这个 ACT 条件。
- 没有新未来样本、全轨迹 NDU 评价或部署候选。此结果不能单独闭合完整 Hepta Neuron 或全系统质量目标。

## 发布范围

独立分支 `research/wsp-laya-bound-20261221-4f65`，目录 `qualification/wsp_laya_bound_20261221_4f65`。仅新增本证据目录，不改产品代码、主分支或线上 checkpoint。具体父提交、文件清单和哈希见 `PUBLICATION_INDEX.json`。
