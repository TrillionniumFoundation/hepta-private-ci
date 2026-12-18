# Hepta Neuron：保留完整 reference 价值的共享权重修复

日期：2026-12-17（America/New_York）。源码与协议先冻结于 [3331e141](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3331e141773e2ff1c51c1fe645449e2267a40dcf)，随后执行一次求解、一次完整原 Actor 检查。

## 实际完成结果

本次关闭一个明确的设计集问题：在减少参数修改量时，保住已经取得的 reference 全状态价值。上一版仅保住原始 parent，相对更好的 reference 有 2/33 个根收益下降；本次把 reference 完整 continuation 值设为每个状态、每条规律的下限。

共享 196 个 head 参数由一份实际 checkpoint 修改，重新装入原 Actor。所有 13,452 个状态、两套固定规律的完整值均不低于 reference。相对原始 parent 的 head 修改范数由 **0.10591779845933509 降至 0.08639630412285487，减少 18.4308%**。共同的 W1 charges 列删除不计入 head 范数，不能将百分比解释为全模型修改量的同幅下降。

| 指标 | independent law | learned law |
|---|---:|---:|
| 相对 reference 受损状态 | 0 / 13,452 | 0 / 13,452 |
| 相对 reference 改善状态 | 46 | 46 |
| 相对 reference 根下降 / 相同 / 上升 | 0 / 33 / 0 | 0 / 33 / 0 |
| 相对原始 parent 受损状态 | 0 | 0 |
| 相对原始 parent 改善状态 | 342 | 342 |
| 相对原始 parent 改善根 | 9 / 33 | 9 / 33 |
| 相对原始 parent 平均根增量 | 0.04697042644978871 | 0.04594129714378623 |

候选改变 reference 的 24 个动作。46 个改善状态间存在传播关系，不能视作 46 个独立样本。33 个根值全部与 reference 相同，因此本次保留已有根收益并改善部分内部状态，同时减少参数修改量；没有取得额外平均根收益。

## 固定问题和可验证数学界

固定原始 θ₀、reference、charges 列已清零后的 hidden49 和两个完整 law DAG。对每条规律 ℓ，以 reference 完整值 Vᵣ 计算其 continuation 动作值 Qᵣ，定义

\[
S_r(s)=\bigcap_\ell\{a:Q_r^\ell(s,a)\ge V_r^\ell(s)\}.
\]

相同 hidden/mask 的状态对这些集合求交，取组内一致的 reference 获胜动作作为 witness。全部 8,202 组交集非空，只要求 witness 打败 unsafe 动作；其他 safe 动作获胜仍然允许。

在有限 DAG 上，若每态实际动作都在 Sᵣ(s)，依概率非负性与相同费用约定，逆拓扑归纳给出所有规律、所有状态 V_new≥Vᵣ。比较依赖同一终端、合法集和固定规律；没有证明保存规律等于真实市场。

三个 continuation 分数线性，提交分数为 ±tanh(z/2)。采用严格有向区间、全局二阶余项 d²/10、每组 |h·ΔB|≤1，构建凸二次不等式。对编号小于 witness 的 unsafe 动作保留 2⁻²⁰ 余量，其余使用弱比较以匹配 first-max tie。目标是在相对原始 head 半径 4 内最小化 ½‖θ−θ₀‖²。

共有 **19,943 比较 + 16,404 trust + 1 半径 = 36,348 条约束**。数值求解只提出候选，随后将 binary64 原字和冻结系数转为精确有理数重算全部原约束，均通过。

46 个非负对偶乘子给出该固定凸问题的精确原始—对偶 gap 上界约 **1.5053214338612536×10⁻¹¹**。强凸性给出到这个问题唯一最优点的距离小于 **5.487×10⁻⁶**；后者的平方大于等于两倍精确 gap，另用 Fraction 核验。界仅针对固定 witness、trust、余量和可写 head，不是所有参数族或全局 NDU 的最优性。

## 来源恢复和实际执行

此前 v2 precheck ZIP 因 transport 中断未保存。本次 131 个原输入全部按既有 manifest 的 SHA 与大小恢复，用未改 compiler、interval 和 precheck 确定性重建 derived problem。comparison 数、总约束数、reference 精确最小 slack 与目标均与保留的原工具输出一致。新 derived 文件明确标为重建，不冒充旧压缩原件，不将旧预检重复计为新科学实验。

新科学阶段只调用一次 SLSQP，200 iter / ftol 10⁻¹²、worker 180 秒、外层 300 秒。实际四次迭代约 **3.641 秒**。它用解析目标/约束导数；没有神经反向传播或 SGD，也不应称为没有任何导数算术。

数学门通过后先冻结完整候选，162,015 字节，SHA-256：

`323f5703c86a6e51b6cdd945630d4e1627364ce6cc60effcf26ceda04af5de31`。

之后才实际调用原始 `NumpyPolicy.predict` **13,452 次**，重算解析表示、隐藏层、四输出、sigmoid 和六动作 first-max；全部动作在 reference 安全集内。66 张 law 图上执行 **26,904** 次新状态值更新，并对保存 reference 做另外 26,904 条 Bellman 直接代入核对。全图结果见前表。

监督墙钟 **40.078 秒**，科学过程 **39.475 秒**，峰值 RSS 440,264 KiB。完整时间包括重建、求解、精确检查、Actor、价值和输出。source/input manifests 执行后再核，全部字节不变。本阶段没有对应新约束的 BP 对照，不能声称本候选质量优于传统训练或全流程训练具有同倍加速。

## 结论范围

已关闭的是 **33 个已曝光设计世界上，保留 improved reference 全状态价值并缩小共享 196 维 head 修改量** 的求解和实际验证问题。v1 负结果保留，原 target 与本次 reference target 分开。

本次没有新世界、熵或独立质量检验，没有把 Fresh128 暴露世界用于这次求解。先前泛化损失仍须由冻结候选后的新世界及连续显著性账本处理。

模型是历史 Fit53 binary64 85→48→4 图，pocket4 Laya PRICE+ACT 是另一图。HIA F32 字编辑内核不能自动继承本 F64 候选的 margin、argmax 和价值保证。F32 转换、native 执行、PRICE/ACT/费用共同 NDU 与生产发布均有各自的证明和验证要求。

原权重、hidden、全部状态与候选保持私有。公开结果为源码、协议、身份、精确约束结果与聚合统计；没有将私人模型上传公开 Git。
