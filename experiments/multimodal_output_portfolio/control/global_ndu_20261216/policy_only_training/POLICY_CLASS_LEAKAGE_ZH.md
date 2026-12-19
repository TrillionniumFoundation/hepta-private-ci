# 有界策略的动作泄漏、STOP 费用与控制类差距

状态：固定源码与两份证明的窄理论审计；没有 RNG、积分实验、训练或新 gate。本轮 85 维训练实现、LR1、样本与接受规则均不改变。

固定来源：

- actor：`39a098712a83959c9484a92588299a60b7d1aa37`。
- 旧默认自评分负对照：[OBJECTIVE_DEGENERACY_ZH.md](../budgeted_action_reference/OBJECTIVE_DEGENERACY_ZH.md)，`5fc5b60a19a884110494b3131e5ad2059134fe68`。
- 新 teacher 非平凡性证明：`2419154c4476ae877d37ffbaff97223adf0e949e`。
- 两份原证明及 actor 的 policy、mask、预算、STOP、decoder 段已实际读取。本文沿用旧证明的质量区间与逐路径差，不把它们称为新实验。

## 1. 一个动作不能独占概率

原 policy 在所有合法动作上使用
\[
\ell_j=\tfrac32\tanh r_j,\qquad
p_j={e^{\ell_j}\over\sum_{q\in\mathcal L}e^{\ell_q}}.
\]
设 \(K=|\mathcal L|\ge2\)，则
\[
\boxed{
{1\over1+(K-1)e^3}
\le p_a\le {e^3\over e^3+K-1}.}
\tag{1}
\]
因此，相对任一指定动作 \(a\)，至少有
\[
\boxed{q_K={K-1\over e^3+K-1}}
\tag{2}
\]
的概率流向其他合法动作。

证明只需将 \(a\) 的 logit 取允许上界、其他 logits 取下界来最大化 \(p_a\)；下界反向取值。
在实数 tanh 模型中有限 raw 不能到达两个端点，故 (1) 的端点通常只是上确界/下确界。
用闭区间写出的非严格界仍统一有效。

更一般地，若有 \(m\) 个“不希望选择”的合法动作，则
\[
\sum_{j\in B}p_j\ge {m\over m+(K-m)e^3}.
\tag{3}
\]
其概率不能通过继续增大 raw 权重消除，因为最终 logit 差仍至多 3。

| 合法动作数 K | 单动作最小概率示意 | 单动作最大概率示意 | 其余动作的最小总泄漏 |
| --- | ---: | ---: | ---: |
| 2 | 0.047426 | 0.952574 | 0.047426 |
| 3 | 0.024289 | 0.909443 | 0.090557 |
| 4 | 0.016325 | 0.870049 | 0.129951 |
| 5 | 0.012294 | 0.833925 | 0.166075 |

这些概率界在“任意允许 logit 向量”上是尖锐的。
对于固定同一个偏好动作，85 维共享类也可令 W=0、对应 bias 趋于正无穷、其余 bias 趋于负无穷，逼近相应端点。
但这不证明共享线性特征可以在任意多个不同状态同时逼近各自想要的不同动作。

所有小数只是解析式的示意求值，不是 F64 的向外舍入证明。
实际 tanh 可在有限 raw 处舍入饱和；log_softmax/exp 及 represented-weight categorical 的误差仍需原数值合同。
本文不把实数 softmax 的概率界直接充当数字采样程序的精确误差证明。

## 2. 旧负对照：固定 decoder 已使 refinement 逐路径受损

旧默认 profile 是 gamma=9/10、policy 费 \(p=1/100\)，
最小 refinement 费 \(1/50\)，decoder 费 \(1/50\)。
旧证明给出所有合法状态的自评分范围
\[
L_G={375122207148817\over1280000000000000},
\quad
U_G={99359693626323\over320000000000000}.
\]
于是相对于立即**收费 learned STOP**，任何以 refinement 开始的完整后续轨迹，在当前 step 的归一化金额单位下至少损失
\[
\delta=
L_G-\tfrac9{10}U_G-\tfrac1{10}\tfrac1{50}+\tfrac1{50}
={202336550470271\over6400000000000000}
\approx0.03161508601>0.
\tag{4}
\]

该 \(\delta\) 已计入共同当前 policy 费的抵消、第一次 refinement 费、decoder 费和折扣。
后续 policy/refinement 费用非负，不能通过省略它们把实际续推报得更好。
该条件不适用于新 teacher 的 decoder、外部 target 或 gamma=1。

在任何仍有合法 refinement 的 paid decision，STOP 合法。
给定当前完整历史，设立即 learned STOP 的未来净回报为确定值 \(S\)，
\(I\) 表示该 decision 首次选了 refinement，则
\[
R_\pi\le S-\delta I,\qquad \Pr(I=1\mid\text{history})\ge q_K.
\tag{5}
\]

对于 entropic CE
\(\rho_\eta(R)=-\eta^{-1}\log E e^{-\eta R}\)，
\[
\boxed{S-\rho_\eta(R_\pi)
\ge D_\eta(q_K,\delta):=
{\log[1+q_K(e^{\eta\delta}-1)]\over\eta}.}
\tag{6}
\]
\(\eta=0\) 的连续极限是 \(q_K\delta\)。

这里的比较者是确定选择 STOP、但仍执行并支付 policy 的控制。
它不在当前 bounded softmax 类内，却是按同一调用收费的可测控制 benchmark。
(6) 是不能消除的**控制类差距下界**，不是某次学习算法的实测 regret，也不声称此下界等于最优类差距。

若第 k 步的差要回到 root 金额单位，乘的是 \(\gamma^k\)。
对 root entropic risk \(\eta\)，对应条件 root CE 的差为
\[
{\log[1+q_K(e^{\eta\gamma^k\delta}-1)]\over\eta}.
\tag{7}
\]
不能一边缩放 payoff，一边忘记 entropic risk 在归一化未来单位中变为 \(\eta\gamma^k\)。

预算或 horizon 已强制终止时没有新的 policy 调用，也没有合法 refinement 竞争者。
(5)–(7) 不为这些状态凭空加入泄漏或 policy 费用。

## 3. 真正 static STOP 还省下一次 policy

默认 root 有五个合法动作。因此令
\[
q_5={4\over e^3+4}\approx0.16607477.
\]
同一 prompt 的真正 `static_stop` 只初始化和解码，没有 policy 调用。
确定 learned STOP 的回报恰为
\[
R_{\rm paidSTOP}=R_{\rm static}-1/100.
\]
于是任何当前 bounded-policy 参数都满足
\[
\boxed{
R_{\rm static}-\rho_\eta(R_\pi)
\ge {1\over100}+D_\eta(q_5,\delta).}
\tag{8}
\]

| 风险参数（分析用） | 相对确定收费 STOP 的损失下界 | 相对真正 static STOP 的损失下界 |
| --- | ---: | ---: |
| eta=0 | 0.00525047 | 0.01525047 |
| eta=0.7 | 0.00529916 | 0.01529916 |
| eta=1 | 0.00532017 | 0.01532017 |

这两项来源不同：\(1/100\) 是实际多执行 policy 的费用；
\(D_\eta\) 是 bounded stochastic policy 必须给劣质续推保留正概率的损失。
把 STOP 概率提高不等于消除了这两项，更不能把收费 learned STOP 当成便宜 static STOP。

旧质量范围是保守的、未要求同时可达，因此 (8) 只是统一下界，不是受限最优值的精确求解。
本分析没有积分实际 reset 分布，也没有生成或选择一组“有利”训练结果。

### 相同 prompt 混合也成立

若固定 root prompt law 下 \(R_{\rm static}(X)\) 随 X 变化，不能简单把它当一个常数拉出期望。
正确方式是先对 X 条件化：
\[
E[e^{-\eta R_\pi}\mid X]
\ge e^{\eta/100}
 [1+q_5(e^{\eta\delta}-1)]e^{-\eta R_{\rm static}(X)}.
\]
由于 \(q_5,\delta\) 对所有 prompt 统一，取外层期望后仍得到 (8)，
其中左侧改为两个 **joint-root CE** 的差。
逐 prompt 的 conditional CE 差也有相同下界，故其固定平均同样有界；
这不意味着 joint-root CE 与平均 conditional CE 一般相同。

这些定量式只针对这里的 entropic CE／eta=0 期望子类。
不能把它们不加条件地称为任意递归 NDU 的数值损失公式。

## 4. 新 teacher 的存在性为什么不自动转移

新证明 `2419154c4476ae877d37ffbaff97223adf0e949e` 改为 frozen count-readout、
固定外部 one-hot target、gamma=1。
它证明存在可测确定控制：先选 prompt 对应 target 通道 refine 一次，下一次 paid decision 明确 STOP。
其相对真正 static STOP 的统一正余量属于这个更大的可测控制类。

第一次决策有 K=5。选中任一 target 通道后，最贵 refinement4 加第一次 policy1 使余额仍至少5；
第二次 policy 支付后余额仍至少4，四种 refinement 与 STOP 仍全合法，所以第二次也是 K=5。
因此当前 bounded 类遵循这条两步动作方案的概率至多
\[
\left({e^3\over e^3+4}\right)^2
\approx0.69543129.
\tag{9}
\]
这是动作表达能力的上界；共享参数是否能够同时逼近这两个阶段的上界还需要另外分析。

**不能从 (9) 推出该类可胜或不可胜 static STOP。**
偏离该方案的路径可能先 STOP、选择其他通道、继续多次 refine，收益和概率必须按真实控制 law 积分。
存在一个受限类外的良好 witness，不等于在受限类中存在同样收益，也不等于其中不存在其他良好策略。
新 teacher 的旧费用、目标和风险接受合同保持冻结，仍须读取首次实际训练与 fresh 评价的结果。

同理，新证明的“命中 target 且其他通道 last_count=0 后应停止”只针对明确的可达状态子集；
不能把该局部停止结构变成整个受限类相对 root static 的负结论。

## 5. 可扩展架构选项及比较目标

下列都是未来设计选项，没有在本轮替换原 actor。

| 选项 | 能解除什么限制 | 仍需重新固定的范围 |
| --- | --- | --- |
| 去掉外层 tanh，使用 unbounded affine logits 和稳定 log_softmax | 消除由固定 logit 差 3 导致的正泄漏下界；确定动作可进入概率分布闭包 | 共享特征/参数表达能力、数值下溢与支持合同、训练及部署策略；原 policy 费仍然存在 |
| 保留 capped logits，但另设温度 T>0 | 泄漏变为 \((K-1)/(e^{3/T}+K-1)\)，T 越小下界越小 | 任意固定 T 仍不能表示确定动作；T→0/argmax 是不同控制算法，梯度常数与评估 law 改变 |
| 把确定 STOP 明确纳入 admissible controller | 可以精确停止，去掉 STOP 区域的随机泄漏 | 若仍执行网络后选择 STOP，必须继续付 policy 费；只扩大控制类不自动省费 |
| 用已付费、已准入的便宜停止 guard 绕过后续 policy | 可能同时减少不必要采样和网络调用 | 必须计入 guard 的真实逻辑成本/时点、decoder reserve 和合法信息；改变执行图与净回报模型，不能假称免费静态分支 |

去掉 tanh 并不必然失去 policy-only 的数学光滑性：
在固定且 bounded 的 h 下，affine logit 的一阶导数常数为1、二阶导数为0，
同一 score 鞅证明可取 \(G\le\Delta\sqrt{Q_*}/(2\sqrt2)\)、\(L\le\Delta Q_*/2\)。
这是对另一数学策略类的结论，不是对新代码的数值或资源验收。

对于旧负对照，即使消除了动作泄漏，只要仍需一次收费 policy，最优可逼近的 learned STOP 仍比真正 static 少 \(1/100\)。
更改 policy 类不会消除旧可学习自评分 head-bias 的退化方向。
若要让真实任务质量成为目标，仍需要冻结外部 scorer/targets，而不是把内部 G 的抬升当作进展。

所有新架构必须沿实际采样策略评价。将训练时的 stochastic policy 改为部署 argmax，
或加入可读取外部 target/未来结果的 guard，不能沿用原 heldout 成绩；
需要重新说明可用信息、控制类、完整费用、目标和数据合同。
