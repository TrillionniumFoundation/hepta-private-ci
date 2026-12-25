# Full BP 独立结果审阅

## 结论

本次只读独立验证完成，未发现使已保存结果失效的数值或比较族错误。完整 CDF、配对指标及次级界共 **1,464 项标量核对一致**；检查 **689 个世界**的成员绑定、保存的 actions/forward 记录及原比较对象 PMF。一次验证耗时 **6.636477378 CPU 秒**，其中分析为 6.498579619 秒；未重训、重跑 Actor、重算 PMF、重抽世界或 bootstrap。

确认集 pooled 的 BP 在两种 law 下均满足 E6 与 zero159 的 mean、CVaR 和 calls 预算，且样本 NDU 更高。但 **OOD 分层仍违反 E6 calls 预算**；开发集仍未通过 zero159 mean/NDU。它也未在确认集样本 NDU 上全面超过已有 budget-bias 策略。单独的 **60 项次级同时界仅 calls 2/30 为正、mean 0/30 为正**；不能据此提出总体 CVaR 或总体 NDU 优越性。

## 范围、冻结与实现

候选为 `full_bp_4287_adam4096`。可调坐标共 4,287：encoder 48×85、encoder bias 48、前三条读出 3×48、对应 bias 3、risk 系数 3×4。原来的 159 维仿射类在实数算术下包含于这个较大非线性类中；这不是等参数量比较，也不证明 Adam 的全局最优性。4096 次训练更新仅用原开发集，本审阅没有重做训练。

保存的 `PARAMETERS_FROZEN.json` 时间为 **2026-12-25 11:31:54.484437 UTC**，`ACCESS_RELEASE.json` 为 **11:33:21.058182 UTC**；参数和比较协议的 pin 与这条记录顺序一致。评估实现源码冻结时间更晚，不能表述为全部评估代码均在开放结果前冻结。这里核验的是保存证据的一致性，不能代替独立认证的全局访问日志。

评估使用原 Actor 计算 continuation；前三条输出再加固定形式的 risk 特征项。STOP/PUT/CALL 终端由原 learned-law posterior 解析解码，不由改变后的第四条神经读出重新定义。第四条读出权重及 bias 保持，但 encoder 变化仍能改变 raw belief logit；不得将此误写为 raw belief 功能完全不变。

源码依据：`full_bp_baseline/core.py:4`、`:24`、`:31`；`full_bp_evaluation/common.py:65`、`:71`、`:87`、`:97`；`full_bp_evaluation/evaluate.py:75`、`:90`、`:125`。

## 独立核验内容

独立验证器仅复用已固定的独立 CDF 核心 `regret_result_review.py`，不调用原评估的 `risk_summary`、训练、Actor 或 PMF 生成函数。根据保存的离散分布合并完整 loss CDF，独立求上尾 5% 的 pooled CVaR，并重新计算 mean、calls、J、固定 eta 目标和 eta gap。

四个 cohort 为 development 177、confirmation pooled 512、IID 256、OOD 256。开发集为 BP 加 14 个比较对象；确认集为 BP 加 15 个比较对象。完整指标 756 项，BP 减比较对象的指标 708 项，共 1,464 项。calls 为保存的逐世界期望 calls 的精确汇总；本审阅没有再做图路径遍历。

689 个合并 PMF 中原比较对象的内容与其固定来源逐项一致。保存的 Actor/core 差异数组重新核对后：

| 保存记录检查 | 结果 |
| --- | ---: |
| Action mismatch | 0 |
| Continuation F64 word mismatch | 640,152 |
| Score F64 word mismatch | 653,733 |
| 两种数值差异的最大绝对值 | 4.440892098500626e-16 |

这是保存的前向记录之间的一致性检查，不是独立重新执行整个神经网络。batch core 与原单状态 Actor 的矩阵运算顺序有舍入差异；原 Actor 是执行动作的权威来源。0 action mismatch 不表示所有浮点字相同。

checkpoint 各参数逐字重建与传输文件一致；4,287 个可调字均发生变化。以保存的 parent 与 checkpoint 的每个 binary64 数视为精确实数，独立计算的平方范数为：

```
269266049279570744505064466653218180917
/ 680564733841876926926749214863536422912
```

约为 0.39565089974546386，小于平方半径

```
501547100544088579179142412049
/ 1267650600228229401496703205376
```

约为 0.39565089974618356。这里使用精确差值的平方和，不以一次 F64 subtraction 的结果替代实数差值。

## 确认集样本结果

| pooled law | Mean | Pooled CVaR95 | Calls | J |
| --- | ---: | ---: | ---: | ---: |
| learned | 0.20919742393132232 | 1.2060134448508877 | 4.265645243202249 | -0.13496238971342212 |
| independent | 0.22223609470072492 | 1.2052146606920315 | 4.2656398694287265 | -0.1217239691665702 |

这两行均通过两基线的三项样本预算并严格提升样本 J。相对 zero159 的 J 增量分别为 0.014348093358672357 与 0.013116961541153086；相对 E6 分别为 0.04032301592184512 与 0.04219246084130321。

分层结果不支持“所有域都可接受”：IID 在两种 law 下通过两基线；OOD 在两种 law 下均未通过 **E6 calls**，其 calls 分别为 2.523712889154324 与 2.5237960512376785。开发集两种 law 均未通过 zero159 mean，且 J 低于 zero159。

确认集 learned 样本 J 相对 teacher-occupancy budget-bias direct/Adam 分别低 0.009596220099593206 / 0.010158459577415199；independent 下也低 0.010609124864882236 / 0.010930071136821538。因此该 wider BP 是有用的强基线，现有结果不支持它全面支配编程后策略。

## 次级 60 项界

这是单独标记的次级比较族：15 个固定比较对象 × 2 laws × 2 标量方向。方向为 BP mean 减比较对象 mean，以及比较对象 calls 减 BP calls。原 96 项预注册 Hoeffding 族与原 4000 次 bootstrap 输出保持原样；本审阅不增加 BP bootstrap，也不合并声称 primary+secondary 总体 95%。

使用 [Maurer–Pontil 2009, Theorem 11](https://arxiv.org/abs/0907.3740) 的独立但可不同分布的 bounded observations 形式。512 个固定抽样位置中各 256 属于预先指定的 IID/OOD 域，目标是它们的等权 pooled population mean。配对差值范围宽度 mean 为 8、calls 为 12。跨候选相关性不妨碍 union bound；世界间独立性及生成器支持界仍是必要前提。

family alpha=1/20，每项 delta=1/1200，故 log(2/delta)=log(2400)<8。正项指数级数至 32 阶已精确核对大于 2400。独立整数矩验证每个差值向下舍入到 2^-80，样本均值取下界，sample variance 上界补宽度/2^80，并对平方根向上舍入。最终下界为

```
mean_lower
- upward_sqrt(16 * sample_variance_upper / 512)
- 56 * range_width / (3 * 511)
```

全部 60 项与独立计算一致。仅以下两项严格为正：

| law | 比较对象 | 指标方向 | 样本差值下界 | 同时总体下界 |
| --- | --- | --- | ---: | ---: |
| learned | teacher_occupancy_adam__base | baseline calls − BP calls | 0.8585856156281294 | 0.06808306432573688 |
| independent | teacher_occupancy_adam__base | baseline calls − BP calls | 0.8585188900800123 | 0.06799265470270541 |

其余 calls 28 项与 mean 全部 30 项的下界不为正。没有总体 CVaR、J、分层族、跨迭代联合置信或择优后保证。

## 证据身份及复现

完整 hash 与验证输出见 `FULL_BP_REVIEW_PREFLIGHT.json`、`FULL_BP_REVIEW_RESULT.json`、`FULL_BP_REVIEW_RECEIPT.json`。重要绑定：

| 角色 | SHA-256 |
| --- | --- |
| 独立 verifier | 47e865c004b1d29a63b3e89e67f778cc93e17f392135b772e84760867374d391 |
| 独立 CDF 核心 | b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d |
| 原 BP 结果 | 0fb0b6d5aa066cc83d64faf4c00d863b7f66d87659f6099314a1fc39ce5d46b2 |
| 原 60 项次级界 | f21a97f16ea0e0a51c977e434bf2e8e0271fa2a5c2baff1a3fa0522bd324c2bc |
| 参数冻结 | 9cd7e0b92a46bdf496a60c98bbcf5a5a6c34cee6968241a43e6422ce74e50faf |
| 评估 source freeze | b5fa74f6f837696d7a9c8fc6bb5626e8543b62415d50f31f1272297c817718a0 |

verifier 使用显式 CLI 路径，复现只读既有私有证据；未通过该审阅重新获取任何现场数据。可公开范围严格为 verifier、独立依赖、preflight、聚合结果、报告、receipt 和对应 allowlist。checkpoint/parameter/forward/world/PMF 原件、input descriptor 与私有路径不随公开 bundle 发布。

