# 从 e470 原训练摘要恢复图像充分矩的严格区间

## 1. 结果与来源

固定 e470 原执行保存的 **train original/silence** 摘要，在明确的 binary64 两遍方差算术模型下，可从混合均值、方差及 64 个语音损失，为图像常量的一阶、二阶矩建立窄的严格区间。端点用精确有理数计算；小数向外舍入。

图像在原 128 等权原子中的贡献记为
\[
A_I=128^{-1}\sum_{i=1}^{64}y_i^I,\qquad
B_I=128^{-1}\sum_{i=1}^{64}(y_i^I)^2.
\]

| 算术条件 | 后续同缓存合法调用可用的 \(A_I\) | \(B_I\) | 图像矩单独造成的 \(U\) 误差上界 |
|---|---|---|---:|
| 每次均 round-to-nearest | \([-0.15879959571187447,-0.15879959571186652]\) | \([0.05089844868017591,0.05089844868018049]\) | \(5.589\times10^{-15}\) |
| 任意 IEEE 正确舍入方向，允许调用间变化 | \([-0.15879959571187872,-0.15879959571186217]\) | \([0.05089844868017176,0.05089844868018459]\) | \(1.173\times10^{-14}\) |

完整分子、分母及 65 位向外小数见 RESULT_SAVED_TRAIN_MOMENTS.json。保守版本含两次跨调用舍入桥，没有代换旧 Torch 原子。计算未运行模型、读取私有 tensor、拟合、解逆根或用 validation/test 选参数。新的头优化和稳定收益仍须实际执行。

原记录声明 NumPy 2.3.5，但没有认证原 NumPy 二进制、构建标志及浮点环境。本稿提供**固定源码算术模型的数学包络和保存记录的精确计算**；结果中 original_numpy_binary_or_fp_environment_attested=false、source_mathematical_bound_only=true。本轮 64 个图像原子的逐位值仍未恢复。

源文件固定在 hepta-private-ci 提交 3a17a043393dd6f9612f8a1f7d9f85effc7ec86b：

| 文件 | 身份 |
|---|---|
| run_rank8.py | blob 469335026b89f742590dc349b6cd3175c13ebbb9；SHA-256 4d3537d074197b23b3bd4eff975f121ae858f3464d73c2de61720c48122bc175 |
| readout_math.py | blob 0987ba4c341b158a44becfc67d53346259abd2fb；SHA-256 b2b6146d90382a54464cedd4c77fa161d554a383ff607e5b87635e2bf2fa8d48 |
| SOURCE_FREEZE.json | SHA-256 e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4 |
| RESULT.json | blob 3cc69921a1586b1c632e524e887923752275ba68；87,269 B；SHA-256 16cb14c779dc1c69e96eecaa6d952d90a01680631f041ed821ecd774c1b74d92 |

[run_rank8.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a17a043393dd6f9612f8a1f7d9f85effc7ec86b/research/ndu_portfolio_continuation_20261229/speech_speakerfold_rank8_20270101/run_rank8.py) 将同一 image_losses 缓存传给两组摘要。[common_value](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a17a043393dd6f9612f8a1f7d9f85effc7ec86b/research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101/readout_math.py) 每次重新形成 continuation。非负 MSE 和原支持门保证成功调用的 \(N=128\) 个实际原子满足 \(y_i\in[-4,-1/4]\)。

[NumPy v2.3.5 _methods.py](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/_methods.py)，blob 21ad7900016b5f97f3c084ea21829dfa7b62de98，给出当前 float64 输入、ddof=0 的两遍方差过程。[最新原子恢复审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/133def8df6bf28af86644ea953d97e3d25f11768/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/image_atoms_recovery_and_task_audit_20270101/ORIGINAL_IMAGE_ATOMS_RECOVERY_ZH.md) 明确旧 Torch 原子不能代替本轮 NumPy 原子，并提出聚合矩桥义务；本稿处理这项义务。

## 2. 算术前提与无下溢条件

基本加、减、乘法按 binary64 正确舍入。归约是每项恰好出现一次的加法树，不引入其他运算。128 项中，每项到根至多经过 127 次非平凡加法。令
\[
\gamma_k(\varepsilon)=\frac{k\varepsilon}{1-k\varepsilon}.
\]
RN 取 \(\varepsilon=2^{-53}\)；覆盖 IEEE 正确舍入方向取 \(2^{-52}\)。至多 \(k\) 个相对误差因子的乘积偏差由 \(\gamma_k\) 控制，无需假定特定 pairwise 顺序。

原子与计算均值都在 \([-4,-1/4]\)：子树的常量支持端点和可精确表示，正确舍入的单调性保留界。区间内 binary64 数是 \(2^{-54}\) 的整数倍，非零精确残差至少 \(2^{-54}\)，其舍入后平方至少 \(2^{-108}\)。除以 128 后仍在正常范围；零值精确，各总和远离溢出。因此除以 128 的二进制缩放精确，方差链没有隐含的 subnormal 误差。替代算法、低精度累加、重复/遗漏项及未绑定自定义 ufunc 不属于此算术模型。

## 3. 均值和两遍方差的反演包络

将实际 binary64 原子作为精确实数，令
\[
\mu=128^{-1}\sum_i y_i,\qquad v=128^{-1}\sum_i(y_i-\mu)^2.
\]
保存的小数先恢复到原 round-trip binary64 字，然后按有理数处理。由于原子同号，外部均值 \(\widehat m=\mu(1+\theta)\)、\(|\theta|\le\gamma_{127}\)，故
\[
\boxed{\mu\in M=
\left[\frac{\widehat m}{1-\gamma_{127}},
\frac{\widehat m}{1+\gamma_{127}}\right]\cap[-4,-1/4].}
\]

方差内部另算均值 \(c\)，不要求它与外部均值逐位相同。取
\[
|c-\mu|\le E=\gamma_{127}\max_{m\in M}|m|.
\]
恒等式
\[
128^{-1}\sum_i(y_i-c)^2=v+(c-\mu)^2
\]
保留了内部均值误差的非负平方。减法误差在平方中出现两次，平方运算再引入一次误差，加上至多 127 次归约因素，总共 130 个因子。因此
\[
(1-\gamma_{130})[v+(c-\mu)^2]\le\widehat v
\le(1+\gamma_{130})[v+(c-\mu)^2],
\]
于是
\[
\boxed{v\in V=
\left[\max\!\left(0,\frac{\widehat v}{1+\gamma_{130}}-E^2\right),
\frac{\widehat v}{1-\gamma_{130}}\right].}
\]

每个保存语音损失字 \(\ell_i^S\) 在已观察正常范围内乘 \(1/2\) 精确。RN 下精确恢复
\(s_i=\operatorname{fl}(-1/4-\ell_i^S/2)\)；任意方向下用精确表达式两侧相邻 binary64 给区间 \(S_i\)。参考量化器通过整数除法、余数和 ties-to-even 求端点，仅用于本次受限正常数范围，不是通用全域 IEEE 实现。定义
\[
A_S\in128^{-1}\sum_iS_i,\qquad B_S\in128^{-1}\sum_iS_i^2.
\]
区间运算得到
\[
\boxed{A_I\in M-A_S,\qquad B_I\in V+M^2-B_S.}
\]
与物理支持 \(A_I\in[-2,-1/8]\)、\(B_I\in[1/32,8]\) 取交。矩之间未被假定独立；区间是包含相关真值的外包络。

## 4. 跨调用舍入桥与区间交集

共用缓存的是 image_losses；common_value 每次会重新形成图像原子。允许两次调用改变舍入方向时，不能直接把两个图像原子字当成相同。

两次成功调用均落在 \([-4,-1/4]\)。同一个精确减法表达式的两个正确舍入结果，相差至多该区间内最大的相邻间隔 \(d=2^{-51}\)。因此
\[
|A_I^{(1)}-A_I^{(2)}|\le(64/128)d=2^{-52}=:\kappa_A,
\]
\[
|B_I^{(1)}-B_I^{(2)}|\le(64/128)\,8d=2^{-49}=:\kappa_B.
\]
其中平方差使用 \(|y^2-z^2|=|y-z||y+z|\)、\(|y+z|\le8\)。

以 original 调用为锚：先将 silence 的矩区间分别扩张 \(\pm\kappa_A,\pm\kappa_B\)，再与 original 区间求交。供未来同缓存合法调用使用时，将交后的锚区间再扩张一次相同桥界。RN profile 两次均为 RN，桥界取零。后续调用仍须使用同一缓存代际并通过原支持门；改变模型、输入或 image_losses 应重新绑定。

代码输出 original_call_A/B 与 reusable_image_A/B，保留两种用途。其保守版本可用区间宽度分别不超过 \(1.655\times10^{-14}\)、\(1.282\times10^{-14}\)。

## 5. 对原目标和梯度的可组合误差预算

固定一个合法图像 law，以其 binary64 原子作为精确常量，沿用现有连续 frozen-head 目标。浮点求值的误差属于实现误差，另计。

设可用矩区间中点为 \(\widehat A,\widehat B\)，半宽为 \(\delta_A,\delta_B\)。对固定合法语音贡献 \(a_S,b_S\)，
\[
\mu=A_I+a_S,\qquad v=B_I+b_S-\mu^2,
\]
\[
\widehat\mu=\widehat A+a_S,\qquad
\widehat v=\max(0,\widehat B+b_S-\widehat\mu^2).
\]
向非负轴投影不扩大相对真实 \(v\ge0\) 的误差。局部可取
\[
\epsilon_v=\delta_B+2|\widehat\mu|\delta_A+\delta_A^2.
\]
在 \(\mu,\widehat\mu\in[-4,-1/4]\) 上，也可统一取
\[
\epsilon_v=\delta_B+8\delta_A.
\]

本次实际矩盒还可直接证明中点具有正的图像条件方差：其 \(A\in[-159/1000,-158/1000]\)、\(B\ge127/2500\)，故
\[
B-2A^2\ge238/10^6>0.
\]
任意 64 个等权语音原子贡献满足 \(b_S\ge2a_S^2\)，于是
\(B+b_S-(A+a_S)^2\ge(B-2A^2)+(A-a_S)^2>0\)。
通用实现仍可保留非负投影；不能假定任意其他矩盒中点自动物理可行。

原系数必须使用实际 binary64 字：
\[
\beta=\operatorname{F64}(0.1),\quad
a_H=\operatorname{F64}(1.02),\quad
\lambda=\operatorname{F64}(0.005),\quad m_H=a_H-\lambda>0.
\]
对相同费用 \(C\)，原目标为
\[
F=\mu-\beta(\sqrt{1+v}-1)-C,\qquad H(U)=a_HU+\lambda\log\cosh U.
\]
平方根在 \(v\ge0\) 上导数至多 \(1/2\)，且 \(H'\ge m_H\)，因此
\[
\boxed{|F-\widehat F|\le\epsilon_F=\delta_A+\frac{\beta}{2}\epsilon_v,\qquad
|U-\widehat U|\le\frac{\epsilon_F}{m_H}.}
\]
表中 \(U\) 误差由此用精确有理数算出。它只计图像矩；新的 speech masked MSE、tanh、folded head、逆根、LP 和费用误差均须另计。

原风险目标对语音原子的解析权重为
\[
q_i=\frac1{128}\left(1-\beta\frac{s_i-\mu}{\sqrt{1+v}}\right).
\]
用 \(\widehat\mu,\widehat v\) 在同一公式中算 \(\widehat q_i\)，有
\[
|q_i-\widehat q_i|\le\frac{\beta}{128}
\left(\delta_A+\frac{|s_i-\widehat\mu|}{2}\epsilon_v\right).
\]
这是原解析权重的近似式；若对另一个截断目标做自动微分，需要另核其梯度是否相同。

设 \(D_{ij}=\partial s_i/\partial\alpha_j\)，则图像矩造成的梯度误差满足
\[
\epsilon_{g,\infty}\le\max_j\sum_{i=1}^{64}\frac{\beta}{128}
\left(\delta_A+\frac{|s_i-\widehat\mu|}{2}\epsilon_v\right)|D_{ij}|.
\]
对末层 logits 的凸组合 \(z_i(\alpha)=\sum_j\alpha_jz_i^{(j)}\)，原 masked tanh/MSE 给出
\[
|D_{ij}|\le\frac2{L_i}\sum_{t<L_i}|z_{it}^{(j)}|.
\]
原 hidden/head 接线一旦给出可认证 logits 或其界，上式即可成为具体数值预算。本文没有读取这些 tensor，也没有产生实际方向或梯度数值。

在既有合同规定的凸域 \(K\) 内，真实 \(F\) 凹且 \(K\) 为 simplex 子集，\(\ell_1\) 直径不超过 2。令当前点为 \(w=\alpha\)，并明确采用差距上界
\[
\widehat G\ge\max_{a\in K}\widehat g\cdot(a-w).
\]
如果线性求解器保存的是 \(L\ge\max_{a\in K}\widehat g\cdot a\)，应取
\(\widehat G=L-\widehat g\cdot w\)，保留当前点内积。于是
\[
F(\alpha^*)-F(\alpha)\le\widehat G+2\epsilon_{g,\infty},
\]
\[
U(\alpha^*)-U(\alpha)\le
\frac{\widehat G+2\epsilon_{g,\infty}}{m_H}.
\]
这里应将其他梯度算术误差一并加入 \(\epsilon_{g,\infty}\)，并为 \(\widehat G\) 保留实际 LP/可行性资格。本文交付图像常量误差这一项，没有完成新的求解器或最优头。

## 6. 实际执行、审查和下一接口

evaluate_saved_train_moments.py 用 Python 标准库 Fraction 实现。唯一 EXECUTION01 在执行前绑定 RESULT、SOURCE_FREEZE 和脚本 SHA；脚本运行前后 SHA 一致。

- 48 个合成两遍方差控制：4 组支持端点/邻近字/分散数据 × 4 个舍入方向 × 3 种归约顺序。内部均值刻意使用与外部不同的归约顺序，检查均值和方差区间包含精确真值。
- 4 个已知图像控制，含 original/silence 采用不同舍入方向的情况，检查锚区间和可复用区间包含真矩。
- 实际 exit 0，elapsed 0.467806587999803 秒；完整 stdout、空 stderr、冻结和结果保留。该时长属于本次数值计算，不代表模型训练、云执行或 20 小时持续研究。
- 结果文件 48,830 B，SHA-256 91dcd4b254dbec7f5e634e1e43ce5a685a7200cd0a46e26a1723239ee0d00114。
- 计算仅将 baselines.train.original_summary/silence_summary 传入公式。原 RESULT 中其他 split 只随完整文件身份保留，未参与区间、阈值或候选选择。

严格性来自上述推导和前提；有限合成控制用于核实现，不能认证原机器环境。独立审查在首次执行前指出“共用 image_losses 不自动推出跨调用原子字相同”，实际脚本已纳入第 4 节桥界；后续静态审查确认本次数值域内量化器与区间公式，并提出第 5 节的中点方差检查。

可直接对接的是 original_call_A/B、reusable_image_A/B 和 image_only_uniform_error。下游选择符合其实现资格的 profile，绑定同一缓存代际，接入原训练 hidden、affine head、target/mask 及既有方向或凸域求解器。唯一候选、成本和采用门应在新执行前冻结。

原 rank8 仍选择 silence，原 validation 失败和已有负结果保留；本稿没有改善模型的实测结果。所有输出保持 macro_blockers_closed=false。跨来源/类别收益及六个宏观 blocker 的其余义务仍按原标准验收。

## 7. 复现

Library 完整包包含 originals/RESULT.json、originals/SOURCE_FREEZE.json、执行脚本、结果、原始流和审查资料。将包解压到独立目录后，脚本仅读取这两个 SHA 固定输入；它没有网络、模型或私有文件搜索入口。

GitHub 源码交付保留相同脚本与结果。若从仓库复现，应先按上表固定提交和 blob 将原文件复制到脚本目录的 originals/ 中；脚本对完整 SHA 不符会直接拒绝。重算保存数字不改变原 e470 科学执行记录。
