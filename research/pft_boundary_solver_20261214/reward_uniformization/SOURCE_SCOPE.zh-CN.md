# 本目录使用的研究来源与审计范围

日期：2026-12-14。本记录说明本目录的判断和新增工作依据，不冒充所有仓库、所有历史分支的逐行独立数学审计。

## 固定版本

| 来源 | 固定提交/对象 | 本次用途 |
|---|---|---|
| `hepta-papers` 有效 PFT 稿 | `05e2d03871cd612af5dfff82461f20d4acd7e1dc`；`JMLR.tex` blob `b6ed2ad02a671ad4461af43672a9954e6b474924` | 核查参数状态、utility、训练初态、终端函数及已有理论范围；保留原标题 |
| `hepta-private-ci` 单输入研究 | `6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3` | 审读 quotient、边界控制、场正则性、token 场、variable projection、recursive utility gradient 和 analytic tangent 文档；定位明确未闭合的 reward 增广尾界 |
| `hepta-private-ci` HCSN 来源包 | `97239878a7f239161a3e7ce0846456b9a621ef0e`；capsule blob `56f916ea0d84eb249debc0bda67359d4adc1ef09` | 提取并哈希固定 `model.py` 与 `population_generator.py`，确定实际 `_flow` 增广结构与原 `_action` 多子步语义 |
| `hepta-papers` R6 研究 | `0662e06ffc428c8f9b1ea5468b65f71853d6a015` | 审读报告、状态表和相关子项目，区分已存在的结构求解、实际历史云实验与当前剩余目标 |
| `theta-theory` 默认头 | `e3eb919b520472808709c55864f42efabb99ab2a` | 读取 `README.md` 与 program 研究入口；README blob `5b402febd8d9c0d6dc3f635f9eec8e464506f007` |
| `NDU` 默认头 | `aa545e6186cf90dca7ad9caa807079ec60ab26d5` | 取得 5,574 项目录树并读取 `README.md`；README blob `d2ba74283b7f28c41148a653ee117c5804c629c7` |

PFT 稿的准确路径与变量证据见 [PFT_VARIABLE_MAP.zh-CN.md](PFT_VARIABLE_MAP.zh-CN.md)。这里没有把仓库稿件称为已经发表的期刊论文；正式发表文献只用于方法背景。

### NDU 与 theta-theory 的结论索引

[NDU 固定 README](https://github.com/TrillionniumFoundation/NDU/blob/aa545e6186cf90dca7ad9caa807079ec60ab26d5/README.md) 明确区分 OR、NDU 理论、ARC/JAC 与当前 NDU-RL 研究，并把 NDU-RL 的同目标、同信息、完整资源预算下超过强普通方法以及采用后的后续收益保留为开放目标。该入口也明确区分调用减少与完整物理时间收益，说明同信息完整递归梯度可与普通方法相同。本次把这些作为原项目自述的进度与限制读取，没有重跑其中的历史 1,258 项工程回归或各研究实验，也没有将它们计为本轮新增验证。其当前算法固定交付入口为 README 链接的 `8375e0a706746ef805912739f08494af636a29c6/NDU-RL/README.md`；这里只登记该索引，不声称已独立读取并复核该子树全部内容。

[theta-theory 固定 README](https://github.com/TrillionniumFoundation/theta-theory/blob/e3eb919b520472808709c55864f42efabb99ab2a/README.md) 的研究对象是从确定性机械轨道导出的物理时间、作用时间、生成元、观察与控制；其当前总入口是 `program/CURRENT_RESEARCH.md`，源码导航是 `program/CURRENT_MASTERS.md`。它把全空间低频识别的否定结果、付费刷新与受限源的正结果分开，并保留有号共同极限、内部作用量等独立问题。该物理/算子研究不因使用 “theta” 名称就等同于 LLM 全参数反演定理。本次读取用于来源辨别与研究入口定位，没有把其 74 份当期稿件或全部作用时钟证明称为已独立复核。

## 避免重新包装已有结果

R6 报告已经记载 Gaussian 参数桥接、有限读出直接求解、实际两宿主读出分片、HCSN 有限未来压缩及两通道不足的可达例。最新 PFT 有效稿也已有最小状态补全、因果行动空间与矩阵 LQ/FBSDE 桥接。它们不能再计为本目录首次补上的理论。

单输入研究的 analytic-tangent 文件明确保留了“累计 reward 增广不是保守 Markov 矩阵”的缺口。本目录针对这项具体缺口补了单步与多子步 reward/JVP 尾界，随后得到直接全局先验表达和一个非交换分段推论。不同于重新枚举普通输入输出不辨识的简单反例，这些结果给出了可运行数值核和已收回的首轮云核验。

相关 R6 报告中的通用 PMP 协态示例不能直接替换原 PFT 的 scalar utility 公式。前者终端通常涉及损失梯度，后者最新正文明确采用 $Y_T=g(X_T)$；两个对象在本目录变量映射中分开。

## 实际覆盖边界

本次取得过 `hepta-papers` 默认分支目录树和 NDU 目录树，并针对后续专题稿与直接相关源码下钻。`hepta-papers` 的默认 `main` 主要用于索引，历史 family 状态不能覆盖最新专题分支；旧 source 分块也不能代替当前有效的展开 `JMLR.tex`。

此处没有声称逐行独立验证 1.7 MB PFT 正文的每个证明，也没有把目录路径数转化为开发完成率。NDU 与 theta-theory 的本次上下文读取不构成其全部历史分支审计。完整项目的仓库盘点、运行时和原生采用情况由主审计另外汇总。

本目录的新“闭合”只在写明的矩阵算子、方向、固定计划与精确算术范围成立。机器舍入的严格包围、原生 HCSN 完整方向链、完整模型学习、同质量分布式效率和开放网络采用仍需独立证据；这几项不能从局部界或云任务成功状态推出。
