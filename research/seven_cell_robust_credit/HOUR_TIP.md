# 最新主干复核，综合分数与平均收益为什么方向相反

[上次全树](DEC26_JOINT.md) · [本次核算](hour_tip.py) · [逐项数值和清单摘要](hour_tip.json) · [Direct 与 Adam 的原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/comparison/E6_Direct_Adam_Comparison_20261226_ZH.md)

**主干增加了学习与停止决策的证据。没有改变宿主权限、七类接口或 HIA 源码。** 从 [26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26eb2d635916be55600fdd1c47cc4d07d24e2805) 到 [d2760e51](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4) 增加 11 条路径。接着 [8308c431](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8308c4311be34fd59997d52ecc6ed3e7db662fb5) 增加 29 条，修改该研究的说明。第一次抓到最终新增对象时，中间版本的说明缺少一个文件对象。单独取回并按 Git 身份复核两个提交后，重新完整读过 20,626 条路径、19,647 个不同文件对象，路径展开 339,789,016 字节，唯一内容 333,067,182 字节。累计 Rust 6,970 路径，HIA 30 路径。逐份解析新增 13 个 Python 和 21 个 JSON。研究分支的实验另列。

## 对综合指标的重新分解

新研究在 1,386 个训练支持状态上比较 Direct 和固定投影 Adam，共享同一 49 维头部修改族。两者都改变相同的两个停止动作，权重不同。原文报告的新留出含 128 对 IID/OOD 世界。下面从[仓库发布的有效数字区间](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/holdout/EMPIRICAL_POOLED_ENCLOSURES.json)直接读取有理数端点，重算 18 组各四个差值，核对方向和综合指标恒等式。未调用原作者的核算脚本，也没有取得私有世界与模型重跑前向。

成本和尾部风险使用父代减候选的方向。$J=\mu-R/4-pN$，R 为完整混合分布损失的 CVaR95，p 为一次调用的价格。下列数字按原 p=0.01，列出合并样本上的实际贡献。表中舍入只为显示。

| 评价方式与对比 | 平均收益差 | 风险贡献 | 调用贡献 | 综合差 |
|---|---:|---:|---:|---:|
| learned，Direct 对 E6 | −0.00262330 | +0.00392179 | +0.00205574 | +0.00335423 |
| independent，Direct 对 E6 | −0.00279272 | +0.00390916 | +0.00205544 | +0.00317189 |
| learned，Adam 对 E6 | −0.00251314 | +0.00153369 | +0.00097172 | −0.00000773 |
| independent，Adam 对 E6 | −0.00250975 | +0.00160763 | +0.00097187 | +0.00006975 |
| learned，Direct 对 Adam | −0.00011017 | +0.00238811 | +0.00108402 | +0.00336196 |
| independent，Direct 对 Adam | −0.00028297 | +0.00230153 | +0.00108357 | +0.00310213 |

Direct 对 E6 在不计调用成本时仍有正的综合差，分别约 0.00129849 和 0.00111644。Adam 两种评价的综合差过零点分别约为每次调用 0.01007954 和 0.00928229。给定风险系数，这直接来自 $-(\Delta\mu+\Delta R_{\rm saved}/4)/\Delta N_{\rm saved}$，分母严格为正。程序按分子与分母四种端点组合算区间，宽度小于 $10^{-20}$。原价格介于两者之间，故 Adam 的综合差会改变符号。此次分析保留原价格和原验收条件。

## 为什么不能只靠降低采用概率修复

记 $r,s$ 为在抽取任务前独立随机选择完整 Direct、Adam 的概率，其余选择 E6。混合策略均值精确等于各策略均值的加权和。对每种评价分别从父均值下端点减去子均值上端点，可得严格正的差值下界。两种评价共同有

$$
\mu_{\rm mix}-\mu_{\rm E6}\le -0.00262330 r -0.00250974 s.
$$

系数均向零保守截断。任何非零随机切换概率都会破坏这批合并样本上的平均收益不退。该证明不要求 CVaR 对混合线性。它不涵盖根据当前状态切换、逐层插值或重新训练，也不能给出未来总体的下界。18 组固定样本中仅 OOD 的 Direct 对 Adam 两项通过四指标联合要求，[有限样本审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/holdout/INDEPENDENT_SUMMARY_REVIEW.json)报告 0/18 通过。

**对下一代的约束。** 让 PERC、MEM 记住被证明可修改的时刻和任务条件，PRED 分开输出期望质量、风险和成本。只有可验证条件成立，CTRL 才能提议切换。ACT 应能明确恢复原来的动作。VERIFY 对未授权的时刻检查原行为不变，另用新留出核对有授权的变化。LEARN 保存提案和拒绝原因。只改变整模型的切换概率无法应对这里的反例。七类职责仍足以表达这项改动，现有证据不支持全局修改共享权重或替代 V8。

复核需要本地对象库包含上述三个版本的树及最终主干全部文件对象，还需中间提交单独一版说明。执行以下检查。

~~~bash
set -euo pipefail
python3 -B -S hour_tip.py "$OBJECTS" | cmp - hour_tip.json
~~~
