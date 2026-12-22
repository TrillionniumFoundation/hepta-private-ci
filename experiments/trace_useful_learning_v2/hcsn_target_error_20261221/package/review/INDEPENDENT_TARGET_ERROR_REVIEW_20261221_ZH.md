# 保存 HCSN target-error 诊断的独立静态审阅

结论：固定源与保存结果的数学常数、实现对应及结果解释未见阻断性错误。新 target-relative 界可以比此前 baseline-relative 界更紧，但不逐行支配；对两个有效上界取逐行最小值是合法的。此次工作只审公式、代码及保存 SUMMARY，没有重跑 CSV 算术、模型、训练、回归或原任务。

## 1. 审阅身份

| 对象 | 字节数 / SHA256 或 Git blob |
|---|---|
| `analyze_saved_target_error.py` | 15125 B / `3e3bb3df80d30c4dda32dc57f97273e98a60b66845a591556ce8173131d60225` |
| `HCSN_TARGET_ERROR_PROTOCOL_V1.json` | 2498 B / `c8eb0eaf4268954603eaa9bd7dadccb9bd7aa1823ea0622b30203b85c3bfcc69` |
| 保存 `SUMMARY.json` | 5880 B / `48f54a5c5760b27d60f76a68849d5aaad1939cde4f96878172b59c9c7a0c5e6a` |
| 上游 `DIRECT_REALIZATION_BOUND.md` | main 固定 `dc6deeb06c42da6d304a80c97817fe3ef43f577a`，Git blob `481ce7856955435d88375c25b94eed7b0458494d` |

保存 SUMMARY 来自 main `/private/tmp/hepta-hcsn-target-error-d01ae8c518bc-v1/analysis/SUMMARY.json`，通过完整 UTF-8 文件读取核得上述 SHA。实施者给出的原 managed job 为 `1a29bfb789e-d253-7bb8`、exit 0；本静审不重复运行或替代其原始终态记录。全文来源保留在 [上游数学原件](DIRECT_REALIZATION_BOUND.original.md)、[分析源码](analyze_saved_target_error.py)、[协议](HCSN_TARGET_ERROR_PROTOCOL_V1.json)、[保存结果](SUMMARY.original.json)。

上游界已经存在于固定 dc6，不能称作本轮新创。此次应用的输入是历史 absorbing-profile v3 的 1769490 B 原 ZIP（SHA `f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73`）和原 271439 B、1024 行诊断 CSV（SHA `21cdd3fa23acf8c4dea90fc508a81c5a7f3f2ea259f4d8a144dea4164cfaffb6`）；它们不是新的 reflected-comparison 样本。

## 2. 精确实数公式与常数

固定 affine head `z(f)=Wᵀf+c`，任取保存目标 `f_t` 与实际 free feature `f_f`。令 `e=f_f−f_t`、`r=Wᵀe`、`p_t=softmax(z_t)`、`q_t=p_t−e_y`、正目标预算 `D=L(f_0)−L(f_t)>0`。对有限 logits，精确恒等式为

\[
L(f_f)-L(f_0)=-D+q_t^Tr+\mathrm{KL}(p_t\Vert p_f).
\]

KL 的方向必须是 target 到 free，源码使用该方向。由 log-sum-exp 的倾斜概率方差上界，

\[
0\le \mathrm{KL}(p_t\Vert p_f)
\le \frac{(\max r-\min r)^2}{8}
\le \frac{\|r-\bar r\mathbf1\|_2^2}{4}.
\]

最后一步是 `(r_i−r_j)²<=2||r−mean(r)||²`；无需假定局部小误差。另一个有效界是 `L(f_f)−L(f_t)<=max(r)−r_y`。所以源码的

\[
U=-D+\min\{q_t^Tr+\operatorname{range}(r)^2/8,\ \max(r)-r_y\}
\]

确实是上界。与原有效上界取 `min(old_upper,U)` 仍有效；它仅合并同一行的证明条件，不改变候选、目标或评估样本。通过条件为 `U<=0` 时只推出不增；若要严格下降需严格式或显式正 margin。

令 `G=||Wq_t||₂`、`S=max_{i,j}||w_i−w_j||₂`、`S_y=max_j||w_j−w_y||₂`。由 `G rho+S²rho²/8<=D` 得

\[
\rho_H=\frac{2D}{G+\sqrt{G^2+S^2D/2}},\qquad \rho_L=D/S_y.
\]

两式的二次项常数、消去相减的正根形式与代码一致。两个以同一点为中心的充分球的并集就是较大球，所以取 `max(rho_H,rho_L)` 正确。要求 `D>0`、分母非零；若所有 head 列相同，则 loss 与特征无关，不可能有此正目标预算。源码实际检查 `S>0`、`S_y>0` 和全部 `target_drop>0`，未悄悄除零。

这里直接用目标的实际 fixed-head CE drop，不需假设旧方向恰好解了某个线性系统，也不需假设目标严格位于精确求解的 ray。上游关于方向、cap、残差和小步极限的陈述没有被偷换成 absorbing-v3 已满足的额外前提。

## 3. 源码对应与输入边界

源码绑定原 ZIP 和原 CSV 字节；检查 133 个唯一 ZIP 成员、4 候选及原 scale 顺序、固定 256 sample 顺序；以无表头 CSV 读取 target displacement，第一行没有丢弃。原始模型的 166 个 F64 参数中，固定 head 正是最后 90 个值；各候选核对相同 header 和相同 90 值 head。完整模型数值更新没有发生。

目标 logits 保留原 scale 乘保存 displacement，再与保存 baseline logits 相加；同时核原目标记录的 CE change。实际 free logits/label、原诊断中的 CE change、重建 head 及 feature→logit error 关系均检查一致性。没有按 free 或 development 结果重新选择目标，也没有新 solve。

`stats` 用 log-sum-exp 计算 CE/log probabilities，KL 未截断成零；合法的小负浮点残差只在明确容差内接受。`zip(..., strict=True)`、有限值检查和 1024 键唯一性约束与所读固定输入一致。保存 `checked_bound_violations=0` 是程序在 `1e-11*(1+尺度)` 容差下完成后的计数，不是精确或区间算术证书。

## 4. 保存结果支持的解释

| scale | 平均 target drop | 平均 signed linear error | 平均 KL | 实际平均 CE change | 原条件 / 新条件 / 合并条件通过行 |
|---|---:|---:|---:|---:|---|
| 1 | 0.0215793540 | 0.0217543709 | 0.0008783660 | +0.0010533830 | 126 / 129 / 133 |
| 0.5 | 0.0108826688 | 0.0112957324 | 0.0003798301 | +0.0007928936 | 124 / 129 / 132 |
| 0.25 | 0.0054646547 | 0.0057901627 | 0.0001412653 | +0.0004667733 | 128 / 134 / 134 |
| 0.125 | 0.0027381661 | 0.0029464710 | 0.0000470732 | +0.0002553780 | 134 / 137 / 137 |

每组 256 行；实际严格 CE 下降行依次是 145/141/140/140，四个原 `acceptable` 都为 false。新界分别在 204/223/238/250 行更紧，合计 915/1024；不是所有行都更紧。合并条件增加了能被充分条件解释的行数，不能把剩余失败条件行视作必然 CE 上升。

四组平均 signed linear error 已分别超过各自平均 target drop，再加正平均 KL，与四组保存平均 CE 上升一致。这是同一批保存向量的精确恒等式的浮点诊断，不定位为何训练产生该误差，也不证明一个唯一的动力学、可达性或表示瓶颈。KKT/drive residual 仍不能直接当作此处 free-feature error。

所有新的范数半径条件通过数都是 0；这不说明不存在改善样本，因为范数界是保守充分条件。恒等式最大绝对误差约 `6.7654e-16`，feature/logit 关系及 head 重建误差约 `3e-15`；这些记录支持普通 binary64 一致性，没有提供舍入包络。浮点通过计数不能改写为严格形式化数值证明、泛化保证或生产采用证书。

## 5. 工作量与成本措辞

准确措辞是：0 新完整模型/动力学 forward、0 训练/回归解、0 新开发集策略评测、0 候选参数变动；同时确实做了 1280 次 affine-head 重建、1024 次 target logits、2304 次 softmax/CE、1024 次 KL 的保存算术。不能把“0 新完整模型 forward”写成“0 权重乘法或 0 计算”。

保存 body CPU 为 `0.080534` 秒、body wall 为 `0.081201125` 秒；明确不含 Python 启动/import、原工件获取、协议准备和最终 SUMMARY 序列化。这不能拿来与原训练、完整验证或整个会话成本比较以宣称加速。

本静审没有要求重跑当前已足够支撑的保存算术，没有修改原目标、输入或结果。它确认可用的解释边界，而不把已有数学界的复用升级成新的模型正结果。
