# Cell Circuit 最新主线增量核查

日期：2026-12-31（America/New_York）。固定提交：**488f4f49a2ad08048acdfdf19df843ce93eea4c5**。本轮独立复核异步、迁移、HIA 与 typed learning 来源接线；不改原综合报告、分支或上游冻结证据。

## 结论与来源

没有发现已读取的完整历史窗 B+D 证明、矩形迁移界或 HIA 半径切换算术推导存在实质矛盾。这些成果已在最新主线，本轮不记为新定理，未重跑上游资格面板。

Typed journal 与历史 Sparse eligibility API 是真实进展，producer 也已经存在。尚缺的是原 Cell 提交与 Agentd Decision/action 的持久关系、同一 LedgerWriter 的当前视图、真正的 artifact/CURRENT 选择、延迟 outcome 到 proposal 的原始来源链，以及独立评估后的采用与下一普通调用。抽取的七个对应实现 blob 与 Phase4 基线 babf43ee 完全一致，支持保留该路径的具体 blocker；不表示最新整个仓库没有其他变化。[S4][S5]

本轮单次运行六个小型确定性控制，全部通过、exit 0；子进程 wall **0.08379282298847102 秒**，user/system CPU **0.059017/0.007011 秒**，Linux peak RSS **33,220 KiB**。只使用 Fraction 和一个 NumPy float64 镜像；无训练、真实用户数据或 HIA/VM native 执行。28 份固定原件前后不变，见 EXECUTION.json 与 RESULTS.json。

所有源路径、Git blob、原始字节 SHA256 和固定 URL 已列在 SOURCE_IDENTITIES.json；原件存 upstream/。API 返回正文如多出末尾换行，仅按原 Git blob 恢复字节，未更改内容。下列已有结果归属此前并发工作：

| 已有上游证据 | 复核结果与范围 |
|---|---|
| ASYNC_THEORY | 完整历史 B+D 界及 2×2 切换反例已存在 |
| morphology Colab V2 | 原 RESULT 15 tests、0 failures/errors、exit 0；21988 bytes，SHA256 430b5723aba6687f3e67de3e0b3aa3e7dfcec55138247acd7c78441d2afb82a4 与公开回执一致；agentd_qualified=false |
| typed readback / eligibility | Mac aarch64 projected workspace 的 hepta-neuron 410/410、0 skip，nextest 36.207 秒；不是本轮 Linux target-energy 的旧 394 或当前 400，也不是完整 workspace/下游 Agentd 编译 |
| HIA radius switch | 已有 21087 唯一输入：4576 returned、16511 trapped、0 mismatch；1024 组合检查；512 冻结输入已含在 21087 内 |

410 项的记录工作树头为 8e5869608ec18e94b997001865ef5b191c901176，三个相关 crate 源记录等价 cd0a961152013bdd93da42261c04750ce4fcb0ea 再叠加该任务源码；公开实现提交为 a9b8126b09d74db2e1088917d577de129f082508。13 项发布记录与测试前后 hash 一致；本轮直接重新取得其中 **4 个**实现/测试文件，488f blob 和字节 hash 均吻合。不要把记录一致扩大为重新取得全部 13 项。[S6]

## 1. 两种不同的稳定性结论

令有限个 Cell 的状态属于完备闭乘积域 X=∏X_i，局部范数为 ||·||_i。类型端口明确维数/单位、encoder/state schema 版本、epoch/fence、输入/reset 语义与来源逻辑时刻。不同历史时刻组成的输入仍须落在合法乘积域。

对冻结契约内的模式 F_t 要求在整个合法域：

\[
\|F_{t,i}(x)-F_{t,i}(y)\|_i
\le\sum_jG_{ij}(t)\|x_j-y_j\|_j,\quad
G(t)\ge0,\quad G(t)w\le qw,\quad w>0,\ 0\le q<1.
\]

这里所有模式必须使用同一 w、q。||x||_w=max_i ||x_i||_i/w_i。

**持续工作的 Agent 首先需要增量稳定性。** 对相同外部输入、相同切换与异步更新/读取调度的两条轨迹，上式可导出轨迹差递推；时变映射不需要共同固定点。不同输入、不同来源时间、分支差或编辑误差必须另以有界 δ 覆盖。上游 morphology 正是这种双轨误差命题。[S2]

**向同一静态点收敛是更强结论。** 若外部输入/契约固定，所有允许模式另外具有共同固定点 x*，则以 e_i=||x_i−x_i*||_i 应用无扰动递推可证明到 x* 的收敛。不能只凭共同 Lipschitz 常数就声明共同固定点。没有共同固定点不是原双轨定理的漏洞。

### 公平窗口、延迟与完整历史证明

事件 t 将状态 t 更新至 t+1，更新集 U_t 可包含多坐标，未更新坐标保持。读取时刻 t−d_ij(t)，**D∈Z≥0，0≤d_ij(t)≤D**；初始历史覆盖 −D,…,0。**B∈Z≥1**，每个滑动窗 {a,…,a+B−1} 都覆盖每个坐标的至少一次更新。

若更新坐标满足

\[
e_i(t+1)\le\sum_jG_{ij}(t)e_j(t-d_{ij}(t))+r_i(t),
\qquad 0\le r_i(t)/w_i\le R,
\]

设 S=R/(1−q)，x_i(t)=(e_i(t)/w_i−S)_+，V(t)=max_{t−D≤s≤t,i}x_i(s)，M_0=V(0)。归一化增益行和至多 q，故更新后 x_i(t+1)≤qV(t)，保持坐标≤V(t)，从而 V 单调不增。

固定任意 a，从 a 起任一更新后坐标都≤qV(a)，以后更新仍不会反弹：其输入已由 V(t)≤V(a) 覆盖。经过 B 个事件，全部当前坐标获得该界；再过 D 个事件，旧历史完全退出窗口。因此

\[
V(a+B+D)\le qV(a),\qquad
H(t)=\max_{t-D\le s\le t,i}e_i(s)/w_i
\le S+q^{\lfloor t/(B+D)\rfloor}M_0.
\]

上游已有这个完整历史证明；本轮核对无额外 +1。q=0 约定 0^0=1。D=0 得公平异步界；同步全更新 B=1,D=0 得 q^t。R=0 时是增量收敛；有共同固定点时进一步到该点；R>0 只给半径包络。逻辑事件数不是墙钟/吞吐保证。只有“无限次更新”而无统一 B 时不能宣称此统一事件速率。[S1]

经典背景核对了 Bertsekas 1983 原作者 PDF 的 §2 Assumption A、§3 命题、§4.1 加权 sup-norm 和 §4.2 P-contractions。显式 B+D/扰动写法按仓库既有证明归属，不冒称是原论文的逐字定理。[P1]

## 2. 切换、共同定点、reset 与时序错配

**各模式各自稳定不足够。** 上游已有

\[
G_A=\begin{pmatrix}0&2\\0&0\end{pmatrix},\quad
G_B=\begin{pmatrix}0&0\\2&0\end{pmatrix}.
\]

二者平方为零、谱半径 0；分别用 w_A=(4,1)、w_B=(1,4)、q=1/2 可证收缩。但交替从 (0,1) 出发有 e(2k)=(0,4^k)。公共 w 若存在则 2w_2≤qw_1、2w_1≤qw_2，要求 4≤q²，矛盾。本轮只复核原代数，不复跑该面板。[S1]

**公共增益不保证共同固定点。** F_0(x)=x/2、F_1(x)=x/2+1 均 q=1/2，固定点分别 0、2。从 4/3 交替执行精确循环 4/3→2/3→4/3。相同模式序列下两条轨迹可以靠近，单条轨迹却不趋于静态点。本轮记录 12 个事件和一次 float64 镜像，镜像差 0；反例的依据是精确恒等式。

**reset 分支导数不覆盖跨边界跳变。** [0,2] 上令 F(x)=x/2+1（x<1），否则 F(x)=x/2。两分支斜率 1/2，却有 2/3↔4/3 周期；对 δ>0，

\[
|F(1-\delta)-F(1+\delta)|/(2\delta)=(1-\delta)/(2\delta)\to\infty.
\]

δ=1/4096 时比值为 4095/2。必须限制到共同分支合法域或把跳变列入扰动/迁移残差。

**两轨来源时刻不同须另计 forcing。** 两条初始历史完全相同：x(−1)=y(−1)=0，x(0)=y(0)=1；同一 F(u)=u/2，B=1,D=1。一条读时刻 0，另一条读 −1，则新差为 1/2，但全部历史同点误差为 0。于是“同点历史误差、G=1/2、R=0”会错误预测 0。

这不否定各自到固定点的异步收敛。成对比较需对齐读取时刻/事件，或用诸如 L|y(τ)−y(τ′)| 的有界项覆盖时间错配。上游已明确要求输入/事件/分支差由扰动覆盖；本轮补显式见证，不声称发现其定理错误。跨 encoder、单位、schema、epoch 的状态更可能不在同一比较域，必须拒绝或适配并证明残差。[S2]

## 3. 近似、量化、权重编辑与迁移

若编辑相对冻结参考映射在整个合法域统一满足

\[
\|\widetilde F_i(z)-F_i(z)\|_i/w_i\le\varepsilon,
\]

且调度、版本与共同增益条件继续成立，可取 R=ε，误差半径为 ε/(1−q)。有限样本残差小不建立全域不等式。编辑后可重新验证共同增益，或统一计入相对参考映射的扰动；无限制在线编辑不能自动沿用旧证书。

本轮精确例子 x_{t+1}=x_t/2+1/8、x_0=0，满足 x_t=(1/4)(1−2^{-t})，趋于半径 1/4 而非理想 F(x)=x/2 的固定点 0。持续小扰动只保证误差包络。

**数值稳定也不自动保持动作。** 在相同 action 集与语义映射下，若每个 action score 相对参考最多变化 η，原最佳 score 与所有其他 score 的间隔 m>2η，才可保证 argmax 不变。η 应覆盖状态误差经 readout 放大及 readout 参数编辑，不能只用隐藏状态 ε。没有 margin 时任意小扰动也可翻转动作；保持动作亦不证明任务收益提高。

exact MEM 的恒等坐标增益为 1，不满足整个状态严格 q<1。上游将它视作另有不变量/界的记忆子系统；记忆写入、地址、拒绝/reset 分支变化须另证或预算，不能为满足公式擅自加入遗忘。[S2]

### 最新 morphology 推导复核

阶段 k 定义 L_k=B_k+D_k、c_k=q_k^{⌊N_k/L_k⌋}。对带符号矩形数值迁移 T_k，

\[
a_k=\max_i\frac{\sum_j|T_{k,ij}|w_{k,j}}{w_{k+1,i}},\quad
b_k=\max_i\delta_{k,i}/w_{k+1,i},
\]
\[
M_{k+1}\le[a_kc_kM_k+a_kS_k+b_k-S_{k+1}]_+
\le p_kM_k+d_k.
\]

绝对行和是精确加权诱导范数；不能靠符号抵消缩小。p_k=a_kc_k≤ρ<1、d_k≤d* 时，
M_K≤ρ^KM_0+(1−ρ^K)d*/(1−ρ)。
阶段内还需 S_k 统一有界；固定物理单位稳定需权重统一有界且坐标语义可比较。单次 a≥1 可由足够驻留抵消。[S2]

所有新历史槽必须来自已覆盖的旧历史，reset/量化/未表达差分进入 δ。实际检查器只接受 D_new≤D_old、同年龄映射并逐条处理 pending message 的 discard/rebind。它不能认证真实队列清单完整性、网络 fence 或无限未来公平性。上游 15 项 Colab 结果只资格化这个有限检查范围。[S2][S7]

## 4. HIA 的实际作用与边界

最新 radius-switch 是 26-op 六词 u64 纯算术候选：

\[
N=[\lceil AH/65536\rceil+b-S]_+.
\]

quotient、side 是不可信见证，通过 checked subtraction 验证 floor 与次序。令 L=2^40−1、Q=65536；A≤2^20，H,b,S≤L，z≤2^44−1，则 AH≤2^60−2^20，zQ≤2^60−2^16，有效 z≤16L，U,N≤17L=18,691,697,672,175<2^45。这些范围内 wrap 中间算术不实际回绕。返回值可能超过下一次 40-bit history 输入域，必须重查。已用 Python 任意精度整数复算界并核对上游记录，原含大整数的 JSON 未经 JavaScript Number 重序列化。[S3]

半径向上量化必须明确换成更宽的参考半径 S̄≥R/(1−q)；N=0 不表示物理误差归零。两调用组合选定量化系数 α=A/Q、χ=C/Q 后，
N≤αχM+d+η，η<α+1≤17 个整数单位。
这个小于 17 只涵盖两次算术上取整，不涵盖系数量化、模型、真实输入预算的误差。

本轮取 a=1、c=131071/131072，原 ac<1，但 A=⌈Qa⌉=Q、C=⌈Qc⌉=Q，量化后 αχ=1，整数上界从 1 永远保持 1。因此要重查量化后的收缩余量；这是原说明的精确实例。

已有 19-op affine 的 17112 例使用独立 u64 interpreter，但期望值复用 builder Fraction spec，不能称两个独立规格。最新 26-op 的独立 oracle 改进了这一点；已有 21087 例仍是本地解释对照，native_admitted、native_executed、agentd_qualified、universal_equivalence_proved 全 false。原 affine 原生尝试记录的 UNKNOWN 与过长请求被拒不能改写为成功。[S3][S8]

HIA 可用于有界整数算子、ABI、编译/解释与以后真实 native qualification；不会从算对标量上界自动产生真实 circuit 的增益、队列、owner、收益或全系统 RSI 证明。

## 5. Typed journal / Agentd 接线核查

CellOwnerJournalReadbackV1 已泛化到 typed kernel，用共享锁、原独立 witness 与完整 replay，并检查 witness 当前性。它是不授权推理/修改的观察；共享锁排斥 writer，不能作为运行中另开的学习 owner。

witnessed_sparse_eligibility_history(&mut self, queries) 复用真实历史查询，保留原 CellHistoricalCheckpointV1 并核对 checkpoint digest 与原 receipt；只解包真实 Sparse、role-Sparse、mixed-Sparse。测试包括后续新工作/冷重开仍读原动作状态，拒绝 Temporal/ProgramCell 伪装 Sparse eligibility，拒绝数值 digest 冒充 frame anchor，拒绝 witness 漂移，且不写 journal/witness。这些是实现与测试，不只是计划。[S5][S6]

当前七个对应实现 blob 与 Phase4 基线 babf43ee70f29270bc89db8b8c0dc7796c5d0bf3 一致：

| 代码表面 | 已有内容 | 此路径的剩余缺口 |
|---|---|---|
| producer | AgentdLearningPlasticityProducerV1 调用 runtime handle | Cell 原动作来源仍须纳入 |
| resolver | Arc<Mutex<SparseJournal>> 的 current eligibility、前缀 anchor | 原 run 的 CellSparseHistory、action/source relation 与消费当前性 |
| owner query V1 | objective/artifact/ledger/dataset/generation/参数信号 | Cell header/scope/op/request/exact frame 与 Decision/action 映射 |
| admission/runtime | &DurableLedger 入口，runtime 自持 ledger/registry | 唯一 LedgerWriter 活跃数据及真正 CURRENT 选择 owner |
| population | 私有 journal、witnessed current checkpoint | 同一串行所有权边界调用已有历史资格 API |
| 后续生效 | proposal 组件已有 | 真实延迟 outcome→候选→独立评估→采用→下一普通调用 |

current shared_frame_anchor 可被其他 partition 推进，不能当作过去动作的 exact commit_frame_anchor。checkpoint_monotonic_micros 是 Cell 输入 tick，不能替代 effect/action/feedback 时钟；历史数据 clone 不能提供当前性许可。需要将已有 Cell、Decision、Ledger、Artifact、NDU、proposal owner 接成同一条可复查因果链，不是再造替代服务。[S4][S5]

本轮不重复根线程负责的 posterior R4、projection R3、sparse-head R5。488f 总览/VALIDATION 中 R4 等待终态的表述可能落后于实际终态文件；总报告应以根线程已核对的原始终态为准。

## 6. 本轮新增控制与交付

| 控制 | 精确结果 | 性质 |
|---|---|---|
| B=1,D=2,q=0 | 当前 t=1 归零；完整历史 t=3 才归零 | 已有 B+D 界的边界实例 |
| 不同固定点 | 公共 q=1/2，4/3↔2/3 | 精确两周期；一次浮点镜像 |
| reset 跳变 | 2/3↔4/3；跨界比值无界 | 代数反例、四个精确数值 |
| 两轨异时读取 | 历史同点误差 0，新差 1/2 | 错误 R=0 比较前提的反例 |
| 系数量化 | ac=131071/131072<1，αχ=1 | 收缩余量丢失实例 |
| 持续 bias 编辑 | 精确轨迹趋于 1/4 | 扰动半径可达 |

证明来自明确假设、代数和不等式；有限运行只检查代码与实例，不认证任意神经 Cell 的全域增益、真实调度、用户收益或 RSI。没有扩跑既有面板、训练、推 Git、定时任务或在线遗忘实验。

主目录：/home/qian-qi/work/hepta-circuit-ed6d/。本说明、两份原脚本、RUN_PROTOCOL、RESULTS、EXECUTION、stdout/stderr、源身份、Phase4 比较、上游证据摘要、REFERENCES 和 28 份 upstream 原件由 MANIFEST.json 逐项列字节/SHA256；manifest 不包含自身。

- RESULTS.json：92d6a2cdaf54340d4f818f520f94b6bf5f6d516aba658e05d584e8f6dd3fa9c9
- EXECUTION.json：f2cc1f831872a07c45f4710f12132e36ed0c3fe06756e90d38981162ddcfd161
- independent_controls.py：fe176dda1b1243cf845a26bad9861aa8bd295d225c2615377e7cc0334e2b9f71

## 固定原始来源

所有 S 源固定 488f 提交；本地完整原件与准确身份见 SOURCE_IDENTITIES.json。

- [S1 ASYNC_THEORY.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261229/continuation_7ecbb/ASYNC_THEORY.md)
- [S2 MORPHOLOGY_THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261231/MORPHOLOGY_THEORY_ZH.md)
- [S3 HIA_RADIUS_SWITCH_THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261231/HIA_RADIUS_SWITCH_THEORY_ZH.md)
- [S4 PHASE4_AGENTD_OWNER_BINDING_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261231/PHASE4_AGENTD_OWNER_BINDING_ZH.md)
- [S5 cell_journal_eligibility.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/codex-rs/hepta-neuron/src/cell_journal_eligibility.rs)
- [S6 FINAL_INTEGRATION_TEST.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261231/rust_readback_validation/FINAL_INTEGRATION_TEST.json)，并核对同研究目录 PUBLISHED_SOURCE_READBACK.json。
- [S7 cloud_morphology/PUBLIC_RECEIPT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261231/cloud_morphology/PUBLIC_RECEIPT.json)
- [S8 HIA_MIGRATION_ATTEMPT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/488f4f49a2ad08048acdfdf19df843ce93eea4c5/research/cell_system_review_20261231/HIA_MIGRATION_ATTEMPT.json)
- [P1 Dimitri P. Bertsekas, Distributed asynchronous computation of fixed points, Mathematical Programming 27 (1983), 107–120，作者原始 PDF](https://www.mit.edu/~dimitrib/Distr_Comp_Fixed.pdf)。本轮核对 §2–§4；未使用未取得的 Baudet 论文正文。
