# fit53 真实 READ 接口能否确定未来任务期望：33 状态精确证书

## 1. 本轮回答了什么

**在实际 fit53 的 31+2 状态参考 law 上，已选定的 12 个受控单次 READ 分布不能确定全部未来 endpoint 期望。** 六个与 READ 同时刻的短时目标可辨识；六个较长时目标，以及六个原 deadline6 的恒定旧 IID 公开 schedule 目标，均有严格反例。每个反例是两组合法、严格正的 33 维信念：它们给出完全相同的 12 个 READ 条件分布，但未来正 endpoint 概率不同。

这次把“隐藏状态和信用是否足够”缩小成了一个可证明的观察接口问题。**它没有证明原网络的完整 encoder 失败，也没有证明反例信念可以由原 TRAIN64 的历史达到。** 原策略可能使用更丰富的预测 bank、公开 schedule、历史或其他信息；本次没有把这些信息等同于 A，也没有执行策略评估。输入只有固定参考和真实发射合同，没有新训练、神经 forward、抽样、blind 数据或 owner 调用。[结果](RESULTS.json)、[精确证书](CERTIFICATES.json)、[独立检查](VERIFICATION.json)保留了全部 18 个目标。

## 2. 先固定真实合同，再计算

本轮依赖固定 #8028 头 `57655b024867fc861f0d7d82a2d930265c5e69ee`。参考 JSON 解压 SHA-256 为 `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`，435016 字节；保存的原 gzip 为 131815 字节，SHA-256 为 `19fb6a5211008922f93ab81087e5801fbdac2e76bcdb838b01534ca0d6454b2b`。完整依赖和 Git blob 身份见 [SOURCES.json](SOURCES.json)。

读完 `lib.rs` 的发射、belief、future、due_request、legal，以及 `policy_normalized.rs` 的 qualified law 后，先封存 [PROTOCOL.md](PROTOCOL.md) 和 [FROZEN.json](FROZEN.json)，然后才构造 A、计算秩或选择反例。协议 SHA-256 为 `67a2a7543b9091ce30c5c6fb2a9592079b9ee049999251e2cc7701b16f39eea7`。

这里使用原 **31 个活动节点加下、上两个 refractory 状态**，顺序不变；refractory 的恢复率为指数分布的跳转率。本轮不使用前面新建的确定性不应期 bridge，也不把 fit53 物理参数替换成新学的 reset mixture。原生成元活动区的左右速率为

\[
q_+=\frac{\sigma^2}{2\Delta x^2}+\frac{\mu_d}{2\Delta x},\qquad
q_-=\frac{\sigma^2}{2\Delta x^2}-\frac{\mu_d}{2\Delta x},
\quad\mu_d=\text{drift_bias}+\text{gain}\,d.
\]

边缘活动节点向对应 refractory 状态跳转，两个 refractory 行再以 recovery rate 乘原 Gaussian reset bin 概率返回活动区。此次只使用已封存的历史转移表；没有重算 expm、改生成元或主张连续扩散精确性。[S1][S2]

原 reference 保留历史 raw F64 表；qualified reference 的定理指定另一层明确的有限 law：**逐行精确归一化原 F64 的 T 和 C，可靠度和失败概率使用精确补数**。本轮逐个 binary64 word 转 Fraction，再除以精确行和，严格遵循该 law。原始字节不变。最大原始行和偏差为 `2.051874295472267e-14`，归一化造成的最大单元素变化为 `3.863652630061537e-15`。这些量只描述 raw 表到声明 finite law 的变化；不是连续解误差证书。[S3]

## 3. A 是可重复的受控观察设计

固定未知初始信念 \(p\in\Delta_{33}\)。设可以制备具有同一个 p 的独立副本，分别选择旧 IID 公开支持内的单次 READ 条件：

| 量 | 固定值 |
|---|---|
| drive | −1、0、1 |
| 一个边界的 duration | 0.25、0.5 |
| due tick 的 reliability | 0.65、0.85 |
| failure probability | 原 binary64 的 0.08，补数精确计算 |
| READ delay | 一个边界 |

共有 12 个条件。**这是 12 种单次 READ 的条件概率 law；不是同一轨迹上已有的 12 次观察，也不是一个 READ 样本就给出这些概率。** 为写成一张随机矩阵，令选择每个条件的概率为精确 1/12，并把条件标签作为观察的一部分；每个条件有 failure、decoded 0、decoded 1 三类，故 \(A\in\mathbb R^{36\times33}\)，\(Ap\) 是联合 law。

原合同是 current-at-due：先传播到到期 tick，再使用该 tick 的 reliability 和 decoder C；失败是与隐状态无关的公开概率。活动坐标零属于非正类，两个 refractory 坐标分别为 −1、+1。定义

\[
s_i=\mathbf1\{x_i>0\},\quad k_{d,t}=P_{d,t}s,
\quad a_\rho=\rho C_{01}+(1-\rho)C_{11},\quad
\beta_\rho=(2\rho-1)(C_{11}-C_{01}).
\]

因此一个条件的三个观察行是

\[
\frac{f}{12}\mathbf1^T,\quad
\frac{1-f}{12}\big[(1-a_\rho)\mathbf1^T-\beta_\rho k_{d,t}^T\big],\quad
\frac{1-f}{12}\big[a_\rho\mathbf1^T+\beta_\rho k_{d,t}^T\big].
\]

令 B 的第一行为常数 1，另外六行为 \(k_{d,t}^T\)，按 duration 再 drive 排序。上述分解给出 rowspan(A)⊆rowspan(B)；每个条件的行和给出常数行，且 \((1-f)\beta_\rho\ne0\) 允许反解 k，故

\[
\operatorname{rowspan}(A)=\operatorname{rowspan}(B).
\]

真实 decoder 下，两个 \((1-f)\beta_\rho\) 分别为约 `0.26763636363636367` 和 `0.6244848484848484`。改变这两个非退化可靠度只改变同一个 k 的仿射标度，**不增加线性可辨识维数**。它会改变统计精度。按单个条件的成功 decoded-1 概率反解 k 时，概率估计误差的放大系数分别约为 3.7364 和 1.6013；这不是完整估计器的样本复杂度结论。[S1][S3]

## 4. 任务期望可辨识的充要条件

令 r 为一个固定未来正 endpoint 的 backward 函数，其第 i 项是以状态 i 开始的目标概率。对于任意合法信念，任务期望为 \(r^Tp\)。则

\[
\forall p,q\in\Delta_{33},\quad Ap=Aq\Longrightarrow r^Tp=r^Tq
\quad\Longleftrightarrow\quad
r\in\operatorname{rowspan}\begin{bmatrix}\mathbf1^T\\A\end{bmatrix}.
\]

**充分性。** 若 \(r=c\mathbf1+A^Tu\)，则 \(r^Tp=c+u^TAp\)，由观察 law 唯一确定。

**必要性。** 若 r 不属于该行空间，有限维正交补给出 v，使 \(\mathbf1^Tv=0\)、\(Av=0\)，但 \(r^Tv\ne0\)。改变 v 的符号使最后一项为正。令 \(v_+=\max(v,0)\)、\(v_-=\max(-v,0)\)、\(L=\|v\|_1\)，且预先固定 \(\epsilon=1/50\)。由于 v 的和为零，\(\sum v_+=\sum v_-=L/2\)。构造

\[
p_+=(1-\epsilon)\frac{2v_+}{L}+\frac{\epsilon}{33}\mathbf1,
\qquad
p_-=(1-\epsilon)\frac{2v_-}{L}+\frac{\epsilon}{33}\mathbf1.
\]

二者严格正、质量恰为 1，\(Ap_+=Ap_-\)，而

\[
r^T(p_+-p_-)=\frac{2(1-\epsilon)}L r^Tv>0.
\]

所以同一观察 law 不能唯一确定任务期望。这里没有使用有限样本噪声：即使精确知道 12 个条件 law，这个歧义仍存在。任何只依赖该 law 的确定性预测器，在此二元反例上的最大绝对误差至少是任务差的一半；随机估计器的对应两点平均绝对风险也有同一下界。这只是该接口、该信念域和该目标的结论。

## 5. 固定目标与实际结果

表目标为历史 12 个 \(P_{d,t}s\)，其中 t∈{0.25,0.5,0.75,1.5}。原 deadline6 目标为六个 \(P_{d,t}^6s\)，其中 t∈{0.25,0.5}，在六个边界维持相同 drive 和 duration。这里 deadline6 表示第六个边界，物理经过时间分别为 1.5 和 3；没有把它错误解释成固定物理时间 6。

\(P^6\) 直接使用六次相同的 normalized stored operator，**没有拿另一张长时表替代**。历史表来自有限 CTMC 的 F64 expm，并不意味着逐行归一化后还能要求精确 semigroup 等式。六个恒定 schedule 都在旧 IID 公开支持内，但不是对原 64 个 TRAIN 世界重新评估。

精确 7×7 可逆子式证实 \(\operatorname{rank}(B)=7\)。所用状态列为 `[28,2,15,20,9,32,23]`；证书给出精确逆和非零有理行列式，后者的浮点近似为 `−8.860481118732466e-10`。因为 B 含常数，33 状态 simplex 的 32 个切向维度中，有 26 个方向不改变这个观察接口。它不是“36 类观察就能恢复 33 状态”的计数问题。

六个包含性正控制全部通过：t=0.25、0.5 的各三个 drive，r 本身就是 B 的一行。它们的行系数 L1 范数均为 1。其余全部结果如下；“差”是本轮预定有限 witness 家族中所选信念对的目标差，并非全局最大的可能歧义。

| 目标 | drive | 表时长 / 每步时长 | 是否在行空间 | 正 endpoint 概率差 |
|---|---:|---:|---|---:|
| 历史表 | −1 | 0.75 | 否 | 0.003229050519768133 |
| 历史表 | 0 | 0.75 | 否 | 0.0002292902418982788 |
| 历史表 | +1 | 0.75 | 否 | 0.003146853838549941 |
| 历史表 | −1 | 1.5 | 否 | 0.006855135113561964 |
| 历史表 | 0 | 1.5 | 否 | 0.0003292622427232752 |
| 历史表 | +1 | 1.5 | 否 | 0.008260357739850212 |
| 原 deadline6 | −1 | 0.25 | 否 | 0.006855135113561923 |
| 原 deadline6 | 0 | 0.25 | 否 | 0.0003292622427232448 |
| 原 deadline6 | +1 | 0.25 | 否 | 0.008260357739849990 |
| 原 deadline6 | −1 | 0.5 | 否 | 0.0038871384350214694 |
| 原 deadline6 | 0 | 0.5 | 否 | 0.0002076188901856312 |
| 原 deadline6 | +1 | 0.5 | 否 | 0.005169724089033594 |

所有非成员结论都由非零**精确有理数**和精确相同的 Ap 证明，不使用“小残差看起来为零”的判据。最小差为约 0.000207619；最大差约为 0.008260358。证书在声明的有限 law 上成立，未给出连续扩散或其他参数总体的统一结论。

例如原 deadline6、drive=+1、每步 t=0.25 的反例，目标概率分别为

\[
r^Tp_+=0.6066149465362457,\qquad
r^Tp_-=0.5983545887963957.
\]

两信念都对所有 12 个 READ 条件给出同一分布。下表列出偏离统一底质量的八个坐标；其他 25 个状态在两信念中都恰为 \(\epsilon/33=1/1650\)。坐标零明确属于非正类。

| 状态索引 | 归一化坐标 / 类型 | p+ | p− |
|---:|---|---:|---:|
| 2 | −0.8125，active | 0.4459972461695272 | 0.0006060606060606061 |
| 9 | −0.375，active | 0.0006060606060606061 | 0.003088496275799545 |
| 15 | 0，active | 0.04666098736392936 | 0.0006060606060606061 |
| 20 | 0.3125，active | 0.03609075327406104 | 0.0006060606060606061 |
| 23 | 0.5，active | 0.0006060606060606061 | 0.0664793962711974 |
| 28 | 0.8125，active | 0.45367525561672484 | 0.0006060606060606061 |
| 31 | −1，lower refractory | 0.0006060606060606061 | 0.4686883131454859 |
| 32 | +1，upper refractory | 0.0006060606060606061 | 0.4441680367317596 |

表中十进制数只是阅读用近似，严格归一化和相等性由 Fraction 证书负责。在此反例上，任何仅使用 A p 的 endpoint 概率预测器的最坏绝对误差至少为 `0.004130178869924995`。两者正概率都超过 0.5，**不能仅凭此差就声称最优 submit 符号不同**；完整 READ/WAIT/成本价值和策略优势也未在这里计算。

## 6. 可辨识与数值稳定是两件事

B 的奇异值约为

\[
(9.98538,\ 3.14042,\ 0.354244,\ 0.182720,\ 0.0337714,\ 0.00575728,\ 0.000753795),
\]

其当前行标度下的 2 范数条件数为约 `13246.822038086279`。这是一项有限矩阵数值诊断，受基与标度影响；不是原网络的条件数，更不是一个自动成立的样本量或泛化下界。虽然归一化的最大元素变化仅约 3.86e−15，严格 rank 与数据辨识质量仍需分开陈述。本报告没有把微小奇异值判成可用训练信号。

浮点导出数组中，同观察反例的最大 Ap 差约 `1.10e-17`；这只用于排查导出错误。相同 law 的核心证据是精确有理相等。全部信念的最小质量为 `1/1650`，不是靠允许负“概率”构造反例。

## 7. 最小修复的严格含义

对一个行空间外的目标 r，零个新增独立线性特征不可能解决这个接口上的歧义；增加一个可获得的统计 \(r^Tp\) 就足够。因此“最少一项”是**允许任意新增线性功能时的维数结论**。它不是一个无需外部信息就能从 Ap 计算出的捷径：如果能从 Ap 算出 r^Tp，原目标本来就在行空间内。

若内部模块本来保留完整 belief，它可以直接计算并通信 \(r^Tp\)；若观察者只能看到现有 READ law，则需要额外获取信息。按真实发射规则，在目标 horizon 进行 READ，其成功 decoded-1 概率为

\[
u=(1-f)\left[a_\rho+\beta_\rho r^Tp\right].
\]

当 \((1-f)\beta_\rho\ne0\) 时，该新增 law 和常数行即可反解目标期望。这可以解释一个实际观测类型如何补入所缺的行。原 `legal` 允许在健康、有预算、无 pending 且 delay 可在第六个边界到期时发起 READ；但是**等待到目标时刻取得观测不能提供免费的提前预测**，也没有免除抽样、成本、失败和估计误差。[S1]

对一组目标 R，允许任意线性特征时，最少新增维数为

\[
\operatorname{rank}\begin{bmatrix}B\\R\end{bmatrix}-\operatorname{rank}(B).
\]

本轮没有优化真实可执行观察 schedule，也没有计算该整族增广秩。仅增加 refractory 占比、价格均值或 safety-margin 均值是否足够，应重新检验对应增广行空间，不能因为它能区分上面某一对信念就宣称修复所有信念上的任务识别。本轮 A 完全使用真实 READ 合同，没有把价格矩作为额外观测悄悄加入。

## 8. 对隐藏信用与原目标的实际影响

这给当前 blocker 增加了一个明确边界：**拟合某个短时观察 law，即使拟合完全正确，也可能没有唯一确定未来任务价值所需的信息。** 它与此前“模型自产 spike 的同分布似然不自动产生任务信用”相容，但不是同一证明：前者是观察接口的可辨识性，后者是目标函数及 score 期望的问题。

已有 #8030 的固定有限 TRAIN 安全 Q 编辑正例不受本反例推翻；其 full State、encoder、safe-action 约束与本 A 不是同一个接口。已有 #8025 的固定 Q 表达性证书，也不能被本次一般 belief 定理替代。要判断实际原网络还缺多少信用信息，下一步需要明确它保留的全部特征及原历史的可达信念域，然后在该域上检验目标是否由特征唯一决定。**该可达域步骤本轮未做**。

多次或自适应 READ 的联合历史含有如 \(P D_y P D_z\mathbf1\) 的新观察行，可能增加可辨识信息。本次只固定单次条件 law，不能把 26 个不可见方向外推到所有观察策略。固定 teacher、外部未来观测、重构或跨模态目标也可能提供额外信息；这里没有声称必须人工标签。

没有由此获得全网免 BP、训练时间优势、策略最优性、全模态规模优势或真实生物神经动力学验证。已经闭合的是这个具体接口上的充要判据、实际有限 law 的反例，以及受限定的线性修复条件。

## 9. 独立核验与复现

`study.py` 共 230 行，使用公共分母的整数矩阵向量幂精确计算六步目标；最大公共分母为 13907 bit。`verify.py` 共 130 行，不导入 producer；它从原 gzip 重新构造 law，以完整两阶段 decoder 发射矩阵生成 A，以逐步 Fraction 递推独立重算 P^6，再逐项核验概率质量、可逆子式、所有包含性和所有同观察信念对。它不把 producer 的浮点残差当证据。

一次 producer 用时约 2.56 秒；一次独立 verifier 用时约 4.50 秒（CPU 约 4.99 秒）。两者均为轻量 CPU 数学计算，时间仅描述这次实现，不与训练作比较。所有 18 个目标的检查通过；六个包含性正控制通过；没有失败门被删除或后改。两份新 Python 合计 360 行，均无 `from __future__`。

在本目录运行：

```bash
python study.py
python verify.py
```

需要 Python 3.11+、NumPy、SciPy。脚本先校验冻结协议及所有依赖 SHA。复跑会更新本目录结果和计时；若要保留当前归档，请先把整个目录复制到新位置。精确证书不依赖浮点 QR 的理论正确性：QR 只建议子式，实际秩由精确可逆关系证明。QR 在其他软件版本选择不同合法子式时可能产生另一个有效见证，因此不要把跨版本的证书逐字节一致作为数学正确性的条件。

## 固定来源

[S1] [#8028 固定头 lib.rs：发射、belief、future、READ 合法性与到期事件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/reader-stage/src/mcp/weight_semantic/lib.rs)。完整副本在 `source/lib.rs`。

[S2] [#8028 固定头 physical compiler：原 31+2 生成元与输入身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/construction/compile_physics.py)。完整副本在 `source/compile_physics.py`；本轮只读，未执行此编译器。

[S3] [#8028 固定头 normalized law：精确行归一化与 current-at-due 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/reader-stage/src/mcp/weight_semantic/policy_normalized.rs)。完整副本在 `source/policy_normalized.rs`。

[S4] [#8028 固定头 reference evaluator：独立环境与 deadline endpoint](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57655b024867fc861f0d7d82a2d930265c5e69ee/qualification/wsp_physics_factorial_train64_20261205/source_members/reader-stage/src/mcp/weight_semantic/policy_reference.rs)。完整副本在 `source/policy_reference.rs`；本轮没有运行该 evaluator 或 owner。
