# Hepta 全模态输出组合：全仓审计、数学定义与实现路线

## 一、判断

这个方向在数学和工程上成立：把原始多模态输入编码为一个受控生成系统的初始条件，以真实生成转移为 forward process，用 NDU 给其后续分布定价，再在预算与质量约束下选择生成、细化、切换及停止策略。Merton 问题提供的是动态资源配置与随机控制的结构；生成模型的状态、噪声、可选动作和质量函数需要由实际模型另行定义。

项目已经超过纯概念阶段。研究线存在真实 Hepta 随机核心、四种媒体交付、有限历史上的递归控制、有限输出律的约束优化及输入条件化输出头。尚未证明的是：开放自然任务上稳定有效的联合训练、动态反馈相对强固定策略的可靠增益、完整网络的连续时间语义，以及大模型尺度的端到端生产接线。把这些目标一并写成“全部闭合”没有证据支持。

本轮已完成的八端点、240 次真实参数更新研究进一步给出有限任务上的净学习进展：低学习率 CV 的两个端点联合风险为 `0.633807 / 0.638869`，均低于祖先的 `0.653060`；同学习率 raw 为 `0.653909 / 0.655773`。四个高学习率端点全部仍劣于祖先。结果保留全部九模型、34 个执行块和 32 项描述性比较；它不包含自然数据泛化或递归 NDU 的训练改善主张。

完整动态actor研究又完成了108分片与480次更新，但没有建立live状态优于初态完整历史或强固定STOP的联合质量优势；这个负结果与实际训练/成本收益一起保留，不能用执行成功代替策略优越性。固定树72梯度、随机STOP 48actor梯度的全部原数组与完整实际人口现在也已独立复算通过。新的72dc递归NDU训练尝试通过了组合PREFLIGHT，但首两TRAIN片在安全checkpoint恢复时因TorchVersion类型拒绝而失败，完整101片研究没有完成。

本报告区分已经实现的能力、限定问题中的数学最优、实际执行结果以及仍待实验的判断。新实验的独立协议、源码、回执与结果放在相邻目录，不能用运行时成功回执代替科学判据。

## 二、审计范围与版本

固定主线为 `494689d10dde0883f9140b9ed6c42f1c97833fac`；主要最新研究快照为 `dd44d7bd6eb811ca3c69efed3040c65b7625bdae`。另核对 Dec7 joint-training、Dec8 output-control、harmonic HJB、context portfolio、conditional CV、非熵递归等研究分支，并只读回收 HeptaRuntime 上晚于上述 Git 快照的 GRID 结果。

对主要研究快照的 **12,073 个跟踪文件、236,027,681 字节**逐文件读入，重算 Git blob SHA1 并与树对象比较，同时生成每文件 SHA256。结构扫描覆盖 235 个 Cargo manifest、231 个 Rust package，其中 66 个 package 属于 Hepta 命名空间；49 个是 `codex-rs` 下的顶层 Hepta 目录。远端快照枚举 7,577 个分支，其中 300 个名字包含 `hia`；没有修改这些分支。

完整清单在 `full-tree-audit-b388/TRACKED_FILES.csv`，包结构在 `CARGO_GRAPH.json`，范围和哈希在 `SCOPE.json`。这证明固定树的完整清点、字节核验与结构覆盖；逐行语义深审集中在 neuron/NDU/control/runtime、当前训练目标和原始证据。它不等于对 7,577 条历史分支逐行人工审读。主线与所选研究快照的 `codex-rs`、`docs/learning` 没有差异，研究新增能力主要保存在研究源码及归档中。

### 主线到底具备什么

| 部件 | 源码中已经成立的能力 | 需要补接的能力 |
|---|---|---|
| `multimodal_stem.rs` | 数值特征、缺失 mask 的 Q24 仿射投影 | 原始长文本、PCM、图像和视频的可训练有序编码 |
| `shared_encoder.rs` | 一次编码、共享不可变特征、版本与输入输出绑定 | 实际多模态模型 driver；trait 与测试 fake 本身不是该 driver |
| `continuous_time.rs` | interval、时钟、dt、checkpoint 的明确合同 | 真正的状态转移核及其时间组合性质 |
| `model_worker_gated.rs` | 实际 CPU Q24 dense/gated 资格计算 | 原始媒体 encoder 与通用生成 decoder |
| `hepta-ndu/recursive.rs` | 有限时域、零噪声标量递归 | 学习型随机 FBSDE 或高维受控生成求解 |
| `modality_portfolio.rs` | 预算、合法动作、latent/version、最终交付费用保留 | action value 的学习与计算；当前动作值由外部供给 |
| `covariance.rs`、`conditional_moments.rs` | 条件矩、稳定协方差求解与残差校验 | 与实际生成创新、critic、训练闭环相接 |
| `hepta-bellman-operator` | 受限 tabular 参考、学习与适用性校验 | 任意高维神经控制的全局求解保证 |

详细源路径和边界见 `full-tree-audit-b388/MAIN_RUNTIME_CAPABILITY_MAP.zh-CN.md`。不能由主线这些接线缺口反推研究线没有真实执行：此前 native v3 和 sampled Python 小模型都已有实际生成与媒体交付。它们也不能自动被提升为已经上线的通用全模态大模型。

## 三、把用户提出的模型写准确

### 1. Encoder 初始化的是完整生成状态

设公开输入为 `o`，包含四模态内容、缺失 mask、顺序、时标及任务条件。初始化应为

\[
S_0=(X_0,H_0,P_0,B_0,\theta),\qquad (X_0,H_0)=E_\phi(o).
\]

其中 `X` 含四种输出 latent、共享语义状态与已经提交的输出前缀；`H` 含 voltage、adaptation、事件 trace、记忆和时钟；`P` 是偏好状态，`B` 是剩余资源，`theta` 是本次选定模型。随机生成还需要外部创新，确定性 encoder 并不排除后续条件分布。

仓内 `docs/learning/NDU_FBSDE_SPEC.md` 已明确原 forward 变量 `P` 表示内生偏好，且已经提出增广状态 `(X,H,P,B,theta)`。因此新增 output process 应进入 `X,H`，不能把原 `P` 改名为图像或文字 latent。若压缩状态不足以预测未来转移、合法动作与效用，就必须保留更多记忆或使用条件 belief；“一个 embedding”不自动满足 Markov 充分性。

还要保留文字次序与音视频时间对齐。当前 sampled actor 的 `full_public` 已包含较完整信息，不能继续把旧 mean-state actor 的混叠归因套到它身上；内容生成器本身的序列表示、开放词汇和长时记忆仍需单独验证。

### 2. Portfolio 至少有两种不同的可执行意义

**计算配置策略**决定下一步给 shared、text、audio、image、video 哪些模块计算，分配多少合法时长、是否读取更多状态、何时提交或停止。这改变生成路径。

**输出律组合**从几个完整候选生成律中随机选一个，或按公开输入选择混合权重。这改变最终条件分布。现有 410 条件模板头及本轮 FIT/DEV 选择器属于此类；它们的正结果不自动证明中间状态反馈有效。

两者可以共同成为控制 `a_t`，但必须分别说明随机数、成本与信息集。若每次选择一个完整多模态 atom，该 atom 的文字、声音、图像和视频共享同一次选择。分别独立选择四种模态可能破坏联合语义，也不等价于已证明的联合律混合。

### 3. Merton 类比的边界

Merton 的动态规划要求明确的状态转移、可用信息及合法控制。金融持仓的噪声暴露与计算时间分配不同。若给第 m 个生成器分配的操作时间满足 `ds_m=a_m dt`，扩散时间变换通常给出

\[
dX^m_t=a_m b_mdt+\sqrt{a_m}\sigma_m dW^m_t,
\]

而不是把噪声也线性乘 `a_m`。这一式子适用于分别定义的 operational clocks，或事先明确写出的同一物理时钟 Brownian 驱动模型。把同一 operational Brownian 路径放到不同随机时钟上，不能自动推出同一个联合 filtration 下的 Markov SDE，更不能直接填入 `sqrt(a_m*a_n)*rho` 作为交叉协方差。

使用错误缩放会制造并不存在的“分散化收益”。共享核心与共同随机驱动还会产生交叉协方差，不能由四个模态名字推断独立性。实际 generator 若是离散 transition，应先按其真实核做有限步或半马尔可夫控制；不能通过把函数参数 `dt` 改小就宣布得到同一个连续过程。

Merton 原论文：[Optimum Consumption and Portfolio Rules in a Continuous-Time Model](https://www.sfu.ca/~kkasa/Merton_71.pdf)。递归偏好的连续时间基础：[Duffie–Epstein, Stochastic Differential Utility](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。这些理论提供建模与最优性条件，不提供当前神经参数的现成闭式最优解。

## 四、NDU、校准和预算如何共同进入目标

### 1. 训练目标与推理策略要分开

固定外部目标 `J` 与观测规则后，训练选择 encoder、生成核、decoder、critic 和 policy 的候选参数；推理在选定参数不变时选择合法生成动作。训练不能通过提高自己的评分器输出来宣布成功。当前 run 内参数不可变，更新发生在候选副本，通过独立评价后才进入下一模型版本。

形式上可以写为

\[
\max_{\phi,\theta,\psi,\pi}\;U_0^{\phi,\theta,\psi,\pi},
\quad \text{subject to hard pathwise budgets and declared quality constraints}.
\]

这里 `U0` 指固定注册 aggregator、终值、偏好和外部评价规则下，真实生成律的值。若 `psi` 包含 critic，它仅是近似求解器或策略的一部分；提高 critic 的数值不直接提高真实目标。若连效用函数或尺度也自由训练并同时最大化其数值，必须另有外部偏好识别和归一化约束，否则会产生自评分退化。

这是联合优化问题的定义。对固定模型求最优控制、对有限候选律求最优权重、对全部非凸神经参数求全局最优，是三个不同难度的结论。已有有限证书只覆盖它们明确列出的状态、动作、候选族与数据总体。

### 2. 偏好最大化不能代替条件分布学习

一个最高偏好 atom 可能优于按真实条件分布随机生成，却破坏校准与多样性。仓内第 41 节已经给出这类差别。因此需要同时明确效用与 proper distributional risk，而不是把单次媒体相似度当成全部目标。

对条件目标律 `Q(.|o)` 与生成律 `P(.|o)`，一个已实现的工具是联合媒体核的 MMD²：

\[
R(P,Q)=\mathbb E k(Y,Y')-2\mathbb E k(Y,T)+\mathbb E k(T,T').
\]

这里两条生成路径应在给定公开输入后按同一生成律独立抽取。让两条路径互相协调以优化 pair score 会改变问题；只匹配四个边际也不足以保证联合一致性。核需适合所声称的语义；有限像素/PCM/文字模板核的严格结果不能直接外推为开放世界感知质量。[MMD 原始论文](https://www.jmlr.org/papers/v13/gretton12a.html)给出其分布比较框架。

### 3. 一个可直接执行的非熵递归 profile

现有 harmonic profile 对正 continuation `V` 使用

\[
Q_k(s,a)=i_k(s,a)+\frac{\beta_k(s,a)}{\mathbb E[1/V_{k+1}\mid s,a]}.
\]

令 `W=1/V`，正值、离零边界及预算合法性由 profile 声明。有限步控制可以在 emit 与所有合法动作间直接比较；对应逆值递推为

\[
W_k(s)=\min\left\{\frac1{G(s)},\;\min_a
\frac{\mathbb E[W_{k+1}\mid s,a]}{i_k(s,a)\mathbb E[W_{k+1}\mid s,a]+\beta_k(s,a)}\right\}.
\]

这一式子依赖真实 transition 和信息集，也要求每步即时偏好与时间单位一致。按任意人为切分次数奖励固定 `i` 会鼓励空转；第 41 节已经展示这种风险。连续时长版本应使用即时率和折现率。在满足真实扩散/边界核、正值及适当正则条件时，内点逆值 PDE 的形式是

\[
0=W_t+\inf_{a\in\mathcal A(s)}\{\mathcal L^aW+\delta W-\ell W^2\},
\qquad W(T,s)=1/G(s).
\]

预算消耗属于 `L^a` 的状态漂移，停止/emit 与 reset 要另加实际边界条件。首达边界事件不是任意独立 Poisson 到达，不能随意填一个 jump intensity 来替代它。

上述递推和 PDE 首先针对已经构造好的局部 Markov 递归效用，要求 `G>0`、`beta>0`；即时率与折现率可随动作变化，应相应记为 `ell^a, delta^a`。它们本身尚未把完整 policy 诱导的 MMD 风险变成单条路径上的终值。

critic 应估计 `E[1/V_next|s,a]` 或所注册的真实条件矩。将 `log(1/V)` 做普通均方回归再取指数，一般得到几何平均而不是所需算术条件均值。仓内已经修正这一点；新的训练管线应复用该约定。一般 FBSDE 的 `Z` 也不是参数梯度：原规范要求中心化后的 `Z Sigma=B` 与稳定线性求解，不能忽略协方差或时间尺度。

### 4. 全局输出律约束需要额外状态或一致性求解

MMD 中 `E k(Y,Y')` 依赖完整生成 policy 诱导的条件输出律。因此，一般需要把 `nu_t=Law(S_t|公开输入和共同信息)` 纳入控制状态，或先固定候选 law 的 kernel mean/对偶项求局部控制，再求 law 与控制的一致性。有限已知机会树可直接在占用量和输出律上优化；高维未知网络不能直接把全局 risk 填进单轨迹 `G` 就继承相同 Bellman 保证。

一个二元例子足以说明区别。以 delta kernel 比较 Bernoulli(p) 与 Bernoulli(1/2)，MMD² 等于 `2*(p-1/2)^2`；任何固定单路径奖励的期望都是 p 的仿射函数，无法对所有 p 表示这个二次量。若为估计 pair term 同时生成两个副本，必须使用同一 policy 与条件独立创新。刻意令两个输出互为补数，虽各自边际仍为 1/2，却会把实际应为零的 MMD 估计变成 -1/2：这优化了被更改的配对机制，没有改善生成律。

NDU 主体也应保持原有系统/领域/agent/episode 的绑定；神经元或模态可以贡献状态、代价和局部 critic，不因发出一个 score 就自动成为可重写目标的新主体。全局计费、偏好递归与层级消息是不同关系。

## 五、本轮连续时钟结果及其意义

当前 native interval-end reset 在区间内发生首达后于区间末返回 reset 点；它与“每次真实首达立即 reset，并继续推进余下时间”不同。本轮为固定阈值、固定 reset、常漂移和常扩散推导并实现后者。

令 `d=b-r`，未重置 Brownian 路径为 `Y_t=x+mu*t+sigma*B_t`，最大值为 `M_t`。真实事件次数是 `N_t=max(0,1+floor((M_t-b)/d))`，电压为 `V_t=Y_t-d*N_t`。紧区间内最大值有限，故无爆炸；由独立未来增量与当前电压充分性得到真正半群。

两核共享全部未首达的 killed-survivor 部分。旧核把首达后的质量集中为 reset 原子，新核的该部分具有连续密度，因此总变差距离恰为首达概率。仓内真实标量参数 `mu=1.219724278906761`、`sigma=.7115645187340334`、`b=.9946691033408503`、`x=r=0`、`T=.5` 下：

| 量 | 本轮复算 |
|---|---:|
| 两核 TV 距离 | 0.3082800857846035 |
| 新核至少两次首达概率 | 0.004796425105791908 |
| 旧核平均电压 | 0.25060650717531635 |
| 新核平均电压 | 0.29845262792131577 |

Colab 已实际完成确定积分与三组参数的直接/拆分采样资格，24 个预登记有界量检查全部通过；每个 case/phase 32,768 个样本。密度积分与独立事件概率对照最大差 `2.22e-16`；计数半群复合数值差 `1.67e-16`。这是常系数 primitive 的解析证明与数值资格，**0 神经调用、0 参数更新**，不构成自然媒体收益实验。数值积分误差为估计值，不是有向区间证书。

完整证明、源码与云端结果在 `event-time-reset-b388/`。对事件后会改变 adaptation、阈值、漂移、扩散或其他神经元状态的真实网络，应使用带完整状态的首达 renewal 核。若要完整保留已有训练模型，可先添加 phase clock，只在完整 native tick 执行旧核；这保持旧模型行为并得到合法的外部时钟嵌入，但不产生可任意分数化的新扩散。

## 六、当前训练瓶颈与本轮干预

最新正式研究有 136 个块、960 次更新及 32 个训练端点。全部 32 个端点的联合风险和边际风险高于各自祖先。另一方面，冻结原生成器的输入条件程序和有限输出头有明确正结果，两者并不矛盾。

已有独立导数核对没有发现被证实的通用符号链式错误。960/960 梯度被裁剪也不等于参数几乎不动：原 15 步 Adam 与同一梯度序列不裁剪影子的参数位移比约 1.0028。Adam 的自适应尺度使单看裁剪比例具有误导性。

本轮从资格研究原始六步梯度重新分块：三个 target/text RB Hepta 步骤中，媒体头占梯度平方范数约 72.8%–81.5%，video 单独占 58.0%–63.5%。这仅是三个固定资格步骤的梯度能量分解，不能直接当成全部正式更新的方差或因果证明。但当前正式 objective 没有接入已有 raw-media control variate，是可验证的源码缺口。

对同一 raw Gaussian，新增完整条件目标和两学生端点的平滑 proxy。估计器保留原报告风险逐位一致，首阶导数写为

\[
G_{CV}=D(R_q-\widetilde R_{fixed}+\widetilde R_{transport})
+\sum_i(c_i-b_{-i})S_{H_i}
+\sum_i(c_i-\widetilde c_i)S_{Z_i}.
\]

`b_-i` 只使用其他完整独立路径并 detach。减去依赖本粒子的媒体 proxy 后，必须加回 fixed/transport 导数差；仅减 baseline 会有偏。Gaussian residual 必须配 raw Gaussian score，不能偷换成量化 cell score。理想连续 law 的首阶证明、有限浮点程序核对和实际训练收益分别验证。

固定参数资格已真实完成：一个祖先、三个 mask、每个输入 16 次独立重复、每次 4 路径，全 55 个参数块、589,968 个参数对照。包括三条原路径 parity，总计 **195 条完整路径、585 次核心转移、780 件媒体、96 个完整梯度、0 次裁剪和更新**。全部原始输入与模型检查通过，最终模型摘要与初态一致。

| 固定输入 mask | 原估计器样本协方差迹 | CV 样本协方差迹 | CV / 原估计器 |
|---|---:|---:|---:|
| 1 | 3,840,968.410 | 0.843628 | 2.1964×10⁻⁷ |
| 8 | 3,565,978.456 | 0.663275 | 1.8600×10⁻⁷ |
| 15 | 8,725,872.865 | 1.720890 | 1.9722×10⁻⁷ |

这些是每输入 16 次独立四路径梯度的描述性样本矩；不是大样本渐近结论、全网络数值无偏证明或训练改善。配对均值差相对于全参数 trace-MCSE 为 0.684、1.105、1.025。实际运行平台为 HeptaRuntime AI395 的单 CPU 线程、FP64，科学段用时 37.16 秒。之前优先请求的 Kaggle 在私有输入准入阶段失败，未观察到科学 kernel 提交；不能将这里的 CPU 结果称为 Kaggle 或 Colab 结果。完整原始证据归档为 126,386,538 字节，SHA256 为 `df88451c6449fb895c25fb146c56ebb7f03809e09aff1b0c7237f69a4ec7df5c`。

完整结果和组件门在 `cv-qualification-v2-results-b388/`。原 151 数据要求的 3,571 个文件已逐字节与原清单一致恢复，包括从原私有快照找回的真实 RESULTS；没有伪造原时间／资源字段，也没有为通过资格另设宽松数据 profile。

资格 v2 对应原 log-mass v4 核。后续八臂训练统一登记为已有的 numerical-v5 修复：原直接 survivor 公式舍入为 1、同时正首达概率位于 `(2^-54,2^-53]` 时，用 `1-F` 和 `log1p(-F)` 保留该分支。它保持原接受域的算术路径，不能声称解决全部尾部数值问题。新资格另含原失败坐标、31 个旧控制坐标及固定 hit/reset 分支的门；原坐标的严格有理区间与 100 位正积分复算已与历史证据逐字节一致。原 v2 资格与未执行的 v2 训练源完整保留。

已冻结的 v5 训练设计为两训练种子、两档学习率、raw/CV 两估计器，共八个端点，每端点 30 次更新；祖先与八端点各执行同样的 120 个新确认 case。完整计划为 240 次更新、5,280 条路径、15,840 次核心转移、21,120 件媒体。15→30 步续算同时校验实际模型、全部 Adam moments、每参数 step counter 和完整 case 前缀；确认只接受完成 30 步的模型。该研究仍使用固定的三次 shared 转移和冻结 actor，不能据此声称动态 portfolio 学习已经有效。是否获得净学习收益必须与祖先直接比较；仅优于损害更大的 raw 臂不足以成立。

主线/正式训练源码审计见 `full-tree-audit-b388/FORMAL_TRAINING_AUDIT.zh-CN.md`。训练状态以 `cv-training-v5-b388/` 的冻结协议和实际执行结果为准，未完成端点不得用祖先代填或从分母删除。

### 已完成的 numerical-v5 资格及全部八端点结果

同一 HeptaRuntime ROG CPU 环境中的 v4/v5 两套完整资格均已完成，总计 390 条路径、1,170 次 core、1,560 件媒体、192 个全梯度向量、0 次更新。独立比较核对 1,365 个 PT 文件的 27,810,120 个标量、9 个 NPZ 的 12,418,521 个标量及 780 件配对媒体，数值和媒体完全相同；只允许登记的 profile 字符串更换。这是该固定人口上的同环境数值保真，不是全域数值定理。原 AI395 启动未知的历史仍保留，不被新 ROG 研究重命名。证据在 `cv-cross-profile-rog-results-b388/`。

正式 v5 训练的 34/34 块全部完成：16 个训练块产生八个 30-step 端点，全部端点冻结后再开始 18 个确认块。合计 240 次更新、5,280 条实际路径、15,840 次 core、21,120 件媒体；四个单线程 CPU worker 的登记包装执行墙钟为 324.73 秒。完整结果在 `cv-training-v5-results-b388/RESULTS.json`，不是从成功子集拼接而来。

| 估计器 | 学习率 | 训练种子尾号 | 联合风险 | 分模态平均风险 | 联合风险相对祖先 |
|---|---:|---:|---:|---:|---:|
| 祖先 | — | — | 0.653060 | 0.464664 | 0 |
| raw | 0.001 | 701 | 0.869625 | 0.778267 | +0.216565 |
| raw | 0.001 | 702 | 0.832997 | 0.762255 | +0.179937 |
| CV | 0.001 | 701 | 0.701966 | 0.529522 | +0.048906 |
| CV | 0.001 | 702 | 0.798507 | 0.619756 | +0.145447 |
| raw | 0.0001 | 701 | 0.653909 | 0.466955 | +0.000849 |
| raw | 0.0001 | 702 | 0.655773 | 0.471165 | +0.002712 |
| CV | 0.0001 | 701 | 0.633807 | 0.449872 | −0.019253 |
| CV | 0.0001 | 702 | 0.638869 | 0.454401 | −0.014191 |

两个低学习率 CV 端点相对祖先的联合风险差，其单项 nominal 95% bootstrap 区间分别为 `[-0.024212,-0.013886]` 和 `[-0.019371,-0.008380]`。独立复核未导入原作者分析函数，重新生成共同分层 bootstrap 索引并重算 9 模型、32 项比较，最大算术差为 `2.22e-16`。全部比较未做 multiplicity 调整，两个训练种子也不能估计广泛重训不确定性；这仍是已知有限人口上的描述性、条件端点评价。新 familywise 确认必须另冻候选与新人口抽样规则。独立审计在 `completed-learning-audit-b388/`。

这使“固定三 shared 日程上完全没有净学习收益”的实验阻断取得了实质进展，但尚不能写成动态 portfolio 或递归 NDU 已训练成功。学习率、梯度 CV 和后续策略改进需要保持分开的因果对照。

### 实际动态 policy 的完整梯度资格

`dynamic-policy-cv-b388/` 与 `dynamic-policy-cv-results-b388/` 已在同一数值环境完成三 mask、三个硬服务预算、每层八个独立重复的固定参数资格。实际 296 条完整路径、1,184 件媒体、398 次 actor 抽样、316 次 core 转移、40 次付费 verify、145 次全参数梯度；后两项不能用登记上界代替实测。祖先和全部参数未更新。

actor 实际读取当下公开状态与付费反馈，每粒子有自己的动作随机流；随机 STOP 的 score 被保留，强制 STOP 不调用 actor。额外 actor-only 反传的 actor 平方范数为 `18.863472`，经状态回到生成器的平方范数为 `0.00052937`，证明该注册路径上存在真实的两组信用传递。九个层的 CV/raw 全梯度样本方差比均在 `2.37e-8` 至 `4.21e-6` 之间；每层只有八个重复，不能因此宣称总体无偏或训练收益。独立拆分 actor 后，预算190的三个 mask 方差比为 `0.0450 / 0.8414 / 0.003773`，预算115、mask8则为 `1.2011`。全网络的大幅改善主要来自生成器，不能移植为 actor 的相同收益。

这版仍优化完整联合 proper risk，尚未执行固定 word 族选择、策略训练或递归 NDU 梯度。下一对照须同时保留强固定 word、只读初态的 policy、以及真实中态 feedback policy，使用冻结 FIT 选择与独立确认，避免把生成器自身变好误记成动态控制的收益。

### 第二后端资格与完整动态学习研究的结果

随后同一未修改源码在 AI395 独立完成两 profile 比较及动态资格。两 profile 合计390路径、1170 core、1560媒体、192全梯度；同机 v4/v5 的全部既定张量和媒体逐位相同。与较早**确已完成**的 AI395 v4 比较，48项风险和三个完整样本矩也相同。与 ROG 的跨环境比较只有22/48风险逐位相同，最大差约 `3.33e-16`，不据此声称后端无关的逐位复现。原单 v5 启动未知没有被新研究补写为成功。证据在 `cv-cross-profile-ai395-results-b388/`。

AI395 的完整动态资格再次执行296路径、316 core、398 actor抽样及145全梯度，0更新，原 dd… 源码未改；该环境实际为 Python3.14.4、NumPy2.5.2、Torch2.13.0+rocm10.0.0 的 CPU/float64。后续 actor-only 接口的18路径资格又核对三组原 live 路径、三组四路径 actor 梯度和空 Adam 的第二实例保存恢复：23 core、39 actor、5 verify、72媒体、6 actor梯度、0更新。其四个实际 actor 参数块共388103标量；不是把59个梯度启用块全部当作优化对象。全部资格均绑定本机实际前置回执，不能拿 ROG 回执代替。证据在 `dynamic-policy-ai395-results-b388/`、`actor-information-qualification-ai395-results-b388/`。

`dynamic-actor-learning-b388/` 原401e源的完整108片研究已全部完成：62片穷举247个合法固定 word，32片完成两个信息接口×两个种子的四个120步 actor，94片全部核验并冻结选词与端点之后执行七个模型的14片独立确认。实际34920路径、75394 core、139680媒体、8701次随机actor、12407次verify、480次autograd/更新。仅四个actor参数块、388103标量被优化，生成器与critic保持原身份；59个requires_grad块不能误写为59块被训练。四完整Adam末状态均为120，全部训练case前缀一致。

原journal证明最后前置片完成1796820733.8003433，冻结完成1796821121.714162，第一确认启动1796821121.718344。全研究实际2506.6008秒、约41.78分钟；并发片wall之和5768.49秒不作为总耗时。原结果05e92d09、全数组ba1df056与完整222行journal均保留在 `dynamic-actor-study-ai395-results-b388/`。独立以fsum和手工分位数重算35端点均值、525 mask均值、全部60比较与2000次共用bootstrap，最大差3.33e−16。

| 冻结确认端点 | joint风险 | marginal风险 | 平均服务credits |
|---|---:|---:|---:|
| 原初态＋完整历史 | 0.5776641323 | 0.4471352817 | 126.479167 |
| 原live状态接口 | 0.5774167227 | 0.4469491788 | 126.375000 |
| 初态＋完整历史，1701 | 0.5636751292 | 0.4565959932 | 77.177083 |
| 初态＋完整历史，1702 | 0.5626856564 | 0.4521341507 | 83.229167 |
| live状态，1701 | 0.5637246607 | 0.4567411248 | 81.270833 |
| live状态，1702 | 0.5627758215 | 0.4521089309 | 83.979167 |
| 全247词FIT所选STOP | 0.5649882646 | 0.4682120258 | 65.000000 |

四训练策略相对各自初始策略joint风险减少约.01369–.01498、服务消耗减少约42.40–49.30，但marginal风险均有所上升。两seed的live−完整历史joint差为+4.953e−5与+9.017e−5，nominal区间均跨零；没有建立live中态收益。相对强固定STOP，四策略joint差约−.002303至−.001264，四区间也均跨零，服务却增加12.18–18.98。完整结果支持actor学习/成本接线，不支持动态反馈或击败强固定基线已闭合。所有60比较仍为nominal描述性区间，两训练seed不估计一般重训不确定性；本研究没有直接训练递归harmonic NDU。

对照的信息接口是“初始编码数值＋完整既往行动标签和离散元数据”与原完整 live-state 特征，不是把历史也删除的弱对照。live 优势仍可能来自中间计算或表征，不能单独归因为新随机信息或 verify。原 ROG actor 启动未知及其 future fence 继续保留；本次是通过独立后端资格后启动的新主研究。

## 七、实际训练和推理管线

### 训练

1. **先获得有内容能力的条件生成器。** 有序编码器、Hepta 状态、共享/分模态 decoder 使用公开输入可预测的真实条件目标训练；报告联合与分模态质量、校准和最低能力门槛。自然 GRID 结果说明数据量增加已有帮助，但内容尺度与开放语义仍有限。
2. **固定生成器，标定转移与成本。** 明确实际噪声、首达/reset profile、单位、因果信息和每动作成本。保留强固定、输入初态策略及真实中态策略三类对照。
3. **训练 continuation critic。** 用独立后继采样估计注册条件矩，检查范围、时间一致性、协方差和实际 Bellman 残差；不能只检查训练 loss。
4. **训练合法 portfolio policy。** 硬约束先过滤；policy 使用公开中态、剩余预算与 critic，不读取评分目标。输出 allocation、refine 或 STOP。有限族可做精确 Bellman/凸参照，高维 policy 用近似方法并保留误差界和强基线。
5. **分阶段联合微调。** 先验证原始目标梯度、方差控制与更新幅度，再放开 encoder/core/decoder；保留祖先和全部预登记端点。不同训练种子、输入来源和物理创新是不同层次的不确定性，不混成一个虚假的大样本数。
6. **独立确认后再换模型版本。** 真实新确认数据与固定评价目标决定是否接纳。若采用逐候选置信门，须为自适应提出的候选分配失败概率并支付额外评价成本；无法通过的候选保留旧参数。一个保守门不能保证总能找到改善方向。

### 推理

```text
encode(public observations, order, masks, timestamps) -> complete initial state
reserve required emission cost and validate selected model/objective/profile
while a legal continuation fits the remaining pathwise budget:
    observe current state and registered clock
    estimate continuation for feasible actions
    choose allocation/refinement or STOP
    execute the actual kernel with fresh recorded innovation
    commit state and actual resource consumption once
emit requested modalities, decode the bytes, and return the actual files
```

推理不需要每个 token 从头求一个全局 PDE。有限小模型可以直接求解；规模化时将 critic/policy 蒸馏为轻量控制器，保留必要的在线校验。所有模型更新与参数 admission 在本次请求之外完成。

### 建议接线接口

| 接口 | 必须绑定的内容 | 接入现有模块的方向 |
|---|---|---|
| Encoder 初始化 | 原始 codec、输入次序/时标、mask、模型版本、完整状态摘要 | 实际 backend 实现 `SharedEncoderDriver`；不能只传预计算特征就声称支持原始媒体 |
| 生成转移 | 完整 state、action、time profile、innovation、实际成本及后继 state | research native/Python 执行器与 worker 的显式 profile；旧核与新事件核分别版本化 |
| continuation | objective、状态与动作版本、条件 reciprocal moment、误差与适用域 | `hepta-ndu` 条件矩与 covariance 原语；新增实际 critic backend |
| portfolio 选择 | 可行动作、剩余预算、停止决策、预测值来源 | 将真实值求解接入现有 modality/feedback owner |
| 发出媒体 | 真实 bytes、解码形状/时长/采样率、模型/latent digest、实耗 | 统一 output receipt，使用已注册 codec 与最终交付预算 |

这应作为可隔离的研究 profile 逐步进入主线；不应删除现有证据、权限、版本或预算边界来制造“端到端通过”。

## 八、最优性和规模主张的验收边界

有限输出律下，`p_lambda=(1-lambda)p0+lambda*p1` 的逆效用线性、MMD 风险二次，可求有证书的约束最优。第 43 节已有此类结果，但逐输入 oracle 的离线定价使用已知 TEST 条件 law。本轮 `fit-dev-portfolio-b388/` 专门补做只给 learner FIT/DEV 信息的可部署选择器，并比较 DEV 上完整求解的强固定混合。由于历史 TEST 已经被观察，新研究明确属于锁定算法后的回顾性评估。

该分配器的首次 Colab 执行在旧端点整数概率表精确复现门失败，当次研究没有完成。随后原 runtime 不可用，未取回该次冻结表。独立本地 NumPy 2.3.5 和后续 ROG NumPy 2.2.6 诊断均核对了 820 个端点，新源码、原源码和原记录全部逐整数一致；原 Colab 为 NumPy 2.4.6，但不能仅由版本差异认定根因。`allocator-portability-b388/` 的纯 head 诊断不访问目标律，没有放宽原科学判据。

在通过同环境纯 head 资格后，ROG 执行了原封版完整分配器：3,280 个四模态 bundle、13,120 个实际文件全部写出并解码，1,640 个旧 W/R 比较的最大误差为 `2.7756e-16`，0 次新 encoder/core/optimizer。结果在 `fit-dev-portfolio-rog-results-b388/`。首次 Colab 失败和一次进入科学脚本前的部署失败均保留。

| DEV 选择目标 | 方案 | TEST 联合风险 | TEST 效用 | TEST 是否满足原 cap |
|---|---|---:|---:|---|
| cap 0.65 | 强固定混合 | 0.656885 | 1.653408 | 否 |
| cap 0.65 | 条件混合 | 0.656506 | 1.656643 | 否 |
| cap 0.65 | 两族 union 选择 | 0.665606 | 1.657305 | 否 |
| cap 0.70 | 强固定混合 | 0.700572 | 1.675361 | 否 |
| cap 0.70 | 条件混合 | 0.693606 | 1.676236 | 是 |
| cap 0.70 | 两族 union 选择 | 0.710474 | 1.677654 | 否 |

条件混合相对强固定，在两个 cap 下分别提高效用 `0.003235 / 0.000874`，同时降低 TEST 风险；但 cap 0.65 的条件方案仍不可行。扩大到 union 族虽进一步提高效用，风险却更差。由此应继续解决约束的校准与迁移，不能把 DEV 可行当成 TEST 保证。这里的全部值为明确登记的 binary64 数值评价，不是 outward 最优性区间。

410 的结果还是四个分别训练的 FIT head 与 DEV allocator 的 out-of-fold 汇总，fold 身份不是一个未知输入天然附带的部署特征。可以部署已知目录中 `public_sha -> frozen table` 的查表策略；对未知输入则必须预先冻结一个最终模型、公开的 router 或 ensemble，另做独立评价。不能直接继承四折汇总或原 560 目录证书。

### 非线性 NDU 与 joint law 的有限全局参照

`harmonic-law-grid-b388/` 实现了完整历史树、有限有理动作、路径预算、预期成本、PSD Gram 检查和 continuation frontier。独立 literal-tree 枚举 1,875 个完整策略，核对 339 条 law/cost frontier；给定受限模型中最优逆值恰为 `11824/19433`，finite-family gap 为 0。该值不是连续动作、神经参数或一般大模型的全局最优。

对原 410 个固定输出律，224-bit outward 重算证明：媒体和完整 joint law 不变时，只改变 atom 揭示时点，410 条输入在每个相邻时点之间都呈严格递归 NDU 顺序。这是信息时序对价值的影响，不是媒体质量改善。完整可观测历史分布加固定偏好时钟已经充分；显式偏好表达式是方便计算的冗余记账。只有终端边际或压缩物理状态边际则不够，旧的凸 MMD+费用优化证书不能直接搬到非线性递归目标。

### 从有限教师到神经 actor 的可传递误差

`actor-transfer-b388/` 对固定生成器和共同合法行动支持给出教师占用律下的 KL 链式证书。令 `d_t=E_teacher KL(pi_teacher||pi_student)`，`D=sum_t d_t`，则完整路径 KL 恰为D，joint-output TV至多 `sqrt(D/2)`，同一 `[0,1]` 核的 proper risk 差至多 `4 sqrt(D/2)`。风险 cap 的教师余量为η时，`D<=η²/8` 是可行性转移的充分条件；无余量就没有这个保证。硬路径预算仍由动作合法性独立保证。

对于共同正包络内的 harmonic 逆值，逐层 Lipschitz 递推给出 `|W_student-W_teacher|<=sum_t C_t sqrt(d_t/2)`。这可以接有限教师的已证最优性误差，但不能消去更大策略类与有限网格之间的逼近误差。共同生成器是关键前提：同时更新 Hepta 参数可能移动 reset 原子的支持，使完整状态路径律互相奇异，不能照搬 actor KL 公式。

压缩可观察历史还有不可训练消除的误差。已执行的精确例子中，删掉教师用来决策的 bit 后，最小表示 KL 约0.562335；在声明的固定首层策略下，所有共享第二层行动行的风险至少为 `9/80`，超过 `1/16` cap，而完整历史教师风险为0。源码检查声明的行动标签对齐；真实行动语义仍须由接入器绑定。这是精确有限组件、0神经训练，不是假称已完成大模型蒸馏。

### 真实神经递归 NDU 的新资格接口

`neural-prefix-b388/` 已冻结、通过两路独立审查并在同一 ROG 环境完成实际资格。它为三个固定 mask 构建 `8×4×4` 完整状态前缀树，最后一层联合抽取 core 与实际四模态发射。另加三个原完整路径回放，实际 387 输出、513 core、1,548 媒体、6 encoder、0 更新/反传，全部回放与原数值 packet 一致。实际树只计已执行前缀一次，花费 41,865 服务 credits；科学段墙钟为 8.31 秒。

终值是完整条件目标积分 `E_Q[1/(1+k(Y,T))]`，每叶使用原向外核区间；递归 reader 同时处理嵌套 Jensen 偏差和共享前缀相关性。三个树各分配 `alpha=1/60`。其区间仍条件于 total bounded kernel、理想独立基础创新和真实状态适配器；成功有限运行本身不证明这些全域条件。完整目标 byte hash 准入与 case 评分后的目标解码合同分别记录，不宣称 OS 级目标隔离。

三个有限树的 plug-in 效用分别约 `1.412663018 / 1.330364423 / 1.671578694`，但对应的条件置信区间全部为完整允许范围 `[19/16,35/16]`，即 `[1.1875,2.1875]`。数值区间精确不等于统计区间有分辨率；此结果关闭了真实路径与 reader 接线的有限资格问题，没有关闭 population NDU 的精度、梯度或策略比较。完整小回执在 `neural-prefix-results-b388/`。

### 有限树训练目标、整树梯度与新的价值读取

`recursive-tree-training-b388/` 已用512个有理离散世界和4个高斯积分分部组件核对完整整树恒等式。对固定分枝，诚实训练对象是 `J_n(theta)=E[W_hat_root]`。其首阶形式是根值的显式/路径导数加上根值乘每个**唯一实际随机因子**的 score；祖先边不能因分出16个后代而被计16次。Hepta 在这里仍是事件H分数加生存V隐式传输，而不是给独立基础 Gaussian 再加一份密度分数。

已构造的合法基线把受该因子影响的整个子树替换成预先固定常数，再重算根值；它排除该 core H 自身关联的随机 endpoint 和所有后代。完整非线性 Gaussian proxy 的 fixed/transport 恒等式可以控制原生媒体量化带来的高方差。实际文本必须先按原生成过程采样；在 harmonic 非线性之前积分文本会改变目标，不是同一 J 的无偏降方差。

正收入 profile 下，凹性给出 `0<=W-J_n<=B_n`。若能取得 J 的全局ε解，总体差可界为 `ε+B_n`，无需机械地加两次B；实际 SGD并没有由此得到全局ε保证。独立配对树比较要加上候选的单侧偏差保护，才可能推断总体W改善。小价值差也不推出小梯度差，后者需要额外邻域正则界。

`neural-tree-gradient-b388/` 在两路独立源码审查后封存，已授权同一 ROG 环境的实际资格。完整计划为三棵原树的 live/detached 全张量和媒体同值检查，加三个固定输入各八棵新树；共3456输出、4536 core、13824媒体、72个完整55块梯度、0更新。它分别比较 raw、合法子树基线和 whole-tree Gaussian CV，保留全部八次配对向量及不利方差结果。此处记录的是已封实现和执行计划，实际完成及数值结果须以本版独立回执为准。

同批24棵新树也给每个固定输入64个独立首层子树。`prefix-subtree-eb-b388/` 采用 [Maurer–Pontil 2009 定理4](https://www.learningtheory.org/colt2009/papers/012.pdf)的经验 Bernstein 界，并补上深层 Jensen 偏差；所有递归区间、样本方差上界和数值舍入都向外处理。一次64单位观察、三个输入的总α为1/20；排除原观测及本次parity树。该价值读取不改变梯度目标 J_(8,4,4)，也没有先看到新结果再扩大样本预算。

该资格的首次启动已明确终止于 `import torch` 的 `ModuleNotFoundError`，发生在全部新神经路径之前，原 source、PLAN、stderr 和平台终态继续保留。后来在任务独立目录恢复Python3.12.3、Torch2.10.0+cpu、NumPy2.2.6、Pillow13.0.0，实际导入、依赖检查及官方Torch完整wheel SHA均通过；未改共享环境，也不推断原依赖何时或由谁消失。随后以原c4科学源码、27树人口及全部原种子执行单独恢复任务，正式成功。

`neural-tree-gradient-rog-results-b388/` 的原RESULT为 `1aa8e565a4623e5865712cc423d1c2f89c7150f67ee359cdfb6a887b8778d179`：3456个完整输出、4536次core、13824媒体、27次encoder、72个完整55块梯度、0更新，科学wall136.493秒。三组whole-tree原对照各721项张量比较通过。三mask全部九组描述性方差比较保留，CV/raw全向量方差比约2.912e-12、1.575e-11、1.960e-11；每input仅八个独立整树梯度，不能外推总体无偏、学习收益或与另一目标的相对效率。新64首子树EB读取与固定J_(8,4,4)梯度目标保持区分。独立只读NumPy脚本现已对全部85,584原文件、2,526,169,863字节核验SHA，重建27树全部边/交付和8,040个创新坐标；全部72个55块梯度、九summary的2,475数组及54,375标量复算通过。最大scaled数组差5.684e-14、标量差1.105e-14，centered与CV的实际text偏导差为零。完整回执`11f4695e…d5f27`、终态、最终绑定与所有九组数值在结果目录和`completed-learning-audit-b388/FIXED_TREE_COMPLETED_REVIEW.zh-CN.md`，没有按方差筛选。另一个独立Fraction/100位Decimal reader已复核三份EB证书；这些是条件值证书，不是人口梯度界。

### 随机 STOP 的拓扑与近总体 NDU 的低分枝估计

`stopped-tree-actor-b388/` 把随机停止的可变拓扑纳入完整 score：每个真实访问的 actor 决策仅计一次，随机 STOP 必须计入，停止后不再复制媒体、追加收入或虚构概率。对三个 policy 点的3468个有理世界，直接概率导数、raw整树 score 与合法子树基线逐 Fraction 一致；18项错误对照全部被检出。这仍是0神经组件。

可变停止拓扑还有输出律问题：若根的两个子分枝中一个立即停止、另一个再分成两叶，三叶的正确权重是 `1/2,1/4,1/4`，不能各给1/3。一般权重为沿途所有活动祖先分枝数倒数之积。用每个独立首层分枝内部归一化的测度做跨 cluster 的 PP 项，才恢复原输出 law 的 proper risk；共享前缀叶不能按 IID 展开。停止时的原 terminal inverse 也必须进入值与 Jensen 的统一包络。

`positive-rr-b388/` 另给出固定三次 shared、正收入 profile 的几何分枝估计。令 `M_t=f_t(M_(t+1))`、`r_t=c_t M_(t+1)/(beta_t+c_t M_(t+1))`，从独立正几何子数N构造 `T_t=M_t[1-product_j(1-Z_j/M_(t+1))]`。未截断时条件期望恰为总体 harmonic 递推，但没有固定工作量上界。执行候选把子数定义为 `min(N,5)`，完整保留尾质量，得到明确 capped 目标J⁴；这不是失败后丢掉大树。

本三期 profile 的根样本范围为 `[8/19,16/19]`，与总体W更紧的先验范围不同。严格单侧偏差为 `0<=W-J⁴<=4.3050086677587354e-8`；每根最多125输出、155 core，解析期望约1.187498输出、3.360699 core。解析成本和实际执行分别记账。已执行8个三期有理 profile、6种展开形状的156个联合世界及极端形状数学 callback；root 又以独立有限多项式展开和显式链式法则重算8个 profile 的值与导数，全部精确一致。新真实神经 adapter `neural-positive-rr-b388/` 的完整实际资格现已完成；学习仍须另冻另跑。

这个改写显著缩小了可证价值偏差，并允许在很少的期望分枝上接整树导数；数学推导本身没有证明训练成功或总体梯度差，实际样本方差另见下面的完整结果。辅助形状必须在运行模型前独立抽取，常数与 cap 不随θ或结果改变。研究目标是J⁴，不能用 `E[1/T]` 代替总体 utility `1/E[T]`。随机乘积与去偏思想已有 [Moka–Kroese–Juneja 2019](https://www.informs-sim.org/wsc19papers/035.pdf)及 [Blanchet–Glynn 2015](https://web.stanford.edu/~glynn/papers/2015/BlanchetG15.html)等先例；这里的特定 harmonic 公式与 Hepta 接口自行推导核对，不声称一般方法首创。


`neural-positive-rr-b388/` 的独立新源d5b7d2e把variable geometry接到完整live Hepta状态，现已在AI395完成全部52case、196candidate roots、55encoder、147个完整55块梯度、0更新。实际346输出、789core、1384媒体、51140服务积分，科学wall34.934秒；控制与primary仍各自保留。三个强制单路径与原whole-path参考、一棵125叶最大几何控制、三个固定input各16次四独立root平均，均按原计划执行。所有辅助形状在任意NN前预抽；raw、子树baseline和whole-product Gaussian CV在每root构造再平均。

原RESULT `b49d079367c119799fbe999eb847370e4a1f7f65fcc22d98b38610bb235da820` 及其全部小回执见 `neural-positive-rr-ai395-results-b388/`。独立只读NumPy审计直接重读147个完整梯度档及九个summary，覆盖86725296个生成器坐标、2475个数组和11604个统计标量；最大scaled复算差分别4.591e-15和1.685e-14，centered与Gaussian-CV的实际text梯度数组差0。所有九比较保留，没有按方差筛选case。下表为每input16个四根均值梯度的全向量样本协方差trace：

| mask | raw trace | 子树baseline trace | Gaussian CV trace | CV/raw |
|---|---:|---:|---:|---:|
| 1 | 162555882.9823 | 775123.8613 | 5.191685 | 3.194e-8 |
| 8 | 69129122.9137 | 950461.6738 | 5.680434 | 8.217e-8 |
| 15 | 40328154.3527 | 819003.3724 | 3.303523 | 8.192e-8 |

每input恰64个新完整root，以固定Hoeffding加单侧Bcap得到条件总体utility区间：mask1 `[1.281420,1.619370]`、mask8 `[1.205364,1.499779]`、mask15 `[1.457705,1.911499]`，三input总alpha=.05。原始rational端点在回执中，独立审计用100位Decimal核对ln/sqrt外包与方向。它们在total law和独立基础创新假设下有效，不是模型改善或跨任务泛化证书。

`neural-stopped-actor-b388/` 的9d23源也已在同一AI395完成真实随机STOP资格：29候选树、3原完整路径参考、32encoder、342输出、420core、548随机actor、65verify、1368媒体、33080积分，48个完整四块actor梯度，0更新。whole-subtree baseline相对raw的三mask全actor样本方差比分别3.847e-5、1.200e-4、1.946e-4；只有每input八棵独立树。停止后不追加收入，随机STOP本身保留score，proper risk用四首簇归一化测度及完整QQ，未把随机叶平铺。目标仍为有限J_(4,2,2)，其Jensen价值偏差界约.004376；这不是前述固定三shared的positive-RR目标，也未证明动态策略已经改善NDU。完整原小件见 `neural-stopped-actor-ai395-results-b388/`。

后续独立NumPy只读审计已经覆盖STOP原9,911文件/455,174,688字节、全部实际树拓扑、26个full-Q值/跨首簇proper-risk及48个完整四块actor向量。共18,628,944个参数坐标、1,072处直接actor logit偏导，全部三summary的60数组/3,388标量复算通过；最大scaled数组差5.277e-16、标量差1.244e-14。whole-child替换发生在随机status/偏好/内部拓扑之前，随机STOP score保留，真正强制STOP不虚构score。原复算回执`bff45e78…7c501`和最终范围说明在`completed-learning-audit-b388/NEURAL_STOPPED_ACTOR_COMPLETED_REVIEW.zh-CN.md`；未重跑原NN或把八树描述性方差解释为策略改进。

### 随机 STOP 与正 RR 的新统一纯 profile

`positive-rr-stopped-b388/` 的新manifest `b1cad5317db6765151c44e4c0632009fb8ae67a5046ec4158a473f45b2653c30` 将原随机actor/STOP放进每个独立RR child的真实条件转移；活动节点的c=1/16在动作前已知，STOP后identity且不再追加收入。每个child单独选动作，不能先选一个共同动作再生成所有child。其统一child上界为1、active上界16/17、几何延续概率1/17，与旧固定三shared的上界不同。

H=3、L=4时，根样本范围是`[2048/4913,16/17]`，配对差宽`2576/4913`，单侧人口值偏差上界约`8.018e-8`。全部5,418个有理世界同时核对完整actor score、whole-child baseline、原输出law与full-QQ risk；clone/STOP错误在相应callback前拒绝。独立Fraction复算这些新包络、偏差、成本及辅助N泄漏反例通过，见`completed-learning-audit-b388/STOPPED_POSITIVE_RR_INDEPENDENT_REVIEW.zh-CN.md`。

actor不得读取N、潜在shape、child index或整树研究预算；这些只能命名独立RNG/证据。真正STOP使实际拓扑内生，原输出law仍须用固定child0-until-STOP或递归1/N测度，不能平铺所有叶。此包0神经调用、0更新；实际七动作神经STOP/RR接线及资格尚待执行，也不能把finite J_L导数或小值偏差改称人口W梯度。旧fixed-RR联合门的range/profile不能直接用于此新profile。

### 下一轮实际NDU生成器学习

`rr-constrained-training-b388/` 的72dc源已封：四臂为raw NDU、CV NDU、CV NDU加固定risk惩罚、CV NDU加动态dual；各两种创新、120步，55生成器块全部训练，actor/critic冻结。新组合资格以额外旁支明确检查risk只取四独立root的000路径、原路径逐包相等、全部55块risk梯度相等、组合梯度线性及text解析偏导。资格15次反传、0更新，通过后才允许64片960更新。

八完整model/Adam/dual终点与祖先在FIT前冻结；18片FIT完成后固定proposal，再完整执行九模型18片确认，保留全部64描述性比较。rho=.65，lambda动态臂在[0,10]中以步长.1更新；这是有限非凸候选训练，不能替代约束证书。30个固定TRAIN输入轮转四epoch不是每步IID全局输入梯度。原72dc尝试已经在AI395实际通过PREFLIGHT：15个组合/对照梯度、27输出、81core、0更新，科学RESULT SHA为`8a59307b8db99f9c310718fa9b7606bcb8a1aca579759c454eca8ad85b91d900`。随后首两raw_ndu TRAIN片在完成循环后的第二实例安全恢复中均触发`torch.load(weights_only=True)`的`TorchVersion`类型拒绝；两个原stderr SHA相同，为`f928ff9e91b78f081475fe0bdfe070325d025a2c7f4752070c976f5b2729221b`。原执行`complete=false`：1个PREFLIGHT完成、2个TRAIN失败、98个原分片未启动。随后逐字节追回的两个原FINAL.json均明确`completed_updates=15`且55个Adam counter全部为15，故该失败研究实际额外完成30次更新；两片仍未通过第二实例安全恢复，成功训练端点为0。失败状态、checkpoint及完整前缀保留，不能把30次真实更新改称完整960更新研究或训练收益。 全部30条原UPDATE小件随后完整追回，独立核对两条model/Adam/dual链和全部55计数从0连续到15，最后逐项连到两原FINAL；原30次autograd与实际输出/core数量按原件记录。小件在`rr-constrained-training-ai395-failed-v1-results-b388/`，逐项核验在`completed-learning-audit-b388/RR_TRAINING_ORIGINAL_V1_FAILURE_REVIEW.json`；大PREFLIGHT原RESULT在此checkpoint由调度回执绑定SHA，尚未整件复制到本地。

这是执行接口审查遗漏：原环境metadata把`torch.__version__`的str子类直接放进torch checkpoint，源审和既有梯度PREFLIGHT没有覆盖这条真实恢复路径。新v2正在独立目录开发，拟仅将版本metadata正规化为内建str，并在任何PREFLIGHT神经路径前执行真实零更新全model/Adam/dual安全保存与第二实例恢复；原`weights_only=True`与原72dc失败记录不改。v2当前不能记为实际资格或960更新已完成，后续仍需fresh-OS联合接受门。

### 数值失败必须成为明确的新生成law

`absorbing-numerical-law-b388/` 的67ff纯profile把数值失败定义为新符号⊥，不伪造图像或把失败case删掉。扩展kernel满足 `k(⊥,正常)=0`、`k(⊥,⊥)=1`，目标Q不含⊥，失败终端逆值为1；这里仍保留固定三逻辑时钟的偏好，不能与随机STOP后identity的另一profile混同。343个Gram二次型、45个完整law、81个带tag风险世界、三个RR cap分布和移动失败边界反例均经精确组件与独立审查。

实际源码有一项新接线义务：`torch.is_grad_enabled()`会选择不同核心分支，而且导数诊断也可能拒绝一个值已生成的样本。直接把这些拒绝捕获成⊥会令grad与no_grad成为不同输出law。因此新contract必须固定共同采样/失败规则；现有成功资格不能证明此项已解决。参数相关失败边界还可能使旧hybrid梯度漏掉边界项，接受门可以容纳偏proposal，梯度正确性仍须另证。直接失败概率cap可加第三capital，同一input四root只能作为一个global统计块；这些实施建议尚未接真实神经adapter。

在自然 GRID 的新回收报告中，640 段训练的中态分配 q 约 `.7670964`，同生成器强固定 q 约 `.7670980`，差异约 `1.53e-6`，8 个留出说话人中 5 个下降。这个量级不支持已获得可靠的动态优势。160→640 段的约 `.004002` 改善主要来自声音相关项；后续三词分布分析也表明单次 0/256 命中不能推出词原则上不可预测。这些为原报告与其哈希追回，本轮没有重跑完整 960 个原片。

因此当前验收必须依次回答：输出生成是否真实；既定目标是否正确；估计器是否合格；训练是否改善；中态反馈是否超过强固定；真实成本是否满足约束；未知来源及尺度是否泛化。已封闭一个有限问题，不等于后面的所有问题自动封闭。

### 候选参数如何可靠接纳

`step-admission-b388/` 和后续 `step-betting-b388/` 实现了冻结候选的实际联合媒体风险门。每块需要候选与 incumbent 各四条完整路径；同一输入内的六个 pair 不是六个 IID 样本。输入逐块须来自一个冻结的 IID law，目标、模型和总体身份均绑定；轮流扫 mask 不能直接套用同一 anytime 证明。

令配对风险差 `D` 在 `[-3,3]`，需确认至少改善 `tau`，则 null 为 `E[D+tau] >= 0`。对事先确定或仅依赖过去的 `0 <= lambda <= 1/(3+tau)`，资本乘积 `product(1-lambda*(D+tau))` 是非负 supermartingale。程序对真实媒体核使用差值区间上端、对资本递推向下舍入，因此不会因这两项数值误差额外接纳坏候选。预定成分的加权平均仍有效，事后取最大值则无此保证。候选之间继续支出独立的 family alpha；候选内部可以逐块查看，不需再次分摊 look alpha。

在 `D=-.01` 恒定、`tau=0`、family alpha `.01`、最多 32 候选的规划例子中，单一最大下注量在第 2,426 块越过 3,200 阈值，较原 EB 例子的 23,802 块减少很多，仍需 19,408 条完整路径。这是精确常值路径复算，不能解释为真实训练的 power 或成本保证。最大下注量可被一次最差结果归零；固定有限下注量网格也不保证任何真实改善最终都通过。目前没有实际神经候选因该门被采用。数学背景见 [Waudby-Smith–Ramdas 的 bounded-mean betting 论文](https://arxiv.org/abs/2010.09686)。


`fixed-model-betting-b388/` 已封独立后选择强确认源0c91b1：原低LR两CV、两raw与完整祖先共五checkpoint，四个固定假设为CV701/702−祖先及分别−matched raw。每假设alpha1/80、lambda1/3、阈值80，族alpha=.05；冻结之后才发新IID input/innovation，最多2048块、82顺序片、40960完整路径，全部四比较保留，只在完整片且四项均曾越界后停后续片。每块实际媒体native区间在独立分析中再次重算。旧探索结果已参与候选选择，旧区间不作新资本。运行时进度现已报告2048块新前向完成；完整原生区间重算、资本分析和全平台终态仍待最终分析回执，故这里不提前声称四项确认均通过或模型已获familywise改进。

`joint-ndu-risk-gate-b388/` 进一步给出同时接纳人口NDU改善与绝对proper-risk cap的两过程门。全局inverse目标明确为 `E_X W(X)`，utility为 `1/E_X W(X)`，来自输入揭示前identity层；它不是 `E_X[1/W(X)]`。NDU null用四完整RR根均值差加候选单侧Bcap与改善余量。绝对risk由四独立root各自固定首叶构成原四粒子U-statistic，必须保留完整QQ项；样本范围是 `[-1/4,1+QQ]`，而非非负。两个门同时越界才接纳，每未来candidate继续支出一次性预算；任意失败或未通过保留旧模型不等于旧模型已可行。该包a7337a完成256四粒子风险世界、两类有限null过程的全部前缀和24非法绑定控制。新的实际接线正在独立目录实现：每块冻结后直接OS抽均匀mask、63-bit public/target seeds、完整外生RR shape及逐边/交付创新，old/new对应四root共用CRN，所有ISSUED在NN前刷盘；实际输入总体明记为固定renderer的nu_seed pushforward，原风险使用真实sampled text/native媒体和full QQ。当前仅控制器/采样数据结构纯组件通过，未seal为完整神经执行包、未实际神经资格或联合接纳。

## 参考与证据入口

- 主线 NDU 规范：`docs/learning/NDU_FBSDE_SPEC.md`。
- 当前详细既有研究：`HEPTA-NDU-FULL-AUDIT.zh-CN.md`，特别是第 40–43 节。
- 全树范围：`full-tree-audit-b388/SCOPE.json` 与 `TRACKED_FILES.csv`。
- 本轮 target-free 组合：`fit-dev-portfolio-b388/PROTOCOL.json`、`PROOF.md`、`INDEPENDENT_REVIEW.zh-CN.md`。
- 本轮事件核：`event-time-reset-b388/PROOF_AND_INTERFACE.zh-CN.md`、源码与云端三个结果 JSON。
- Merton 1971、Duffie–Epstein 1992、Gretton et al. 2012，链接见正文。
- 与现代统一多模态生成的相邻路线：[LatentLM](https://proceedings.mlr.press/v306/sun26c.html)、[UniDFlow](https://proceedings.mlr.press/v306/susladkar26a.html)、[Omni-Diffusion](https://proceedings.mlr.press/v306/li26dv.html)。它们说明共享 latent、离散/连续生成统一已有具体研究；本项目需要证明的是实际 Hepta 转移、递归偏好、预算及多模态输出组合在同一系统中的有效性。
