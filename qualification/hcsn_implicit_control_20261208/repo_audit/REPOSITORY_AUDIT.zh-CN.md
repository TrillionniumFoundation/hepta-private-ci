# Hepta Continuous Spiking Network：源码与研究证据审计

审计日期：2026-12-08（America/New_York）。本报告由本轮读取 Git 对象与源码形成；继承研究的指标均明确标成既有记录，没有把这些研究的运行时间、测试次数和成果计成本轮执行。

## 1. 审计覆盖与版本

本轮完整枚举了 main 的 Git 树：**11,575 个条目，122,456,598 字节，6,567 个 Rust 文件，551 个 Markdown 文件，398 个 Python 文件，235 个 Cargo manifests（其中 233 个有 package，67 个包名包含 hepta）**。清单 `main_inventory.json` 保留每个路径、blob、字节数；`crates.json` 保留全部 Cargo package 信息。全树关键词扫描使用 `git grep`，关键实现按下列模块进行了直接源码审查；没有声称逐行审完每个第三方或无关 UI 文件。

| 版本 | 状态 | 本轮核实内容 |
|---|---|---|
| `494689d10dde0883f9140b9ed6c42f1c97833fac` | 当前 GitHub main | 全树清单、神经元/工件/Agentd/控制面核心源码 |
| `e94e29626db3bf8acedb68d4da7fcfeb9053bb7b` | GitHub `research/hcsn-boundary-mechanism-audit-20261208` 远端头，08:19:15Z | GitHub branch endpoint 直接核实；比 main 含后续研究审计 |
| `e3ea73a40eaf466439a51c65824cc9fa1346e728` | 同研究名的现有本地工作树提交 | 比 main 增加230文件、56,271行；本轮 GitHub commit 查询404，不能表述为已在远端发布 |
| `9784baee16f1740d5fb5a3434d2a9c1c74aa64af` | 现有本地 `research/wsp-mechanism-edit-20261208-3a475058` | 新增 native affine editor；远端 branch search 无结果、commit查询404 |

本地最新研究工作树另有未提交的 `dual_value_network/`、`excitability/`、`varpro_tape_reuse/`。这些是真实可见代码进展，但不是 main、不是本轮新实现，也不在已核实的远端头中。本轮仅读取，未修改任何原有仓库。

历史 `remote_heads.tsv` 含7,452行；这只是此前分支快照，不能当成本轮最新全分支完成审计。当前报告覆盖整个 main 文件清单与关键研究分支的实质内容，未穷尽七千余远端分支。

主线链接：[固定 main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac)。

## 2. 主线实际已经实现了什么

### 2.1 Native PenDigits phase neuron 是一个有效原型，但结构比目标小

`codex-rs/hepta-neuron/src/hcsn_pen_phase.rs`：

- L10–18 固定8时间点、24个单元、10类、1025×2价格表。
- L113–120 读入双通道表，验证端点与单调性；外层还检查完整模型字节身份。
- L158–178 把输入投影后得到的连续位置映射到价格表，再令 `signal=g_loss*loss−g_equity*equity`、`drive=.15+1.7*sigmoid(signal)`。
- L179–191 是固定泄漏率、固定 `dt=.2`、固定阈值 `.5` 的确定性 integrate-and-fire；达到阈值时解析计算命中时间并在余下步长内重置。范围限制确保每步最多一个事件。
- L192–201 的读出为 `filtered+2*voltage+.2*bump`，输出平均与末步特征后接线性分类器。

每个单元在同一时间点只依赖自己的 state 和原始输入；这里没有跨单元 recurrent matrix，也没有每层在线求内生 `V_b`。两个金融通道先压成一个 drive，不能描述成两个独立的神经状态过程。

其双通道表确有完整 He–Xiong 有限期限解析器的离线来源。后续研究 `SOURCE_MODEL_MAPPING.md` L165–180、`runtime/TABLE_SOURCE_LINEAGE.json` 已将生产源追溯到 `bba0205d677fb42bbecf570df7d08dc55883b30b` 并记录2050个 float32 的逐字节重生。不能把运行时只有查表误写成“金融来源不存在”；应准确表述为**解析值被编译成固定特征表，在线状态动力学另行定义**。

可直接推导其重置连续性：令电压 `v'=d−v`，事件滤波 `z'=-z`，阈值 `θ=.5`，reset `v⁺=0,z⁺=z⁻+1`。组合 `y=z+v/θ` 满足 `y'=-y+d/θ` 且 reset 前后相同。因此无 bump 时这一读出等价普通线性滤波；真正任务非线性来自价格映射、sigmoid和 bump。该恒等式不是新发现，现有研究也已记录；建议所有后续实验保留 `bump=0` 消融。

源码：[hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)。

### 2.2 连续时钟已有，但不等于连续动力学求解器

`continuous_time.rs` L1–7 明确声明是 interval planner，不是 numerical kernel。它定义 ValueKernel、PopulationGrid、PopulationAge，负责微秒时钟、ZOH输入、forecast horizon、事件预算和 checkpoint关联。L384以后在调用者已经验证后生成新 clock metadata。它本身不传播 active density、refractory-age density，也不验证相关张量。这是可以复用的时间接口，实际数值后端仍需明确接入。

### 2.3 已有多模态工程接口，不能等同通用 raw encoder

`multimodal_stem.rs` L1–7、L124–175：每模态一个有界 Q24 affine projector；输入本来就是 `features_q24`。缺失模态填零并附 mask。`shared_encoder.rs` L145以后提供后端驱动接口，`encode_for_cells` 每请求执行一次后端并共享 immutable feature buffer。接口实质存在，也有有界执行与身份绑定；这里并未直接包含图像、音频、视频、文本联合表征学习的完整模型。

`runtime.rs` L411–426 调用模型取得 drive/prediction，再提交 Q24 sparse tick；普通 sparse owner 与 PenDigits float phase 原型是不同路径。`population_v2.rs` 是另行版本化的纯稀疏机制，不能把其存在当成连续 free-boundary PDE 已激活。

### 2.4 候选、回滚和NDU已有可复用组件

主线 `hepta-agentd/src/hcsn_pen_model.rs` L164–220 通过工件owner读取已登记模型，L243–258在每次预测前重新检查当前来源和registry依赖。`shared_terminal_runtime_protocol.rs` 含独立 LoadPenPhase/PredictPenPhase 请求，是实际原生消费者。

`hepta-control-plane/src/planner_weight.rs` 是已有WSP两候选NDU比较；`wsp_context/evidence/fixed/measure/pricing` 已覆盖上下文、质量区间、成本和数值转换。它不自动选择、激活或证明全局权重空间最优。新解析编译器应输出可接入这些组件的工件，而不是另造一套控制面。

main 的 `qualification/wsp_*` 还已有 first-hit-memory、reset-resolvent、boundary-transport、belief、coupled DAG 等 Rust 研究原型。例如 `wsp_reset_resolvent_20261201/physical.rs` 构造一个指定SmallHCSN的扩散/三相refractory模型，并数值求解带reset的边界残差；`reset_delta.rs` 使用M-matrix性质对组件value变化作有界验证。这些是实质数学与Rust资产，尚不是完整He–Xiong多模态训练内核。

### 2.5 原生runtime与外部云计算服务需区分

对整个固定main的Markdown、Python、Rust、JSON、TOML、YAML再做关键词检索，未发现Colab/Kaggle实现或provider引用。`codex-rs/hepta-runtime/src/lib.rs`中的`HeptaRuntime`是已有本地owner、状态与topology运行时；`hepta-native-gateway`把相关功能暴露为原生请求。这个Rust类型不能与会话所说提供Colab/Kaggle的外部`heptaruntime`服务混同。云provider是否可调用、运行状态、输出落地及使用成本，必须由该服务的实际工具回执单独核实，不能从这个仓库的runtime类型存在推导出来。

## 3. 具体、可行动的原生集成缺口

**无BP编辑不能直接冒充现有BP handoff。**

`codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs`：

- L103拒绝 `expected.optimizer_steps == 0`。
- L124只接受 `TaskLossBackpropagation`。
- L127–134要求完成的gradient参数数目等于全参数、gradient cells等于逻辑cells、gradient digest非零。

因此即使 direct editor 已经产生合法改进，也不能通过该特定HCSN-BP入口。接口要求有明确语义，不能填假gradient。最小合理增量是一个**独立的解析编辑handoff**，绑定原始checkpoint、state schema、decoder、目标集、retention集、具体solver/算术、请求与候选摘要及完整成本，然后复用现有工件发布、激活和回滚流程。数学成功、保留集成功和外部任务验证应各自是数据字段，不能仅由一个自报 `success=true`替代。

本地新增 `weight_edit.rs` L127–320 已实现 frozen-affine constraints 的两次重正交QR、最小范数可行编辑、残差和信赖域验证；L323–339区分 endpoint、first-hit-with-survival、ever-hit joint/independent和Q/NDU输出家族。这是值得复用的源码，但仍是候选编译器，不自动提供state充分性、目标真实性或全任务改善；也尚未核实为远端已发布。

## 4. 后续研究已经超出主线的小型原型

### 4.1 完整概率状态、moving boundary与reset

本地已提交 `qualification/hcsn_boundary_mechanism_20261208/varpro_pilot/source/model.py` 保留每cell26个active节点和refractory age队列。L94–103构造Scharfetter–Gummel rates；L119–128计算当前控制、边界速度、implicit-Euler killed solve与reset注入；L166–194有完整手写离散adjoint。

这是控制器生成的threshold dynamics，文件L3–4已准确声明不是求解moving-boundary optimal-stopping。金融force所用generator与实际神经generator不同；原金融价格一般不再满足新generator的同一价值方程。`SOURCE_MODEL_MAPPING.md`的残差公式给出

`R_N=(b_N−μ_H) E' +(D_N−D_H) E''`。

该模型的dense `direct`/`boundary` 矩阵把全部cell moments传入其他cell，因此“有边界耦合”还不等于“跨层只传边界”。现有 `strict_boundary_network/network.py` L18–37、L103–118通过压缩参数形状真正限制成2+2层、只保留自身moment反馈和lower→upper boundary边；上层不直接读raw input，readout只读上层。这关闭了拓扑表达层面的缺口，但它自身明确不提供任务训练优势。

### 4.2 Reset后必须重新定义value

已有 `reset_value_operators/operators.py` L49–75在当前离散事件时钟下，计算首次命中折现值、running reward、再生分母、reset后call/event价值与解析control导数。它体现了一个关键区别：吸收违约下的股权满足 `E(B)=0`；reset继续运行的神经value应满足 `U(B)=−K+η E_R[U]`。前者不能原封不动地当成后者。

未提交的 `dual_value_network/` 已继续把这些值接入network；`excitability/`已有固定金融force的条件saddle-node与正噪声平滑发放率推导。读到其代码/记录不等于本轮执行或远端发布；应尽量接续这些资产。

## 5. 已有实验必须保留的准确结论

### 5.1 VarPro：质量改善，但当前实现变慢

既有本地 `VARPRO_FINDINGS.md` 和其JSON记录：3seeds、moving/current各两方法，共12候选、108 checkpoints、144测试record。

| Arm | Joint test NMSE | VarPro test NMSE | Joint完整候选均时 | VarPro均时 | registered quality |
|---|---:|---:|---:|---:|---|
| Moving | .479613 | .466470 | 130.622s | 203.534s | 0/6达到worst-val NMSE≤.40 |
| Current | .481018 | .467180 | 129.324s | 200.865s | 0/6达到同阈值 |

这来自既有云执行与独立重放，本轮没有重训。解析head solve约0.54秒/三个候选很便宜，但VarPro多做了一遍feature forward，整训练约1.55倍慢；两者hidden仍使用BP。`varpro_tape_reuse/`已有消除重复forward的代码和资格设计，若接续应采用完整成本、公平缓存和相同hidden更新，不能只报head solve耗时。

### 5.2 真实语言和全网无BP writer早已存在

本轮直接读取固定提交 `76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd` 下 WikiText-2 `src/model.py` 与 `direct/write.py`。2block、width32、1,144,579参数的语言模型确实完整训练；whole-network writer在no_grad中先将全部34个张量置NaN，再逐项写全，不能说“只编辑最后一层”。

既有两轮、3seed test PPL：HX397.34、SDPA400.07、Smooth379.61、HardLIF393.20；12轮单seed：HX327.28、SDPA317.31、Smooth312.02、HardLIF316.89。

三个whole-network直接写入结果约716–734 PPL，匹配3.8–4.2s时间BP约658–693 PPL。它证明无BP全参数构造可实现，却没有证明匹配质量训练加速。

该HX语言模型的两点金融price插值严格落在 `a+b u+c w+d uw` 形式；跨block确实只传归一化log boundary，但时序为固定指数历史，未传播完整active/age law。金融命名和唯一边界接口都不能单独证明比匹配普通平滑网络更强。

来源：[WikiText固定研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128)。

### 5.3 多模态研究的实质与缺口

固定来源还记录：

- 原始RSICD图文训练及外部UCM评估，HCSN concordance .60456，对乱序约.49816；与smooth/attention的差异区间跨零。
- FSDD→AudioMNIST对隐藏144权重作直接编辑，3秒CPU时与BP均在3个parent满足新旧任务规则；直接编辑target77.5463%、BP78.4028%，尚无BP同质量加速。
- CREMA-D有1,016,475,200参数的真实8步CPU BP执行记录；“每个参数张量有gradient”和117个probe改变不能夸成每个权重都已有效学习，完整cold质量对比仍缺。
- raw-video 3D CNN与冻结pretrained AV管道有实际训练/推理记录，但预定视觉/联合增益门未通过，不能归因成He–Xiong解析核心优势。

这些是现存研究范围，不能因为不在main就抹去，也不能因为有记录就写成全模态目标闭合。原始来源映射见已发布分支 `MULTIMODAL_PRIOR_AUDIT_ADDENDUM.md` 与其source manifest；本轮重点核查源码结构与记录解释，未重跑所有历史模型。

## 6. 最优先的实质推进项

1. **接续统一value law。** 以已实现的reset resolvent为基线，显式区分价格generator、神经generator与任务reward；构造同一generator下的call-like reward value和event/risk value。若变化控制，重新求值或验证数值误差，不把旧表称新方程精确解。
2. **建立真正的内生边界模块。** 当前learned boundary ODE与optimal-stopping自由边界不同。若目标是后者，需要同一reward/reset下的QVI及value matching、smooth fit，并验证隐函数分母、可行域和边界移动的概率质量转移。
3. **充分状态与纯边界消息分开验证。** cell内部保存active+age law；层间可以只传B或margin。单个margin/Call/Loss均值通常不够恢复分布。已有strict network是拓扑起点，不能挪用dense网络质量结果。
4. **解析编辑接口增量。** 添加适配已有工件owner的非BP handoff；复用现有affine compiler、WSP NDU成本比较与rollback。不能在BP-only入口伪造梯度。
5. **公平实验接续。** 对strict/dense、动态/固定边界、同generator/冻结金融表、Call-only/Loss-only/dual、reset/no-reset、phase-bump/no-bump、BP/VarPro/直接编辑做机制消融。首要是同目标质量总耗时与保留任务，不是只比较优化步或head solve。
6. **规模化结论随后。** 当前原始多模态/语言研究已提供起点；全模态大模型优势须在真实输入、同数据暴露、强baseline、同总成本和长上下文上验证。既有短CPU原型不能外推GPU大模型优势。

## 7. 本轮没有执行的事项

本审计不包含新云训练、重新跑完整Cargo suite、修改main、激活模型或更改远端分支。原始工作树保持不变。GitHub main全树枚举和关键源码实审已完成；全历史分支逐行审计、全模态优越性、全网无BP同质量加速、20小时持续研发和全部研究blocker闭合都不能从本报告推出。

