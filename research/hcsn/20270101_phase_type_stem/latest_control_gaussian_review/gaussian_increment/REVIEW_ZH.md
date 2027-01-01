# 固定 32e6 的 Gaussian 与 RSI 收益增量：有界只读审阅

## 范围与来源

固定 `TrillionniumFoundation/hepta-private-ci@32e6e4fa2943e6cbb7abdc0650f348b64097480b`，父提交 `e6d6f5762658bcf672ebe6f77546613b0cd2b2e8`。GitHub 返回40个 changed paths，均属 research 或 tools/hcsn；没有 codex-rs、hia、AGENTS 改动。清单见 FETCH_METADATA，精确14份获取原件及 SHA/Git blob 验证见 READSET。

全文阅读收益命题及独审、HIA 原数值协议/结果、Gaussian 结果/协议/历史/两份保存件复核、Gaussian filter；资格 driver 只读 compare、run_flow、最终计数/拒绝/归档门相关片段。没有下载 scalar ZIP、完整私人状态或运行封套，没有独立重算全部1524行，也没有读取全部40路径。这里核对的是来源、公开统计与源码合同的一致性，不能冒称又一次原科学执行或全原件保管。

## 1. 条件收益命题

`RSI_GAIN_AND_LINEAGE_CRITERION_ZH.md` 的有界差分 Hoeffding 系数、轮内联合界与可求和 δ_g 正确。候选之间可共享评价块，无需候选间独立；但对每个固定候选/任务族，块间的条件独立与冻结样本量是实质条件。轮次、候选数、族权重和评价规则须在看到该轮结果前固定，不能把单轨迹时点扩成独立样本。

新加入的 G_g 部署条件均值桥是必要的明确假设：相同边际分布不足以保证选择后的部署条件期望。文中的 `Y_i=D_1` 反例正确。C_upper 必须为采用时可测、覆盖全部失败/UNKNOWN及部署恢复的一次性实际成本上界；部署块独立不是条件期望线性性的必要条件。结论是以联合置信事件支持接受版本的条件期望净收益，不是每次实收收益、任意漂移或永续改进保证。

将改进器 φ 本身纳入同一外层冻结评价是有效延伸；由前代真实生成、采用和下一代调用的谱系仍需另外取得。外部研发手改源码不能计入自主谱系。此数学稿明确没有新任务数据，与本轮 Phase/HIA 或 Pair 的功能门不混用。

## 2. HIA original_numeric_r0：确实新增了数值执行

公开原协议、结果和保存件复核一致：固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3`，profile `gaussian33-pairwise-rne-r2`，原 Core SHA `d71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44`，ELF SHA `ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1`。

其原结果是36 VM cases（16标量除法、20 buffer）、20 native调用、75完整实际buffer，6正例、13 return10、1 return11；21个原进程终止，outer0，stderr0。VM步数总和22,210,276、单例最大5,477,725与所列36项一致。44条parent方法事件含一次reference入口/返回及21次native包装入口/返回，不能误报44次实际native。

16项 division 只在 VM 内调用 `gp_div_normal`；ELF只有 gp_seed/gp_step。最小正规数边界为真实标量 VM 资格，不能写成 native 标量 ABI 已测。t63→64 输入来自冻结数学前缀，不是本次native连续走过63步。独立原件复核560项是保存件检查，科学调用0。

这确实关闭旧“仅构建、数值待执行”的该 profile 缺口，但没有关闭整个F64精化、重叠alias、完整native历史、post-T64预测或原业务owner采用。当前文档保留这些限制。不得把它的36/20/75加入本线Phase的179/33、两轮212或静态190+2 B3账本；compiler与模型身份均不同。

## 3. Gaussian binary R2：真实filter执行与保管

公开原结果与 driver 静态循环一致：3组Beta形状×4条常量/交替模式=12条既有结构流，每条64步，两实现各768步；7检查点×9标量×12×2=1512，另Gaussian12项T64后预测，共1524。对应1536 forward、6模型构造、48拒绝、1560帧、3,895,344槽。此处是本地Linux x86_64/CPython3.14.4 CPU实际运行，明确不是Colab。

driver 保存每次实际返回状态并作为下一步输入，逐步累计实际evidence；检查时用 `Fraction.from_float(actual)` 减原始有理参考。累计evidence用相对2e−11，其他含协方差用绝对2e−12。结果表最大绝对误差 `1.9763411830879452e−16`、累计evidence最大相对误差 `1.1495047148774546e−15` 与保存件复核报告一致。这里仅比对已发布记录，不冒称自己重算原1524行。

Gaussian 代码实际是2×33×33 joint节点滤波，保留参数与符号相关性；step/summary/forecast使用 `math.fsum`。这是该Python实现的有限资格，不能继承为pairwise gamma12的HIA算术资格或所有观测流F64定理。第一观测不施加hazard，step到64后拒绝新增观察，但只读next forecast是本Python profile单独纳入的12项；与上一节HIA不含post-T64的合同不同。

原宿主、封套、科学child三者均0；binary R1的child0但外层因encodings.cp437拒绝，仍整体失败；更早R0存储超限失败、两云请求UNKNOWN及未派发旧封套均保留。只读checker首版误解相对门也保留失败身份；修正checker没有修改科学容差。这些不能并成“首次所有门无失败”。

## 4. 状态与容量的明确边界

原结果的完整trace23,692,889B、primary24,412,200B、CLOSED24,692,655B与恢复JSON79,845,641B在公开复核中逐级对应；原字段声明已完整解码1560帧、全部槽、质量和最大偏差1.1102230246251565e−16。公开scalar包明确不含全状态，此次也未取完整状态，故本审阅只引用其原保管/复核结论。

25,496,920B静态上界使用常量/交替支持数 `t(t−1)+2`，不是随机一般流容量界。model_id与完整F64状态校验只是结构身份；代码明示 `owner_origin_authenticated=False`、`physical_deadline_authenticated=False`。它们不能替代真实来源、原owner准入、事件合流或谱系恢复。

## 5. 对当前架构的具体影响

可把 Gaussian33 Python profile 及指定4959 HIA数值profile登记为各自有限数值资格，并以其原读取身份支撑后续连续参数核研究。不能把它们登记为当前dc7 Phase静态模块、PairProgram joint16 或业务组织已经通过。现有结果不提供新随机轨迹校准、实际动作收益或自主改进证据。

收益命题给后续主动观察/改进器实验一个有效接受标准：冻结任务块、实际配对效用、所有失败成本和部署桥，随后由原owner采用及冷使用。Pair眼前首门仍只验证其联合状态、程序选择和journal合同；下一步计划器必须另冻结目标和预算，不能仅凭这14份文献/结果完成“RSI收益”登记。

固定链接：[收益与谱系](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32e6e4fa2943e6cbb7abdc0650f348b64097480b/research/cell_system_review_20261231/RSI_GAIN_AND_LINEAGE_CRITERION_ZH.md)、[原HIA数值结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32e6e4fa2943e6cbb7abdc0650f348b64097480b/research/cell_system_review_20261231/pred_continuous_prior/hia_pairwise_r2/original_numeric_r0/NUMERIC_RESULT_ZH.md)、[Gaussian R2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/32e6e4fa2943e6cbb7abdc0650f348b64097480b/research/cell_system_review_20261231/pred_gaussian_node_binary_r2/RESULTS_ZH.md)。
