# 实际 H2 到连续联合生成：最小接口差分

## 1. 已核源码与可复用范围

以下只描述本轮已全文读取的函数，精确文件身份在 SOURCE_READ_SCOPE。旧包不修改。

| 当前实现 | 实际能力 | 连续新 profile 需要增加的部分 |
|---|---|---|
| h2_engine.prepare_root | 原 input/initial 一次；四块公共 raw prefix；完整原 owner/tape | 保持 input law 和根准备费；明确 prefix 是否仍为强制开销 |
| h2_engine.child | 从真实 parent400 走 16 次 q.step；一个 mode/sign；一次当前 readout/head | 一个资源向量作用于同一当前状态的联合转移，而不是独立生成四个备选结果后混合 |
| h2_raw.blend | selected raw 做 parent + (candidate−parent)/2，其余 carry | 可声明 mode-specific clock flow；若训练 alpha/rate，要保留其新导数和真实工作成本 |
| h2_critic.forward | 16 个 readout、4 missing、2 actual-budget balance；不含当前 raw | 给可部署的当前生成进度/兼容性特征；若声称 Markov sufficient，须证明或给可达 alias 反例/界 |
| h2_critic.policy | 五个输出经固定温度 softmax，产生 action lottery | rate actor 或有真实可行/求解 gap 的连续 optimizer；不把概率当 rate |
| h2_objective.forward | 18 action + 1 context normalized-retained-log CE；每次零 CE 也保留 | 声明新连续 driver、h 缩放、风险坐标和一步积分，不能免费替换旧 raw/normalized 目标 |
| h2_reverse._row | future raw bar 与 fresh post-tanh bar分开，readout/physical 各回一次；旧23固定但传递 bar | 联合转移的 rate/parameter/law bar，完整预算导数；实际 encoder backward仍是新任务 |
| h2_objective.scalar_pullback | probability/event 与 child 及 psi(full_state) 链累计；系数 bar 另存诊断 | 控制影响 drift/covariance/预算的全部路径；psi 链不能再加一遍 |
| modal_error_contract | 同 law/同系数共同盒、后置费系数1、条件接受门 | 新联合 law 的共同域、积分/jet/solver误差及真实新硬输出身份 |

当前 child 的 sign 是已声明的有限事件；trace 的 q_step 不是一个已知 Brownian covariance 证明。当前 alpha=1/2 也不是 rate=1/2 的实际半份计算。以上区分是新接口的拒绝条件。

## 2. 可运行后端必须消费什么、返回什么

下一版应先实现一个独立的 JointStepPrimitive，而不是改旧 child：

- 输入：完整 current physical state、四个 current raw/cache、真实 remaining budget、固定 generator/偏好身份、可行 rate、dt、实际 noise/event 输入与其 law 身份。
- 返回：同一个联合后继 physical/raw/cache/budget、每个真正执行的算子和实际资源计数、完整 noise/law/coeff 返回、forward tape、拒绝或失败前缀。
- 实际预算预留在计算前；任何 rate 对应整数 tick、分块 activation 或 setup 时，把舍入/启动分支作为显式执行语义。不能算完四个全块后仅按 rate 缩小账单。
- 每个 decoder/candidate 是否共用同一次 readout，必须由新 forward 定义。共享中间量合法，但不能把复用称成再次跑了完整 encoder/head。
- 需要数学协方差时，返回由源模型定义的 \(C(r)\) 或其可验证因子。八个有限 paid 末态的经验二阶矩只能定义新的冻结局部近似，不能冒充原 q_step 的真实 diffusion。

这些字段应由真实计算产生，缺项即拒绝；源合同不能预填某次实际 source、环境、law 或资源已经通过。

建议的接口形状：

    joint_forward(context, parent_state, parent_raw, budget,
                  rate, dt, noise, *, retain) -> JointTape
    joint_pullback(tape, state_bar, raw_bar, budget_bar,
                   *, retain) -> {
        parent_state_bar, parent_raw_bar, parent_budget_bar,
        rate_bar, generator_parameter_bars, input_bars,
        fixed_preference_diagnostics, actual_work
    }

必须分别保留 raw 和输出导数类型。未来 carry 是 raw bar，不能再次乘 tanh；新 fresh output bar才经过一次 output→raw。text raw logits无该 tanh。仅采用一个 selected 模态的旧 overwrite pullback不满足联合后继接口。

## 3. 一个有用但必须正确命名的 raw-flow 原语

若希望先实现一个可微 raw 更新层，可以明确提出
\[
 R_m(h)=U_m+(R_m(0)-U_m)e^{-\lambda_m r_m h},
 \quad \lambda_m>0,                                  \tag{A}
\]
其中 \(U_m\) 是同一个真实联合 physical/readout 上产生的 candidate raw。令
\(a_m=1-e^{-\lambda_m r_mh}\)，则
\[
 \bar R_m(0)\mathrel{+}=(1-a_m)\bar R_m(h),\quad
 \bar U_m\mathrel{+}=a_m\bar R_m(h),
\]
\[
 \bar r_m\mathrel{+}
   =\lambda_mh\,e^{-\lambda_mr_mh}
       \langle U_m-R_m(0),\bar R_m(h)\rangle.          \tag{B}
\]
当 candidate 自身依赖 \(r\) 或 parent state 时，还要反传 \(\bar U_m\) 的所有相关路径；不能只保留最后一式。多个模态共享一个 candidate readout时，先累加全部 feature/state bar再回 readout一次。

(A) 可作为声明的连续增益/流层，不自动实现物理计算 clock。若实际为计算每个 \(U_m\) 都付了一整块成本，这笔成本就必须照算。若要声称计算率控制，需流式 decoder、可分割算子或真实时间调度的实现与费用合同。rate=0处值不消费 candidate，但计算该处完整导数可能仍需 candidate或一个可核替代；训练/推理工作分别记录。

(A) 尚未写入或执行当前 H2/portable；它只是一个可接旧 raw-carry adjoint 的具体新原语设计，不把其解析导数当作新后端实际资格。

## 4. 价值 jets 不一定需要密集 400×400 Hessian

独立 clocks 的局部系数为
\[
 \alpha_m=V_s\cdot b_m+
 \frac12\sum_j\sigma_{mj}^\top V_{ss}\sigma_{mj}
 -c_m\cdot V_B+\ell_m,\quad
 v_m=\sum_j(\sigma_{mj}^\top V_s)^2.                 \tag{C}
\]
如果源模型明确给低秩 \(\sigma_m\)，实现只需要相应 Hessian-vector contractions，不必生成密集 Hessian。必须把这些方向、方向源身份和所有返回保全；只算四个 directional contractions不能声称取得整个 Hessian。

当前 115 词五动作 policy head不提供 (C)。一个新 scalar-value critic需要：

1. 在真实 full state/raw/budget 上定义其观察；表示不足可由可达 alias 给出下界。
2. 明确输出 \(V,V_s,V_B\) 和 (C) 所需 contractions 的算法及成本。
3. 把 calibration、Bellman残差、导数误差和 actor 优化误差分开。只有值标签拟合并不能证明梯度/Hessian准确。
4. 若后续对 (C) 中的 critic 参数或状态继续反传，要保留 mixed higher derivatives；故意 detach 是一种 block-coordinate 训练近似，不能称完整共享参数梯度。

对于高维真实后端，先做一个固定状态/固定控制域的 source-defined local model，并把其未验证 jet误差保留为 unknown。不要用旧两开发行的 oracle hard values替代线上可见的 (C)。

## 5. 训练的两条路径及固定偏好

在光滑固定活动域，用点号表示同一 generator/actor 参数方向。真实 forward导数应满足
\[
 d\dot S=(b_S\dot S+b_B\dot B+b_r\dot r+b_\theta\dot\theta)dt+
          (\Gamma_S\dot S+\Gamma_B\dot B+
           \Gamma_r\dot r+\Gamma_\theta\dot\theta)dW,
\]
\[
 d\dot B=-(c_S\dot S+c_B\dot B+c_r\dot r+c_\theta\dot\theta)dt.
\]
对应 BSDE 线性化为
\[
 \dot Y_t=G_S\dot S_T+G_B\dot B_T+G_\theta\dot\theta+
 \int_t^T(f_S\dot S+f_B\dot B+f_r\dot r+
          f_\theta\dot\theta+f_y\dot Y+f_z\cdot\dot Z)\,ds
 -\int_t^T\dot Z\,dW.                               \tag{D}
\]
(D) 是理论链式式子；实际实现优先对一个已声明的有限步计算图做完整 reverse，而不是声称已经执行了连续 BSDE adjoint。

当同一参数同时影响 actor \(r\) 与 candidate \(U\)、physical drift、event law或后继值时，它们的 cotangent都必须相加。只有满足精确局部最优化和 envelope 前提，才可在相应局部最优值导数中消去 optimizer 导数；这不消除生成参数对未来状态 law 的影响，也不适用于有限步未收敛 actor。

偏好系数固定有两种不同定义：

- 固定外生用户上下文下的数值 \(\beta,\kappa,A\)，不同候选状态都用同一数值；
- 固定一个状态映射 \(\psi(S)\)，参数不更新但值随生成状态变。

两者都可定义，但不能互称等价。共同训练 \(\psi\) 或温度可能提高内部 NDU而不提高原外部质量；这需要一个明示可学效用的新目标，不能作为固定任务偏好比较。旧 H2 源明确采用第二种并保留其状态导数。

当 visible_count、tick分配、codec floor/round/argmax、Stop或活动集改变时，普通路径导数只在固定分支内有效。分支切换需离散对照、单侧分析或版本化的平滑问题。后置现金费的 cotangent是 \(-1\) 乘其当前值种子，不再乘外 inverse；资源机会成本 \(V_B\) 是另外一条路径，不能混账。

## 6. 预算、求解器和误差返回的最小接线

未来调用顺序可以明确为：

1. 用实际当前 state/raw/budget构造可行集；保存是否准入、source/law/偏好身份。
2. 取得真实 dynamics jets和可部署 value jets。若 (C) 缺少一个项，不能调用一个“已标定”的 portfolio solver。
3. 在已证共同域上形成 Hamiltonian，选择已有 strict risk + 对角预算 QP 或相应一般控制求解器；返回 lower/upper gap、实际 witness、active face、实际率与价格。有限网格上界不是无限函数类全局最优，必须保留原覆盖前提。
4. actor近似求解时保留 \(\delta_{\rm solve}\) 或一阶变分门 \(\zeta\)。只有同一表下的真实优化门才可代入 THEORY 的 (18)/(19)。
5. 真正执行 joint_forward，不把 oracle 选率的值当成新生成结果；随后保存实际 successor/codec/output。
6. 候选完整实际 hard 指标、递归目标和 lower目标并列，与预固定独立 Direct及入口Stop作同价格比较。评价集不得回流调节曲率、费用或选择更新。

uniform error inputs最少包括：
value、state gradient、所需 Hessian contractions、budget gradient、dynamics/law误差、积分误差、root误差、actor求解误差和每项费用位置。没有真实覆盖输入时，相应root-regret字段必须为 null/条件式，而不是0。

## 7. 一个固定、最小且不可被误读的下一阶段设计

此处只规定下一实验要解决的缺口，没有生成新数据或开启执行：

- 起点是当前 portable 的真实可达 refinement或一个新源定义的 joint后端；先冻结 joint_transition及其参数/资源含义。当前 portable只训练 policy，不可作为“生成器已联合训练”的结果。
- 首次 qualification只针对一个固定 public当前状态集合、一个固定 rate face、实际 joint_forward及完整 rate/generator反向；方向、h、矩阵和资源先固定。不可用后验评价挑方向，也不能把固定face FD当全域导数证明。
- 性能比较必须同时保存入口Stop、同预算固定schedule、同可达模型的oracle、独立同容量 Direct；oracle只作优化/信息参照。
- 若要证明严格内点的效益，至少实际确认一条第6节机制及其真实参数余量。原独立clock仿射模型若只给顶点，不把softmax的多个非零概率当成功。
- 若目标是原hard multimodal质量，最终仍需同目标/同费用硬输出对照。lower改善、Hamiltonian局部上升、oracle更优或source-only通过，都不替代该结果。
- 独立新目标的公开合成实验可以验证机制；它不能证明 P17/P37以外的人群泛化，也不能改写现有 N7/paired的负比较。

这份设计不另造第二个QP、不改任何冻结实验、不提供未经实际source/资源准入的执行请求。


## R1 的现金项约定

THEORY 的连续 BSDE/HJB、局部 alpha、critic误差和Continue residual统一使用net运行项 ell_cont。离散step若在inverse外付h*c_cash，则inverse内必须使用gross ell_step，ell_cont=ell_step-c_cash；不得把净项放入再重复外扣。这个leading-generator关系不改变有限h后置费位置。局部共享噪声half例子的全K唯一性另外要求A>0、共同边际a>0，或明确只比较满预算face；不是含idle时无条件唯一。
