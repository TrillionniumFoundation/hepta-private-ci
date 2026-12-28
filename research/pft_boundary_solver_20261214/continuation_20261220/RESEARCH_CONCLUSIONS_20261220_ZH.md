# PFT 输入输出边界反求、Hepta Neuron 与 HIA：综合结论

2026-12-20（America/New_York）。本文件连接仓库审计、数学推导和实际执行证据。最新运行结果见相邻执行台账；旧模型实验、矩阵复算、模拟检查分别计数。

## 1. 原问题的结论

给定 checkpoint、架构、可编辑空间、完整输出约束、保留条件和选择准则，可以将参数场反求构造成可求解的边界约束优化问题。固定backbone的概率约束读出算法已经有真实模型及三台设备的执行证据。当前父特征V3三个开发案例通过严格概率与保护门；随后固定κ=[0,.1,1,10]四臂实际实验同样全部通过目标/保护，但32行首次转移质量验收0/4，主κ10平均NLL增量+.6276838530848439>.01。旧校准质量改善没有解决该转移缺口。物理概率floor的12项原门通过，拟安装3,584个F32字与单机V3参考一致，未做新模型安装或端到端提速比较。此前V1第三例拒绝、V2三例失败和四κ转移失败全部保留。只有一对输入输出，一般不能唯一恢复历史全部权重。

例如非零 x 的线性观察 Wx=y 允许

\[
W=\frac{yx^\top}{\|x\|^2}+A\left(I-\frac{xx^\top}{\|x\|^2}\right)
\]

中的任意 A。最小范数选择一个代表，不识别原 W。参数场表述不会自行增加观测信息；神经网络内部对称性、未观察方向和离散输出还会增加不唯一性。

prompt 是前向网络输入，不自动等于初始参数场；target 文本是输出事件，不自动等于 FBSDE 的终端伴随向量。网络深度上的激活演化和训练时间上的参数演化需分别定义。

## 2. FBSDE 的真正接合点

给定参数动力学与目标

\[
d\Theta_t=b(\Theta_t,u_t)dt+\sigma(\Theta_t,u_t)dW_t,\qquad
J=\mathbb E[\int_0^T c(\Theta_t,u_t)dt+\Phi(F_{\Theta_T}(x),y)],
\]

在所需正则性和最优性条件下，伴随终值为
\(p_T=J_\theta F_{\Theta_T}(x)^\top\nabla_1\Phi(F_{\Theta_T}(x),y)\)。
硬终端约束 C(Θ_T)=0 则含未知乘子：
\(p_T=\nabla\Phi_0(\Theta_T)+J_C(\Theta_T)^\top\lambda\)。
状态、控制、伴随和乘子须共同求解，不能将文本 y 直接赋给 p_T。

最新 PFT Paper 09 已有由二次目标导出的标量/矩阵 FBSDE、\(Y_T=Q_fU_T\)、Riccati/Bellman 和相应唯一性条件。需要连接的是实际神经网络任务、真实优化器/噪声、观测与成本，不是重复已有边界推导。一般网络仍需导数信息、前向求值和迭代；FBSDE 表达本身不保证省去 BP 等价成本。

参见 [仓库与论文审计](REPO_PROGRESS_AUDIT_20261220_ZH.md)、[JMLR 2018 控制算法](https://jmlr.org/papers/v18/17-653.html) 和 [ICML 2018 控制算法](https://proceedings.mlr.press/v80/li18b.html)。

## 3. 当前可求解的共享参数问题

固定正确目标前缀特征 H、父完整词表 logits Z、可写集合 S 和保护特征 P。所有位置共用增量 U，定义

\[
L(U)=\sum_t[\operatorname{LSE}\{Z_t+(HU)_tE_S^\top\}
-\{Z_t+(HU)_tE_S^\top\}_{y_t}],
\quad
\min_U\frac12\operatorname{tr}(U^\top Q U),
\quad PU=0,\quad L(U)\le-\log\rho.
\]

完整 softmax 包括冻结词表，目标包括 EOS。L 对固定仿射 head 是凸的；Q≻0且可行时存在唯一最小能量解。这种唯一性来自额外选择准则，不是历史权重的可辨识性。保护后的 H 满行秩且目标均可写时可构造任意0<ρ<1的严格可行点；秩亏需进一步判断。

逐 token 固定等 q=ρ^(1/T) 会额外约束不必要的 logit 方向。联合路径方案可分配位置间的概率代价。继承的 solver 已有白化、全局保护零空间、目标行空间 SVD 和联合凸求解；不能把其现有924变量重新算作本轮新增降维。

greedy 成功不等于高采样概率。本轮实际 margin=1 方案全部目标具备正间隔，但33-token总路径概率约4.69e-20。反过来，同一模型/前缀语义下，总路径概率≥ρ>.5意味着每项条件概率≥ρ，因此目标必为对应前缀的唯一argmax。实际独立greedy仍用于核对运行语义。

### 原始坐标下界与冲突条件

本轮新增诊断不依赖近似数值零空间。Q=CCᵀ，α=−logρ，对任意μ≥0、有限Ξ，记R=QU+μ∇L+PᵀΞ，有

\[
E(U)+\mu(L(U)-\alpha)+\langle\Xi,PU\rangle
-\tfrac12\|C^{-1}R\|_F^2\le E^*.
\]

该结论来自强凸切线下界和弱对偶。不能删去等式乘子项；容差问题\(\|PU\|_\infty\le\varepsilon\)还要减去\(\varepsilon\|\Xi\|_1\)。普通F64诊断不等于严格区间包围。新增5项独立检查已重新执行，完整结果保全。

若一组记录有完全相同的H/Z却要求不同标签，其NLL至少为NH(q)。两个互斥标签各一次，概率乘积最多1/4，无法同时要求.95。仅严格相同条件适用，不能把近似特征强行合组。

详见 [原始坐标证明](path_probability_floor/ORIGINAL_SPACE_DUAL_REVIEW_ZH.md)、[完整新检查](path_probability_floor/independent_reexecution_rog_v2/independent_review_results.json)。

## 4. 去中心化参数场怎样合并为同一个问题

对参数列owner j，Q为块对角，定义

\[
\Gamma=Q^{-1}-Q^{-1}P^\top(PQ^{-1}P^\top)^\dagger P Q^{-1},
\quad G=H\Gamma H^\top.
\]

对各列属于range(G)的目标logit增量W，

\[
U_{\min}(W)=\Gamma H^\top G^\dagger W,\qquad
E_{\min}(W)=\tfrac12\operatorname{tr}(W^\top G^\dagger W).
\]

完整路径约束可在目标空间联合求解，再把同一个解回拉到各owner。保护投影必须全局进行；各P_jU_j可非零而彼此抵消。各节点先独立优化再平均，或各自强制P_jU_j=0，通常改变问题。

本轮双owner实例为Q=I、各64列、三阶段六项真实进程，并已独立复算。它验证固定特征矩阵问题，没有让两端各自运行LLM、采集新轨迹或更新backbone。样本行分片、参数列分片、异构Cell模型须分别定义；简单加和要求共同checkpoint、行顺序、参数坐标和函数分解。

质量保持度量Q=I+κRᵀR/m通常含跨owner项。本轮推导了块基础度量加低秩项的Woodbury扩展，保留
\(\frac12\|\sum_jS_jU_j\|_F^2\)，不能换成局部平方范数和。该扩展仍需实际协议与运行。

大参数维数、小目标/保护行数、同几何多次使用时，Gram形式可能省中央存储与传输；d=128的小例子常被通信和控制器开销主导。强基线须共享特征、冻结词表压缩和缓存。需要同时报告特征提取、设计、传输、求解、回拉、安装、评估和失败成本。

[完整分块推导与成本](path_probability_floor/BLOCK_METRIC_PATH_PROBABILITY_GRAM_ZH.md)列明了上述条件。正式比较方向包括[Factored Gossip DiLoCo](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html)的分布式训练及[CrispEdit](https://proceedings.mlr.press/v306/ikram26a.html)的能力保持编辑；模型、任务、质量条件和预算一致后才可比较效率。

## 5. HIA的具体用途

HIA可以承载数值内核、分片、类型/内存约束、运行生命周期、写回与恢复。语言不会自动解决可辨识性、数值误差、质量泛化或训练加速。

此路径需要稳定分解和log-sum-exp、矩阵回拉、强凸内层求解、完整F32字读回、完整状态恢复及跨owner版本一致性。实现后须在相同问题和门槛下测端到端成本。

审计固定main的Neuron限制为width≤256、outputs≤16、rows≤512；case03的28个writable输出超出单问题容量。runtime ridge的p≤64、q≤8、rows≤2048，以及cohort编辑数上限，是不同接口的限制，不能互相借用通过结论。全局联合解形成后可分块回拉；拆成独立softmax优化则改变原目标。

HeptaTorch已有部分F64 tensor/reverse-AD路径，不能说全部能力不存在；完整训练、加速器和分布式验收仍开放。本轮未新增HIA模型实验，因此没有新的HIA速度结论。

## 6. 达到原目标的验收

| 层次 | 完成标准 |
|---|---|
| 数学对象 | 明确动力学、目标、观测、可编辑空间与可达性；信息不足用新增条件处理 |
| 数值求解 | 同一问题的原坐标概率/保护、驻点和下界检查，保留全部拒绝 |
| 实际模型 | 固定checkpoint、新前向、F32写回、完整目标与保护、完整状态恢复 |
| 学习质量 | 新登记且未参与拟合/选择的数据、同任务强基线与不确定性 |
| 分布式 | 真实多节点、完整请求/结果、共同版本及协议、失效成本 |
| 效率/规模 | 端到端成本、节点/数据/模型规模变化、相同质量条件 |
| HIA集成 | 完整native路径与同问题对照，不以文件数量代替运行证据 |

已有负结果继续保留：20个margin arms虽全部目标greedy成功，旧64行观察NLL全部变差；旧exact-q严格.95只3/4通过；部分F32保护超限。协方差方案显示质量保持方向的潜力，但已暴露面板和未登记质量门不能证明泛化。

预先给定完整logit相对误差界时，本轮证明
\[
\widetilde\ell_t\le\log[1+e^{\eta_t}(e^{\ell_t}-1)].
\]
已连接能量/幅值界、F32安装误差与总路径预算；实际backbone/BLAS误差界尚未建立，不能以事后buffer替代提前保证，当前.95协议未变。

实际完成情况以[执行台账](EXECUTION_LEDGER_20261220_ZH.md)为准。进程wall、并行计算、历史累计与研究主动时间分别记载，没有将它们相加写成连续20小时主动研究。

新增的[分布式固定特征与多轨迹证明](path_probability_floor/DISTRIBUTED_FIXED_FEATURE_CONVERGENCE_ZH.md)分别处理模型列分片和用户轨迹行分片，给出共同版本要求、全词表Hessian界、聚合/陈旧误差条件及每条轨迹的向量对偶。该证明没有把当前物理分片实验扩写成真实多用户训练。

真实模型V1的case01/02虽通过目标与保护门，旧64行观察NLL分别增加0.390126、0.789270；case03则因驻点门拒绝未加载模型。随后独立版本V2在原cached-Z case03上通过原门；新的ROG真实模型V2三组均数值接受，但实际路径概率和保护门均失败（0/3），且观察到旧缓存与新parent特征差异。相同权重和依赖标签未消除运行语义差异，三组完整状态均恢复。原强基线批次在19条记录后失联，新预注册恢复批次27/27进程全部完成并满足共同质量门；138原件、621项独立检查通过。相同SVD条件化强基线的求解中位时间比为3.293423、3.143161、2.288313。此为固定读出层等式边界子问题的描述性计时，不能当作概率floor、全网络或端到端训练加速。

完整证据入口：

- [仓库进度与旧正负实验](REPO_PROGRESS_AUDIT_20261220_ZH.md)。
- [两台真实owner和独立数值复算](physical_target_gram/actual_two_hosts_v3/independent_readback_v1/README_ZH.md)。
- [真实模型执行入口](path_probability_actual/README_ZH.md)。
- [case03原门槛拒绝记录](path_probability_case03_array/rog/RESULT_REVIEW_ZH.md)。
- [一般块度量、原空间下界和浮点预算](path_probability_floor/BLOCK_METRIC_PATH_PROBABILITY_GRAM_ZH.md)。

- [真实模型V1完整结果与56项离线核对](path_probability_actual/actual_runs_v1/README_ZH.md)。
- [V2驻点修复的单次固定矩阵开发结果](path_probability_floor/v2/cached_case03/actual_v1/RESULT_REVIEW_ZH.md)。
- [HIA与Runtime固定版本容量审计](RUNTIME_HIA_AUDIT_RECOMPILED_ZH.md)。

## 控制边界桥接的明确解

新增的[控制边界桥接](path_probability_floor/CONTROL_BOUNDARY_BRIDGE_ZH.md)给出任意控制时长𝒯>0的静态终点与动态最小能量等价、线性终端乘子的显式解、完整轨迹概率约束下的终端伴随条件，并明确非线性约束资格及σ=0适用范围。[独立数学审查](path_probability_floor/CONTROL_BOUNDARY_BRIDGE_INDEPENDENT_REVIEW.json)核对了8组结论；这是推导结果，没有新增模型实验。

## 共享目标兼容性与非线性延拓

实际读回确认case01/02/03的prompt逐元素相同，三个含EOS目标互斥。同一条件分布的三项概率总和≤1，三项各.95不能直接累计到一个未条件化模型。各例独立编辑并恢复仍然有效，但不证明共同训练兼容；多Cell协议需要明确条件、任务语义与联合可达性。见[目标兼容性与6成员读回](path_probability_floor/SAME_PROMPT_COMPATIBILITY_ZH.md)。

[非线性延拓](path_probability_floor/NONLINEAR_BOUNDARY_CONTINUATION_ZH.md)给出满行秩、Lipschitz和小初始残差条件下的局部求根，分别约束相对线性残差与步长，并量化过期Jacobian误差。固定四参数问题的精确、近似线性、扰动导数变体分别2、9、6步达到预设残差门；反例证明最小步长不保证全局最小终点能量。没有LLM调用或HIA实验，保留局部范围和导数成本说明。

## 激活初值下的参数控制场

把用户的initial input明确放在状态初值 h(0)=Enc(x)，以深度s为控制轴，h'=f(h,Θ)、Dec(h(T))=y。给定先验场与度量后，由Hamiltonian产生伴随方程和未知终端乘子。对于h'=θh、xy>0，令A=∫q⁻¹、b=log(y/x)−∫θ⁰，则精确最小能量场为θ*=θ⁰+b/(Aq)，能量b²/(2A)，伴随满足ph=−b/A。全部存在条件、零值/符号不可达情形和乘子限定见[激活初值数学核对](path_probability_floor/ACTIVATION_INITIAL_VALUE_CONTROL_REVIEW_ZH.md)。端点本身只固定积分；先验与度量才选出唯一代表。

多轨迹共用h_i'=Θφ(h_i)，Frobenius二次先验时，正常最优性条件给出Θ=Θ⁰−Σ_i p_iφ(h_i)ᵀ。各Cell可以计算可加的状态—伴随贡献，但h_i、p_i和终端乘子仍通过同一个Θ耦合；这不是各自求完权重再平均，也不自动省去导数与前向成本。

[ROG真实V2三组失败及语义检查](path_probability_actual_v2/actual_runs_v1/README_ZH.md)把数值可行、实际前向和状态恢复分别核对。V3以新运行环境的父特征作为设计输入，三个登记执行已完成，详见下节。

## 特征不确定性与保护的可行边界

新增[鲁棒边界推导](path_probability_floor/feature_uncertainty/FEATURE_UNCERTAINTY_BOUNDARY_ZH.md)给出事前椭球特征误差与统一相对logit误差界下的凸路径NLL上界、完整冻结词表的保守压缩，以及精确保护条件 |pᵀU_k|+ε_p‖Σ_p^(1/2)U_k‖≤τ_k。若一个正定误差球上要求τ_k=0，则该列只能U_k=0；这说明可达性必须先核对。现有实际模型误差还没有这样的统一有效界，不能把观察到的最大差当作保证。

源协议先推9abf45d…，随后只执行一次固定合成检查。预设二分类例中名义解最坏概率0.9340106873，解析鲁棒解的数学概率为.95，浮点计算0.9499999999999998；仅合成公式核对采用1e-14容差，不改变真实模型严格概率门。最小保护漂移0.0327159887使τ=.04可行、τ=.02不可行。另核对小词表上界、11个固定凸性比较点和保护支持函数，均通过；0模型/owner/HIA调用。

## 已闭合的强基线比较

[完整27次比较](matched_readout_training_recovery_v2/actual_v1/README_ZH.md)保存所有worker、完整STUDY和独立复核。主要比较两端都付保护零空间及目标SVD成本；三例直接SVD条件时间中位数0.739784/0.774490/1.202401毫秒，共享SVD的L-BFGS为2.436421/2.434347/2.751470毫秒。九次shared基线均达到1e-12梯度阈值；native对照九次未达该内部阈值但全部达到原外部质量门，该差异未删除。

后端导入/warmup另记，并进入数组和新进程总成本。shared基线新进程中位时间约1.868/1.826/2.169秒，直接SVD约.164/.164/.215秒；这些差异主要包含新进程Torch初始化，不能转授给常驻训练。每方法每案例仅3次重复，不报告稳健总体加速结论。全部full_pipeline_speedup仍null。

V3 fresh设计源码e398b3b…的ROG46文件preflight、19项完整模拟检查和11项集成检查全部通过；三组真实模型验证均已完成并通过原联合门，完整记录另节列出。

## 源码进度增量

后段重新读取六个相关仓库main，并复核Hepta、Runtime、HeptaTorch的新增变化。[增量审计](RELATED_REPOSITORY_INCREMENTAL_AUDIT_ZH.md)保留确切源码版本和覆盖范围：HIA增加调用/借用及跨host观测流程，Runtime修复显式源码配对，HeptaTorch新增有限IEEE矩阵通过；当前完整17门仍HOLD，不能将这些进展写成完整训练部署。PFT研究分支成果未冒充main产品。

[冻结词表压缩独立推导](path_probability_floor/feature_uncertainty/FROZEN_VOCABULARY_COMPRESSION_REVIEW_ZH.md)明确相对logit算术误差界，并给出0≤压缩NLL−支持上界NLL≤2ε‖Σ^(1/2)U_y‖及更紧的已知量上界。范数零点不光滑，现有Newton–CG不能直接替换损失即宣称实现鲁棒算法。


## 当前父特征V3真实执行与功能缺口

[三次V3完整结果](path_probability_actual_v3_fresh_features/actual_runs_v1/README_ZH.md)在先前固定源码e398b3b…后顺序执行，各一次。严格路径概率分别.9500005878882184、.9500006131984158、.9500000275039752；16行保护最大logit漂移分别6.67572021484375e-6、8.106231689453125e-6、8.58306884765625e-6，greedy/EOS和完整状态恢复全部通过。父模型先封存再采集H/P，独立前向特征逐元素一致；新增设计调用10/18/34均计入成本。

旧64行观察NLL仍分别增加.39007486106768563、.7893146475963325、1.030235383547219。目标可达与有限保护条件已在这些开发案例得到实际验证，功能质量改善仍未实现。主审阅72项元数据/标量检查全部通过；33个小原件已发布，三份大candidate原件上传尚在核验。该审阅没有冒称离线数组重建。

新增[精确功能KL与联合行空间](path_probability_floor/functional_kl/FUNCTIONAL_KL_BOUNDARY_ZH.md)将父完整分布KL直接加入选择准则，严格区分校准KL、标签NLL和NDU。仅目标H的低维空间会删去保持校准功能所需的方向，需联合H/R。当前内核的首轮固定合成检查已经完成：完整词表KL/梯度/HVP、有限差分、一般非对角Q联合空间与解析KKT均通过；没有新的质量提升模型结果。


## 随机边界的可达性和函数空间

[随机端点推导](path_probability_floor/STOCHASTIC_ENDPOINT_REACHABILITY_ZH.md)与[独立复核](path_probability_floor/STOCHASTIC_ENDPOINT_REVIEW_ZH.md)在明确的加性确定噪声模型 dX=u dt+σ(t)dW 下给出完整条件：有限能量精确端点可达 iff ∫σ²/(T−t)<∞；唯一最小能量为(x−y)²/(2T)+½∫σ²/(T−t)，桥控制u=(y−X)/(T−t)。有限L²终端伴随另需且仅需∫σ²/(T−t)²<∞。因此有限能量控制和标准终端FBSDE的适定性不能合并成一个条件。

有限软端点Riccati/FBSDE已显式求解，独立审阅补齐完整配方、唯一性、一般σ的终端MSE及软控制到硬控制的精确L²收敛式。常非零噪声下，软端点MSE可趋零而总成本发散。该推导约束参数随机场建模所需的边界假设，不否定已验证的离散路径概率head问题，也没有把标量桥控制结果推广为完整Transformer原权重识别。没有新增模型实验。


功能KL内核先冻结f005657b…后仅执行一次。压缩与完整词表KL差4.476e-16、梯度差3.816e-17、HVP差6.939e-18；梯度/HVP有限差分误差1.527e-11/5.070e-12，一般非对角Q解析投影差2.221e-16。全部预定门通过，0模型/owner/HIA；详见[合成结果](path_probability_floor/functional_kl/README_ZH.md)。完整solver的实现与首轮验证见下节；后续四κ实际实验已完成，转移质量验收失败，见本文件最新结果节。


## 完整函数 KL 求解与固定转移面板

完整 E+κKL、整段概率下限、保护约束求解器已实现并先冻结 c1a2aee…，首轮10组合成验证全部通过，包含一般Q、完整Hessian/Jacobi、解析乘子与失败路径。κ=0/.1/1/10的解析玩具校准KL从.830365689降至.093574480，能量从4.334861008升至6.468360055；所有原严格概率、原坐标stationarity和gap门均通过。该合成批次只做固定特征运算；后续实际四κ结果见下文。见[完整solver结果](path_probability_floor/functional_kl_solver_v1/README_ZH.md)。

实际对照的数据协议已在aad17b0…先冻结，唯一tokenization在0.180756秒内完成。32行TinyShakespeare固定面板与旧输入无完全相同上下文，原始NPZ及终态已在aa51380…发布。旧64行在此新实验中明确改为开发KL校准集，四κ全部数值候选先冻结后才读新面板，主比较κ10及NLL增量≤.01预先固定。该面板不声明预训练未见或IID泛化。

物理概率求解的实际输入准备及manifest已发布aad17b0…，单次prepare0.835174秒、35项读回复核通过。后续三阶段物理执行现已全部完成，见[完整物理结果](physical_path_floor_v1/physical_execution_v1/RESULTS_REVIEW_ZH.md)。


## 新增闭合结果与当前执行状态

[精确校准与转移界](path_probability_floor/functional_kl/EXACT_CALIBRATION_AND_TRANSFER_ZH.md)及独立审阅已发布9141958：在完整有限softmax与非空真子集可写词表下，校准KL=0 iff RU=0；给出硬校准可达条件、κ→∞的唯一解极限与能量/KL单调性，以及校准标签偏差和新特征残余的NLL界。父分布等于真实标签分布是偏差项消失的充分条件，并非必要条件；独立审阅提出的这一措辞错误已经修正。

[联合目标/校准分片归约](path_probability_floor/functional_kl/DISTRIBUTED_JOINT_REDUCTION_ZH.md)及审阅已发布fd732df。块正定Q、共享行/模型身份、非负κ/路径乘子及非空可行集下，保护投影后的联合Gram给出精确最小能量提升，原坐标残差平方可逐owner相加。97行联合Gram比33行目标Gram增加约8.64倍元素；尚无本扩展的物理执行或加速结论。

实际功能质量实验源已先冻结d7fb3b6：固定case03、κ=[0,.1,1,10]、主臂κ10、原严格概率/保护门，以及新32行平均NLL增量≤.01。所有数值候选和失败先封存，随后才读取新面板成员；原64行明确作为已暴露校准集，不再冒充未见测试。首轮20组纯mock全部通过，373份原件完整封装并逐文件复核，结果发布701fcdd。模拟没有Torch导入、真实模型或solver调用。之后33个部署文件及27源/5输入/6模型preflight均通过，记录已推e529f7b、ca77d84、e5ac42b。唯一四κ实际作业1a296eeb09c-d253-2503现已结束；root读回完整RESULTS确认complete=true、scientific_success=false，所有实际目标/保护门通过而四κ新32行平均NLL恶化均超过+.01，主κ10增量+.6276838530848439。全4臂与最终状态恢复、源/输入/模型完整性通过；168项逐臂标量/元数据独立复核全部通过；完整原始数组与大文件仍在归档。科学1200秒/soft1185秒保持，外层操作超时在启动前经审阅改为1230秒以预留清理窗口。

物理概率floor三阶段已全部完成：ai395/pocket4六个owner科学作业均成功，ROG三次科学协调均成功。唯一错误解释器启动在import时失败、科学求解0次，原件dd6deb3保留；afba0ab预注册的一次venv纠正成功，之后阶段3完成，owner均未重跑。全部12项原坐标门通过，F64路径概率0.9500000353944954、能量0.6415529874704751、max|PU|=6.60392911332224e-14、驻点残差5.871098550266401e-11、F64 gap1.0300009889441242e-7。与当前父特征V3参考更新差3.5136849642282187e-12，拟安装3,584个F32字完全相同；本物理协议实际模型安装和前向均为0。完整118原件/878424B及独立审阅见[物理结果](physical_path_floor_v1/physical_execution_v1/RESULTS_REVIEW_ZH.md)。

owner wall总和0.041464秒、协调器wall总和23.012428秒，其中solver1.180239秒已经计入协调器；同ROG时钟观测编排窗口2021.438174秒包含失败、传输、审阅和发布等待，并非速度基准。逻辑F64传输含初始特征与回传更新为162480B，实际线上字节未测。12,340,029B协调器输入仍仅在ROG持有冻结SHA，因此当前归档不声明完整离线包或端到端训练提速。

[核心仓库再核对](RELATED_REPOSITORY_POST_MOCK_RECHECK_ZH.md)显示private-ci main推进至7e6060e…（9提交、4个测试fixture净变化），HeptaTorch至3df1af4…（1提交、18文件，包括factory None dtype和复数构造binding）。其他四个main未变。完整17门仍开放；该新有限factory报告不是本研究的HIA全训练运行结果。


## 矩阵随机边界与硬端点适定性

[矩阵随机边界完整推导](path_probability_floor/MATRIX_STOCHASTIC_BOUNDARY_ZH.md)将标量结果推广到确定系数线性系统 dZ=D(t)u dt+G(t)dB，Q(t)正定、W(t)=∫_t^T DQ⁻¹Dᵀ ds在t<T正定。有限加权能量精确端点可达当且仅当 I₁=∫tr(W⁻¹GGᵀ)<∞，最优反馈u*=Q⁻¹DᵀW⁻¹(y−Z)，最小值为½(y−z₀)ᵀW₀⁻¹(y−z₀)+½I₁。标准L²终端伴随另需且仅需 I₂=∫‖W⁻¹G‖²_F<∞；两条件不可互换。

证明补齐非交换矩阵顺序、奇异终端加权余项、实际连续终态、软边界Riccati/FBSDE与软到硬强收敛，以及有线性状态漂移和部分终端输出的变换。21项主张逐项独立审阅，其中“端点识别历史控制”判为一般不成立，“自动推广随机系数/全网络/物理训练/HIA”明确没有证明。仅引用核验的正式SIAM、ESAIM和IEEE出版记录；0新solver、模型或随机模拟。


## 四 κ 实际功能质量的固定检验

预先固定的四臂完整执行，原严格目标与保护门均通过，但转移质量0/4通过：

| κ | 旧64行校准ΔNLL | 新32行首次转移ΔNLL | 首次转移KL |
|---:|---:|---:|---:|
| 0 | 1.030235384 | 0.766005772 | 0.622426100 |
| 0.1 | 0.329355364 | 0.695553964 | 0.557700849 |
| 1 | 0.066738898 | 0.628330573 | 0.490502294 |
| 10 | 0.004081717 | 0.627683853 | 0.494347599 |

主κ10固定验收失败，原+.01门不变，未挑选另一κ代替主比较。每臂greedy/EOS、保护、原特征、实际编码和完整父状态恢复均通过。root读回完整JSON和权威终态，168项独立标量/身份核对通过；不将它冒充原数组复算。science wall37.181234秒、CPU48.945028秒，370次backbone和370次head调用全部计入；5388次内层目标/梯度及7597次HVP说明没有网络BP不等于无数值迭代。详细结果、成本、阶段计数和图见[四κ审阅](functional_kl_actual_v1/actual_runs_v1/ROOT_SCALAR_REVIEW_ZH.md)。

首次检验后32行已是暴露开发数据，后续只读几何诊断会明确该身份。完整parent与较大旧candidate受工具16MiB请求体限制，需要字节分片归档、全文件SHA和重建脚本；不能把分片误记为原单一Git NPZ blob。当前归档完整性按各manifest逐项更新，原科学作业没有重跑。


## 分布式完整 KL 的固定等价性验证

源码6855806先发布后执行，一次固定合成运行接受；三owner为同进程函数，12次主链加6次几何调用，两个优化器调用全部有终态。联合H/R的秩亏输入、全局保护方向及18项预定输入拒绝检查全部通过。分片与集中原目标差4.973799150320701e-14，更新Q距离1.3889291629059502e-14，原路径概率.8000002008519446≥.8、保护残差3.1086244689504383e-15、原驻点范数3.5365489736384815e-13。完整89原件516142B与447项根读回复核见[结果审阅](path_probability_floor/functional_kl_distributed_v1/synthetic_run_v1_review/RESULTS_REVIEW_ZH.md)。

外层wall1.339703357秒；分片和集中求解阶段分别.389452578与.164405456秒。这是固定输入的一致性验证，物理owner为0，没有端到端训练加速或质量提升结论。实际四κ的33份小证据3369671B已经7a91112完整发布，含全部四份inner_trace；27MB共同parent仍单独按字节分片归档，未提前宣称完整离线包。当前安装HIA入口的v8整数/布尔后端与仓库浮点/AD路径的差异，见[安装契约审阅](HIA_INSTALLED_PROFILE_AFTER_ACTUAL_ZH.md)。


## 从有限校准到有假设的风险预算

[协方差质量约束推导](path_probability_floor/functional_kl/COVARIANCE_QUALITY_GUARD_ZH.md)补齐低校准KL不能自动保证总体质量的缺口。固定特征h、实际权重差U、C=E[hhᵀ]时，任意标签分布均有 |E ΔNLL|≤√(2 tr(UᵀCU))，且 forward KL≤‖Uᵀh‖²/4。给定可靠的C上界Q，tr(UᵀQU)≤ε²/2是一个充分质量预算；这是有条件的风险控制，未证明当前实际面板满足所需人口覆盖。

文中给出零校准KL而新点NLL至少增加log10的精确反例、明确IID/固定backbone/已知全分布范数上界下的统一协方差界，以及边界要求与风险预算冲突的必要条件。参数列分片可用J·blockdiag(Ĉ_jj)+ηI保守上界，但交叉项相消使其相对损失没有统一J倍界。若保留原能量Q0，不能把风险矩阵投影当作原能量最优归约；这个双二次型问题需单独处理。15项独立解析检查完成，根只澄清了这一适用范围，公式未改；0新数值、模型或优化运行。


## 旧 V2/V3 原始数组归档与复算闭合

8份指定旧NPZ、79,936,225B全部保全，6个单一原blob和两个各35片的case03字节归档均已完整核对。两件大原件保留分片表示，没有伪称单blob创建成功。先发布的d2a4e9d程序在六个candidate全SHA匹配后唯一执行，150/150一致性检查通过；V2原概率/保护仍0/3通过，V3仍3/3通过。复算wall1.476916619秒、模型/solver调用0，只重算已经保存的真实logits/F32安装/能量与保护。旧64行观察logits未在这些NPZ中保存，不冒称补出观察质量分布。[复算结果与可移植入口](npz_transfer/root_offline_review/RESULTS_REVIEW_ZH.md)、[完整原件索引](npz_transfer/FINAL_INDEX.json)保留全部CLI/传输失败及未测量成本。
