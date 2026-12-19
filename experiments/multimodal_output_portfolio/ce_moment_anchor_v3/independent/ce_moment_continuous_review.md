# CE mean+variance v3：实际结果的独立连续区间复核

## 结论与范围

本复核只读取已完成的 Colab 四个 FIT 和原始 GRID。使用与 v2 完全相同、未经修改的 186 行 Fraction reviewer，一次处理四个 FIT；读取 FIT 之前再次通过 12 个解析根隔离案例。没有拟合、重训、抽样、导入科学模块或修改科学协议。

实际源由 CLAIM 与 DELIVERY 两份原始收据绑定至 `03c0f01d6ebd195be1efaf845d5ac9868e4b8a35`。入口源 SHA-256 为 `043c5a631dc9b8560e681cbff322524aa9993bb4d50bb80ee1779aeea816f256`。9 个源文件、协议与本地冻结 staging 逐字节及逐哈希一致。本复核没有进行新的 Git tree 查询，提交绑定采用原运行收据与冻结字节链。

正确的方差边界显著降低了同一已知 law 上的最坏策略损失。两组 moment 仍在真切换点之后继续选择 risky，因而零 regret 门仍未通过。原 33 点网格恰好跳过窄小的错误选择区间，两组均显示 0；密网格和连续证明都保留正损失。

以下针对预算 2、η∈[0,2]。预算 1 仅允许 safe，regret 恒为 0。所有严格十进制端点通过整数除法向外舍入。

| 模型 | 33 点最大 regret | 4,097 点最大 regret | 精确实数策略全域 sup 严格区间 |
|---|---:|---:|---|
| mean_r64 | 0.2064085832896094 | 0.22383339395918594 | [0.22445829317765261745, 0.22445829317766195067] |
| moment_r64 | 0 | 0.0035814361503293942 | [0.00368919728364573108, 0.00368919728365615826] |
| mean_r256 | 0.032100634520560341 | 0.11162194766419609 | [0.11172334708512667977, 0.11172334708513664797] |
| moment_r256 | 0 | 0.0050142390670631269 | [0.00515444979607001664, 0.00515444979608043862] |

两组 mean 与 v2 anchored 对照的全部系数逐个 `float.hex()` 相同，连续区间结果完全重现。实数策略在预测平局处选 safe，正损失峰值由 risky 一侧极限接近，因此报告 supremum，未宣称峰值在精确根处达到。

## 全部比较根与非单调性

固定真值为 safe=1/2，risky 各以 1/2 概率取 −1、5/2。真 CE 差为

\[
g(\eta)=\tfrac14-\frac{\log\cosh(7\eta/4)}{\eta},\qquad g(0)=\tfrac14.
\]

它严格递减：令 t=7η/4，则 g′=−[t tanh(t)−log cosh(t)]/η²，括号内函数从 0 起严格递增。唯一正根满足

\[
0.165529801283347264917599326525<\eta_*<0.165529801283347264917599326527.
\]

两端符号由 Fraction 指数/对数区间核严格验证。η=0 单独取均值极限，不把指数比较方程在 0 的形式相等当成 CE 平局。

对保存的 binary64 系数作精确 Fraction 解码，构造 p(x)=q_safe−q_risky，x=η/2。平方自由分解、Sturm 计数和有理二分枚举 [0,1] 内全部根，同时保留端点根、精确二分根、重根、三重根、导数根和分辨率内的多根簇计数。本次每个普通比较根带的 η 宽度不超过 2⁻⁴⁷。

| 模型 | η 比较根严格区间 | η 导数根严格区间 |
|---|---|---|
| mean_r64 | [0.32615923291899662217, 0.32615923291900372761] | 无 |
| moment_r64 | [0.16804218074766197332, 0.16804218074766907876] | [1.65327893936699865662, 1.65327893936700576206] |
| mean_r256 | [0.24323633921415677150, 0.24323633921416387694] | 无 |
| moment_r256 | [0.16904090221017042949, 0.16904090221017753493] | [1.61082972506797261758, 1.61082972506797972301] |

两个 moment 比较多项式并非全域单调，各有一个导数根，但各只有一个比较根，没有隐藏的第二次动作切换，也没有重复/三重比较根。错误区间位于真 η* 与预测根之间，完全落在原相邻网格点 0.125 和 0.1875 之间。密网格错误点数分别为 5、7，最大已观察损失位于 η=0.16796875、0.1689453125。

在无根段，p 的符号由精确有理中点决定；利用真 CE 差的单调性，safe 段的 sup 由左端 g 给界，risky 段由右端 −g 给界。根带允许两种动作，保持保守上界，并保留合法下界。汇总全部段得到全域结果，未根据实际系数假定单根或单调。

指数区间核使用 80 阶正 Taylor 与几何尾界，负指数用倒数界；对数使用 atanh 级数与显式尾界。中间值向外压到分母 2¹⁶⁰，后续仍以 Fraction 运算。此部分不依赖原训练源或 NumPy。

## binary64 包络与可达输入

沿用原协议的每动作舍入包络 δ_a=2⁻⁴⁰(1+||c_a||₁)，比较差包络 E 为两动作之和。分别隔离 p−E、p+E 的全部根；带外动作确定，带内保留两动作可能性。假设是 binary64 最近舍入、渐进下溢且无 FTZ、math.fsum 误差不超过一个 ulp、输入为 [0,2] 内可表示 η、系数绝对值不超过 10⁶。

下界取确定段内部的实际 nextafter binary64 输入，并由 Fraction CE 核给出严格损失下界。读回器还直接计算该输入处的浮点评分，核对实际选择。

| 模型 | binary64 评分下全域 sup 的条件区间 | 可达 η 的十六进制表示 | 该点 regret 严格下界 |
|---|---|---|---:|
| mean_r64 | [0.22445829316981264786, 0.22445829318550184736] | `0x1.4dfcaf9a997ffp-2` | 0.22445829316981264786 |
| moment_r64 | [0.00368919727624239945, 0.00368919729105944917] | `0x1.58267fb51abffp-3` | 0.00368919727624239945 |
| mean_r256 | [0.11172334707766046565, 0.11172334709261279134] | `0x1.f225e4d0ce3ffp-3` | 0.11172334707766046565 |
| moment_r256 | [0.00515444978849320204, 0.00515444980365721251] | `0x1.5a321dd5412ffp-3` | 0.00515444978849320204 |

moment 两组见证的 safe 评分均为 0.5，risky 评分分别为 0.5000000000072747 和 0.5000000000073656，实际严格比较选择 risky。浮点包络导致的损失界宽度约为 1.5×10⁻¹¹，残余正损失远大于该不确定性。

全部不确定子段保存在 JSON。以下是相接子段的并集覆盖：

| 模型 | η 浮点动作不确定带覆盖 |
|---|---|
| mean_r64 | [0.32615923291302806319, 0.32615923292497228659] |
| moment_r64 | [0.16804218074261711990, 0.16804218075271393218] |
| mean_r256 | [0.24323633920883480641, 0.24323633921949294745] |
| moment_r256 | [0.16904090220500478380, 0.16904090221534318062] |

## GRID 逐项读回与保留的代价

标准库读回器读取全部 18 个 NPY 成员。4,097 个 η 与 8,194 个真 CE 组成 12,291 个共同标量；四组全部评分、选择、regret、绝对误差组成 98,328 个 profile 标量；总计 **110,619 个保存标量全部一致**。原 33 点与 4,097 点最大 regret、错误选择数均与 RESULT 一致。

评分按原归档系数独立计算，严格比较并保留平局选 safe。真值、regret、误差用 Decimal 90 位在保存的 η 上独立读回。这是数值一致性检查，严格连续界来自 Fraction 区间核；没有生成新科学样本。

原四组数值验证均通过。Newton 更新次数分别为 7、4、7、6；moment 两组自由梯度范数约 6.25×10⁻¹⁸、3.66×10⁻¹⁵。原 mp70 参考梯度仍没有严格绝对误差界，不能据此宣称形式化优化误差证明。

moment 相对同 λ mean 的原完整 ridge 目标增加：λ=1/64 时为 **0.05620400394174141**，λ=1/256 时为 **0.01037262320381327**。所有正 regret 和目标增加均保留，`zero_regret_gate=false` 原样保留。两组 moment 的损失排序与 v2 不同，较小 ridge 没有自动带来较小策略损失。

本结论适用于固定两动作、完整已知 terminal law 的 scalar critic。它未提供未知内容泛化、全模态 encoder/decoder 学习或生产 CellUpdate 训练链路完成的证据。

## 复核入口与文件

Fraction reviewer 未作任何源码适配，沿用 v2 的同一 SHA。12 个解析检查包括三个不同根、双重/三重根、端点根、根簇、近零根、相切根、正常数/负常数、复根、区间外实根和恒零平局策略；另核验 η=0、真正根两端符号和可达输入下界。全部通过，检查过程不读取 FIT。

新增 GRID reader 的三个位置参数均由调用者提供，没有写死工作区路径：`attempt_root frozen_source_dir interval_review_json --output new_json`。attempt_root 要保留原归档结构：根下有 CLAIM.json、DELIVERY.json，科学源位于 science/，实际结果位于 science/results_v3/。frozen_source_dir 指向 Git 树中的 ce_moment_anchor_v3 源目录。reader 内固定提交号和入口名称用于绑定本次实验，不能替换成其他 run。

示例（从复核文件目录运行；路径按 Git checkout 或解压位置替换）：

```bash
python ce_moment_grid_readback.py /path/to/unpacked_attempt /path/to/ce_moment_anchor_v3 ce_moment_actual_interval_review.json --output fresh_readback.json
python verify_ce_reviewer_boundaries.py /path/to/ce_mean_anchor_v2/independent/review_ce_anchor_results.py --output fresh_boundary.json
```

本次新增文件为 ce_moment_actual_interval_review.json、verify_ce_reviewer_boundaries.py、ce_moment_reviewer_boundary_verification.json、ce_moment_grid_readback.py、ce_moment_grid_readback.json 和本报告。既有 reviewer 无需重复副本。readback 从 v2 适配了提交/入口/结果目录绑定，增加完整 GRID 标量和 mean 系数复现检查；科学源未改。

### 冻结科学源 SHA-256

| 文件 | SHA-256 |
|---|---|
| `run_v3.py` | `043c5a631dc9b8560e681cbff322524aa9993bb4d50bb80ee1779aeea816f256` |
| `proper_loss.py` | `395813c343681c2775219cfdf8a1c439ddbea5c618a30287d081b46c5388f7ef` |
| `problem.py` | `200e46b2e88d5bd53e922af2995feefb0474723617df93eab353fb287f5bec2c` |
| `fit_model.py` | `120096b48c38fee409d00975baa654a13739d603487b313614bc90c04ea98d04` |
| `curve_bounds.py` | `74deceadbb01d096608a1c39e633e64e713aa7b7992a2b8bf678a3b92958132d` |
| `BASELINE_PROTOCOL_V2.json` | `3b13b03a1664963bab220eb29be2efaba8b38537f948e939124a8c1b3cbec6d2` |
| `BASELINE_RESULT_V2.json` | `41cbce3f9c98267b560d66c562caffdae919e8da8f531951ad636f21a1d7afd1` |
| `BASELINE_FITS_V2.json` | `82417e34852b54030ccdf167fb8d848b6dd46613e19b39fb81f6754ab5273071` |
| `DERIVATION_ZH.md` | `4acfa478a21b8e8763d1d38454ea9dcd7df8b5b9ee951682a43d25fd5a637d4b` |
| `PROTOCOL.json` | `56479ef9049f54df64e61c8b7321113b59284fec291b47d2df9a957132bbb693` |

### 原结果和独立复核 SHA-256

| 文件 | SHA-256 |
|---|---|
| `RESULT.json` | `f1ce760fc10769958413b293644f61108c37e6045afd966f5733662796feb1c0` |
| `GRID.npz` | `945c13462e3a0e1acb8663f20478c2661106ea7d2a089e7f183bb0dd0153a4ae` |
| `mean_r64_FIT.json` | `86d99d80a9fe015d27239cf88abe4433a74e6787f86513de0b3e6c57e9486f54` |
| `moment_r64_FIT.json` | `b17fa351e2f639721ca5e04aa7e7e8ef7bd643aadbb5f1667bb977026735ed15` |
| `mean_r256_FIT.json` | `8fa5cef41b4a089931b8616d73c3667dcea69fb5e35cddb551e8d16a0a9dcff4` |
| `moment_r256_FIT.json` | `244e84eb92d8b857360c8b8743e236478e10440171b302f3e32d811a397cd045` |
| `review_ce_anchor_results.py` | `81414cc2e0dfcfb6d2efebef10d2cddbe7297f5bfc876513e33f2a60bfe7e431` |
| `verify_ce_reviewer_boundaries.py` | `a29becd1ecf910bbcc350a610c0cf86f583ece5f73f3b262811bb2f25e12dcbd` |
| `ce_moment_reviewer_boundary_verification.json` | `4225e288e3d1b7eae3a77b1f7e7af236f39ea4c77ec41d622b86d805b8e7869d` |
| `ce_moment_actual_interval_review.json` | `0a7795e2b3624aa3299dfb8fdc7326530e1d5ae90a0ec3ccfdb82ffa79657303` |
| `ce_moment_grid_readback.py` | `a6b365c2f2226d78e942552aabf1fc9bf0e60f627f648dbb51d601f05717243c` |
| `ce_moment_grid_readback.json` | `bddac32ef43a9ddbba1e8c178250d428753bba2994f6b84366ec6955671f8987` |
