# Learned STOP lift 独立审查

日期：2026-12-08。审查未修改源文件，未运行神经模型、随机抽样或优化器。结论：在文档声明的共同动作系数、严格正 lift、固定 transition/terminal payoff 条件下，无数学阻断；最终纯 Fraction 参考已完整独立复跑一次，与原结果逐字节相等。

## 审查身份

| 对象 | SHA-256 |
| --- | --- |
| `LEARNED_STOP_HARMONIC_LIFT.zh-CN.md`，118 行 | `5951c4c100afdd25e2f64f323c7cbbbc5bb0545178901429b4a2db637d6d2eaf` |
| `learned_stop_harmonic_reference.py`，244 行 | `2bb5b9cbb18507661f53e771f02e2cb25ed6ad7bfe3fe45de3d2c3bda37669eb` |
| Dual/输出工具依赖 `tilted_actor_path_reference.py` | `3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99` |
| 双方完整结果，68,830 bytes | `fc90fac1b4240645cbf43a99da5a7622202cc6b953f423a6c263b8e01b33a201` |

独立输出为 `learned_stop_harmonic_control_independent_results.json`。原输出为 `learned_stop_harmonic_reference_results.json`。执行后直接比较完整 bytes，且 source/依赖仍为上述身份。

## 数学结论

1. `W_stop=(F−i)/β` 在 `F>i,β>0` 时为合法正值，并使纯 STOP 的同一聚合器值恰为 `F`。未转换 STOP 值的 `8/5→13/10` 例会逆转与 `3/2` continuation 的动作选择。
2. 共同动作无关的 `i,β` 下，声明的联合概率混合对 reciprocal denominator 线性，单行最大值可由纯动作取得；单调反向归纳连接原纯控制 Bellman 的最优值。有限正 softmax 仅可逼近顶点，文档没有把有限训练说成全局最优。
3. lifted STOP 是有 score 的 edge：存活且接受时，必须先计入其负 actor score，再进入固定值吸收后继。flow-induced kill 则没有返回 edge，也没有该 score。源码的 `child=None` 分支正确保留前者。
4. `[1,2]` 原 utility 在 `i=β=1/2` 时产生 `[1,3]` 的 lifted STOP 区间。原采样 acceptance、cap tail 与固定 STOP 的 `8/9` 特殊占用常数不能照搬。参考使用 `m=1,M=3`，检查了对应 `3` 与 `(2/3)^R` 界。
5. 随机交付需要先定义当前信息下的条件停止效用 `F`；逐样本把 `G` 变换再平均会改变目标。另用独立 Fraction 算式核到 `G∈{1,2}` 等概率时，正确 `F=4/3`，错误 samplewise lift 为 `5/4`。
6. `F−i` 的正 margin 对 lifted log-error 控制必要。`F,Fhat∈[1,2],i=1/2` 时 `|log What−log W|≤2|log Fhat−log F|` 由导数 `F/(F−i)≤2` 成立。正值 parametrization 不自动带来该校准。

## 实际独立执行与局限

一次完整复跑核对 16 个有限模型、2 个 actor 方向、11,664 个完整纯 Markov 策略、384 个 capped phase rows；全部通过。依赖文件已在运行前核 SHA，输出另写 create-only 文件，没有复用根代理的运行结果代替本次执行。

文档准确限制为一种与纯 Bellman 最优值一致的随机策略松弛；它没有声称等同于所有随机 STOP 偏好，也没有将离散动作抽签等同于模态连续资源分配。

尚未覆盖 native 条件 STOP critic 校准、hidden-target posterior/feedback law、实际媒体交付成本或动作相关 `i_a,β_a`。当前理论不是这些原生 gate 已通过的证据。详细执行身份和独立随机交付反例保存于 `LEARNED_STOP_CONTROL_INDEPENDENT_REVIEW.json`。
