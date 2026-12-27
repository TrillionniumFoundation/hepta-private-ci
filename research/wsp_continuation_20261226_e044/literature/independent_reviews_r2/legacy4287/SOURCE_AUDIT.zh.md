# 旧 4,287 参数 encoder-BP 的真实支持与新实验边界

## 可复核结论

旧 `e16e/full_bp_baseline` 已经做过真实的手写 reverse-mode：每一步重算 tanh encoder 并反传，4,096 步 Adam。不能把后续 encoder 训练描述为首次尝试。

它的支持却不是原 E6 的完整 4,324 参数网络。旧支持是 **4,128 个共享 encoder 参数 +147 个原 continuation 参数 +12 个新增 risk 系数，共 4,287 个词**。原 Belief 第四输出行及偏置没有训练，最终 terminal 决策使用固定 learned-law posterior 和解析 risk shift，未使用原网络的 sigmoid Belief。

本次从固定提交 `67221fa3731fb8c7ab0ac6faf2f7efea988533da` 只读原源码与公开元数据，未读本轮 v6 数据、旧训练数组或 checkpoint，没有拟合和新评估。详细源身份列于 JSON。

## 支持、解码与写回

| 对象 | 旧 4,287 合同 | 原 4,324 全网络合同若另做实验 |
|---|---|---|
| 共享层 | `w1[48,85]`、`b1[48]` 均训练 | 同样属于训练支持 |
| Continuation | 原 `w2[:3]`、`b2[:3]` 147 词 | 同样属于训练支持 |
| Belief 行 | 49 词保留，但共享层变动使原 Belief 函数一般会变 | 可训练这 49 词，须使用并评价原 sigmoid decoder |
| 新增特征 | 每路 4 个 risk 特征，共 12 个外部系数 | 若保持原结构应没有这些外部词 |
| Terminal | 固定 posterior 的 \(\pm(2p-1)-\rho/A\) | 原 Actor 的 \(\pm(2\sigma(f_B)-1)\) |
| 参数文件 | 原 gzip 中写回四个 slice，加 96 字节 risk sidecar | 应独立冻结完整原结构写回合同 |
| 目标 | 冻结 teacher action 对的加权平方 hinge | 需要明确新的损失，不能自动称为 NDU 可微优化 |

`core.py` 的 `SHAPES` 和 `NAMES` 明确给出五块。前向为

\[
h=\tanh(XW_1^\top+b_1),\qquad
q=hW_{2,0:3}^\top+b_{2,0:3}+ZC^\top.
\]

四个额外输入是 canonical fee、remaining_tick/6、\(\rho/A\)、\(A\)。固定 Actor.represent 产生原 85 个输入，其 renewal tables、confusion 和物理状态 charges 未被修改；手工梯度只穿过这里的 tanh 和线性输出，并不训练解析状态传播算子。

`run.py` 确实把训练后的四个原网络 slice 写入完整 checkpoint JSON，再 gzip；原第 4 行、偏置及非 network 字段保留。12 个新增系数写在 `RISK_COEFFICIENTS.f64le`，只拿 gzip 重跑原 Actor 不会复现该完整实验策略。

后续 `full_bp_evaluation/evaluate.py::all_actions` 用 materialized checkpoint 调用原 Actor.predict，取其前三个 continuation 输出，再加 risk sidecar 并应用解析 terminal decoder。它另外与 `core.decode` 对照舍入差异。这里原 Actor 的 continuation 是权威值，但最终策略仍不是原 Actor 全部输出的未改写 argmax。缓存 physical state 的输出复用到费用增广状态也不等于每个增广状态重新完整前向。

## 目标与预算的原始证据

原数据为 177 个已暴露开发世界中的 1,052 个 teacher-support 状态、2,765 个合法 action-pair 约束。损失是

\[
\sum_i w_i\max\{b_i-c_i^\top(q_{\rm new}(s_i)-q_{\rm parent}(s_i)),0\}^2,
\]

margin 为 \(2^{-20}\)，没有额外 regularizer。每个世界约束总权重为 \(1/177\)。初始化为原 E6 网络词和零 risk 系数，因 decoder 已更换，其实际零改动策略是 zero159 analytic-terminal parent，不是原 E6。

4,096 次全批量 Adam 的步长 0.01，动量 0.9/0.999，epsilon \(10^{-8}\)。每步联合位移投影到

\[
R=\frac{708199901541993}{1125899906842624},
\]

使用 \((1-2^{-40})\) 浮点收缩余量；最终对已保存各词相对基线的精确 Fraction 差检查总平方范数。不是为每个 tensor 分别给同一半径。

原协议硬 CPU 240 秒、软 238 秒、wall 600 秒、单 CPU、2 GiB 地址空间。公开原回执记载 1 次成功、0 次失败重试，fit CPU 5.542640973 秒，总 CPU 10.865969008 秒；所有 4,287 个词均改变。最终 surrogate loss 0.0013108783936485685，初值 0.0056285508236391954。这些都是旧运行数据，不是本次运行或新 NDU 改善证据。

## 对下一次比较的约束

原 4,324 参数、原 decoder 的 reverse-mode 有新的支持和部署语义边界，但必须说明与旧 4,287 的差异；不要以更名制造“首次完整训练”。若比较直接编辑与 BP，应独立固定同一参数域、真实 decoder、共同损失、范数、数据暴露和完整成本账本。闭式 147 头部求解与非凸 4,324 参数训练分别回答不同问题。

`regret_programming` 是另一个 159 维实验，其原回执 `new_model_backward_calls=0`。报告把 4,287 基线与 regret 结论放在相邻段落，不意味着 regret 本身重跑了 encoder BP。

## 固定来源

- [core.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67221fa3731fb8c7ab0ac6faf2f7efea988533da/research/wsp_action_programming_20261225_e16e/full_bp_baseline/core.py)
- [PROTOCOL.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67221fa3731fb8c7ab0ac6faf2f7efea988533da/research/wsp_action_programming_20261225_e16e/full_bp_baseline/PROTOCOL.json)
- [run.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67221fa3731fb8c7ab0ac6faf2f7efea988533da/research/wsp_action_programming_20261225_e16e/full_bp_baseline/run.py)
- [RESULT.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67221fa3731fb8c7ab0ac6faf2f7efea988533da/research/wsp_action_programming_20261225_e16e/full_bp_baseline/RESULT.public.json)
- [evaluation source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67221fa3731fb8c7ab0ac6faf2f7efea988533da/research/wsp_action_programming_20261225_e16e/full_bp_evaluation/evaluate.py)
