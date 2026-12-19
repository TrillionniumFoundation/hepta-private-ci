# Margin 实际四臂比较方向窄核

## 固定原件与范围

- verification：`4f4b994e092cda150e04506b45777e75d07d5be9`，139,501 B，SHA256 `8876f449035d623ee17cbbd35b25f7d2e311761f2939c4dfbeb1eca6a063d4a9`。完整 Git 原字已取并核身份；本次语义审阅只覆盖 `final_arm_pairwise_comparisons`、相关来源与范围标记。
- worker：`f68d986eab4690f0190275914694321b2f8c6361`，核实际第 377–395、410–413 行；tree：`a7a224d1490d709f61f760cd1213bbcb05403793`，核 `improvement` 第 209–214 行。两源 SHA 与 verification 的来源字段一致。
- 独立数据检查：`33211e9d904b1f122285b9ce8fcce4754994b9d2`。60 个字段/来源/有理数谓词通过；只解析已经报告的整数分子分母，不运行 interval、exp/log、tree、模型或科学候选。

## 方向与实际结论

`ordered[a][b] = improvement(final_eval[b], final_eval[a])`，所以外层 a 是 new，内层 b 是 old。报告的量化 CE 下界是 `CE_a.lower − CE_b.upper`，严格接受条件为该下界大于 `1/4294967296`；未量化差的报告下界再减同一 margin。12 个有序对逐项核对布尔及减法均相同。

本次同一有限八个评估 context 的报告给出五条严格关系：

- `joint_ungated > factorized_gated`。
- `joint_ungated > joint_gated`，且 `joint_ungated > static_gated`。
- `factorized_gated > joint_gated`，且 `factorized_gated > static_gated`。

`joint_gated` 与 `static_gated` 两方向都未通过严格门。`strictly_accepted=false` 不能单独推出反向严格优势、精确相等或劣于初始 checkpoint。这里是最终臂之间比较，不替代各臂相对初始值的另组比较。

## 不提升的结论

本比较字段只做 CE 差门，不包含训练 proposal 的逐模态 content conjunction。因此 ungated 在这份有限评估上 CE 更高，不能据此推它满足被绕开的 content 约束、具有更好语义质量或应部署。此处未重新构建 final_eval、重算科学区间，也未收齐或验收全部 490 业务文件。

verification 的 `full_neural_global_optimality_established`、`natural_population_improvement_established`、`deployment_accepted`、`provenance_authority_created_here` 均为 false；固定八 context 比较不得外推自然总体、全部神经参数最优或生产授权。本窄核无发现方向或这 12 个已报有理字段的静态不一致。0 AST/import/候选执行/H/tree/commit/ref。
