# Encoder 初值与受控状态压缩：固定04ff增量复核

固定来源为 `04ff6e557e95ea0217061eab5fe9c6e21edc96fa`，目录 `experiments/multimodal_output_portfolio/encoder_abstraction_20261229`。这是三个并发提交新增的14文件，不修改此前10d5科学快照的含义。本次精读理论、两个计算脚本、协议、freeze、原始结果、运行回执及既有review，核对13项manifest、5项源freeze，并以 `allow_pickle=False` 读取完整NPZ的180个数组。只重算保存数组的统计与身份，没有运行模型、求根、LP、DP或训练。

**结论：共同有界效用范围内的单调性、耦合差界以及有限时域压缩策略损失界成立；保存的有限模型结果与其数组相符。它给出encoder需要满足的受控分布条件，没有证明自然encoder已满足它。** 常数初值丢失决策所需信息时，后续再精确的NDU求解也无法恢复它。[理论][theory]、[实现][source]、[资格代码][qualifier]

## 1. 前提与范围保持

本profile固定完整创新／条件方差形式，`H(u)=(1+dt*rho)u+dt*lambda*logcosh(u)`，`C=1/(1+dt*(rho-lambda))`。对共同宽度D内的后继Y，风险函数方向导数的密度为

\[
1-\frac{\beta(Y-\mathbb EY)}{\sqrt{1+\operatorname{Var}(Y)/\Delta}}.
\]

该密度期望为1；`beta*D≤1`使其非负。沿同一有界区间内的线段积分可得单调性及 `|T_r(Y)-T_r(Y')|≤C||Y-Y'||_inf`。这是有界域充分条件，可包括零概率原子或有界连续law；不否定此前无界后继下的最小概率门与越界反例。[理论§1][theory]

终值在[-M,0]、奖励在[-R,0]，并满足

\[
H(-M)\le-M-\Delta R-\beta\Delta\left(\sqrt{1+M^2/(4\Delta)}-1\right)
\]

时，方差的区间上界M²/4和H逆的单调性给出相同范围保持。固定 `dt=.5,rho=.4,lambda=.15,beta=.3,M=2,R=.1` 的保存值为：`beta*M=.6`、`H(-2)=-2.30062479394816`、右端下界 `-2.1598076211353314`。数学稿还提供严格有理比较，范围保持并非只靠这三个浮点观察归纳。

## 2. 分布误差不能用embedding点距离代替

在共同耦合下，均值差不超过L1差，中心化作为L2正交投影给出 `|sd(Y)-sd(Y')|≤||Y-Y'||_2`；风险尺度对标准差的导数至多 `1/sqrt(dt)`。因此

\[
|T_r(Y)-T_{r'}(Y')|
\le C\left[\|Y-Y'\|_1+\beta\sqrt\Delta\|Y-Y'\|_2+\Delta|r-r'|\right].
\]

对L-Lipschitz的共同后继函数v，在有限二阶运输成本和适当可测性下取耦合下确界，得到 `C[(1+beta*sqrt(dt))*L*W2(P,Q)+dt*|r-r'|]`。这一步的W2针对**执行相同合法控制后的真实受控后继law**。低重建误差、相邻embedding或更大参数量均不自动给出该W2界。[理论§2][theory]

## 3. 有限时域策略损失：证明成立的具体条件

压缩映射必须能从当时已有观测计算；合法动作、预算、剩余交付义务及更新必须完整保留。两系统使用同一driver和已证明保持的效用范围，终端、奖励和推前转移误差须逐状态、逐合法动作统一受界。抽象Bellman需被准确求解，并固定tie rule。

设抽象后继值的Lipschitz常数为L，令

\[
E_H=\varepsilon_G,\qquad
E_t=C_t\left[E_{t+1}+\Delta_t\varepsilon_{r,t}
+(1+\beta_t\sqrt{\Delta_t})L_{t+1}\varepsilon_{P,t}\right].
\]

每步先在同一真实law下替换后继值，再用共同抽象值控制law／奖励差；有限动作的最大值不放大统一误差。对提升后的抽象策略作相同归纳，得到两个绝对误差都不超过E，故真实最优策略与提升策略的损失至多2E。这里没有把最大值算子声称为凹函数，也没有假定压缩后的观测过程自动Markov。[理论§3][theory]

自然PERC/MEM接口若丢失预算或可用动作，策略可能直接不可执行，2E界不能修复这种结构错误；若压缩需要未来标签，该映射也不满足因果实现条件。更新encoder、decoder或状态schema后，这些条件必须重新评价。

## 4. 实际执行与本次静态核对

| 保存的检查 | 实际数量／结果 | 范围 |
|---|---|---|
| 有界law耦合／单调比较 | 64项；包含128个独立Brent根对照，最大根差4.440892098500626e-16 | 共同4×4耦合，固定有界值，不是自然数据训练 |
| W2运输参考 | 16项；最大LP成本差5.551115123125783e-17 | 有序四点平方距离，包含零原子与端点分布 |
| 有限控制模型 | 36组全部通过 | horizon={1,2,4}、扰动={0,.01,.05,.15}、三个固定seed；不是36个自然任务 |
| 零扰动充分压缩 | 9组，保存最大regret为0 | 保留预算的压缩在这些专门构造模型中充分 |
| 保存数组 | 180个数组，形状、有限性、值／策略统计和合法预算mask匹配 | 本次读取数组重新汇总，没有重做DP |
| 原科学执行 | 1次、0训练步；资格主体8.654620320秒，外层10.328440181秒 | 本地CPU单核，512MiB地址空间上限、30秒时限；不是Colab、native或HIA |

完整状态为“4类进度×不可变输入bit×4档预算”，每层32状态；抽象保留进度和预算，每层16状态。五个动作成本为0/1/1/2/3。源码实际以完整转移law评价提升后的抽象策略，保留真实bit，不把抽象自评冒充真实策略价值。[资格代码][qualifier]、[完整结果][result]、[数组][arrays]、[执行回执][receipt]

本次从保存数组逐项重新算出的三组stage统计与JSON完全一致：真实最优／抽象值误差、提升策略／抽象值误差、真实最优／提升策略regret。所有保存动作符合对应预算；全部值仍在[-2,0]容差内。跨模型保存的最大regret约0.00404464537，最大值误差0.15（包含终端），最大E约0.219149174；这些跨模型最大值不能被组合成同一模型的紧致性比例。所有指定比较均通过原容差，没有改门。[本次静态身份与统计](ENCODER_ABSTRACTION_REVIEW.json)

## 5. 信息丢失反例及结论边界

均匀bit决定正确动作，正确终值0、错误-1。完整信息取值0；常数encoder使任何与bit独立的确定或随机动作都得到相同的半对半law。保存NDU值为 `-0.45090918933465274`，损失严格正。这是不可恢复信息的条件反例，不是自然HCSN encoder已失败的实验。

另一记录用原子概率1e-8得到无界域全局因子约2121.32，而当前有界域因子仍为0.6。两个门适用域不同，不能据此删除旧无界反例或把有界证明扩大到任意后继。

本阶段仍调用固定V1 `moment_risk.py`，父模块SHA为 `a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec`；本轮新V2/V3接口不会被自动采用。上述结果的值域很小，V1极大数反例不直接否定它们的已测范围。F64残差及比较容差没有提供全域机器舍入界、真实任务转移界、自然encoder学习或decoder语义保证。

## 6. 交付身份

13项manifest及5项源freeze均匹配固定04ff内容。NPZ为103079字节，SHA256 `bd2a16527f213b45f26623abee5e8848904dc6cff1f40da81a4e0b8f34f1917b`；资格JSON为67270字节，SHA256 `43c7ed546a77e14325f1046a8c1dd85545efbdb441bd8d5158ee70655e18238a`。原stderr文件为空，本次通过其Git blob读取确认；二进制通过同一固定ref的base64文件接口取回，不依赖文本抓取对二进制的解释。原冻结中的 `scientific_qualification_executed=false` 是执行前状态，后续真实运行以回执和结果为准。

[theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04ff6e557e95ea0217061eab5fe9c6e21edc96fa/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/THEORY_ZH.md
[source]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04ff6e557e95ea0217061eab5fe9c6e21edc96fa/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/abstraction.py
[qualifier]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04ff6e557e95ea0217061eab5fe9c6e21edc96fa/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/qualify.py
[result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04ff6e557e95ea0217061eab5fe9c6e21edc96fa/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/results_local_v1/QUALIFICATION.json
[arrays]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04ff6e557e95ea0217061eab5fe9c6e21edc96fa/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/results_local_v1/FINITE_ARRAYS.npz
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04ff6e557e95ea0217061eab5fe9c6e21edc96fa/experiments/multimodal_output_portfolio/encoder_abstraction_20261229/RUN_RECEIPT_LOCAL_V1.json
