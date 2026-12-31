# 固定 scorer 特征的受保护编辑实现

本目录把已发布的编辑协议实现为可运行候选构造与独立检查。对象是冻结上游后的单行 scorer.3，支持完整父 adapter 加增量、原始保护/目标检查、F32 因子存储检查，以及统一线性基底上的分片统计聚合。这里的正确性执行使用小型合成矩阵，未加载或修改真实 checkpoint，未执行物理多节点，未获得模型质量或速度收益。

## 来源及变化

数学与实际端口依据为 [WEIGHT_EDITING_PROTOCOL_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d/research/pft_inverse_boundary_20261231_debb7f791085/theory/WEIGHT_EDITING_PROTOCOL_V1_ZH.md)，Git blob `daad734ca6c2ceb9f63664770a9596403ac28c33`。后续 [共同对偶 Gramian 理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b4aaa2700e3d9a8b050c3ff354f9fc3f2706da6/research/pft_stable_transport_20261230_9712/cell_gramian_boundary_theory_v1/THEORY_V1_ZH.md)，Git blob `d7daa512ab7eb708cb5d17548266d11756411324`，已经读入审查；本实现没有把既有理论重新命名为新发现。

本次新增的是明确拒绝不可兼容端点的求解器、独立原矩阵检查器、实际 F.linear 路径入口与数值回归例。分类目标另用同批 margin 模块；这里的等式臂只接受有明确定义的连续目标，不能以任意 one-hot SSE 代表七选项任务收益。

## 接口

| 文件 / 函数 | 输入与结果 |
|---|---|
| protected_row.py / Policy | 必须显式传入判秩、保护、写入容限和有效更新范数预算，无部署默认值 |
| protection_basis | 输入原 K，返回数值补空间 Q、奇异值与原 QᵀK 残差 |
| protected_solve | K[d,p]、H[d,n]、R[1,n]；返回 Δ[1,d] 及原 K/H 检查；不兼容时返回拒绝的投影提案 |
| row_candidate | 冻结母行、父 A/B、bias、K/H/Y；新 B=1，新 A=F32(B_parent A_parent+Δ) |
| local_statistics | 共同基底与来源身份、原观测、全局样本权重；只生成未加先验的局部 S/g |
| merge_statistics | 检查共同上下文、重复 owner 和重复样本，确定性求和；全局 prior 只加一次，度量 BᵀB |
| independent_checks.py / check_factors | 从实际保存的 F32 因子、母行、原 K/H/Y 重算保护、写入和更新范数，不导入求解器 |
| check_sharded_solution | 从原 H/R/权重重新形成目标和梯度，不信任提交的 S/g；软拟合不宣称硬写入成功 |
| torch_port_check | 真正执行 CPU torch 的 base linear、A linear、B linear 和相加，按实际 profile 顺序核对有效权重范数；尚须实际完整模型 forward |
| fp32_row_error_bound | 条件化的算术误差上界诊断，具体前提与边界见 NUMERICAL_NOTES_ZH.md |

## 部署范数必须由实际父版本提供

调用者必须先固定真实 parent、完整快照身份、隐藏特征、目标/保护数据与容差。当前实际 profile 的两个限制应同时进入 `Policy.update_norm_max`：

\[
\rho=\min\{0.005\|W_{\rm parent,scorer3}\|_F,
0.0025\sqrt{\sum_l\|W_{\rm parent,l}\|_F^2}\}.
\]

求和范围须与实际 adapter 的 `norm_report` 相同，其他层冻结。不能只用母行范数、旧 factor 范数或新 Δ 自身来替代父有效权重分母。代码返回父有效行的 F64 范数供交叉核对；最后采用实际模块的 norm_report 和存储后完整前向结果。scorer.3 的 768 个坐标也须继续满足原 profile 的 native 坐标门，候选工具不扩充可写范围。

`torch_port_check` 与读取到的实际 norm_report 保持同一顺序：父与新有效权重分别在 F32 合并，再各自转 F64，随后相减并在 F64 中求平方和与平方根。先用 F32 相减或 F32 求范数会得到不同的边界结果，不能替代此顺序。纯 F64 理想有效行检查另行记录。改变因子规范会影响未来的优化器状态和轨迹，本实现不接续旧 AdamW 状态。

## 检查结果

原版本通过 `python test_protected_row.py` 执行标准库 unittest，11 项检查全部通过；该历史结果保存在未改写的 `NUMERICAL_CHECK_RESULTS.json`。测试覆盖非零父 adapter、满秩保护的零/非零目标、冲突目标、保护与写入两类谱截断、范数预算、极小非零增量与零预算、有限输入的中间溢出、F64 通过而 F32 保存失败、非正交基/非零 prior/不等样本数的加权分片聚合，以及三段 FP32 运算顺序的舍入例。

后续仅为 `local_statistics` 增加权重总和有限性拒绝；当前源版本执行了新增 overflow 回归及既有 weighted-shard 回归，共 2 项通过，未重跑上述 11 项。精确源身份、补丁范围及本次结果见 `WEIGHT_SUM_GUARD_ZH.md`、`WEIGHT_SUM_GUARD_CHECK_RESULTS.json` 和 `MANIFEST.json`。

分片解还与直接由原始观测构造的增广最小二乘独立比较；原始梯度检查拒绝了有意扰动的聚合解。重复 owner、重复样本、不同 parent 均被拒绝。保存的 NUMERICAL_CHECK_RESULTS.json 明确标记真实 checkpoint、torch 端口和物理多节点均未执行。本地没有 torch，未为此安装新的模型栈。

最后一次运行的计时只覆盖 unittest 测试体，不包括 Python 启动、依赖导入、源码构造、先前检查或研究时间，不能当作模型方法成本。先前检查用于开发排错，没有将重复检查累计为新的科学结果。

## 使用限制

代码只生成候选，`deployment_accepted` 始终为 false。谱截断后的数值成功不证明原精确矩阵的秩；有限保护集不覆盖所有输入；原始梯度小不说明独立任务质量提高。F32 端口检查包含 before_k、after_k、after_h 三条行路径，每条各有 3 次 F.linear，完整调用时共 9 次；此静态计数不表示本轮已经执行。它不覆盖 encoder、tokenizer、动作策略、独立 Outcome 或 owner 采用。所有这些身份和验收由外层固定的实验协议继续约束。

研究文件不包含权重、用户数据、账号信息或生产路径；复制本目录运行不会读写现有模型或服务。
