# 具体参数化后端审计：可实现局部 VJP 与仍缺的真实模型链

审计固定生产 ref：d6473aee54ef87f1ec191b66015b4e4e5a70b857。现有 training_execution_path_audit_v1/AUDIT_ZH.md 和 492e finite-graph credit 已先读，不重造 actor-critic 理论。此次只补两个可实现的具体 affine 算子与其尚未接通的真实模型边界。所有原件和 SHA 随 SOURCE_PINS.json 保存，0 H/训练/下载/数值入口。

## 1. 实际调用链及缺口

| 已读位置 | 已有能力 | 本次不能据此声称 |
|---|---|---|
| neuron/multimodal_f32_input.rs：MultimodalF32BindingV1::project | 逐binary32原word RNE成Q24，保留模型/张量来源pin，调用原stem | RNE的训练反向、自然模型或张量来源真实性 |
| neuron/multimodal_stem.rs：ModalityProjectorV1 / MultimodalStemProjectionV1::project | 不可变row-major仿射参数、present算子、missing零与mask | 学得projector、未知encoder VJP |
| neuron/multimodal_shared_encoder.rs：encode_multimodal_for_cells_v1 | 把整个stem向量及mask提交同一SharedEncoderOwner一次 | 语义兼容性、backend正确性或backward |
| neuron/shared_encoder.rs：SharedEncoderDriver::encode | 绑定一次前向的request/generation/input/output digest，私有batch共享 | 参数布局、tape、具体可微forward或VJP |
| neuron/cell_head.rs：CellHeadV1::evaluate | 真实affine action/value/uncertainty行，阈值abstain | 环境transition p、真实terminal assessor或授权action |
| ndu/modality_portfolio_f32.rs：refine_from_f32 | 实际encode后只更新pending选定modality槽，其他槽与provenance保留 | 对StableId、reset/phase/clock/菜单的连续导数 |
| bellman/joint_world_model.rs：predict_joint_transition | 固定(state,action,next,outcome)联合counts与来源，原M | latent参数化概率、sampling score或状态动力学Jacobian |
| ndu/riccati_graph_episode.rs + 492e credit | 已完成同账户图的值、概率与logE坐标credit | 自动完整encoder→world law→全局utility参数梯度 |

定向代码搜索用于发现路径，然后以d647固定ref读取。唯一实际读到的生产命令driver在 neuron/src/bin/hepta-cell-population/models.rs，名为IdentityEncoder，encode逐字复制输入；它明确不是 learned Encoder。搜索还返回recorded/provided feature资格port及测试fake driver。这个有限范围证据不等于“整个仓库绝无任何训练backend”。此前MiniLM forward资格也不能补作可调用backward合同。

## 2. 本次代码直接使用的参数布局

ModalityProjectorV1 参数为 W[output_width][input_width] row-major，随后单独bias向量。两者为private Arc<[i64]>，构造器验证digest/shape/range。VJP读原类型getters，不收替代权重向量。CellHeadV1同样row-major，共action_width+2行，最后两行为value/uncertainty；head digest还绑定cell/generation/encoder/threshold。

候选在NDU crate内消费这两种具体类型，依赖早已存在的 codex-hepta-neuron；没有新Cargo依赖，没有新增backward trait或可返回伪成功的callback。它沿完成图的同private counter收费，但seed仍是显式caller claim。完整类型/坐标/资源证明见PROOF_ZH.md。

## 3. 实际非线性 task head：布局可知，完整VJP尚未实现

原件 neuron/task_head_native.rs，blob de86c6716dc495f257f16b3f17fea66d13f7b232，12910B，SHA256 a75cdad0fbcb4e99141e1b35d6525f595b06a1759e56e32fe0f4df7f3986c227。

LoadedTaskHeadV1::from_artifact 校验原manifest和有限LE f32 payload。其mode=SHADOW_ONLY、authority=DENY_ALL、state_contract=zero_state_only；manifest固定temperature和阈值。不是可授权的policy action，也不是环境law。

令宽d、状态宽s、rank r、classes K。精确offset为：

gate weights [0,d)，state weights [d,d+s)，gate_bias=d+s；
down_start=d+s+1，D为r×d row-major；
up_start=down_start+rd，U为d×r；
task_start=up_start+dr，T为K×d；
task_bias=task_start+Kd，bias长度K。

总数 d+s+1+2dr+K(d+1)≤262144。原forward中state系数乘精确零，仍在pinned payload内。仿射用f64累加后cast f32；gate sigmoid以f64算后cast；down→GELU→up各有f32中间点；residual融合为f32运算；task logits f32；softmax/logit温度以f64计算。

若另行声明逐中间点锚定的连续profile，代数链可写：

g=σ(gw·x+gb)，z=Dx，h=G(z)，v=Uh，a=x+gv，l=Ta+tb。

给定logit cotangent c：
bar a=T^T c，bar T=c a^T，bar tb=c；
bar v=g bar a，bar g=bar a·v；
bar U=bar v h^T，bar h=U^T bar v；
bar z=bar h⊙G'(z)，bar D=bar z x^T；
bar gatepre=bar g g(1-g)，bar gw=bar gatepre x，bar gb=bar gatepre；
bar x=bar a+D^T bar z+gw bar gatepre。
zero-state坐标固定，所以state coefficients的该局部导数为0；这不表示一般有状态任务都为0。

但原erf_bounded不是符号erf库：|x|<3用80项有限series，3≤|x|<6用64级continued fraction，|x|≥6直接返回sign。对原算法连续扩展，必须微分所声明的有限branch运算并控制float误差；不能直接用真erf的导数冒充该实现的精确梯度。branch边界、abs/sign与舍入均需明确。此次不实现这个较大扩展，不用近似head VJP掩盖上游encoder/law缺口。

feature_layout声明了text/image/product/absolute-difference/cosine，但predict只接现成feature vector。abs处和零norm的预处理VJP不能由布局字符串自动得到；须读取并绑定实际producer。

## 4. softmax score 与真实联合law

若一个另行注册的连续categorical模型真实定义p=softmax(l/T)，则给定概率cotangent d：

bar l_j=p_j(d_j-Σ_i p_i d_i)/T；
观测class k的score为 (1{k=j}-p_j)/T。

这只是条件数学公式。当前task_probabilities是advisory class输出，没有证明它就是公开历史下联合(next state,outcome,cost,duration,information)的条件law，也没有实际采样/过滤绑定。不能把上述score直接加进canonical NDU后声称真实模型梯度已闭合。输入或支持随θ移动时，还要处理合法支持、边界质量及停时项；逐样本hard事件导数0 a.e.不消除law变化。

## 5. 后续可执行的最小接缝，而非已实现能力

本次两个affine层可用明确的数值种子完成局部VJP。下一真实接缝必须提供同一模型版本/请求的具体forward算子、参数布局、tape或充分重算信息，输出对其输入及真实参数的VJP；并明确中间舍入/abs/clamp/reset/动态state的连续profile或拒绝规则。

之后还须把state/输出接到真实terminal assessor和完整公共joint law。路径效用仍使用canonical mean-before-flow；held P按已授权合同处理，不能为目标免费优化P；费用/clock与观察时间不搬移。模型输出、local value、BSDE Z和外部调制信号均不自动取得这个语义。

因此本候选是两个已存在算子的可审连续反向数值适配，具有完整参数/输入/seed绑定和同账收费。它没有训练基础模型，没有更新controller，也没有声称本轮存在严格NDU增益。
