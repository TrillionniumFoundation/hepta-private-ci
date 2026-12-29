# NDU 主线增量审阅：矩标定与训练梯度

日期：2026-12-29。固定提交：`db05b0042bb855189bcd4ff9ce9895172ac50535`。本轮精读该提交新增的两个理论原稿、README、候选来源说明、发布清单及三份独立审阅，包含失败筛选补充。原文保持不变；本轮未训练、采样、求解或调用模型/原生核，也未建立新的计划所有者。

## 1. 对当前接线顺序的直接影响

**先定义内容如何进入 NDU 目标，再连接内容训练梯度；将矩标定作为冻结问题上的独立评价步骤。** 两组增量都已通过记录中的数学独立审阅，但仍为 SOURCE ONLY。原稿保留的“待审”字样是历史形成状态，不能据此忽略后续审阅，也不能把审阅通过改写为真实数据标定或训练完成。

### LEARN：补上真实目标路径

梯度原稿首先证明：若图中的 phase、余额、槽数、合法动作、费用、完成收益与终端损失均不依赖内容模型参数，decoder 输出又不反馈到这些字段，则每个固定合法策略及有限最优值对这些参数的导数为零。真实执行 encoder/decoder 本身不能产生该目标缺少的内容梯度。

因此，当前完成/费用控制可以继续作为 CTRL 的调度目标；内容训练需要明确 `参数 → 输出或联合后继概率 → 内容效用/继续值` 的路径。零梯度结论针对未反馈到合同的内容参数，不能扩张为任意参数化控制策略都没有调度信号。

### PRED：标定两个继续值族的矩

新路线直接控制经验最优继续值和实际完整策略继续值在真实联合后继上的一、二阶矩。它可能免去原 TV 路线的支持大小并集因子，但仍要求完整合法后继范围、阶段条件 IID 和未来可测性。没有统计上的支持因子，不表示状态抽象、完整后继描述或范围求取的计算成本消失。

### CTRL：分别保留策略 gap 与统计传播

新界把局部矩误差传播为完整策略损失。它要求实际报告策略对应证明中的完整规则；不能用局部动作误差代替完整策略 gap，也不能由全局失败标志任意重写晚期策略后继续使用原证明。

## 2. 已核对的条件性数学结论

两稿沿用同一特定有限算子及共同不变域 \([-M,0]\)，要求 \(\Delta>0\)、\(\rho>\lambda\ge0\)、\(\beta\ge0\)、\(\beta M\le1\)。记 \(C=[1+\Delta(\rho-\lambda)]^{-1}<1\)。本轮逐式检查与已有独立审阅一致，未发现新公式错误。

**矩标定。** 对合法支持上的继续值宽度 \(w\)，经验方差采用分母 n。中心化一、二阶矩给出

\[
|\widehat v-v|\le\tfrac54w^2a,
\qquad L_{\rm mom}(w)=w+\tfrac58\beta w^2,
\qquad a_j=\min\!\left\{1,\sqrt{\frac{\log(8J/\alpha)}{2n_j}}\right\}.
\]

8 来自双继续值族、双矩、双尾；\(\Delta\) 在风险导数中消去。令 \(\varepsilon_t\) 覆盖该阶段全部合法动作和两个继续值族，则

\[
E_H=0,\quad E_t=C(E_{t+1}+\varepsilon_t),\qquad
V_0^*-J_0^{\widehat\pi}\le\min\{M,\gamma+2E_0\}.
\]

其中 \(\gamma\) 是实际完整经验策略的求解与数值误差。固定样本数、正确联合条件分布、全支持范围和实际策略的数据依赖都是前提；观测 min/max、相关长轨迹或四份独立模态边际不能自动替代它们。

**训练导数。** 在参数邻域内固定 DAG、支持和合法性，令 \(m=\sum p_i y_i\)、\(v=\sum p_i(y_i-m)^2\)、\(s=\sqrt{1+v/\Delta}\)，以及 \(D=1+\Delta\rho+\Delta\lambda\tanh U\)。概率切向满足 \(\sum_i dp_i=0\)，则

\[
dU=\sum_i\frac{p_i}{D}\left(1-\frac{\beta(y_i-m)}s\right)dy_i
+\sum_i\frac{y_i-\beta(y_i-m)^2/(2s)}D\,dp_i
+\frac\Delta D\,dr.
\]

继续值系数非负且总和为 \(1/D\le C\)，但共享参数的概率、rate 直接项和终端梯度仍须保留。固定经验计数的 \(dp=0\) 模式与参数化真实概率的 \(dp\ne0\) 模式不能混用。最优动作有严格间隔时可沿稳定分支求导；并列时应使用活跃完整策略的方向导数，固定 tie 规则不生成一般最优值梯度。

## 3. 尚未被这些证明解决的条件

| 层面 | 已建立 | 接入时仍须验证 |
|---|---|---|
| 内容目标 | 完成账本无内容依赖时的零梯度结论 | 内容敏感效用、真实联合任务、参数到输出/概率/效用路径 |
| 预测标定 | 两个继续值族的同时矩界 | 阶段条件 IID、完整支持、范围和未来可测性确实成立 |
| 数值实现 | 实数矩界及局部求根倒斜率误差界 | 稳定方差/区间算术、完整策略 gap、模型 Jacobian 与梯度误差 |
| 学习估计 | 固定图隐式导数与固定策略梯度界 | 离散采样梯度语义、plug-in 偏差/方差、encoder 改变状态或支持的处理 |
| 失败与选择 | 在补充条件下，无条件错误报告概率至多 \(\alpha\) | 实际报告策略等于全数据阶段规则；重复运行、数值失败及多种方法的联合预算 |

失败补充已闭合原稿的一处表述风险：先在全部数据上定义阶段局部策略，再由全局事件 G 决定是否报告；G 不改写证明使用的策略。所得是 \(P(G\cap\mathrm{bad})\le\alpha\)，不是 \(P(\mathrm{bad}\mid G)\le\alpha\)。只报成功运行或在 TV/矩界中事后挑较小值，必须另有共同有效事件或预算分配。

## 4. 对七族现有接口的增量要求

| 细胞族 | 在既有接线中增加的明确责任 |
|---|---|
| PERC | 在一次矩标定及固定图梯度检查期间冻结 encoder、特征与状态划分；改变支持/合法性作为新的模型问题记录 |
| MEM | 保留联合后继、阶段、条件采样来源和簇身份；缓存重放与新鲜条件样本分开 |
| PRED | 同时提供最优与实际策略继续值族，合法范围、分母 n 的矩及统计误差；不把经验零频率视为真实零概率 |
| CTRL | 保留共同不变域、完整策略 gap 和实际费用；确保晚期规则不依赖禁止的早期样本或全局 fallback 改写 |
| VERIFY | 分列值误差、统计误差、状态抽象误差和梯度误差；通过现有 owner/ledger 合并重复检验和方法选择的预算 |
| ACT | 将真实输出质量、失败和资源成本作为同一后继事件记录；规划、编码、失败与执行费用各实际计入一次 |
| LEARN | 显式选择经验图或参数化真实 law；核对 dy/dp/dr/终端项及分支条件，再执行内容学习与独立确认 |

HIA 的近期入口应先消费已冻结的合法表、联合样本和参数身份，保留上述误差项与数值区间。现有 typed update、parent freeze/fence 继续承接候选生命周期；它们本身不能证明阶段采样条件或提供缺失的内容目标。本增量不引入新的计划 owner、采样通道或第二套 RSI 判定协议。

## 5. 来源与本轮执行范围

- [矩标定原稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db05b0042bb855189bcd4ff9ce9895172ac50535/research/ndu_portfolio_continuation_20261229/continuation_moment_calibration_v1/THEORY_SOURCE_ONLY_V1_ZH.md)：10,093 字节，SHA256 `02ed27eb3486e01e6c6914d3a1ed9b9fe148d7defc22e6219f8f3d8d78b82b19`。
- [失败选择补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db05b0042bb855189bcd4ff9ce9895172ac50535/research/ndu_portfolio_continuation_20261229/continuation_moment_calibration_v1/FAILURE_SELECTION_ADDENDUM_V1_ZH.md)，连同首次和补充独立审阅一起解释原第 5 节。
- [训练梯度原稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db05b0042bb855189bcd4ff9ce9895172ac50535/research/ndu_portfolio_continuation_20261229/ndu_training_gradient_v1/THEORY_SOURCE_ONLY_V1_ZH.md)：7,541 字节，SHA256 `f804bc9b40c91a5a15a6db77c47cb78e161bfb4aabf09c6e95717ce00a32888b`；其 ROOT_TRAINING_GRADIENT_REVIEW_V1.json 逐项复核导数、分支与抽样边界。

两份发布清单与候选记录保留了源文件身份和零科学执行范围。本轮仅增加此审阅。原稿已覆盖零梯度、并列分支、值误差不推出梯度误差及失败筛选反例；尚无新的数值梯度实现需要资格检查，因此未重复有限差分、反例计算或训练。

## 6. 后续主线追加：encoder 抽象与在线信息条件

追加日期：2026-12-29。本节只审阅 `db05b0042bb855189bcd4ff9ce9895172ac50535` 至 `ef8be6ca6bd67728fd7bd2b23ec41e12ceef4ffb` 新增的 `encoder_ndu_abstraction_v1` 九个文件。前五节保留为 db05 时点的审阅，以下更新其理论状态。

**上游现已补齐有限 NDU 中 encoder 状态抽象的充分条件、近似完整策略界及部署信息条件。** 因此，不能继续把“encoder 改变状态划分/支持的处理”笼统列为缺少理论。应区分已有的控制值保证、当前 encoder 是否满足这些条件，以及跨离散结构变化的训练导数语义。最后一项不是本次状态抽象定理的结论。

### 已补齐的条件性结论

对阶段确定映射 \(z=\phi_t(x)\)，若同一原像类内具有完全相同的合法动作与操作语义、相同 rate，终端效用通过 \(\phi_H\) 表示，且完整联合后继的推前分布满足

\[
(\phi_{t+1})_\#P_t(\cdot\mid x,a)
=\bar P_t(\cdot\mid\phi_t(x),a),
\]

则逐动作备份、最优值和固定抽象策略值均被精确保留。原像类中只取动作集交集改变了优化问题；各模态边际相同也不足以推出联合条件。证明适用于明确的有限、确定性 Markov 策略，每个非终端状态需有合法动作或显式停止/吸收定义。

在共同不变域与完全相同合法动作下，若终端、rate 和联合推前 TV 的统一误差分别为 \(\varepsilon_T,\varepsilon_{r,t},\eta_t\)，则

\[
E_H=\varepsilon_T,\qquad
E_t=C\!\left(E_{t+1}+\left(M+\frac{\beta M^2}{2}\right)\eta_t
+\Delta\varepsilon_{r,t}\right),\qquad
V_0^*-J_0^{\pi\circ\phi}\le\min\{M,\gamma+2E_0\}.
\]

此处的 \(\gamma\) 仍是抽象完整策略 gap；根初值的 gap 只支持根初值结论。归纳先比较同一真实分布下的继续值，再比较推前核与抽象核，未把抽象偏差混入样本误差。本轮核对这两次比较、常数、终端项与策略损失范围，与已有独立审阅一致，未发现新增数学缺陷。

### 部署与学习仍需兑现的前提

| 层面 | 新提交已经给出 | 尚不能由文稿认定 |
|---|---|---|
| PERC / MEM 状态 | 语义 latent 与精确资源、进度、RNG/owner 状态组成控制状态的条件；阶段可采用不同映射 | 当前四类 encoder 的语义充分性；隐藏状态原像类内的统一偏差已被测量 |
| PRED / CTRL | 精确值保持、近似联合核/rate/终端误差传播、完整策略损失界 | 平均拟合核、重建 MSE 或参数摘要已给出 \(\eta_t\)；改变动作集后旧界仍适用 |
| LEARN | 控制相关状态表示的明确目标与候选检查条件 | 训练可找到该映射、更新后原证书自动有效、跨离散划分/支持变化可直接沿用固定图梯度 |
| ACT / VERIFY | 在线信息、同一控制问题与成本计一次的明确边界 | 实际执行 encoder 的信息可用性、费用/延迟及自然任务质量已经独立验证 |

在线补充要求存在可执行的确定 encoder，仅从当时允许的观测、历史及可访问内部状态计算 \(\phi_t(X_t)\)。完整状态中存在映射，不代表推理时可获得隐藏环境真值或未来标签。新增表征更新、观察获取及延迟必须进入同一转移/可行性合同；初始化已报价的费用不重复扣除。预算、quota、epoch、未确认输出等精确控制字段继续由现有工程身份保留。

这使当前接线要求更具体：对每个更新后的候选，在其实际信息与成本合同中重新检查动作、联合核、效用及误差；保留原先每次资格检查期间的冻结边界。它不要求禁止表示学习，也不保证任意动态分化或支持变更都满足条件。原信息碰撞反例针对确定 encoder 的同 latent 碰撞及特定风险语义下的随机控制器；不能扩张为任意随机 encoder 的少量输出重叠都具有相同损失下界。

### 固定来源与本次范围

- [状态抽象理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef8be6ca6bd67728fd7bd2b23ec41e12ceef4ffb/research/ndu_portfolio_continuation_20261229/encoder_ndu_abstraction_v1/THEORY_SOURCE_ONLY_V1_ZH.md)：8,797 字节，SHA256 `0869d5e5d8150c54f141c5d45895caa52c1489d7a09b5e4a7ea6b559a37f829b`。
- [在线信息补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ef8be6ca6bd67728fd7bd2b23ec41e12ceef4ffb/research/ndu_portfolio_continuation_20261229/encoder_ndu_abstraction_v1/DEPLOYMENT_INFORMATION_ADDENDUM_V1_ZH.md)：3,614 字节，SHA256 `dd177a1c69327ca3260ae2087d3368d88f291cbf518a69bd8e32fe6a061dc87b`；首次与补充独立审阅确认上述范围和澄清。

九个新文件中八条发布清单记录的字节数、SHA256 和 Git blob 身份均核实；原件及历史待审文字保持不变。本节是源码理论审阅与状态更正，未重复训练、采样、模型/native 调用、反例或既有实验，未新增计划所有者。
