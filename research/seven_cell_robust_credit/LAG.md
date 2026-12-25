# 新增直接读出，延迟混合仍难收回双路费用

[预先规则](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b0657161e3b385ad89dfd9670ffd62831c4399f9) · [开分前的模型和代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/984dd6ec7ac80e8c0b18df028f643c999eee4b9c) · [逐源结果](lag_score.json) · [价格、切换次数和在线结果](LAG_BUDGET.md)

上一轮的[可达范围](ENVELOPE.md)表明只改记忆门不够。本轮加入直接读出，让延迟反馈改变 PRED 混合权重。24 源有 2,261 个 C 时点，1,477 次相邻连续权重变化。按调用收取费用后，对冻结单路只赢 5 源。提前决定是否启用的备选机制选择 5 源，只有 3 源胜出。**没有通过预先提出的四项主比较。**

| 主程序减对照 | 胜、平、负 | 来源等权均差 | 最坏差 |
|---|---|---:|---:|
| 直接 D | 5、0、19 | −0.100600 | +0.31276 |
| 事件 E | 14、0、10 | −2615.238171 | +0.15081 |
| B 计费选择的较优单路 | 5、0、19 | −0.106170 | +0.31276 |
| B 固定权重混合 | 7、2、15 | −0.186418 | +0.06262 |

负均差与低胜率同时成立。相对已选单路的差值中位数为 +0.029065，主要改善来自 aus_production、gas、USProdIndex。事件对照的均值极受 usa_tradegdp 影响，不宜用作广泛有效的证据。B 的端点选择有 19 项直接、5 项事件。主程序在 C 计入 14,097 次调用，同阶段 B 所选端点为 1,605 次。直接中的 EMA 也计价。费用已覆盖两条流和两次混合，未包括宿主分数运算、记账、进程和存储时间，不能推断端到端价格优势。

## 在线信息和误差证明

令 \(u\) 为事件流比例，\(f_i(u)=a_i u^2-2b_i u+c_i\) 是两时距预测的真实归一化损失，\(a_i\ge0\)。固定中心 v 由 B 产生。每个 C 时刻 i 使用

\[
 w_i=\Pi_{[0,1]}\frac{v+\sum_{j\le i-4} b_j}{1+\sum_{j\le i-4} a_j}.
\]

[顺序执行](lag_control.py)只接收当前观测，把前一时刻的短期结果填入未决表。等另一时距到达后才累加系数。对 2,357 个时点逐步序列化和恢复，包括 96 个结尾只结算的时点。每个时点重新从可见前缀计算的权重完全一致。这里用内存中的序列化对象测试恢复，持久化 Rust 读写另见[写入来源](ORIGIN.md)。

令 \(z_i\) 也纳入至 i 的所有结果，\(B_i=\{\max(0,i-3),\ldots,i\}\)，\(H_i=1+\sum_{j\le i}a_j\)。在原投影最优点 \(w_i\) 处，用一阶最优条件与完整二次式的强凸性可得

\[
 |w_i-z_i|\le \min\left(1,\frac{|\sum_{j\in B_i}(a_j w_i-b_j)|}{H_i}\right)=D_i.
\]

具体地，原问题梯度沿 \(z_i-w_i\) 非负。完整问题在 \(z_i\) 处沿反向也非负。相减并使用斜率 \(2H_i\) 即得该式，投影到边界同样成立。令 \(V_i=\min_u[(u-v)^2+\sum_{j\le i}f_j(u)]\)。把 \(z_i\) 代入上一期给出 \(f_i(z_i)\le V_i-V_{i-1}\)。于是对任意固定 \(u\in[0,1]\)，

\[
 \sum_i(\widehat f_i-f_i(u))
 \le (u-v)^2+\sum_i 2\max(|b_i|,|a_i-b_i|)D_i+\sum_i R_i .
\]

若两个端点某时距的 Q24 整数为 d、e，实际输出相对连续混合的误差至多 \(\epsilon=|d-e|/(8192\cdot 2^{24})+1/(2\cdot2^{24})\)。对每个预测的连续残差 r，将 \(\epsilon(2|r|+\epsilon)/(4s)\) 跨两时距相加即为 \(R_i\)，s 是训练归一化量。[逐点复核](lag_theory.py)还检查更紧的 \(V_T+\sum_i[f_i(w_i)-f_i(z_i)]+\sum_i R_i\)。各来源均成立。该界是对相同双路条件的路径比较，随输入而变。相对廉价端点必须加上额外费用。usa_tradegdp 的每时点宽界超过 62,000，不能把成立的上界解读成小误差保证。

## 原生结果与复现

[新 HIA 核](lag_blend.hepta)对偏移 \(2^{48}\) 的有符号整数做凸组合。两个非负乘积的和至多 \(2^{61}\)。对偏移前的结果为负时加 2,047，否则加 2,048，再右移十二位，严格实现半格远离零。[独立清单](lag_kernel.json)记录了 897 字节机器码，加载后比较实际内存。遍历九种边界输入的全部配对和每个可用权重，共 331,857 项，另拒绝六项非法输入。现阶段权重估计和大整数算术在宿主完成。候选 21 库和本次额外读出分开固定。

以[候选](CANDIDATE.md)重建 image21，用 `artifact_set.build_pinned` 构建 laglib，源、目标和导出均为 `lag_blend`，参数数目 3，ELF 摘要见 `lag_control.BINARY`。按 [route_inputs.json](route_inputs.json) 校验源文件。执行 `python3 lag_fit.py image21 laglib csv work/lag`，输出应为 [lag_lock.json](lag_lock.json)。保留 work/lag 的模型，执行 `python3 lag_score.py 5400a6ccee23ec45224edb57a8e7ced4af40bdea07457906822b4ce5bf98ef99 image21 laglib csv work/lag`。比较每源轨迹与完整计量，包括所有对照重放的调用。
