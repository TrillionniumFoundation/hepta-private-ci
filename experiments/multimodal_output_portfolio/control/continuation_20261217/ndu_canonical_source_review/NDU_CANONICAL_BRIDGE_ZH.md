# Canonical NDU 原文与当前指数目标实验的边界

## 1. 结论与本次证据范围

当前 NDU 原文支持一个明确桥梁：**固定风险参数、完整状态、共同货币尺度和规定策略类下的指数确定性等价，是原文单独给出的 monetary NDU 子类。** 它不等于一般的、依赖 continuation value 和 BSDE innovation 的 driver，也不把一次 policy-only 更新变成在线内参数适应或完整神经 NDU 求解器。

本次只读 Git，未调用 H，未运行论文构建、验证器、模型、采样、训练或旧实验，未修改 ref。获取了四份当前正文的完整原始文本，直接核读下述定义、条件、梯度、实证范围与实际 TeX include；逐文件阅读范围见 source_scope.json。**这不是四篇全部附录的正确性认证，也没有独立重放论文所报数据。** 同伴 AoS 窄审为 hepta-private-ci blob `db4f082ecc710c9fcbac6e9a0f76c23d1a7aa0f1`。

本说明固定于 `TrillionniumFoundation/NDU@f44cdee08c20f5883f1bd8588245f11301326dd5`，不跟随后续 main 漂移。目录或期刊分支名不表示已投稿、录用或外部验证。

## 2. 404 的真实原因与版本选择

hepta-papers main 的 `4ba80cae8f831747a7df2a07fedfd315ed1aeb5c` 是 **commit**；其 `catalog/papers.yaml` 实际 blob 是 `ddea39cf1ca2b898141c6988b44021f82e1a378f`。目录仍指向旧期刊工作区，不能据此猜路径。

实际迁移说明 `b3362e931d229ad6eb29c5964b59fc878d14943b` 和逐项索引 `fe4113c2bd16c8b47d4de07f0804f759350845b4` 明确给出：

- 原 journal/nature 前态：`2c88cbab4d66a9317dd1b477be2e0c7c568b5094`。
- canonical 迁入提交：`NDU@f312092d841ef39124de405671b4f059051bb8d4`。
- 完整历史归档：`NDU@a93ccb09b90820250c07a4ff3343beba7e11bab1`。
- 307 个移除路径各有原 blob/mode、目标与归档链接。计数来自实际索引；本次未运行全量迁移验证器。

当前 journal/nature 为 `a9268e286503c6caa59b49e922772b3be09a78ac`，根已无 papers；AoS 与 Econometrica 分支也已移除对应 NDU/NF 家族。canonical NDU 的 research/README.md（`db12561903e8290f71004f6f7be5ec17a620cbb7`）给出真实后继入口。实际论文入口位于 `papers/<family>/source/`。

| 入口 | 当前实际正文 blob | 当前题名/范围 |
|---|---|---|
| [Neural Foundations](https://github.com/TrillionniumFoundation/NDU/blob/f44cdee08c20f5883f1bd8588245f11301326dd5/papers/Neural_foundations__ECTA_/source/ECTA.tex) | `b2a81d10ac2039d082c551361aca3b33cdc4995f` | 可控偏好形成、递归效用、成本及共同货币表示 |
| [AoS](https://github.com/TrillionniumFoundation/NDU/blob/f44cdee08c20f5883f1bd8588245f11301326dd5/papers/NDU_AoS/source/ECTA.tex) | `ab822978a203d4b8fb9124d2a8610b3084faf237` | Conditional Quotient-Class Identification and Inference in Recovered Value-Jet Experiments |
| [Nature](https://github.com/TrillionniumFoundation/NDU/blob/f44cdee08c20f5883f1bd8588245f11301326dd5/papers/NDU_Nature/source/main.tex) | `03ac62684837200579d7284de4aacf53904766cc` | A methodological audit of behavioral and neural tests for a proposed fast–slow architecture |
| [OR root manuscript](https://github.com/TrillionniumFoundation/NDU/blob/f44cdee08c20f5883f1bd8588245f11301326dd5/main.tex) | `602c51c6a5dadd040935415f8f2afd1cf9638c7c` | 外部动作与内部 valuation control；主目标为 discounted additive utility |

NF source/README.md（`d317e28e6efb72622d0889d5221577304d72d1ba`）明确 scientific inputs 由 ECTA.tex 声明。目录另有旧 standalone appendix.tex（`e50af486d79af04c58994f2e07a3d32d15119ee3`），当前 ECTA 没有 input 它，不能抽其旧公式冒充当前附录。

AoS 另保留 correction：`research_platforms/continuations/2026-11-08-correctness-repair/corrected_sources/papers/NDU_AoS/source/ECTA.tex`，blob `a49cda1435cc118ec9cf50660c24d6fa1733cb24`。其说明要求多项式次数与 smoothness 匹配；7/9 示例至少 6/8 次。本次核该说明与相关段，并用字符串比较确认 general-envelope/bookkeeping 整段与 ab822 逐字相同；没有静默替换 canonical 或认证完整 CLT。

## 3. 一般 NDU 的对象与假设

NF 当前 `NDU_def`、`eq:state`、`eq:utility` 对给定 formation policy θ 写为

\[
du_t=h_{\theta_t}(u_{t-},c_t)\,dt+
 \sigma^h_{\theta_t}(u_{t-},c_t)\,d\mathcal Z^h_t,\qquad
V_t^\theta=\mathbb E_t\!\left[\zeta+
 \int_t^T g_{\theta_s}(c_s,u_s,V_s^\theta)\,ds\right],
\]
\[
g_\theta=f_\theta-\lambda\mathcal L,\qquad
V_t=\operatorname*{ess\,sup}_{\theta\in\mathcal A_t}V_t^\theta.
\]

c 是消费/外部输入，u 是有记忆的内部状态，θ_t 是可选的形成规则；内状态和效用评估都可受它影响。流效用与成本须在共同 cardinal units 中。Prescribed-policy evaluation 的状态可解、可测、y-Lipschitz、可积条件，与经典 Markov 最优反馈的紧动作、常数可逆扩散、正则条件分别陈述。退化仿射技术和有限神经反馈另有专门结果，不能合并成任意网络或 reset 模型的自动保证。

AoS `def:du` 和 Nature `NDU_def_SI` 给更宽的 BSDE envelope：

\[
-dY_t=[f(t,X_t,Y_t,Z_t;a_t,\theta_t)
       -\lambda\mathcal L(t,X_t,a_t,\theta_t)]dt-Z_t^\top dW_t,
 \qquad Y_T=G(X_T).
\]

在足够平滑且 DPP/比较/选择条件成立时，

\[
\partial_t v+\sup_{a,\theta}\!
 \{b^{a,\theta}\!\cdot Dv+
 \tfrac12\operatorname{tr}(\sigma^{a,\theta}\sigma^{a,\theta\top}D^2v)
 +f(t,x,v,\sigma^{a,\theta\top}Dv;a,\theta)-\lambda\mathcal L^{a,\theta}\}=0.
\]

原文各结果各有域。AoS bookkeeping lemma 要求全局 z-Lipschitz，**不能直接覆盖二次 entropic driver**；其依据须来自下节 NF 的 bounded entropic 分支或其他适用的 quadratic-BSDE 条件。

| 对象 | 含义 | 不能自动等同于 |
|---|---|---|
| θ_t | 轨迹内依据可用信息选择的 configuration/control | 一次离线 SGD 更新的参数向量 |
| stored rule a_t，da_t=ν_tdt | 持久配置及可收费的调整速率，须进入状态 | 任意可测 θ_t 的 \(\dot\theta_t\) |
| ω、ϕ | 学到的 policy/encoder/critic 全局权重 | 原文已经求得的最优 formation control |

NF `eq:residual` 确实允许网络权重成为 θ_t 的分量或函数，但仍须指定信息、持久状态、可行集合、支付和真实作用路径。Nature 明确配置持久化需另增状态/速率方程，行为 proxy 并未拟合该扩展。

NF DPP `eq:ndu_dpp` 要求完整状态含未来可行性变量，并有 stopping-time concatenation/eventwise selection。固定 85/147 共享参数的 policy 类一般不对逐状态拼接封闭；所有 admissible controls 的 Bellman optimum 与有限参数类最优值须分开。离散 budget、STOP、first-hit/reset/jump 过程也需自己的转移/停止理论，不能直接借常数可逆 Brownian diffusion 定理。

## 4. 原文确实给出的 entropic 桥梁

NF 当前实际 input 的 dynamic_monetary_compatibility.tex（blob `0cd0f888d3886c46f77c5071801095364c6e4553`，命题 `prop:dynamic_monetary_compatibility`）不是只含关键词的摘要。它直接规定完整 Brownian 状态、紧动作、可拼接策略、有界 reward/cost/terminal money，以及现金转移不改变状态技术或可行集合，随后单列

\[
g^a(t,x,z)=r^a(t,x)-\lambda\mathcal L^a(t,x)
           -\frac{\eta}{2}\|z\|^2,\qquad \eta>0\ \text{固定},
\]
\[
Y_t^a=-\frac1\eta\log\mathbb E_t
 \exp\!\left[-\eta\left(G(X_T)+
           \int_t^T(r^a-\lambda\mathcal L^a)(s,X_s)\,ds\right)\right].
\]

这是 bounded entropic 分支，具有自己的正指数鞅论证；不借 AoS 的全局 z-Lipschitz 条件偷换适用域。此处策略 a 仍可改变真实状态 law，并非只对固定数据做一个静态指数变换。

对严格递增的表示变换 \(U=\phi(t,X,Y)\)，原文逐项给出

\[
\zeta=\sigma^\top D_x\phi+\phi_m z,\qquad
F=\phi_m g-\phi_t-\mathscr A\phi
 -(D_{xm}\phi)^\top\sigma z-\tfrac12\phi_{mm}\|z\|^2.
\]

取 \(\phi(m)=-e^{-\eta m}\)，二次 innovation 项消去，\(F=\phi_m(r-\lambda\mathcal L)\)。**最优策略/条件排序的等价，要求变换状态、innovation、terminal 和费用一起；费用项是 \(-\phi_m\lambda\mathcal L\)，不是在指数效用后任意再减旧费用。** NF economic_extensions.tex（`145a30b82669a78b58f50091425d2ad921c5643c`，本次读 1–41）还要求共同 reference packages/货币标尺；各候选自学的 cardinal score 不能未经校准直接比较。

### 4.1 有限 horizon 的实现形式

以下是该固定 η 目标的独立离散推导，不是声称 Brownian 定理自动覆盖当前 reset 实现。令真实完整轨迹净回报 \(R=\sum_{k=0}^{H-1}r_k+G\)，终止后吸收，所有实际费用恰计一次；定义正 partition \(\mathcal P^\pi_k\)。在相同完整 history、合法动作和策略下，

\[
\mathcal P_H=e^{-\eta G},\qquad
\mathcal P_k^\pi(h)=
 \mathbb E^\pi[e^{-\eta r_k}\mathcal P_{k+1}^\pi(H_{k+1})\mid h],
 \qquad \mathrm{CE}_k^\pi=-\eta^{-1}\log\mathcal P_k^\pi .
\]

必须对真实联合 \((r_k,H_{k+1})\) 取期望；有相关成本时不能擅自拆成两个均值。本节要求 \(H_{k+1}\) 包含已实现的 \(r_k\)，且 G 对终端 \(H_H\) 可测；若 G 仅在终端隐藏，须用有效完成值 \(\mathcal P_H=E[e^{-\eta G}\mid H_H]\)。隐藏过去 reward 与未来相关时则需风险加权信息态或另证充分条件，不能只靠联合一步 kernel 使用普通的纯未来 conditional partition。若本步允许类别分布 \(p\in\mathcal C(h)\)，backup 是
\(\min_{p\in\mathcal C(h)}\sum_a p_a\mathcal P_k(h,a)\)。
bounded-logit/odds 类的 \(\mathcal C\) 与整个 simplex 不同。先按 action 条件算 CE 后线性平均，通常也不等价：

\[
-\eta^{-1}\log\sum_a p_a e^{-\eta \mathrm{CE}(R\mid a)}
\ne \sum_a p_a\mathrm{CE}(R\mid a).
\]

随机 STOP 的 output/decoder 如仍随机，必须进入 STOP 的真实完成 law；不能把当下 feature 或未付费 counterfactual quality 当已完成 payoff。强制终端不凭空加入一次 policy factor/费用。共同固定 η 有条件 tower 性；若 root 回报使用 \(\sum_k\gamma^k r_k+\gamma^HG\)，直接套“每层相同 η、再乘 γ”的递归一般改变目标。可用未折现的 root-unit 累积状态，或阶段风险参数 \(\eta_k=\eta\gamma^k\) 保持对应关系。当前 teacher 的 \(\gamma=1\) 避开这个额外问题。

### 4.2 一般 driver 的差别不能省略

例如无噪声、无控制、终端钱 c，取 globally Lipschitz \(g(y)=-\chi\tanh y\)、\(\chi>0\)。BSDE 退化为 ODE，得到

\[
Y_0=\operatorname{arsinh}(e^{-\chi T}\sinh c),
\]

通常不等于固定 η 的 \(\mathrm{CE}_\eta(c)=c\)。这是在**同一未变现金标尺和 terminal**下的区别，不否认合适的表示变换；任何变换都须重新核整条 driver/费用合同。一般 y-Lipschitz driver 的 terminal stability 通常带 \(e^{L_y(T-t)}\)，不能直接套 cash-independent CE 的 sup-norm 1-Lipschitz 常数。可学习/状态依赖 η、非指数 driver 或递归 portfolio 也须另给条件算子；它们不是把一个常数换成 tensor 就自动得到。

## 5. 梯度：value、BSDE innovation 与参数学习是不同对象

先避免符号混淆：\(Z^{\rm BSDE}\) 是鞅 innovation（平滑 Markov 情形为 \(\sigma^\top Dv\)）；\(\mathcal P_\eta=\mathbb E e^{-\eta R}\) 是标量 partition。**回归后者不等于学得前者，也不等于 encoder/transition/decoder 的参数梯度。**

### 5.1 原文的实际伴随方程

NF 当前 main 的 `prop:utility_gradient`、`eq:normalized_economic_adjoint` 和 `eq:general_consumption_gradient`（1562–1574）在 prescribed formation、C¹ 系数、bounded first derivatives 与 square-integrable variations 下，为其不含 z 的 \(g(c,u,y,\theta)\) 定义

\[
D_t=\exp\!\int_0^t g_y\,ds,\quad
dp_t=-[g_u+h_u^\top p_t+
       \textstyle\sum_j(\sigma^h_{j,u})^\top q_{j,t}+g_y p_t]dt
      +q_t\,dW_t,\quad p_T=G_u .
\]

若 \(m=g_c+h_c^\top p+\sum_j(\sigma^h_{j,c})^\top q_j\)，条件一阶变化是
\[
p_\tau\cdot\dot u_\tau+
D_\tau^{-1}\mathbb E_\tau\!\left[
 \int_\tau^T D_s m_s\cdot\dot c_s\,ds+D_TG_b\dot b\right].
\]
内点 formation 的必要一阶条件还包含
\(g_\theta+h_\theta^\top p+\sum_j(\sigma^h_{j,\theta})^\top q_j=0\)。
它有 diffusion、continuation 和 initial-state 路径；边界是可行单侧条件，不能把 STOP 或 simplex 边界当连续内点。把 prescribed-policy 导数提升为优化后 envelope，原文另要求共同可行集、稳定唯一最优解及统一一阶余项；这些不是神经 SGD 的默认属性。

更一般 \(g(t,X,Y,Z;\omega)\) 的线性化还含 \(g_z^\top\dot Z\)。在可交换微分/期望、适当可积性和真鞅条件下，可用 dual
\[
dD_t=D_tg_y\,dt+D_tg_z^\top dW_t,\quad D_0=1
\]
得到
\[
\dot Y_0=\mathbb E\!\left[D_T\dot G+
 \int_0^T D_t(g_x\dot X_t+g_\omega\dot\omega_t)\,dt\right].
\]
这条是本文明确条件下的线性 BSDE 对偶推导，不能不加条件地把 NF 的 gy-only 公式挪到所有 z-dependent driver。entropic 的 \(g_z=-\eta Z\) 对应指数倾斜；任意 learned driver 还须证明相关 integrability/比较与导数条件。

### 5.2 当前指数目标可检查的 score/path 公式

固定共同支配坐标、density \(p_\omega\)、可微 payoff \(R_\omega\)，令 \(S_\omega=\nabla_\omega\log p_\omega\)。在允许换微分和积分且合法 support 不移动的合同下，
\[
\nabla_\omega\mathcal P_\eta=
 \mathbb E[e^{-\eta R_\omega}(S_\omega-\eta\nabla_\omega R_\omega)],
\]
\[
\nabla_\omega\mathrm{CE}_\eta=
 \frac{\mathbb E[e^{-\eta R_\omega}\nabla_\omega R_\omega]}
      {\mathcal P_\eta}
 -\frac{\mathbb E[e^{-\eta R_\omega}S_\omega]}
       {\eta\mathcal P_\eta}.
\]

对固定 center c 和 \(u_\eta(x)=(1-e^{-\eta x})/\eta\)，
\[
\nabla_\omega\mathbb E u_\eta(R_\omega-c)=
 \mathbb E[e^{-\eta(R_\omega-c)}\nabla_\omega R_\omega
           +u_\eta(R_\omega-c)S_\omega].
\]
实际实现须说明坐标：同一 law 变化不能同时作为完整 reparameterized path 和额外 score 重复计入。每次 action/transition 的实际因子也只能计一次。对本步 score \(S_k\)，只有选动作前可测的 baseline \(b(H_k)\) 才由
\(\mathbb E[S_k\mid H_k]=0\) 保证不改期望；未来 payoff baseline 不能任意乘整条轨迹 score。

固定 η 的 expected exponential utility 与 joint-root CE 有相同排序，梯度相差当前正的全局尺度；**同一个学习率并不对应同一步 CE 梯度更新。** 对 \(\sum_c w_c\mathrm{CE}(R\mid c)\)，每个 prompt 需要自己的 \(\mathcal P_{\eta,c}\)。样本比值一般有偏；独立估计分母只能去掉同批协方差，不能消除倒数偏差。当前 policy_only_step.py 对这一点有显式文档。

仅逼近 value 也不足以控制梯度：\(v_\epsilon(x)=v(x)+\epsilon\sin(x/\epsilon^2)\) 的 value sup 误差至多 \(\epsilon\)，gradient 误差却可达 \(1/\epsilon\)。需要另加 derivative approximation/regularity 或独立 residual/gradient 检验。OR 文稿的 `sec:fbsde_coupling` 也明确，退化 \(\sigma\) 下 \(Z^{\rm BSDE}=\sigma^\top Dv\) 丢失 null-space 的内部状态梯度；它提出的 direct-P 路径解决的是表示缺口，不自动给出神经优化或自然质量保证。

## 6. 与已冻结 teacher 的逐项映射

本次实际从执行提交 `hepta-private-ci@75efa615069a17bffe373022acec822e7348e7e3` 读取 run_policy_only_round.py，得到 blob `f4bb6270d3d64887a20a66021149886129a082c5`，与已审源码逐字一致。其 historical ONE_ROUND_PLAN（`d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c`）的“未执行”是当时冻结状态，不能用它覆盖后来实际运行。此 note 不重算该轮结果。

| 实际源合同 | 对应的有效结论 | 仍未覆盖 |
|---|---|---|
| 147 维 θ 中仅 42:127 的 85 维 policy 更新，另 62 维固定 | 固定生成机制中的动作策略学习 | encoder、barrier、physical transition、decoder 或 general driver 的 joint 训练 |
| 固定外部 quadrant teacher；\(Q=1-\frac14\sum(o_j-t_j)^2\) | 可观察、固定且有界的 feature 任务目标 | 自然文本/音频/图片/视频质量或人类效用 |
| B14/H4、所有真实费用、γ=1、固定 η word、center0 | 有限 horizon joint-root expected exponential utility | 任意 γ 的固定 η 递归、平均 per-prompt CE 或一般 y/z-driver |
| 16 个固定 train prompts × 32 worlds；单步 SGD learning_rate1 | 一个预声明 finite-task 梯度候选 | 全局最优、训练收敛、连续 prompt population 泛化 |
| candidate 先冻结，再生成独立 eval bases；16 个 heldout prompts ×64 worlds | 独立评估该候选、配对比较同边际 law | 用同一批反复选参数后的无条件保证 |
| 真正 static STOP 只付 init/decoder；learned STOP 有真实 policy 调用 | 对等外部评分下的计算策略基线 | 把 learned STOP 的 policy fee/score 套到 static STOP |

代码来源：policy_only_step.py `e608fb62e6bfd9df7615c1b3eb3be48bbd24cae5`、held_clock_features.py `ab1ab98344b197e59ffae591afb2c5a2ec3bfba3`，及上述入口。policy 只见已定义的 observed-state features，不见 target 或未来噪声；targets 只进外部 loss。固定 history 下被冻结的 transition/decoder 不依赖这 85 维参数，因此本轮只对真实 policy log factors 求 score，detached payoff 是该受限任务的正确接口选择。若解冻其他块，此理由随之消失，必须重新连接实际 law/path/decoder 导数，不能继续沿用本轮 detached shortcut。 这里的梯度结论针对声明的实数 law；F64 RNG、softmax 和 reset 的数值近似仍属 e_num，不能把机器采样程序本身称为精确连续 law。

入口常量 0.7 是实际 Python/F64 word，不是精确有理数 7/10。精确有理后验与 word-transfer 修正属于另外已冻结的数值合同；此 note 不把实际训练回填成 rational arithmetic。源码也区分 joint-root utility 与条件 CE 的 normalizer，并把 numerical error 未有统一界时的统计下界标为未扣该误差；不能仅由 finite world means 自动宣布候选改善。

## 7. 原文支持到哪里，实证不能外推到哪里

**NF 的 representation/approximation 结果有条件。** main 1267–1377 的 path approximation、formation-value error/policy regret 和有限类别 valuation-feedback 结果，以及 compact_neural_feedback.tex（`48e5947afd03719935b09ab1feeb2ce1a43bf7ed`）要求紧类、uniform regularity、规定观测/噪声及明确的 approximation/optimization error。有限样本 valuation 回归中的 \(r_N\) 是预设的优化误差条件；论文没有由此证明任意 SGD 达到它。网络表达能力、可测最优 selector、数值近似误差和训练算法的收敛是分开的命题。cash_risk_separation.tex（`26093ab96ae356e479d4df0bcafd025f5a912733`）的识别依赖外加独立现金 lottery、共同货币尺度和 disclosure 时序，不是从自然 feature reward 自动识别 η。

**AoS 当前实证/识别对象很窄。** ab822 中 NDU-id 子类去掉 V/Z 依赖，内部 diffusion 不受 control，另需已知/校准状态及价值尺度、外部 recovered generator/value jets、局部随机 shifter、丰富支持、内点平滑最优分支及正 margin。识别的是带投影/归一化选择的局部 quadratic-cost quotient。神经 sieve/residual optimizer 是实施选项，前提含近似最小化与梯度残差；不是本 actor 的 rollout/SGD 保证。paired_value_windows.tex（`9effe18d8c6cc107e4dc2aaa7be8306a6bfb4816`，同伴全文审）另识别 fixed-policy、fixed-window 的净 flow，仍要同 episode 的两个真实校准价格和真平方可积鞅；trained critic prediction 不是观测价格。本项目自定 fee0.01、η 或外部 teacher 都不能借此声称已识别不可归一化的认知成本。

**Nature 当前文本明确收紧为方法审计。** main 和实际 includes likelihood_identification_audit.tex（`e0a03d284732abf6c608e20f4cba96e98304ca1e`）、c2_development_reanalysis_20261107.tex（`a64114e58b374f419dbade94234a404afe22bd6a`）、c2_external_ds004295_20261107.tex（`fa929fdaa08a7bbc3bd7a839d54d39fc04ce6b26`）报告：

- 旧四参数 rate 的 \(\gamma_0,\lambda\) 同时平移不改 likelihood；只出现 \(\gamma_0-\lambda\) 的组合，不能从 prior/正则化造出二者分别识别。
- ds005364 的 94 个 feedback-complete runs、3,533 test choices，dynamic−fixed 为 −0.01449 nats/choice，95% interval [−0.03714,0.00101]。
- 外部 ds004295 author-table 的 23 participant cells、1,932 test choices，差值 −0.00517，interval [−0.01759,0.00465]。
- 两项 primary 都没有 incremental predictive support；也没有据此证明劣效或等效。历史 primary fMRI corrected-null，旧 model-derived neural regressors invalidated；未完成的 neural gates 不因理论文字而补齐。

以上数值是**本次实际读到的论文/appendix 报告**，本次未复核全部原数据、冻结 receipts 或重跑统计。development 数据曾被检查，external 全体 prior non-exposure 未获认证，proxy 不复现 source-study 的所有 game-reset 结构。因而不能把这些稿件当成已验证完整 NDU、生物架构或本次多模态生成收益的外部证据。

导航另列 NF 的 29 人观测分析和 NDU-RL 活动研究分支。本次没有核读其完整代码/原始执行闭包，既不将它们当作不存在，也不以目录中的结果摘要补足当前 teacher 或完整 NDU 的验证。

**OR root 使用另一受限目标。** main 第273行脚注明确 \(g=f-\lambda\mathcal L-\rho y\)，独立于 z、affine in y，等价于有内生 preference state 的 discounted additive utility。它的“Full NDU”指联合外动作/内控制，不意味着覆盖任意 nonlinear recursive aggregator。该文 CEW 实际定义为 \(\exp(\overline U)-1\)，也不能与本项目 \(-\eta^{-1}\log\mathbb E e^{-\eta R}\) 混称。其 analytic-oracle 小神经检验及 larger benchmark 的 source 描述，不构成本次对执行日志/泛化/统一误差常数的独立验证。

## 8. 一处不能照搬的 OR 量词推断

main `602c51c6a5dadd040935415f8f2afd1cf9638c7c` 的 `thm:operator_level_noncollapse`（993–1008；proof 2176–2181）在固定 \((x,a)\) 下指出：两个 distinct、exposed active 的 affine forms 可使
\(\Phi_{x,a}(V)=\sup_\theta\{g_\theta+\beta P_\theta V\}\)
不可能用一个 fixed affine form 对所有 V 表示。这一局部结论成立。

但它接着推出“相同物理动作集的任何 action-only MDP 都不能在全部 terminal/horizon 上 value-equivalent”，**在已写假设下漏掉跨动作冗余**。独立的有限反例如下，所有状态都采用相同规则：

\[
A=\Theta=\{0,1\},\quad X=\{0,1\},\quad g_\theta=0,\quad
P_\theta(\cdot\mid x,a)=\delta_{a\oplus\theta},\quad 0<\beta<1.
\]
每个固定 a 的 \(\Phi_{x,a}(V)=\beta\max(V_0,V_1)\) 非 affine，两个面确实各自在不同 V 上严格活跃；然而冻结同一个 \(\theta=0\)，仍有
\[
(\mathcal T^{\rm full}V)(x)=
(\mathcal T^{\theta=0}V)(x)=\beta\max(V_0,V_1).
\]
于是对任意 terminal payoff 逐 horizon 归纳同值；这不是扩大动作集或换 evaluator。它不保留固定 a 下每个 θ 的 law，恰说明**保全每个 action-conditioned 算子**与**只要求 optimized Bellman/value 相同**是不同量词。

若作者要前者，应明确写入；若要后者，需要真实全 Bellman margin 或排除跨动作覆盖的额外条件。原 frozen-face inclusion 与“已有严格 value margin 则不等价”的较弱命题不受此反例影响。main 1025/2196 的“在一个 nontrivial open set 上 affine 即全域退化”也需收紧：单个 active face 的开锥上可以局部 affine，其他区域仍切换。此 note 不修改论文，只避免让本项目的可行性依赖该过强推断。control_theory 已独立核所写有限例子；其确认不冒充全文 OR 定理审查。

## 9. 对当前实现路线的直接影响

| 层 | 现有材料可支持的具体工作 | 在声称完整一般 NDU 前还缺什么 |
|---|---|---|
| encoder/state compression | 在指定 law 下记录 observed state、预算与历史，并评估固定外部 target | 对所有相关历史的 sufficient-state/aliasing 或受控误差界，包含未来可行性；不能由维度/名字推断 |
| 联合 transition 与成本 | 按实际 sampler/STOP/decoder 完成 law，收费一次，固定 source/precision | joint 训练的可微参数化、合法 support/边界、forward/backward 一致性及真实输出验证 |
| 标量目标 | 当前 γ1、fixed η、共同外部 scorer 的 joint-root partition/utility | 可学习 driver 的主定义、cash/reference calibration、比较/稳定性/可积性及其离散 backup |
| optimizer/critic | 真实一轮 policy-only 更新、fresh 配对比较；直接 value-gradient 的受限参考 | encoder/core/decoder/driver 的完整梯度，导数/数值误差、优化残差和独立 validation；不把 Z 回归当全部梯度 |
| HIA decision | 给定合法域和已校验整数输入，native/VM 执行有限选择器 | 上游 continuation bounds、模型/压缩误差、一般 driver 的实际 producer；数值选择器不证明模型收益 |
| 自然多模态 | 固定资产、外部评分、费用与独立 split 的具体准入路线 | 文本/音频/图像/视频真实 decoder、足量自然数据、完整持久输出及受控训练效果 |

优先次序可保持有限而可检验：先闭合已有自然任务的真实输出/评分与依赖；维持固定 η 子类时，按其真实 joint law 和费用证明/估计适用误差；若推进一般 NDU，再单独冻结 g、状态/配置更新、约束和导数合同，选择与之匹配的 solver。原文提供了这些对象之间的条件关系，**没有提供当前仓库已经满足全部 uniform 条件、已经完成一般 NDU joint 训练或已经胜过强基线的事实。**

本 note 的新增数学是第4.1/4.2节离散桥梁与简单反例、第5.2节 score/path 整理、第8节量词反例。它们均为静态推导，没有新实验、计算门或数据选择。全部原文身份、阅读范围及 source/observed/reported/derived 区分随附 source_scope.json。
