# 全模态 NDU 输出过程：仓库审计与可执行增量

日期：2026-12-18（America/New_York）。源码盘点、已有研究、本轮执行和系统完成条件分别绑定到实际证据。

## 结论与交付

用多模态 encoder 构造生成过程初始状态，再用递归 NDU 决定生成、细化、交互和停止，可以构成严格定义的训练／推理框架。Merton 的动态控制方法提供数学模板；实际生成过程的预算、动作、相关性和终值必须单独建模。金融模型的闭式投资比例不能直接成为多模态生成最优策略。

本轮增加了可执行的四步、16 状态、581 参数策略实验：状态相关风险与折扣、同一联合分布内的动作抽签与随机生成结果、完整风险伴随，以及独立物理成本计账。对应 `joint_control.py`、冻结的 `PROTOCOL.json` 和 `train.py`。理论继承关系见 `DERIVATION.md`，不把已有通用导数重新称为新理论。

科学进程加载提交 `8843138264944f2aafb4e335412966690f1a60ae` 的源码后开始，六个固定训练均完成，实际源哈希保存在 `RESULTS.json`。之后 `e36afed` 补充浮点域／路径预算保护，`3c12c63` 冻结完整树验证。保护版重评估另见 `REPLAY_VERIFICATION.json`，不改写原科学执行身份。

另一个修复独立基于 main：`fix/r19-frozen-dependencies-20261218-81f0` 恢复 r19 所需的四个原始 r18 Git blob，保留原字节，八项 source-freeze 和实际导入检查通过。未把导入通过写成原科学结果重跑。

## 1. 审计范围和版本

主线快照 `1c9bba2f4add855f5f47bde99d340bad3b7ab731`，根树 `2723bd3a1aeb6e654440d7e96e1e5e544c3a166d`。完整盘点 12,594 个 tracked blobs、239 个 Cargo manifests、52 个 Hepta crate（49 个根 crate 加 3 个 ext crate，不含 3 个 fuzz manifest）。初始远端盘点 5,792 个 branch refs；`hepta-ndu` 60 个文件，`hepta-neuron` 129 个文件。

这是全仓路径／依赖盘点，加上相关源码和研究链深入审查；不是所有文件和历史分支的逐行语义验证。主线 `.hia` 后缀数量为零，也不能由命名统计否定其他仓库／研究分支的 HIA 实现。

| 已审研究前沿 | 固定提交 | 已有贡献及边界 |
| --- | --- | --- |
| `research/ndu-output-control-20261214-3179` | `1d09b070c5e15400890483171d53275154f5d289` | 有限 Bellman／Decimal oracle、固定风险策略训练、一般敏感度和单步单调 CE；本轮接续其环境 |
| `research/ndu-omni-v12-20261214-bd64` | `92e8bb14caa4cc65308f5a4c444099ac965b77d3` | 合成四模态逐步生成、普通激活对照、HIA 选择器；相对简单 retry queue 的稳定额外优势尚未建立 |
| `research/ndu-controlled-generation-20261213` | `1623d7d57460810f42101669b00e70ed435f0f16` | 一般递归导数、联合模型／政策改善、JointAtom、自然图像特征实验；不能由 main 的接口状态否定这些实物 |

## 2. 主线实际能力

下列路径相对仓库根目录，版本固定为上述 main。表内省略前缀的路径属于 `codex-rs/hepta-neuron/src/`。

| 模块 | 实际能力 | 剩余连接 |
| --- | --- | --- |
| `shared_encoder.rs` | 一次调用 driver、验证绑定、共享 Q24 特征 | 已找到的 qualification driver 读取已有特征；不是原始四模态编码器 |
| `multimodal_stem.rs` | 固定仿射投影、拼接、缺失掩码 | 输入已是特征；未学习共享语义和私有生成状态 |
| `continuous_time.rs` | 微秒时钟、子步计划、checkpoint 身份 | 本文件不执行 ODE/SDE 数值积分 |
| `task_head_native.rs`、`memory_model.rs` | 真实冻结特征分类头、整数两层 memory 模型 | 有真实模型计算，尚非全模态生成 backbone |
| `tools/hcsn/unified_cell_r12_20261031/` | DistributionCell、GRU、SSM 的实际 PyTorch 训练 | 使用 Adam、`loss.backward()`；有限合成序列，未消除 BP |
| `plasticity/temporal_credit.rs`、`real_time_credit.rs` | eligibility／modulator 累加、真实时间衰减、冻结候选 | 一般梯度等价与 backbone 更新采用仍需实证 |
| `weight_edit.rs` | 冻结仿射头的 QR 约束更新 | 有维度和线性域限制，不等价于任意非线性模型的学习 |
| `codex-rs/hepta-ndu/src/modality_portfolio.rs` | MP1 接收外部动作价值并执行预算／输出确认 | 模块不求这些值；固定最多两次细化，也不对应本轮 H=4 |
| `codex-rs/hepta-ndu/src/feedback_generation.rs`、`generation_rollout.rs` | 外部 Bellman 值握手、已完成 rollout 转换和费用评价 | 主线尚缺真实生成状态→learned critic→实际 decoder 的完整闭环 |
| `codex-rs/hepta-ndu/src/conditional_moments.rs`、`covariance.rs` | 条件中心矩、解 `Z Σ = B` | 条件识别由上游保证；Z 不是生成器权重梯度 |

生产组合主要调用 `evaluate_candidates_with_policy`。`hepta-agentd` 与 `hepta-intelligence` 同时依赖 neuron 和 NDU；neuron 自身没有直接 NDU solver 依赖。`objective_frozen_credit` 有实际入口，但受非默认 `frozen-credit-preview` 功能门控制，返回冻结 preview，不代表默认产品正在自我训练。

适配器还应显式转换模态身份：MP1 的动作顺序为 text/audio/image/video，而 rollout mask 中 image 和 audio 位次不同。按枚举／名称转换，不能默认数组位置等价。

## 3. 从输入到受控生成

设原始输入 X、可用模态掩码 M。定义共享条件 c=E_phi(X,M)，再初始化各模态状态 z_0^m=A_phi,m(c,epsilon_m)。epsilon 提供条件分布所需随机性；单一确定初值配确定动力系统只给每个输入一种输出。共享条件和模态私有状态应共存。

控制状态至少包括条件表示、各模态 latent／生成时钟、可观察质量与不确定性、跨模态约束、belief、精确剩余预算和截止时间。状态是否足够，要按未来受控转移与终值的可预测性判断；低重构误差本身不证明控制充分性。

连续模型可用受控扩散／跳跃过程 dS=b_theta(S,a)dt+Sigma_theta(S,a)dW+reset jumps，同时 dB=-cost(S,a)dt，离散工具和解码动作另扣费。按计算时间分配时，一种模型是内部时钟 d tau_m=u_m dt，漂移乘 u_m，扩散乘 sqrt(u_m)。生成时间、操作预算和墙钟应分别测量。保留共同噪声和跨模态耦合；reset 不退还已消耗算力。

动作包括继续哪一模态、细化粒度、跨模态信息交换、付费观察、重置和 STOP。STOP 还须保证所需输出可交付。本轮 quality bits 表示质量状态，不表示某模态缺失。

全局 NDU 可定义为 dU=-f(t,S,a,U,Z)dt+Z dW、U_T=G(X,全部输出)，reset 再加入跳跃项。足够正则的 Markov 模型产生带 f 的广义 HJB；形式上写下方程不等于证明存在性或求出了全局解。

G 固定并对齐外部任务：单模态质量、共同内容、时序／口型、任务成功和交付约束。计入所有已执行 encoder、控制器、评估器、生成、失败重试、通信和解码费用。不能训练评分器给本模型更高分，再把内部得分上升当作外部生成质量改善。

## 4. Merton 类比

[Merton 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf) 的可迁移部分是状态方程、动态规划、风险、边际价值与资源影子价格。计算预算不是自动增长的金融财富，内容质量也不是默认可交易、可做空或线性相加的收益。

额外假设局部收益线性、风险二次、资源可连续拆分时，可用局部二次规划：最大化 g·u-rho*u'Cu/2-lambda*c·u，约束 u>=0 和容量／预算可行。它是低成本基线；有补全门槛、顺序依赖、reset 和共享参数时，不能替代全局控制。

按概率选择一个生成器，与同时获得加权收益不同。前者方差为 sum_m w_m*(sigma_m²+mu_m²)-(sum_m w_m*mu_m)²，一般不是 w'Σw；跨模态互补也不能由协方差矩阵完全表达。

[Duffie–Epstein 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf) 提供递归效用及适当条件下的时间一致性／HJB 基础。[Wang–Zhou 2020](https://www.columbia.edu/~xz2574/download/wz-mv.pdf) 明确讨论均值方差目标的时间不一致性。逐步重算 mean–variance 分数，不自动等于最大化最初的全局 NDU。

## 5. 本轮严格联合分布 profile

固定当前状态风险 rho>=0、折扣 0<=d<=1。STOP payoff 为 G(s)-emit_fee；细化 payoff 为 -price_a+d*V_(h-1)(s')。动作抽签 π(a|s) 和实际生成转移 P(s'|s,a) 共同进入 CE_rho(X)=-log E exp(-rho X)/rho，rho=0 用期望极限。

确定动作值必须为 Q_a=-price_a+d*CE_(rho*d),P(V_next)，动作层再做 CE_rho,π(Q)。环境层风险为 rho*d。两层直接使用同一 rho，在 d!=1 时改变目标。80 位 Decimal 反例的正确值 0.0950228283285015，错误值 0.0369491530836624；这不是舍入误差。

令 beta 为环境层倾斜概率，alpha 为动作层倾斜概率。后继值 Jacobian 为 sum_a alpha_a*d_a*beta_(a,s')，风险伴随按此传播。softmax logit 局部导数为 (π-alpha)/rho，零风险取 π*(Q-EQ)。物理访问概率仍按 πP 传播，费用、停止概率和交付概率用后者。

有限状态、有限时域、有界效用、已知转移、非负折扣及非空合法动作集下，单调性给后向 Bellman 最优值；不强制随机化时存在确定性最优动作。此结论限于注册模型。MLP 的 Adam 训练不继承全局最优保证，有限已知 law 的 oracle 也不证明真实生成器 law 已被识别。

环境包含四个相关质量位、成功／干扰 reset、两组互补奖励、全四位完成奖励、正动作价格和最终 emission。只训练 581 个策略参数，不改变转移、偏好、折扣或终值；六次固定训练完成后才生成和评价 128 个留出情境。

## 6. 实际训练结果

六次训练（两方法×三个 seed）各 1,200 次 full-batch Adam 更新，总墙钟 402.2968 秒、进程 CPU 390.6243 秒，峰值 RSS 57,152 KiB；此处没有宣称 GPU 加速。正确伴随的三个 greedy 留出均值为 0.098904、0.107363、0.106032；平均 0.104100。每个情境的效用、费用、工作量、停止分布和六组最终参数均保存在 `RESULTS.json`；条件转移由冻结源码和情境种子重建。

| 政策 | 留出递归 NDU 均值 | 平均物理工作量 |
| --- | ---: | ---: |
| 精确有限 Bellman | 0.117728 | 4.576107 |
| 本轮正确伴随，三个 greedy seed 平均 | 0.104100 | 4.858585 |
| physical-occupancy 消融，三个 greedy seed 平均 | 0.101450 | 4.963643 |
| 相同当前偏好的短视控制 | 0.073213 | 3.523016 |
| 固定轮流细化 | 0.064980 | 5.000000 |

相对短视基线平均增加 0.030887，按 128 个配对情境 bootstrap 的 95% 区间为 [0.024836,0.036696]；22/128 情境的三个 seed 平均仍较差。这个区间衡量本固定有限分布上的情境差异，不衡量 foundation model 泛化或全部训练随机性。

所有政策共用最多五单位的硬上限，但实际平均工作量不同。不能把 NDU 增加直接称作相同计算量的效率提升。正确伴随三 seed 均值略优于消融，但 seed 11 的消融反而更好；数学梯度正确性不能据此夸大成每个有限步优化运行都必胜。精确 oracle 的 gap 仍存在。

独立验证覆盖 276 个完整历史小树，价值最大误差约 2.17e-16；48 个 Decimal 数值对照最大误差 3.33e-16。初／终参数的 64 个固定差分检查通过，最大误差 7.99e-12；独立审阅还逐坐标检查全部 581 参数，最大误差 6.94e-13。后一个是训练前核验，不等于全部训练轨迹都作了 581 坐标差分。

审阅发现并修复两个具体边界：支持集数值跨度溢出必须拒绝；路径预算必须检查停止分布的支持，不能只查均值。负例中平均工作量 3.3616 小于预算 4，却有 0.4096 概率需要五步。当前保护版会拒绝该不合法输入。

## 7. 真实模型与后续训练

`1623d7d` 中 Natural36 已有完整 11 件原件、合计 5,469,231 B。十个 payload 的 manifest 大小和 SHA256、四个 NPZ 的 CRC 与 `allow_pickle=False` 完整读取均已核验；`outputs.npz` 是完整的 2,945,275 B。旧状态中“只回收五件／只有 prefix”的当前判断过时，需要保留历史失败并更新现状。

该实验使用真实图像与 CLIP／MUNI、八图和三份 noise，权重冻结，目标是图像特征重构；未输出像素图、音频、视频或全模态内容。文件交付完整不能代替模型能力验收。

1／7／25 步实验每次从相同初始 noise 出发，各自走完整生成时间到 1，步长不同。它们不是一条 25 步轨迹的三个前缀。接入在线 STOP 须固定网格、保存 latent 和真实生成时间、从前态继续，并重新测费用及终值；不能把三种完整 solver 的结果冒充逐步 continuation 标签。

完整训练分三个连接层：用真实生成器建立外部质量与完整成本基线；学习符合实际观察条件的 continuation critic／controller；把同一固定 NDU 的灵敏度经动力学和初始化器传回 Hepta Neuron／encoder。参数改变转移 law 时，必须包含 law、reset 和信息状态的导数，不能只更新动作概率。

可微连续路径可用离散 adjoint／自动微分和显式算子 Jacobian；离散动作或事件 law 则需 score-function、重参数化或有限事件枚举。解析首达／reset 算子有望减少部分求解和梯度噪声，实际收益须连同求值、导数和估计成本测量。冻结线性头的直接编辑可局部替代迭代优化，不推出非线性基础模型训练已可全面替代 BP。

## 8. HIA 的位置

[Hepta 固定版本架构审计](https://github.com/TrillionniumFoundation/Hepta/blob/e38e998b0a7c3cccc546a2867706134036081ccd/docs/HIA_ARCHITECTURE_AUDIT_20261218.md) 已有 typed assembly、直接机器码后端和有界 self-hosting 证据；完整语言 soundness、全产品原生所有权、GPU/NPU 执行仍是各自独立的目标。安装端 grammar/backend 查询存在路由超时，源码能力不能自动当作每台 host 当前可调用。

HIA 适合固定状态布局、模型／偏好身份、整数预算和输出预留、数值域与动作检查，以及已支持算子的原生执行。当前公开数值表面还不能直接承接本轮 F64 exp/log 求解器、完整张量梯度或 GPU/NPU 训练；也不能把调用固定 Rust API 的 bridge 全部计作 HIA 原生。

控制器应离线学习／优化、在线运行紧凑函数，摊销成本；不应每个小步都重新调用昂贵 agent。历史固定候选池已有 NDU 选项相同却更慢的记录。新控制必须通过信息或全局决策增益支付自身开销，语言不会自动补出未知转移、数据或全局优化解。

## 9. 原始文献与创新边界

| 正式来源 | 对实现的作用 |
| --- | --- |
| [CLEAR，ICML 2026](https://proceedings.mlr.press/v306/wan26p.html) | 全局预算与影子价格有直接先例；经济学式算力分配本身不足以构成新贡献 |
| [MPC-Flow，ICML 2026](https://proceedings.mlr.press/v306/webber26a.html) | 已有 flow 推理控制，部分算法避免整条轨迹反传；不等于免去基础模型预训练 |
| [Self-Flow，ICML 2026](https://proceedings.mlr.press/v306/chefer26a.html) | 表示与生成联合训练可作基线；论文多模态结果不等于完整公开全模态部署资产 |
| [Transfusion，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html) | 共享骨干可组合文本 next-token 和图像 diffusion，模态局部生成损失可以不同 |

可检验贡献应落在跨模态互补状态、递归风险／信息获取、Hepta 首达与 reset 结构、完整梯度及实际成本下的质量收益。不能仅从金融术语类比判定新颖性。

## 10. 尚未闭合的系统层

| 层次 | 已有实物 | 下一层完成条件 |
| --- | --- | --- |
| 有限控制 | 联合 CE、训练、树／差分和路径预算 | 大状态的误差受控 critic、真实 law 估计 |
| 复现 | r19 原依赖恢复；Natural36 原件齐全核实 | 源码、安装环境与原结果持续一致 |
| 真实生成状态 | 自然图像特征重构 | 同轨迹 prefix、成本观察、实际可交付 decoder |
| 全模态模型 | 接口、合成实验、局部真实组件 | 四类原始输入、联合 latent、四类 decoder 与跨模态验收 |
| 联合训练 | 有限 actor、前沿局部权重实验 | encoder／generator／controller 同目标学习、独立任务与消融 |
| HIA 闭环 | 机器码与有限原生控制 | 安装端 tensor／设备执行、加载身份和完整成本验证 |

有限原型不足以给整体基础模型填写完成百分比。本轮关闭的是有源码与运行记录的具体缺口；尚无“所有 blocker 已闭合”或“主动研究满二十小时”的证据。
