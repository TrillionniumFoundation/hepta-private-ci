# B49 Fresh512：五个固定神经权重的独立新世界确认

**唯一确认事件完整结束；精确修复权重在合并新样本上的平均收益提高，但相对父权重的真实混合尾部风险变差。** all/IID/OOD × learned/independent 的六项父模型对比全部出现 pooled loss CVaR95 回退。因此，开发 177 世界上成立的教师实现与风险保证，不能无条件推广到这批新世界。

相对两个固定梯度终点，精确修复在 all/OOD 上有很小的均值点优势和较低 pooled CVaR，在 IID 上则均值更低、风险更高；全部 12 个 exact-vs-gradient 主均值描述区间都包含零。这不是直接编辑普遍胜过梯度的证据，也没有据此选臂、调参或新训练。

结果依据唯一原 H `1a29f129b97-d253-c263`，durable exit 0、四阶段均完整。完整原统计为 [STATISTICS.json](output/statistics/STATISTICS.json)，655,708 B，SHA `d4ddfd591955179b1bb8002f9d88464ae9cdd1aba1e970ebe2855e04d5b231b6`。本文小数只是原保存量的显示；全部 42 对比、30 混合分布、336 描述性区间与所有正/负 ordinal 原样公开。

## 1. 这次确认了什么

候选、完整方案、来源身份与两个概率 law 在抽取新世界之前冻结。历史排除使用已经逐字闭合的 5,520 个 public signatures，并核开发 177 世界属于历史集合；换 namespace 不算新世界。随后只读取一次 131,072 B entropy，在两个预声明域内各取 256 个不同且未命中历史/本批已取项的世界。实际接纳 512 个，history/peer rejection 均为 0；没有缩小样本、换 entropy 或失败补跑。

IID/OOD 是生成域名称。它们不是对抽样独立性、真实市场分布或总体置信覆盖的证明。原接口/世界生成器与已知历史同源；本轮没有把开发数据重新标成测试，也没有用本次结果修改任何权重。

| 固定臂 | 正文字节 SHA-256 | 事前含义 |
|---|---|---|
| parent | `f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033` | 原父模型 |
| exact_active | `471acc6fb29e3d36f0093cf8c4bdd5bb20f3a8ee271730df63918283448f9f33` | 原 23 active 行的唯一精确修复、实际字序列化后通过原开发门 |
| rejected_qp | `7a4919bc25811c1a33f0a2ed8921c2c67c968a83177937a0ed5aba3cf8da8e82` | 原 QP 唯一终点；旧 1,236 支持状态有 1 个教师动作不符，仍保留拒绝 |
| gradient_original | `c654ce8de4064c5cac86cd3b36e5d96db00dfcc115a35dd1717db701775fb2a6` | 原 RHS，同49参数、同约束问题的固定对偶投影梯度，8,192 步终点 |
| gradient_guard | `313e9f3ac80a13e2eceac4b3b718c9fd8314af0c52e2a1283010dc32178736e9` | 同生成 guard 的 RHS，另一个固定 8,192 步终点 |

五份正文均为 196 个 F64 字、1,568 B；四个候选均保持原 147 字且落在原球内。本轮只复用其原字，没有新 QP、梯度更新、参数编辑或教师过滤表选择。梯度对照是固定连续代理问题的两种一阶算法运行，不是所有传统神经 BP 调度的穷尽对照。

精确修复先前在 177 个已曝光开发世界、1,236 个教师正支持状态实现了教师动作，详见[固定原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1d7520b22314bc30bb41ec9d44f07cba8c68517b/research/wsp_b49_exact_active_repair_20261222_0b80/README.zh.md)。本次生成新的世界图并评价五个实际神经 Actor，不把旧教师 PMF 当新世界结果。

## 2. 完整 Actor 与两个 law

共有 237,103 个完整状态：IID 121,180，OOD 115,923。每个状态按固定五臂运行原 untransformed Actor，完整输出 50 个字：Q6、belief、logit、mass33、bank9。总计 **1,185,515 次完整 Actor，59,275,750 个输出字**。原 `predict` 保留两处矩阵乘法，没有改成只算 B49 缓存尾部。

所有 50 字先完整计算并检有限性，再对共享 42 字后缀作无损记录；948,412 次重建比较、39,833,304 次后缀字比较均保留。没有因存储共享而省去四个候选的完整计算。所有候选固定 Q0..Q3 不匹配数为 0。

每个世界按 learned 与 independent 两个原 law 独立评价五臂，共 **5,120 个根 PMF**。行概率按冻结规则作精确有理归一化，原 F64 行容差为 2e−11；路径费用沿原 F64 字作为精确输入。根费用为 0，STOP payoff 为负累计 fee，提交 payoff 为二元 ±1 减 fee。这里的 R 是声明的模拟任务终端收益，不是市场已实现盈亏，也未声称等于生产 Owner 浮点费用累加字。

新 PMF 由固定行动在完整状态/费用图上评价；没有新的 max-policy DP 搜索或按表现改变动作。所有五臂完整评价，原失败臂也没有移除。

## 3. 全部 18 项预声明主对比

候选列统一为 exact_active。Δmean 大于 0 表示本批平均终端收益提高；Δpooled loss CVaR95 大于 0 表示风险变差。均值后的区间仅是保存的 paired mean ±1.96 sample SE 描述近似，**没有多重比较校正、精确覆盖或同时置信声明**。最右是逐世界 mean 差为负/相同/正的数量，不是显著性计数。

| 组 / law | 基线 | Δmean | 描述性 mean ±1.96SE | Δpooled loss CVaR95 | mean 负/同/正 |
|---|---|---:|---|---:|---:|
| all / learned | parent | +0.009016003 | [+0.003612695, +0.014419312] | +0.008410957 | 30/419/63 |
| all / learned | gradient_original | +0.000231668 | [-0.000803747, +0.001267082] | -0.000732012 | 7/501/4 |
| all / learned | gradient_guard | +0.000231668 | [-0.000803747, +0.001267082] | -0.000732012 | 7/501/4 |
| all / independent | parent | +0.010415864 | [+0.004379441, +0.016452287] | +0.007942948 | 29/419/64 |
| all / independent | gradient_original | +0.000167282 | [-0.000912208, +0.001246772] | -0.000723521 | 6/501/5 |
| all / independent | gradient_guard | +0.000167282 | [-0.000912208, +0.001246772] | -0.000723521 | 6/501/5 |
| iid / learned | parent | +0.000316018 | [-0.001932205, +0.002564242] | +0.001500037 | 20/212/24 |
| iid / learned | gradient_original | -0.000096152 | [-0.000669264, +0.000476959] | +0.000202351 | 5/248/3 |
| iid / learned | gradient_guard | -0.000096152 | [-0.000669264, +0.000476959] | +0.000202351 | 5/248/3 |
| iid / independent | parent | +0.000514405 | [-0.001836377, +0.002865187] | +0.001395753 | 20/212/24 |
| iid / independent | gradient_original | -0.000113905 | [-0.000636883, +0.000409072] | +0.000209924 | 4/248/4 |
| iid / independent | gradient_guard | -0.000113905 | [-0.000636883, +0.000409072] | +0.000209924 | 4/248/4 |
| ood / learned | parent | +0.017715988 | [+0.007243315, +0.028188662] | +0.015877202 | 10/207/39 |
| ood / learned | gradient_original | +0.000559488 | [-0.001431754, +0.002550731] | -0.001696544 | 2/253/1 |
| ood / learned | gradient_guard | +0.000559488 | [-0.001431754, +0.002550731] | -0.001696544 | 2/253/1 |
| ood / independent | parent | +0.020317323 | [+0.008588756, +0.032045891] | +0.015172763 | 9/207/40 |
| ood / independent | gradient_original | +0.000448470 | [-0.001647824, +0.002544764] | -0.001802330 | 2/253/1 |
| ood / independent | gradient_guard | +0.000448470 | [-0.001647824, +0.002544764] | -0.001802330 | 2/253/1 |

固定 24 项次要对比为 rejected_qp/gradient_original/gradient_guard 各对 parent，以及 exact_active 对 rejected_qp，跨全部三组两 law。它们完整保存在 [PUBLIC_SUMMARY.json](PUBLIC_SUMMARY.json) 和原 [STATISTICS.json](output/statistics/STATISTICS.json)，没有按方向删掉对比。

合并 512 世界的 exact-parent 均值增益主要来自 OOD；IID 均值点差很小且两个描述区间都跨零。相对父模型，learned 下有 30 个世界收益更低、63 个更高、419 个相同；independent 下为 29/64/419。完整负例 ordinal 保留，可通过同文件的 `world_axis` 恢复固定 case_id。没有把坏例只压成平均值。

## 4. 真实混合风险不能换成平均逐世界风险

每组混合对各世界给予等权，先混合原根 PMF，再取损失 −R 的最坏 5% 尾部。30 个分布记录使用定向 Q128 包围原有理混合分布，不以浮点普通均值替代。`proved_regression` 等标签仅指封存有限分布的包围区间方向，不能读作统计显著性或总体保证。

| exact_active − parent | 平均逐世界 CVaR95 差 | 真实 pooled CVaR95 差 |
|---|---:|---:|
| IID / learned | −0.000266619274371 | +0.001500037375529 |
| IID / independent | −0.000286651877435 | +0.001395752519510 |

这两行方向相反。平均各世界的风险改善，并不能证明随机抽一个世界之后的总体尾部风险改善。原统计为每个世界 CVaR 标量计算的 1.96SE 区间也不适用于 pooled CVaR。

exact-parent 的六组风险差都严格为正；原 177 开发域全阈值保护不能据此宣称在新域继续成立。反过来，本次风险回退也不抹掉原开发支持匹配与实际神经实现成功的事实：两者的世界集合和证据问题不同。

## 5. root expected Brier：合并改善掩盖了 IID 回退

仅使用既有 Actor 输出的根概率 p 和对应 law 图根 posterior q，计算一个二元概率的条件期望分数 `q(1-p)^2+(1-q)p^2`，总计 5,120 个标量。没有额外 FF、DP 或新标签。数值较低较好，但它不是实际市场校准，也不是 Q6 top1 准确率。

| 组 / law | exact − parent | exact − gradient_original | exact − gradient_guard（显示精度内） |
|---|---:|---:|---:|
| all / learned | −0.001144516544 | +0.000102369467 | +0.000102369467 |
| all / independent | −0.001239079944 | +0.000109747573 | +0.000109747573 |
| IID / learned | +0.000075822871 | +0.000003760312 | +0.000003760312 |
| IID / independent | +0.000101881362 | +0.000011116487 | +0.000011116487 |
| OOD / learned | −0.002364855958 | +0.000200978622 | +0.000200978622 |
| OOD / independent | −0.002580041251 | +0.000208378660 | +0.000208378660 |

两个 gradient 的原参数和 Brier 数值并不逐字相同；表内舍入相同不代表原值相同。exact 相对父的 IID learned 有 149/256 世界 Brier 更高，independent 有 143/256 更高；OOD 则分别只有 36/256 与 32/256 更高。每一方向的完整 ordinal 均可审计。

## 6. 精确修复与旧 QP 的新世界汇总没有分开

exact_active 和 rejected_qp 的六组对比，mean、逐世界 CVaR、calls、fees、completion、continuation、first-hit 七项保存标量都逐世界相等；root Brier 仍有约 1e−16 的差异。混合 CVaR 包围一致，差的区间跨零。该 unresolved/equality 不能错误解释成风险回退。

这次没有显示精确修复比旧 QP 有额外 fresh 收益。旧 1,236 支持状态中的一个教师动作修复，是数值实现资格的成果，不能改写成这里的泛化增益。同样，聚合结果和相对父改变数相同不足以证明两臂全部 237,103 个 action 字节相同；本报告未作该全量身份结论。

| 臂 | 完整轴相对父动作改变数 | IID | OOD |
|---|---:|---:|---:|
| exact_active | 12,223 | 3,655 | 8,568 |
| rejected_qp | 12,223 | 3,655 | 8,568 |
| gradient_original | 12,535 | 3,598 | 8,937 |
| gradient_guard | 12,535 | 3,598 | 8,937 |

这些是完整状态轴的动作计数，不是占用加权概率、分类准确率或赢利交易数。

## 7. 调用、费用与固定风险权重

exact-parent 的平均 calls：all learned +0.009167674922、independent +0.009025664913；IID 约 −0.0607，OOD 约 +0.079。对应 fee 的合并差约 +0.00225，IID 略降、OOD 升高。completion 在五臂全部世界均为 1，相关差全零；first-hit 与 continuation 是描述量，没有统一“越大越好”的解释。

固定 κ={0,1/4,1,4} 的效用展示保持全量。exact-parent 在 all 两 law 下 κ=0、1/4、1 的有限分布差为正，κ=4 为负；IID learned 从 κ=1/4 起为负，IID independent 在 κ=1、4 为负。没有选一个有利 κ 来覆盖其他负值。

canonical fee 已进入 R，不能再次无条件扣除成新质量指标；硬件/模型调用单价也未实测。研究完成、原球通过或抽象风险效用为正均不构成生产 NDU 定价或生产采用。

## 8. 一次事件的真实成本与终态

原四子阶段由父监督器在同一冻结源/输入下预建并等待 RELEASE；完整前阶段工件、stream SHA、manifest 与日志通过后才放下一阶段。原数值 profile 在 generation/Actor 前后绑定；单核及数值线程配置固定。预算为合计 CPU 验收 900 秒、外 timeout 1,200 秒/H 1,230 秒、H MemoryMax 请求 1 GiB、总输出 512 MiB，原正式合同全文见 [PROTOCOL_FROZEN.json](protocol/PROTOCOL_FROZEN.json)。未扩大预算。

| 阶段 | after-artifact-fsync CPU 秒 | 同阶段 wall 秒 |
|---|---:|---:|
| generation | 40.805062792 | 54.961044100 |
| actor | 64.634698490 | 74.060924580 |
| evaluation | 12.108237984 | 15.781689806 |
| statistics | 1.039103170 | 1.047707893 |

以上是阶段时点，不是最终总成本。原父终末 stdout 的 combined reaped CPU 为 **119.019717445 秒**，其中 controller CPU **0.320202445 秒**；wall **146.39625583495945 秒**。随后原 H 确认 durable exit0、全双日志、没有取消/外层超时。全部输出 **6,208 件 / 72,941,571 B**。源/输入运输与后续私包制作另计，旧 teacher、QP 失败、精确修复和梯度对照的成本也不包含在本次数字中。

统计子阶段的 `new_model_calls=0` 只表示统计没有新增 Actor；不能用它把整个确认事件的 1,185,515 调用写成零。本报告的独立保存汇总核验也没有新增这些科学工作。

## 9. 完整交付与限制

公开 [16 件冻结源](source/)、协议/输入索引、原 H request/start/status/stdout/stderr、四阶段 RESULT/VERIFIED、[完整统计](output/statistics/STATISTICS.json)、[独立解读](INDEPENDENT_RESULT_REVIEW_ZH.md)、[保存轴核验](SAVED_STATISTICS_AXIS_REVIEW.json) 与原字证据索引。统计中的 bad ordinal 与完整 512 case 轴全部保留，不截断坏例。

完整科学私包由同一事件原字封存到 ROG：

- 文件：`Hepta_B49_Fresh512_Five_Arm_Confirmation_20261222_0b80.private.zip`
- 大小：62,807,544 B；SHA `5d1979dbe29f0cde037139caa7b1ef203a8beb65c92b3dbe290721c65b89dae5`。
- 6,273 ZIP 成员在远端完整 CRC/SHA 核验，独立 file_info 核整包身份；**完整包没有下载到本地工作区**。
- 928,962 B compact 包已本地完整恢复，80 CRC/79 成员 SHA 及四完整 seal/RESULT/STATISTICS 由 ROOT 独立核对；这不等于 ROOT 重读所有 72.94 MB 科学载荷。

完整路径、外部运行库身份范围和运输成本见 [PRIVATE_ARCHIVE_INDEX.json](PRIVATE_ARCHIVE_INDEX.json)。原世界、密集神经输出、逐 PMF、参数体和 entropy 保留私有。Library 配额不足不重试上传；Git 出版不改变原科学状态。原数据现在已曝光，不得在下一次调参后仍把这 512 个世界叫作未见确认集。
