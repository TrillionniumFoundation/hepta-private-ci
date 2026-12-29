# HCSN 与参数场架构专项审计

本文件保留各阶段的固定来源与执行记录。后续研究接入和新增上游材料另见
[当前总报告](README_ZH.md)、[原始事件持久状态复核](STATEFUL_OWNER_REVIEW_ZH.md)
及[最终主线08224d2增量](MAIN_DELTA_08224d2_ZH.md)。旧阶段的未完成描述只反映
该阶段；后续完成路径以对应的新协议和证据为准。

日期：2026-12-29（America/New_York）。父任务中间研究审阅；未修改既有源码，未重新执行所引用的历史 GPU/云实验。本轮源码基线固定于 `4d328bcbf01400e869a8cb0206411a577e471ec0`，新克隆实际路径为 `/tmp/hcsn_85cbbb4d4f72/hepta-current`。新增实测与并发主线更新见本文末尾。

## 结论

当前证据最支持的基座方向是：**输入条件化稳定 renewal 状态核 + 显式多尺度正谱记忆 + 可寻址 episodic 权重记忆 + 有任务耦合的可编辑策略/读出 + 各 Cell 的独立分化增量**。这是有条件的工程选择，尚无所有候选同预算比较可证明全局最优。

最完整的大型事件骨干是两状态 HCSNStem；最有已知任务证据的是紧凑 projective/预算策略；Call/Risk 三状态隐式相位核适合已知动力学目标的局部直接控制；HX 与 theta 适合明确的首达、恢复、风险与记忆任务。不能把不同模型的理论与通过记录合成一个已经验证的全模态 foundation model。

仓库已存在 0.1B/0.5B/1B 真实权重及 CPU 直接构造、GPU 运行、直接编辑、冷恢复。20261228 的可寻址 K/V 权重记忆也已存在。新的增量应在**有用表示、真实任务耦合、跨角色迁移、长期连续编辑与有效自主改进**上产生可核验收益。

## 1. 已读范围与版本

- `/workspace/scratch/594abcc24bf4/hepta-private-ci`：干净 HEAD `eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e`。直接读取 stem 的 `model.py`、`program.py`，episodic memory README、结果 JSON、源身份审计，以及隐式相位/有限锚点/顺序编辑理论。
- `/workspace/scratch/f6e7618b5cb6/hepta-private-ci`：Git HEAD `26b5b860643ba82f8ce475b364257d4a92e355b2`，含其他任务工作。本审计只读相关内容；该目录交付回执报告科学快照 `67d1d8a964d60d55c5470eb892e291830b723748`、32个 main 发布阶段、181路径回读一致。不能把 dirty 内容称为本地 HEAD 内容。当前新克隆 main 已包含相应模块路径。
- `/workspace/scratch/882a59df1c02/hepta-private-ci`：HEAD `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`，只读 oscillatory continuation 的模型和局部定理。

组织、分支、全仓覆盖由父任务统一记录。本文不是逐文件语义正确性证明；历史报告中的数字没有冒充本轮再次复现。

## 2. 架构矩阵

| 候选 | 真实结构与直接编辑入口 | 优势 | 决定性限制 | 推荐用途 |
|---|---|---|---|---|
| 固定上壁 Call/Risk + 三状态 moving implicit | `(x,v,b)`；边界精确松弛、x/v backward Euler；已知下一 margin/Risk 反解 logit/drive | 可达性可检验；单调根、能量界和完整误差预算 | 需要内部目标；能量有界不等于轨迹收缩；不是原 RK4 | 控制/风险 Cell |
| input-conditioned 两状态 HCSNStem | drive/time/gate/out 稠密矩阵；ready/boundary 递推；解析初始化及固定特征头编辑 | 共享 latent 完整；状态 O(LD)；可处理不规则时长 | affine scan 要求同层速率不读同层旧边界；稠密 O(LD²)；解析基底不等于语义 | 共享动态骨干候选 |
| 四标量格点 foundation | signal/target/uncertainty/budget 插值场 + 相位核 | 数值路径可审计 | 扩参数主要提高分辨率；窄控制测试不优于零动作 | 数值对照/专用核 |
| compact analytic/sparse field | 已知规则的紧凑表示 | 1,438 参数实现同类规则，成本较低 | 仍为人工四维特征；不是语义表示学习 | 默认数值控制实现 |
| protected direct-programmed dense | E嵌入、P=I−EEᵀ隔离；语义头沿E | 旧规则代数保持 | EᵀP=0 时 dense 动态无法影响沿E的语义输出 | 保护基线；任务需显式耦合 |
| compact projective stem | 原始 action/observation/duration/resource → 正矩阵信念 → 有限预算政策 | 已知两态任务证据强，历史有用 | 世界模型和 H≤3 政策已知，64事件合同；不是未知世界学习 | 决策器官原型 |
| HX→renewal，含相反 Call/Risk | E/(E+b)、贴现首达G、首达F驱动两状态；固定特征 readout | 外生输入下盒不变、收缩；首达/风险明确 | F作神经rate是新定义，非金融 instantaneous hazard；常输入无自主周期 | 风险/恢复/事件组件 |
| theta positive memory | 正指数模式逼近指定长尾核；精确常值输入更新 | 正性与误差可计；另一个 lowpass 版本有单位DC | 原卷积 DC 不有界；有限模式不能无限时域保持幂律相对精度 | 多尺度动态记忆 |
| episodic memory | 构造后可新增32维 K/V；scope/revision/expiry；真实 MEM 头补丁 | 新事实可写、撤销、冷恢复、HIA精确查询 | 调用者必须给精确键和结构值；不是语言 grounding | 精确事实/任务状态 |
| oscillatory continuation | 固定b二维 Call/Risk 恢复振子；Poincare/相位导数 | 事件时序与节律组件 | 局部条件理论；shooting 非区间存在证明；触边没有硬reset | 节律/调度专项 |

## 3. 已直接核对的关键证据

### 3.1 大参数 stem 的信息含量

`tools/hcsn/direct_stem_20261227/program.py` 明确定义输入是32个调用者给定的无量纲坐标，七个家族头各4个 coordinate probes。DCT、排列和解析 bias 生成全部权重；构造不导入 Torch，不运行 forward、optimizer 或 GPU。这是实际参数编程，但不携带自然语言知识。

真实父参数数为100,824,092、503,687,196、996,692,508。已读 `research/hcsn_stem_20261228/RESULTS_SUMMARY.json` 记录三规模各15主检查、10冷恢复检查、9角色检查通过，GPU训练步数0；同一 JSON 明确 `general_foundation_validated=false`、`rsi_complete=false`。

32维投影后的第一层输入仍在至多32维子空间内，RMS归一化只乘标量。每个 D×D 矩阵至少 D(D−32) 个方向不能从该层输入辨识，drive/time/gate 共至少 3D(D−32)。后层可形成更高维非线性状态，但增加存储系数不能解决这一第一层识别问题。

### 3.2 精确记忆已有，dense 残差没有质量收益

三档 memory MSE 约3.31e-9、3.56e-9、3.71e-9；zero-body 消融约1.06e-13、2.12e-13、2.98e-13；compact K/V基线误差0。这一任务中 dense 残差增加了重建误差。132次 native 调用/规模及11/11角色 facts 召回证明接口和 typed 查询，不证明十一角色技能。

memory 的实际32列 F32 K/V最多4,096行；put/revoke创建新 generation 并保持其他行；查询检查精确键、scope、来源和寿命。新基座应复用。

### 3.3 最新自然文本证据使用 AdamW

固定 `f49b329c57c5ac812d5a6dbf1a5c3675b64e538c` 的独立增量审阅报告：25,088参数、2层宽32、400更新，使用 AdamW。测试 NLL 为 default 2.079007、range_only 2.077868、duration_spectrum 2.150346 nat/byte。慢谱保留 lag256 固定前缀影响，但质量更差。不能计为免BP权重构造，也不能用记忆曲线代替有用记忆。

## 4. 可保留的数学结构

### 稳定 renewal 核

对外生 c,p,h∈[0,1]，已有方程为

\[
\dot a=1/2-(1/2+h)a,\qquad
\dot b=3/4[(3c+9p)/16+ha/4-b].
\]

状态盒[0,1]²正向不变。共同输入 Jacobian

\[
A(h)=\begin{pmatrix}-3/4&3h/16\\0&-1/2-h\end{pmatrix},\quad
\mu_\infty(A)\le-1/2
\]

给出 exp(−t/2) 收缩。c→1−c 明确反转 Call 偏导。累计事件数 N=∫ha 可以超过1，也不属于收缩状态。加入同层状态反馈以后必须重新分析，不能继承外生输入 affine scan 与收缩结论。

### 收缩与长期记忆分工

强收缩稳定，也使旧状态影响指数衰减。正谱bank的原卷积更新为

\[
q_j^+=e^{-\lambda_j\Delta}q_j+
(1-e^{-\lambda_j\Delta})u/\lambda_j.
\]

单位DC低通是另一状态律：将 u/λ 换成 s。二者不能混用。正权重编译实现已知记忆核；通用语义仍需表示与目标来源。

### 固定特征编辑与容量

保留行 K、编辑行 X、参数 Θ₀、目标 Y，Q 是 K 的零空间正交基。解 ΔΘ=QZ、XQZ=Y−XΘ₀。精确可达要求残差属于 range(XQ)，可用维度至多 d−rank(K)；K满列秩时仅允许零更新。同一特征的矛盾目标不可同时实现。

ridge和截断产生偏差。验收必须读取物化候选 Θ₀+ΔΘ 的实际残差、保留漂移与更新范数；理想Δ不能替代加法舍入后的真实参数。

现有 `sequential_preserved_edit_20261227/AtomicEditor` 已实现局部保留、可达性、真实轨迹、版本和进程内原子准入；`tools/parameter_field` 已有可合并 QR。新工作应复用并接到真实新任务。

### PFT 与可辨识性

`observable_readout.py` 的固定 H/完整正概率 P 逆解提供可观测维数 (V−1)rank(H)，剩余自由度 Vd−(V−1)rank(H)。H满列秩仍有公共输出行平移自由度。

PFT/FBSDE可以统一前向状态、记忆、边界目标、编辑控制和成本；单个输入/输出不提供恢复任意未知全网权重的信息。改变 encoder、时钟、backbone 后 H 也变化，固定 H 保证须重新核对。

## 5. 实施建议

1. 固定共享事件/状态/特征坐标，复用现存数值核；短时renewal、多尺度bank、可寻址记忆分别持久化。
2. 从可独立核对的任务知识编译实际参数，记录知识来源、目标、受影响模块及实际数值。
3. 让任务头读取有任务价值的动态状态；保留compact/full和zero-state/zero-body消融。
4. 分裂共享不可变base与独立owned state；分化用独立adapter/head/role contract。副本本身不创造技能。
5. 连续编辑复用QR/AtomicEditor，加入真实自由回放与特征漂移处理；容量耗尽必须显式诊断。
6. RSI至少比较父模型/子模型 × 原改进器/改进后改进器2×2，固定外部任务及成本；版本增加不等于改进能力增加。
7. HIA须绑定实际机器码、数值profile、状态ABI、布局、owner/provider调用和目标设备；局部原生核不能证明全模型执行。

## 6. 固定出处

- [直接权重程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/direct_stem_20261227/program.py)
- [实际两状态骨干](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/direct_stem_20261227/upstream/model.py)
- [可寻址权重记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/episodic_memory_20261228/README.md)
- [三档原始汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/research/hcsn_stem_20261228/RESULTS_SUMMARY.json)
- [隐式直接反解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/fixed_upper_moving_implicit_edit_20261222/THEORY.md)
- [已有顺序保留编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/sequential_preserved_edit_20261227/README.md)
- [有限锚点构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eb4b1fef3bc7c8ff2cd762485eba0481ea0bde0e/tools/hcsn/fixed_upper_capacity_20261222/CONSTRUCTIVE.md)
- [20261229科学快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67d1d8a964d60d55c5470eb892e291830b723748/research/hcsn_rollover_theta_20261229/README.md)
- [自然文本记忆实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/ndu_portfolio_continuation_20261229/natural_inputs/memory_v2/README_ZH.md)

## 7. 当前 main 参数场补核与本轮实现

已按固定 `4d328bcbf01400e869a8cb0206411a577e471ec0` 直接读取完整 `tools/parameter_field/mergeable_readout.py`。它以 Summary(R,rhs,residual_squared,row_ids,coordinate_id) 表示中心化 score 最小二乘目标，QR合并保留正交残差，拒绝重复 row IDs 或坐标不一致；recover 经 SVD 求离 prior 最近的最小二乘读出。它没有硬保留约束、原子版本或分化图度量，因此不能直接当作 hard-constraint editor。现有 AtomicEditor 是 moving-implicit 特定目标反解与 evaluator 接口，也不是任意多角色线性参数场。

本轮新增 `tools/hcsn/stem_cell_20261229/field_edit.py`，处理共享base加role增量的固定特征场。知识来自调用者提供的C,d；只用CPU线性代数，无神经训练、随机模型初始化、梯度或GPU构造。

### 图度量与唯一解

参数T的行按 [base,role_0,...,role_(m−1)] 分块，每块d维。角色r的有效读出是T_base+T_r，特征f对应设计行[f,0,...,f,...,0]。固定非负权重无向图L和λ≥0，H=I+λ(L⊗I)对称正定。固定祖先T₀，累计已接受约束后解

\[
\min_T\operatorname{tr}((T-T_0)^TH(T-T_0)),\qquad CT=D.
\]

写H=LLᵀ、A=CL^{−T}、R=D−CT₀。R在range(A)内时，唯一最小能量更新为

\[
\Delta T=L^{-T}A^\dagger R.
\]

令Z=LᵀΔT，目标为||Z||²、约束AZ=R。伪逆解在range(Aᵀ)；其余可行解加ker(A)分量，二者正交，能量严格增加，证明唯一性。

累计可行仿射子空间嵌套，T_k−T₀位于H-正交法空间，后续可行位移T−T_k属于旧约束零空间，因此

\[
\|T-T_0\|_H^2=\|T_k-T_0\|_H^2+\|T-T_k\|_H^2.
\]

从固定祖先重解也等于保持旧约束下最小化本次位移；batch、分批和行顺序在数学上等价。F64截断、可达性与舍入另经实际候选验收。

### 数值与事务

- shared_role_design 明确角色与布局；graph_metric构造图度量。
- HardConstraintField保存祖先与累计行；propose不改状态，accept拒绝外来、过期或内容变化，edit组合两步。
- 逐行检查实际F64候选 `|CT−D|≤atol+rtol|D|`，独立检查旧行实际输出漂移；图能量使用物化参数差计算。
- 接受时复制为不可写字节拥有数组，防止同值可写别名影响已接受状态；阈值属性只读。锁保护进程内提交，不声称跨进程持久事务。
- 满秩冲突、不可达截断方向、非有限数、舍入误差或能量超预算均拒绝，原状态不变。
- unconstrained_dimensions_per_output 是参数零空间，包含base/role规范自由度。三个角色二维完整有效读出时p=8、rank=6，剩余2维可完全是规范自由度，不能解释为还可写两个独立任务。

### 实际验证

最终7项unittest通过，0.057秒（NumPy2.3.5、SciPy1.17.0）。覆盖独立KKT/最小图能量、三种行顺序、逐次/batch/重复行、多角色旧输出保持、冲突/满秩拒绝、过期/外来/改写/可写别名候选、零设计/近奇异截断、1e16先验加法舍入反例、图能量预算与非法输入。运行入口为 `python -m unittest tools.hcsn.stem_cell_20261229.test_field_edit -v`。该结果证明线性参数子问题与事务行为，不是全模态或RSI质量结果。

## 8. 20261229 causal 分支补审及本轮差异

补审分支 `research/hcsn-causal-stem-20261229-439f56`，固定 `eda95bc614cf91035549a9d077f0312c22b95279`。直接读取 `causal_stem_20261229/README.md`、`causal_editor_20261229/README_ZH.md`、`causal_field_rank_20261229/README_ZH.md`，以及 `causal_index_20261229/README.md`。以下是已保存报告的证据，未重跑其大模型与原生HIA实验。

### 补审改变的判断

1. 因果stem已有七读出共享双状态主干，0.1B/0.5B/1B流式展开参数，纯CPU赋权与逐层HIA整数更新；去掉旧RMS并中心化平衡点。这不是最早的coordinate-probe版本。输出仍接受32维已编码结构事件，未提供开放自然语言分词/自由生成。矩阵、超越函数、系数和求解为NumPy，不能称整网HIA。
2. 该分支的实际动态不是严格只有4维。固定历史差矩阵在精确存储值的实数解释下存在64阶可逆子式；平衡点三步可达/四步可观测和Hankel实验也表明有更多方向。但Hankel能量参与比约4.00，更多非零响应也可能是串扰，不等于任务质量。初始审计中“第一层32维不可辨识方向”仍成立，而“整个网络只有4维”不成立，本文没有采用后者。
3. 分支已有受保护读出、累计新旧约束、背景特征漂移惩罚。其目标 `||D||²+γ||XD||²/n` 对应SPD度量 `I+γXᵀX/n`；已有范数上限与gamma调整。因此不能把“SPD最小改动”“保护零空间”“顺序编辑”称为本轮首次方法。
4. 分支已有模型M0/M1×改进器A0/A1的2×2真实文本实验。21作者、84任务中，较强M1的主要继承对比只改善−0.000228 nat/byte，13胜8负，符号检验p=0.3833，未过冻结门。较弱M0改善不能推出强父代RSI收益。本文第5节的2×2建议是继续满足未过的验收，不应描述成仓库此前完全没有做过。
5. `causal_field_rank` 已在真实隐键上写入28路记忆辅助头并保护18键。两滞后初版六步误差约8.46%–19.22%；事后四滞后反号双路将短窗误差降到5%以内，但单路24步外推约12.03%–15.68%失败；28标量显式递推仍误差0。真实动态读出已存在，应扩展其新任务/长期保持，不以再做一次同类合成读出当foundation完成。
6. `causal_index` 已将记忆日志改为固定256字节增量，并有20,479提交、分支/撤销/冷验。该组件是固定输入目录的研究状态日志，不能替换Rust owner单写者和生产持久见证。本轮field编辑只做进程内事务，未重复声明持久日志创新。

### 本轮可准确报告的增量

`stem_cell_20261229/field_edit.py` 是**跨角色共享base加分化delta的统一累计硬约束接口**：明确角色设计矩阵，用细胞图拉普拉斯作参数增量度量，固定同一祖先先验，独立检查实际F64候选、旧输出与metric budget，并拒绝stale/foreign/可写别名传播。它把现有线性编辑原理适配到多Cell分化参数场；数学工具是已有的凸投影/SVD，不声称新发明通用权重编辑算法。

其后与父任务新动态特征、独立任务集和HIA执行的实际整合结果才是新的任务贡献；本模块7项测试单独不能证明多模态、真实设备操作、独立任务胜率或RSI已完成。

### 固定补充来源

- [因果事件stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eda95bc614cf91035549a9d077f0312c22b95279/tools/hcsn/causal_stem_20261229/README.md)
- [改进器主要检验失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eda95bc614cf91035549a9d077f0312c22b95279/tools/hcsn/causal_editor_20261229/README_ZH.md)
- [参数场与真实动态读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eda95bc614cf91035549a9d077f0312c22b95279/tools/hcsn/causal_field_rank_20261229/README_ZH.md)
- [增量记忆日志](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eda95bc614cf91035549a9d077f0312c22b95279/tools/hcsn/causal_index_20261229/README.md)

## 9. 真实 CellHead 接口与 Rust 前向桥接

本节固定主仓4d328。旧审计中的 `CellHeadArtifactV1` 名称不能直接用于当前源码。`cell_head.rs` 本身只有内存构造器 `CellHeadV1::new` 及canonical digest，没有文件codec；但补查实际调用方后确认，`src/bin/hepta-cell-population/models.rs` **已有serde的Population、Head、Context JSON接口**，实际调用该构造器及evaluate。不能笼统称当前仓库没有这种头的JSON消费者。

现存Population包含context、encoder_generation、input_width、heads；Head包含cell_id、action_width、weights_q24、bias_q24、abstain_threshold_q24。其固定 `hepta.native-population.identity-q24-encoder.v1` 编码器直接接受宿主已计算的特征，不在内部运行HCSN动态。

本轮export_cell.py分别提供两个出口：export_cell写新的constructor description（不是现存wire）；export_population写现存消费者接受的精确Population JSON，并单独返回来源描述，不向deny_unknown_fields的payload混入新字段。

映射固定为真实26维输入、156个权重和6个零偏置：Decision的4行是ACT/WAIT/OBSERVE/STOP分数，Value的第0行是value，第6行直接读取非负uncertainty输入（feature index4）。源模型其他角色未被冒充为动作头。原式常数仍位于bias特征index0的权重中。

nearest-even Q24量化、累加后向零截断与Rust合同一致。适配器计算 `[1]×[0,1]^25` 上量化后系数的精确极值；原始模型最大绝对读出1.5≤8，uncertainty在[0,1]，abstain严格比较uncertainty>threshold。该保证只覆盖源HCSN特征域；不能推广到Rust消费者允许的整个[-8,8]^26域，宿主仍须检查源输入域。

9项Python测试通过，覆盖独立有理数读出、独立源码公式、canonical digest framing、源码身份、真实动态六维结果、域极值、严格阈值、负数截断、实际编辑后的系数、篡改/非法域拒绝以及Population字段集合。

### 真实Rust运行与完整108行资格

从固定4d328原样提取hepta-types、hepta-infer-core、hepta-neuron三个真实crate，使用隔离构建包装编译现有hepta-cell-population。未修改Rust源码、无fake deps、未构建全workspace；使用环境已有锁定缓存依赖，其实际Cargo.lock另存，未声称采用全workspace发布构建配置。237个源文件的清单留存。Rust1.93.0，成功构建41.57秒，产物SHA256为 `fc69aab73ff8bd2732a59190c4946b8ad0b3502a33a0a3049432c231b3ffc312`。

第一阶段运行27次真实消费者进程：2次Install、12次Open、12次Evaluate、1次安装新头后重查旧请求。两个模型各6组动态特征，共12行×6=72项整数，与独立参考逐项相等，canonical head digest相等，旧请求保留父头。证据在 `/tmp/hcsn_85cbbb4d4f72/rust-cell-probe/qualification/` 的RESULT.json、COMMANDS.json、READOUTS.json；父目录另有BUILD_RESULT.json、SOURCE_MANIFEST.json及实际执行脚本。

第二阶段新增可重现CLI `tools/hcsn/stem_cell_20261229/qualify_population.py`：参数为 `--binary PATH --input gpu-input.json --output NEWDIR`，可另指定build-receipt。完整运行根任务qualification_v2的两套真实weights、每套27案例、每例2事件：**108行×6=648项整数全部相等**，2个canonical head digest相等，安装新头后旧request仍固定父头。共**219次真实进程：2次Install+108次Open+108次Evaluate+1次旧request复查**。输入的全部feature与11角色F64 head先用实际模型重放，再由真实Rust读取量化特征。结果位于 `/tmp/hcsn_85cbbb4d4f72/population_qualification_v2/result.json`，另有commands.json、readouts.json、两版Population与描述、原输入及构建回执。

完整资格严格核对实际执行的6个consumer模块源码hash、模型身份和输入协议；输入v2里的非执行producer qualify.py已被父任务更新，该差异明确记录old/current SHA，未假称输入时所有producer源与当前源相同。本次消费者运行前后源码和二进制均未变化。该CLI最终SHA256为 `fb2759880860b7d73fc89460f30f4a707c4bc64ea7954e7af07000a4086eaccf`，已交父任务冻结并纳入下一版输入源码清单。

父模型与根任务qualification_v2/before的raw little-endian F64参数SHA256均为 `7ecf1b26c8760d6fe14352d777df858d4b2e1d5ba7e7ad3b85d3bf69784cab44`；编辑后与edit-2均为 `238e25da5494e3db98ef5dfde9a7b39e8976d0b4138e1ecb2b0a970438b94ec6`。model_id和代次也相同。此处不是含头部的.npy文件hash。

源weight-edit代次0/2与runtime encoder_generation不是同一计数。HCSN encoder未改变，两个cohort均绑定encoder_generation=1；既有Population.compatible也要求更新时保留这个代次。真实参数变化由head_digest和cohort epoch体现。

### 剩余边界

已接通的是现存有界本地native-population reference consumer，尚未被Agentd采用。其源码明确保留scoped cohort selection、artifact loading、durable request admission及原freshness/readback责任。HCSN状态推进、域约束和特征来源仍在宿主，尚无生产stateful HCSN SharedEncoderDriver。11角色完整调度、source budget gate、动作选择和设备执行并非六行affine消费者的能力。648项互通通过不等于开放任务质量、全模态语义或RSI能力完成。

固定接口来源：[CellHead](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_head.rs)、[真实Population消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs)、[CLI边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs)。

## 10. 并发主线推进至24bc6的只读复核

父任务报告的新main为 `24bc6b3d7f50cb6fad647b50b2218c488c79b545`，父提交 `0dd77f54dfe10b13290dcac75ad8838663ac8280`。已与冻结4d328只读比较；cell_head.rs、shared_encoder.rs、hepta-cell-population目录、types的digest/identity均没有差异，当前适配器无需因这次主线推进改变接口或重新绑定源码。

相关增量为 `tools/hcsn/cell_graph_20261229/` 下4文件、497行：gain_bounds.py、test_gain_bounds.py、qualify.py、build_hia.py。检查器对声明的非负误差gain矩阵验证共同加权无穷范数 `G_m w ≤ q w`、有界扰动、最大延迟和滑动更新公平性，再验证给定有限轨迹满足相应收缩包络。冻结合成实验代码设7坐标、两个模式、q=3/4、扰动界9、稳态半径36；4种seed×4种delay×2种schedule即32条420步轨迹。HIA文件生成有界的两输入Q16加权、向上舍入原语及冻结用例。本审计只读这些新文件，没有重跑该分支的32条轨迹或HIA用例。

这是真实新增的条件性图级异步误差检查，不能再说仓库完全没有这类方法。其gain来自声明，不是对部署细胞网络测量；qualification明确标注synthetic scalar comparison graphs、native_execution=False、rsi_improvement_established=False。它尚未补足实际网络gain测量、HCSN全图绑定、独立任务RSI收益。当前读出和core资格仍绑定4d328，不把这次新增但未在本轮执行的图实验算入通过数。

固定增量来源：[gain检查器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24bc6b3d7f50cb6fad647b50b2218c488c79b545/tools/hcsn/cell_graph_20261229/gain_bounds.py)、[冻结合成资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24bc6b3d7f50cb6fad647b50b2218c488c79b545/tools/hcsn/cell_graph_20261229/qualify.py)。
