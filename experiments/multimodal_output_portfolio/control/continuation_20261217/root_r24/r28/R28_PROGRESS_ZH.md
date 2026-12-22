# R28：NDU 多模态受控生成研究与执行进展

## 1. 当前结论与审计范围

把文字、声音、图像、视频经过 encoder 映射为受控生成过程的初始状态，再以递归 NDU 选择后续生成、停止和算力分配，能够形成定义明确的训练与推理研究框架。当前已得到有限预算模型的完整联合梯度、连续时间一致性条件，以及四资源二次 Hamiltonian 的精确局部求解器。这些进展支持继续实现；尚未构成全模态大模型已训练成功或全局最优的结论。

本轮沿 research/ndu-controlled-generation-20261213 推进，发布父提交为 4141e72218f3a27e6c226ec50daf45c40db52e46。固定源审计基线为 22e9f7df460818ba9aaeadd0e08961ca1e81abda。已按完整文件和实际 Git 树复核至 3,846/15,206 项，仍有 11,360 项待完成；core 为 398/704、protocol 为 22/56。这是固定基线的源码覆盖，不等于当前所有分支已全量审计，也不是已执行测试数。

完整覆盖账本和源码判断见 [COVERAGE_3846_LEDGER.json](audit/COVERAGE_3846_LEDGER.json)、[COVERAGE_3846_SOURCE_REVIEW.md](audit/COVERAGE_3846_SOURCE_REVIEW.md)。覆盖从 3,804 到 3,833、3,843、3,846 的三段 ROOT 回放分别完成 3,393、1,966、1,736 项检查，对象为实际文件、树和账本的一致性。

## 2. 两种“输出组合”的数学结构不同

### 随机选择输出过程

若 p 决定这一步随机选择哪一个输出过程，给定各动作的条件分布，以本轮有限模型的

\[
C(Y)=\mathbb E[Y]-\tfrac14\operatorname{Var}(Y)
\]

为例，有

\[
C(p)=\sum_a p_a C_a-\tfrac14\operatorname{Var}_{a\sim p}(\mu_a)
\leq\max_a C_a.
\]

固定动作分布且没有其他约束时，随机混合本身不会产生类似资产分散化的额外收益。随机的是“选择了哪条过程”，并没有在同一世界中同时持有几项随机回报。

实际项目有正概率下界、共享参数和有限 softmax 可达域，不能把无约束顶点结论当成实际策略可实现的最优解。可动概率质量为 s 时，相应 Jensen 间隙按 s² 缩放；经过非线性 NDU 逆映射后，也不能把 CE 的凸性不加条件地搬给整个效用函数。

### 同时分配生成资源

如果同一轮同时运行多个生成分支，并定义共同随机场景中的组合结果

\[
Y_w=\sum_mw_mY_m,\qquad w_m\geq0,
\]

则

\[
C(w)=w^\top\mu-\tfrac14w^\top\Sigma w.
\]

这才出现与 Merton 型组合问题相近的均值、协方差和风险调整结构。协方差必须来自真实共同场景或明确的耦合设计，不能把各模态独立跑出的分数拼成一个联合分布。

可以同时保留两类控制：离散控制决定生成事件或停止；连续控制决定各分支、专家、计算预算、带宽或时间片的资源比例。二者需要各自的状态转移和收益定义。完整证明及精确检查见 [MIXTURE_AND_RESOURCE_ALLOCATION.md](portfolio_geometry/MIXTURE_AND_RESOURCE_ALLOCATION.md)。

## 3. encoder 初值与可实现的系统结构

建议把 encoder 输出定义为公共可观测生成状态的一部分：

\[
X_0=E_\psi(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video},M),
\]

其中 M 记录可用模态、缺失情况和任务条件。后续状态还需包括已生成内容、历史反馈、剩余预算、缓存和任务约束。把四类 embedding 拼起来，并不能自动证明该状态满足 Markov 性。

实现需要贯通六个环节：

1. 模态编码器和公共状态接口，固定张量、缺失模态语义、时间戳与缓存约定。
2. 可控生成动力学，显式接收离散动作 a 和资源分配 w。
3. 每种模态的实际 decoder，以及回到公共状态的真实输出反馈。
4. 条件 NDU 与 continuation value，评估整条未来生成轨迹。
5. 质量、资源、停止和可行域约束，避免仅靠提前停止或减少费用提高净目标。
6. 训练与推理的分工：训练改变 encoder、动力学、decoder 与策略；推理在固定参数下依据当前状态分配预算和选择动作。

“全局 NDU”必须明确覆盖单条轨迹、同一任务的多模态联合输出，还是数据分布上的任务集合。当前有限实验使用固定任务和精确权重，不能据此推断真实任务分布的全局最优性。

## 4. 联合训练梯度已补齐概率与输出两条通路

当概率与输出都依赖共享参数 θ，令

\[
\mu=\sum_ap_ay_a,\quad
C=\mu-\tfrac14(\sum_ap_ay_a^2-\mu^2),\quad h(U)=C.
\]

在本轮固定 h、h'(U)>0 的条件下，

\[
dU=
\frac{\sum_ap_a[1-(y_a-\mu)/2]\,dy_a+
\sum_a[(1+\mu/2)y_a-y_a^2/4]\,dp_a}{h'(U)}.
\]

第一项更新实际输出及其 continuation，第二项更新输出选择概率。只保留第一项会遗漏共享参数对策略分布的影响。精确反例的正确导数为 −40/291，遗漏概率通路得到 −104/291。

有限递归参考实现、边界情况与证明已完整回放。真实原生验证使用原任务 1a29fa8971f-d253-d030：2 个正对照通过，3 个刻意断开概率计算图的负例在指定语义断言失败，修正后 5 个用例全部通过。均值与 NDU、预算 1 与 2 的四个实际图中，17 个张量逐项比较，覆盖 827,123 个模型坐标与 3,072 个输入坐标，最大差为 0。共享 STOP 参数两级有限差分误差均在预先固定的 2e−5 容差内。

手写部分是 NDU 的 cotangent 与递归 DAG 传播，底层网络运算仍调用同一 Torch VJP。该结果没有声称全网络逐算子的独立手写反向传播，也不扩展为任意大模型训练正确性。

详见 [FULL_GRADIENT_PROOF.md](finite_gradient/FULL_GRADIENT_PROOF.md)、[ROOT_ACCEPTANCE.json](finite_gradient_native/ROOT_ACCEPTANCE.json)、[INDEPENDENT_ACTUAL_PEER.md](finite_joint_gradient/INDEPENDENT_ACTUAL_PEER.md)。

## 5. 连续时间版本需要正确的时间缩放

离散递归每步都套用不随步长变化的非线性 h，步长趋零时可能产生错误极限。连续时间研究采用

\[
h_\delta(u)=u+\delta\kappa(u)
\]

并把条件漂移、方差与物理步长 δ 一起缩放。对受控扩散

\[
dX_t=b(X_t,a_t,w_t)\,dt+\sigma(X_t,a_t,w_t)\,dW_t,
\]

在已写明的有界域、单调性、弱矩展开和光滑性条件下，得到

\[
V_t+\sup_{a,w}
\{\mathcal L^{a,w}V+r-\kappa(V)
-\lambda|\sigma^{a,w\top}\nabla V|^2\}=0.
\]

风险修正作用于 value 沿噪声方向的梯度。这与 Merton 的动态控制结构相近，但输出质量不是可交易财富，不能照搬金融模型的收益率、无风险资产或 CRRA 闭式解。

本轮补充一般有界条件随机变量的单调性论证，给出 2λ·width≤1 的尖锐条件，以及 hδ 的不变区间与收缩界。统一二阶弱矩余项条件下可得局部 O(δ²)、全局 O(max δ) 误差；仅写 C^{1,4} 不足以推出该阶数，文中给出反例。

4,904 项完整精确检查已由 ROOT 重算并与独立结果逐字一致，覆盖条件逆映射、区间比较、奖励与时钟缩放、二次空间例和错误方差缩放反例。结论依赖所列假设，没有补上一般非线性 HJB 的存在唯一性，也没有证明本项目高维神经系统的全局收敛。

详见 [PHYSICAL_CLOCK_CONSISTENCY.md](physical_clock/PHYSICAL_CLOCK_CONSISTENCY.md)、[PHYSICAL_CLOCK_EXACT_ROOT_RESULT.json](physical_clock/PHYSICAL_CLOCK_EXACT_ROOT_RESULT.json)。

## 6. 四资源最优分配的精确局部求解器

考虑固定状态下

\[
b(w)=b_0+\sum_mw_mb_m,\qquad
\sigma(w)=\sum_mw_mG_m.
\]

在 value 梯度 g、Hessian H 已给定时，局部 Hamiltonian 为

\[
F(w)=\ell^\top w-w^\top Kw,
\quad
K_{ij}=\lambda(G_i^\top g)\cdot(G_j^\top g)
-\tfrac12\operatorname{tr}(G_i^\top HG_j).
\]

H≼0 是 K≽0 的充分条件。K≽0 时，可在四资源单纯形及已明确定义的预算约束下求解凹二次规划；该条件失效时，不能把同样的 KKT 点直接宣称为最大值。

新求解器使用精确有理数，枚举全部 15 个非空支持，处理奇异边界，检查主子式、可行性、互补条件和全局差值。完整运行覆盖 10 个实例：9 个 PSD 实例和 1 个负定反例；共 7,247 项检查、123 个支持、22 个奇异系统。全部结果经 ROOT 独立重放。

具体实例得到

\[
w^*=(17/58,6/29,17/58,6/29),\qquad F(w^*)=877/14848.
\]

这是所列四维局部问题的解。真实模型仍需从生成过程估计 b、G、g、H，并验证条件与误差；上述实例不是大模型性能结果。

预算接口也已厘清：唯一约束为 cᵀw=b 时需 c_i>0、b>0；若在组合归一化之外增加费用限制，必须保留原归一化，不能把附加预算误写成替换单纯形。

详见 [RISK_ADJUSTED_RESOURCE_HAMILTONIAN.md](portfolio_geometry/RISK_ADJUSTED_RESOURCE_HAMILTONIAN.md)、[RESOURCE_QP_CONTRACT.md](portfolio_geometry/RESOURCE_QP_CONTRACT.md)、[RESOURCE_QP_ROOT_RESULT.json](portfolio_geometry/RESOURCE_QP_ROOT_RESULT.json)。

## 7. 原训练协议仍有实质质量阻塞

原 24 槽协议已闭合接收至 slot 15，下一注册槽为 slot 16。slot 14 与 slot 15 均完成实际执行、原始文件完整恢复与 ROOT 精确重算，结果均为 HOLD，原因 ACTUAL_96_QUALITY。

quality=24 表示 96 项中通过 24 项，不是只有 24 项失败。三个价格尺度 1、1/2、1/4 下都仅 24/96 通过，eligible 均为 false。两种净目标下界增益为正，也不允许越过质量门提升检查点。

slot 15 科学部分实际 CPU 16.13 秒、wall 16.26 秒、峰值 RSS 458,702,848 字节。ROOT 验证完成 19,073 项精确检查、1,200 次逆映射、96,000 次比较、2,280 次局部评估。内外进程峰值分别记录，没有把各自峰值相加。

这些作业没有新的 foundation encoder 前向或 VJP；当前梯度代理持有实际反馈不变，不能称作完整端到端生成目标的无偏梯度。历史任务文本有已知训练/评估重合和未知沿革，不能称为干净的 held-out 评估。

下一方法步骤是独立 Phase-I 可行性修复：先降低真实质量约束违反程度，再在可行域内优化全局 NDU。必须重新执行实际 decoder 和 feedback，检验全部 96 项、三个原价格与原参数球。局部仿射子问题的解不能代替真实神经过程的最终验收。旧失败、原阈值和数据均保留，新方法独立注册。

原始结果见 [slot 14](../joint_training/step14/ROOT_ACTUAL_REPLAY.json)、[slot 15](../joint_training/step15/ROOT_ACTUAL_REPLAY.json)。Phase-I 的精确分解与实现仍在独立复核，未计入本报告已闭合项。

## 8. Colab/Kaggle：路径已实现，科学任务仍被阻塞

本轮完成受控 provider 路由的实际预检、安装、正常 CLI 检查与两个任务的完整输入 staging。安装后正常版本为 0.1.11-private-owned-encoder-v1+adoption-v1。预检、安装和输入来源均有原生回执及 ROOT 复核。

实际执行 owned encoder 00 时，正常 Colab 分配器返回既有 assignment，被 COLAB_RUNTIME_NOT_TASK_OWNED 拒绝。CLI exit 0 只表示返回结构化拒绝结果，不是科学任务成功。运行时和 kernel 提交尝试均为 0，没有 encoder 前向、VJP 或 GPU 结果。

已只读核对实际 SDK 全文：GET 可返回已有 Assignment 并提前结束，因此 ready=true、active_count=0 不能证明创建了新运行时。不能把既有 assignment 改标为任务所有，或删掉保护继续。旧 UNKNOWN 保持原状；00 没有盲目重试，01 未执行。

Kaggle 正常 evaluate 对三个已配置账户均返回 HTTP_ERROR。这不足以判定凭据失效。后续沿实际 launcher 与 transport 做最小只读诊断，区分刷新要求、接口状态和 quota 查询，没有通过切换账户规避配额或归属限制。

原 encoder 合同保持：两分片、历史 768 个词严格一致性门、固定模型与输入、900 秒准备/600 秒科学/1,560 秒父任务边界、完整收件。计划涉及选定 encoder 参数的 1,180,160 个梯度坐标，不是 744,371,488 个全模型参数的训练。该任务还冻结部分策略与公共反馈，不能与本轮 dy+dp 联合目标混称同一结果。

详见 [OWNERSHIP_INVESTIGATION.md](owned_encoder/ownership/OWNERSHIP_INVESTIGATION.md) 及对应原始回执。

## 9. HIA 的作用与缺口

HIA 可作为生成状态推进、Hepta neuron 基本算子、资源控制器、预算核算与 verifier 的执行层，价值在于明确状态和副作用、可检查的数值与内存边界，以及稳定部署已定义的算子。

目前可核实的 HIA 对齐证据是图像头的 3,072 个词在四次比较中逐位一致，共 12,288 个词比较。该范围没有覆盖四模态完整 encoder/decoder、神经反向传播或 GPU 后端。

落地路线是先固化公共状态、动作、资源 w、NDU、质量约束与轨迹回放接口，再把验证过的数值控制器接到 HIA。四资源有理数求解器可作小维参考；生产数值后端仍需近似误差与可行性残差边界。HIA 本身不会证明 value 正确，也不会自动解决不可行的质量下界或高维训练。

本轮未声称 HIA 原生全模型训练、自动微分覆盖或全模态速度提升。

## 10. 工程修复与真实 CI

[PR #8785](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8785) 两个目标回归已在正常 CI 实际通过：完整数组先验证再上传，以及登录策略失败后不泄漏执行 ID 预留。三个 Rust 改动另有绑定同一 head 的测试后 just fmt，原始文件与日志完整收回，差异为 0。

整体 CI 尚未全绿，仍有 Codespell 数据误报、分片取消、Fence 初始化失败及未取得完整原因的 cargo-deny 失败。目标用例通过不能代替全部强制门。后续窄候选保留原失败证据，不改阈值或跳过门。

审计另确认等待中的网络审批被取消后可能遗留注册。本轮修复使 Active 与 Deferred 共享独立 registration owner，最后一个未结束的 owner drop 仅删除相同 Arc generation，在释放 map 锁后取消调用；服务 map 不持有 owner，避免循环。现有按 ID 的显式 finish/unregister 没有被宣称获得同样的 generation 保护。

已发布两项独立草稿：

- [PR #8786](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8786)，head 340df3ab185d8dd1c347bf89c343da58e5ef8ebd；修复后五个真实 API 用例等待正常 CI。
- [PR #8787](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8787)，head c38587c09e074c12f27df22b163a4d12a446df16；原实现仅追加同样测试，用于三个指定语义失败和两个通过对照，仅作资格验证、不合并。

二者均基于原 #8785 head 1df111c767a2a8138b281398391feac36ae8e1c6，原分支未改写，正常 full-repository 策略与 workflow 保持。完整差异和树重建的 1,001 项 ROOT 检查已通过；这不是尚未完成的 Rust 测试结果。

## 11. 本轮验收和下一阶段

本轮 86 个 Python/JavaScript 研究源文件共 1,441,141 字节，分两次执行规定的 just fmt。两次实际运行成功，238 个原始文件完整核验，源码零差异。默认选择器排除这 86 个实验路径，因此该流程不构成语言格式、语义或模型正确性验证；数学和语义结论依靠各自检查。

已闭合范围：有限模型联合梯度及原生正负对照、附条件连续时间一致性、四资源 PSD 局部求解、原生结果完整接收、指定源码与树审计覆盖、原两项目标回归与格式流程。

待闭合范围：真实多模态质量约束、端到端 encoder/decoder 梯度、真实任务全局 NDU 增益、来源明确的新云资源、Kaggle 可运行路径、高维 value 近似误差与策略改进、HIA 全模态执行、剩余全仓审计、全部强制 CI。

下一阶段依次推进质量分解与 Phase-I；真实云任务和 encoder 证据；共同场景、协方差与预算接口；独立评估及均值/局部目标/静态预算基线；HIA 数值部署；剩余源码与工程门。只有实际证据满足相应条件才关闭 blocker。

## 12. 研究背景

Merton 提供动态控制与 HJB 的结构参考，递归随机效用提供跨期 NDU 的理论背景。输出质量、共享隐状态与约束仍须单独定义。

- Robert C. Merton, “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” Journal of Economic Theory, 1971. [原文](https://www.sfu.ca/~kkasa/Merton_71.pdf)
- Darrell Duffie and Larry G. Epstein, “Stochastic Differential Utility,” Econometrica, 1992. [原文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)
