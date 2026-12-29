# 连续 NDU：参数梯度与外部 CE 约束

本目录是 2026-12-25 持续研究中的独立数学交付。它承接共同常数 A 的连续时钟理论和 CE 承诺预算理论，证明光滑 encoder、受控 diffusion、可微 Markov policy、generator 与 terminal head 的完整参数导数链。

- THEORY_ZH.md：完整假设、差商证明、线性切向 BSDE、积分因子、物理伴随、独立外部 CE 梯度、约束接口及条件误差界。
- TRAINING_INTERFACE_ZH.md：实现作用点、身份与可见信息合同、费用/有限近似边界及下一资格所需问题。
- PROVENANCE.json：固定项目和 primary literature 来源、实际存储和执行状态。
- SOURCE_MANIFEST.json：以上文字成员的长度、SHA256 和 Git blob SHA。

主定理固定 A>0，不随参数、状态、时间或动作变化；A=0 另述。附录仅对正区间内的参数化全局标量 A 给出必须增加的导数项，不覆盖 state-dependent A。

本次新增模型调用、数据/媒体读取、训练、数值实验与资格均为 0。文件操作和打包不是科学执行。论文基础归于原作者，项目已有理论和已完成四网格保持原 pin；本目录不为旧结果新增未经执行的参数梯度结论。下一科学实现仍须完整源码与协议发布后另行授权。

Git 由 root 统一发布。本目录属于已授权现有 hepta-private-ci 项目工作，按现有项目存储例外保存在 ROG 和 Git 发布载荷；不捏造 Library 上传回执。
