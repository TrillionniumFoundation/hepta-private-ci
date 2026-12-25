# 固定 V3 校准族的输出支持限制

日期：2026-12-21。本文件是源码与保存标量的数学推导；没有重新应用校准器、读取新行情、运行模型或拟合任何参数。

## 1. 原公式、原参数与先前工作

所审 `resident_price_calibration_v3.py` SHA256 为 `623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96`。固定 candidate 为 `8fe51f…`、adapter 为 `94a8a2…`、校准 profile 为 `8090d993…`。原函数先仅为求和舍入归一化 raw 概率，再计算

\[
v_k=\pi_k-\alpha\mu_k+\alpha p_k,
\qquad q_k=v_k/\sum_jv_j.
\]

函数拒绝负分量或非法总和，没有分量裁剪和类别专属温度。以下仅考虑函数所声明的有效输入；公共分母为正，故不改变理想实数中的排序。[原函数](bound_sources/resident_price_calibration_v3.py)

原保存参数为 `alpha=0.0397510467570488`、`alpha_max=0.09029649466914888`。标签计数为 `[0,5,8,9,5,4,1]`；理想 Laplace 先验为 `(1,6,9,10,6,5,2)/39`。实际 JSON 中的先验和均值是有限 binary64 值。

此前 `fdd8d91f…` 的 `CALIBRATION_INTERPRETATION_ZH.md` 已给出一般条件：令 `b=pi-alpha*mu`，某类 `k` 在概率单纯形上有机会获胜，当且仅当 `b_k+alpha` 对其余 `b_j` 满足相应的大小与 tie 条件；当时未代入保存均值。本次使用原保存参数的粗有理界得到具体实例结论，**不把这个一般公式称为新方法**。[先前原报告](https://github.com/TrillionniumFoundation/hepta-runtime/blob/fdd8d91f99234e906dad3b14549c9646cbb36965/experiments/weight/laya_price_readout_20261220_4e1f/saved_calibration_20261220_v1/CALIBRATION_INTERPRETATION_ZH.md)

## 2. 对原保存字值的保守推导

令 \(K=\{0,1,4,5,6\}\)。`static_contract_checks.py` 只解码原 JSON 标量，将每个已保存 float 用 `as_integer_ratio()` 转成精确有理数，核对：

\[
0\le\alpha\le\alpha_{max}<91/1000,
\quad \mu_3<41/500,
\quad \mu_k>1/25,
\quad \pi_k-\pi_3<-1/10\quad(k\in K).
\]

这里故意采用 `−1/10`。直接把保存 binary64 先验之差替换成精确 `−4/39` 会忽略先验的表示舍入；那个更紧的界仅适用于理想有理先验。对于所有 \(p\in\Delta_7\)，有 \(p_k-p_3\le1\)，于是

\[
\begin{aligned}
v_k-v_3
&=\pi_k-\pi_3+\alpha[(p_k-p_3)-\mu_k+\mu_3]\\
&<-\frac1{10}+\frac{91}{1000}\left(1-\frac1{25}+\frac{41}{500}\right)\\
&=-\frac{2589}{500000}<0.
\end{aligned}
\]

因此，**固定保存的先验与均值、且系数位于原合法区间时，五个类 0、1、4、5、6 都严格输给 class 3；argmax 只能落在 class 2 或 3。** 这也包含 `alpha=0`。没有声称 class 3 对全部输入恒定获胜。严格负界避开最低索引 tie 规则。

若把先验按理想有理数定义，上述中间项可改为 `−4/39`，得到更紧的 `−150971/19500000`。本文件的主结论使用前一个、直接覆盖保存参数的较松上界。[标量检查器](static_contract_checks.py)；[检查输出](output/STATIC_RESULT.json)

原训练 32 行中 class 2 和 3 合计 17 行。因此这固定校准族在这 32 行上的正确数最多 17；这是**必要计数上界，不是新准确率**。实际已保存结果仍是 9/32，历史 480 为 193/480；没有重新评分。

## 3. 适用边界

- 证明属于使用保存参数精确实数值的理想程序；没有验证全部 binary64 输入的实际执行，也没有把数值余量代替统一浮点舍入证明。
- 新权重如果重新拟合训练均值、系数或先验，必须重新推导。这里没有证明所有未来 V3 候选都只输出两类。
- 只改原 `alpha` 本身不能成为合规的新候选。实际 V3 验证器要求系数等于原二次目标的固定闭式解，并核对训练 forward receipt；给定均值下的区间放宽只是数学上界族。
- 原 W1/W3 上界证明的是 raw 评分器 top1 的必要限制；校准可以改变 raw argmax，不能把 raw 的 `1/7/18` 上界与这里的 `17/32` 直接取最小，冒充校准后联合上界。
- 此限制没有识别交易收益、Call/Put 状态、执行价格或 NDU 金融目标。它只定位现有 PRICE 概率接口的一种固定表示限制。

## 4. 独立数学复核

HIA 审查线程只读复核了 `p_k-p_3<=1`、五类先验差、公共正分母与理想有理先验的负上界，明确要求保存值另做精确包围，并要求不宣称 F64 全域已验证。此稿据此改用保存字值可直接验证的 `−1/10` 先验差界。原文字反馈见 [独立审阅记录](INDEPENDENT_MATH_REVIEW.zh.md)。
