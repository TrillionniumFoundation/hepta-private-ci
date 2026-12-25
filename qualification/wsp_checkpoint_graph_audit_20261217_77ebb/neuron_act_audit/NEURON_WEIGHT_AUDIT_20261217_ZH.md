# Hepta Neuron 权重编辑代码与数学审计

## 1. 固定源版本与本次工作范围

本次通过 GitHub API 读取的 `hepta-private-ci/main` 为
`07c9e395975298ac25d63885cd376c6a5548d489`。该提交相对于本地只读副本
`215ae819345d0211b512edcbfbe59a03176ee4b8` 只改动三个
`codex-rs/hepta-runtime/src/cell_split*` 文件。以下 Neuron/WSP 内容因此与本地
副本一致；重点文件另外经 GitHub 按完整 commit 读取核实。

本次完成源代码审计、精确 first-hit 机制独立复算，以及冻结 affine head 的
可修复性诊断实现。下文合成机制数值不作为 HeptaTrader 的收益。随后已恢复真实历史 ACT 字节，主代理也通过 Mac 读取了 pocket4 实时服务与配置；当前 checkpoint 和主实验另有独立记录。

## 2. 现有代码比“只有解析算子”更完整

| 模块 | 已有实现 | 能证明或执行的具体范围 |
|---|---|---|
| `hepta-neuron/src/weight_edit.rs` | source-bound frozen affine compiler | 对冻结特征的有限输出约束求最小 Frobenius 范数编辑；数值秩、残差和 edit norm 检查 |
| `hepta-neuron/src/head_learning_contract.rs` | Q24 head 统计合并契约 | encoder、normalization、target units、objective、prior、generation 与 action IDs 对齐后合并精确整数矩 |
| `hepta-neuron/src/hcsn_qvi.rs` | 166 参数 HCSNQ001 原生 CPU forward | 8 cells、40 active bins、8 refractory-age bins、10 logits；完整 population 与 age queue |
| `hepta-neuron/src/hcsn_shadow_readout.rs` | 七特征 streaming ridge readout | 固定 flow 后仅读取已训练 head；明分 legacy initial-active-risk 与 physical full-population-risk |
| `qualification/wsp_first_hit_memory_rust_20261201` | 三状态联合 first-hit 信息实验 | exact rational 状态别名、信息价值、物理 reset 与新 episode 的区别 |
| `qualification/wsp_analytic_belief_program_20261201/native_belief.rs` | 已知 law 的 interval belief forecast | 公共转移表、完成观测、区间后验；在符号有确定余量时排列终端分数 |
| `qualification/wsp_reset_resolvent_20261201` | M-matrix reset value 比较 | 正对角、非正非对角、正势函数给逆正性及误差包围；不同 boundary frame 必须先处理 transport |
| `qualification/wsp_boundary_transport_20261201` | 坐标 transport 后比较 | 防止直接比较不同自由边界坐标上的状态与价值 |
| `qualification/wsp_exact_policy_guard_20261202` | finite-DAG 精确策略改善 | 非负 edge weights 下逐状态 advantage 门控，exact dyadic 全图值差与 reachability 恒等式 |
| `hepta-control-plane/src/wsp_evidence.rs` | 20 项来源 pin 的 WSP evidence | 同时绑定 model/container/candidate/restoration/result/law/cohort/legal/state/lineage/actions/experiment/candidate set |
| `hepta-control-plane/src/wsp_context.rs` | 有来源的 NDU 效用语义 | 支持 absolute/relative affine 和 absolute clipped affine，未知 normalization 明确拒绝 |
| `hepta-control-plane/src/wsp_pricing.rs` | 分离物理资源与效用定价 | inference、dispatch、一次性摊销三类成本；区分 declared scenario 与 calibrated interval |

这些是当前 Rust 代码与资格实验，不自动代表 live MCP 已连接全部组件，也不构成
完整 HIA native 实现。新的子系统应复用这些已有边界与数学事实，避免再建立一套
意义不同的 checkpoint、event、NDU 和 rollback 定义。

主要来源：

- [冻结 affine 编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07c9e395975298ac25d63885cd376c6a5548d489/codex-rs/hepta-neuron/src/weight_edit.rs)
- [原生编译器历史验证与真实 fit53 故障](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07c9e395975298ac25d63885cd376c6a5548d489/qualification/wsp_mechanism_edit_20261208/native_compiler_validation/README.md)
- [NDU 数学和学习契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07c9e395975298ac25d63885cd376c6a5548d489/docs/learning/NDU_FBSDE_SPEC.md)

## 3. 第一优先级是区分“错误权重”和“丢失信息”

令真实可用历史为 H，冻结表示为 z=φ(H)，目标动作价值为 Q(H,a)。在同一信息
与资源口径下，历史最优值与表示最优值之间有

```
E[max_a Q(H,a)] - E[max_a E[Q(H,a) | z]] >= 0.
```

这是 max 的凸性与条件期望给出的 Jensen 差。若同一 z 内存在具有正概率且最优
动作不同的历史，差可以严格为正。任意 head 权重修改只能改变 z→action，无法
恢复 φ 已经丢掉的 hit history、refractory age 或信息观测顺序。

平方损失也有对应不可消除项：使用 φ(H) 的任意预测器，相对于使用 H 的条件均值，
最小额外风险为 `E[Var(E[Y|H] | φ(H))]`。这是诊断表示不足的依据，不是要求完整
历史一定进入全部推理路径；可以用 sufficient event state、适当 belief state、age
measure 等结构化低维状态替代。

### 本次独立精确复算

使用仓内声明的对称二状态 CTMC，间隔 s=ln(2)，终点 t=2ln(2)，任务为判断此前
是否曾到达状态 1。用普通二状态转移和 no-jump probability 独立构造事件 atoms，
枚举 20 个 deterministic information policies × 两种 READ cost，共 40 个策略。

| 机制 | 精确 signed reward |
|---|---:|
| 直接把 endpoint sign 当 ever-hit | 7/16 = 0.4375 |
| 保持 collapsed endpoint 表示，只改任意 terminal decision | 上界 1/2 = 0.5 |
| 保留 joint event history 后的最优 terminal decision | 23/32 = 0.71875 |
| joint history 的 READ 前信息价值 | 7/32 = 0.21875 |
| READ cost=1/8 的全策略最优 | READ，19/32 = 0.59375 |
| READ cost=1/4 的全策略最优 | SKIP，1/2 = 0.5 |

两条当前 endpoint 都为 0 的历史，其 event posterior 分别是 9/25 与 1。这个例子
严格展示了单纯 head edit 的上界，也展示了把“更准 posterior”送入正确 continuation
control 后，最优动作随读取成本变化。代码与结果在同目录的
`verify_mechanisms.py` 和 `mechanism_results.json`。这不是实际 checkpoint 消融。

实际 checkpoint 应执行的针对性诊断是：冻结 encoder，按实际可观测信息生成
feature dump；比较 φ 与增补 event/age/history 后的独立预测能力；用留出的后续
轨迹评估条件残差，不用训练集上可分离程度代替 state sufficiency。

## 4. 各个模块的权重级检查与可编译干预

### 状态表示

先记录每个神经块的输入、输出、序列重置点和权重张量名称，再定位作用于目标头
的 effective operator。置换、缩放、低秩因子分解的 gauge 自由度使单独某个神经元
权重大小无法直接代表重要性。应使用同一输入、同一 logits/decision、同一物理单位
下的干预变化。

对已证明表示足够的 affine 部分，可以直接编译修复。对缺失的 event/age state，
优先写入解析 state update 或增加已定义通道，再比较预算一致的 head 修复与训练。

### First-Passage / Reset

`event_filter.rs` 已明示联合 schema `[unhit0, hit0, hit1]`。物理 reset 把 hit1 的
物理状态搬回 0，却保留 event flag；只有新 episode 才重新定义事件历史。连续模型
还要区分 active law、refractory-age queue 与 escape ledger。

因此，若真实 checkpoint 缺少历史变量，直接增大 reset bias 不能构成数学修复。
若变量存在而读出遗漏，则可以对相应 affine feature 编译权重修复。自由边界变化
会改变网格坐标，必须 transport 或重新生成状态，不能只在旧状态上替换 boundary。

### Call / Put 双通道

当前 `WeightTargetV1` / `WeightDecoderV1` 已提供重要的事件类型检查：

| 目标 | 合法输出约定 |
|---|---|
| EndpointSign | 1 logit，complementary Bernoulli |
| FirstHitSide | 3 outputs，必须包含 survival/no-hit |
| EverHit | 2 independent Bernoulli 或 4-state joint |
| Continuation Q | 1–16 affine outputs |
| NDU value | 1 affine output |

上下 first-hit side 在同一停止规则下互斥，但保留 no-hit 才完整。上下 ever-hit
可以先后都发生，不能强制两者互补。解析 Call/Put 的值也不能未经 payoff、horizon、
discount 与 event 定义检查，直接当作互补概率。这是优先于 weight magnitude 的
语义错误检查。

### Belief

已知 generator / transition 与 observation law 时，belief 可以通过解析 Bayes
filter 更新，并直接编译到固定电路；未知 law 时需要校准或识别，不能把错误 law
上的精确解当作真实改善。应分离 observation reliability、transition law 与 readout
calibration 三种缺陷，分别做消融。

仓内 native belief 对不跨 0.5 的后验区间保留原 terminal decision，对有严格符号
余量的行可交换终端分数。它刻意保护 continuation words 与 terminal score multiset；
这能隔离方向错误和置信度校准错误，但不能替代对 continuation 收益的重算。

### Continuation Q

固定 baseline policy π 的动作值满足

```
Qπ(s,a)=r(s,a)+Σ_j w(s,a,j)[Vπ(j)-fee(s,a,j)].
A(s)=Qπ(s,π′(s))-Vπ(s).
D(s)=Vπ′(s)-Vπ(s)=A(s)+Σ_j w(s,π′(s),j)D(j).
```

在 finite DAG 与非负 w 下，如果每个被更改状态的 A≥0，则 backward induction 给
出每状态 D≥0。固定根的 weighted reachability ρ 还给出 `D(root)=Σ_s ρ(s)A(s)`。
这是仓内 exact policy guard 已实现的定理。它允许同时改善多个节点，并不需要逐个
反复训练。但必须用 baseline continuation，且原始模型中的 terminal values、fees、
time discount、legal actions 都必须正确。只比较当前 head 自评的 Q 会产生循环论证。

循环 reset 系统的对应式是 `ΔV=M′⁻¹[Δr+(M−M′)V]`。当 M′ 是逆正 M-matrix，
括号项逐分量非负给出 ΔV≥0。现有 `reset_delta.rs` 通过正势 w 与 `M′w>0` 验证
该性质，并以 outward intervals 包围数值误差。边界坐标变化另有 transport 条件。

### NDU 价值控制

现有 NDU spec 已明确 U、Z 不是参数梯度；一般 recursive NDU 的 total derivative
不能被一个 TD target 或一阶二元策略公式替代。使用已知 finite-DAG 价值模型时，可以
把有保证的 component ΔV送入固定注册的 NDU aggregation；对于有 clipping 的绝对
效用，应先分别正规化 candidate/baseline absolute quality，再求差，不能直接 clip Δ。

`wsp_context.rs` 和 `wsp_pricing.rs` 已有相应接口。下一步最有价值的实现是连接真实
checkpoint replay 与物理成本记录，让 editor proposal、quality evaluator、NDU
selector 使用同一冻结 objective。编辑目标不能同时编辑成功标准。

## 5. 冻结 affine 编辑的可行性与最小修改定理

设 augment features 的 edit 矩阵为 A，目标 pre-decoder 改变量为 T；retention
矩阵为 R。令 N 的列为 `ker R` 的正交基。任何严格保留 R 上输出的编辑满足
`ΔWᵀ=NZ`。因而目标可行当且仅当 T 的每列属于 `col(AN)`。

若可行，最小 Frobenius 范数解为

```
ΔWᵀ = N (AN)^+ T.
```

证明：约束空间是 ker R；在该空间中 N 是等距映射，故最小化 ΔW 的 Frobenius
范数等价于最小化 Z 的 Frobenius 范数；pseudoinverse 给出线性方程的最小范数解。
特别地，若 retention R 满列秩，则 N 为空，唯一可保留所有输出的编辑是 ΔW=0。
不能通过多次随机调权重规避这一结构事实。

本次新增 `frozen_head_diagnostics.py` 按实际 augment feature 输入计算这个诊断，
输出 retention rank/nullity、reachable edit rank、不可达残差及候选 ΔW。验证包含
unconstrained rank-one 最小范数、retention nullspace、full-rank retention 阻碍与
完全相同 features 上相反目标四例，均通过。它使用 float64 SVD，属于数值诊断；
正式编译仍应复用仓内 source-bound 编辑器，真实更新必须以原始 dtype 和原 forward
算术复放。

这里有已经发生过的真实工程教训：20261208 历史 fit53 编辑实验中，编译器 FMA
与原 forward 分开乘加的算术不同，导致本应保护的 32 个 Q 参数 word 发生约 1 ULP
变化；独立 word 检查拒绝了该候选。后来改为原始运算次序，通过历史 205/205
tests。这是原仓记录，本次没有重新运行那 205 项。

## 6. 建议实际 checkpoint 消融矩阵

固定同一 checkpoint、数据时间切分、原始动作/费用/合法集、随机种子和评估程序，
用以下 parallel arms 分离原因：

1. 原 checkpoint replay；
2. no-op patch→restore，要求 word 与输出复原；
3. 同等支持行的 affine closed-form 编辑；
4. 解析 event/belief/state 修复且保留 readout；
5. 仅 readout 修复且保留解析状态；
6. 结构状态修复+head 编辑；
7. 同样 head mask 的 SGD/Adam，以相同数据和计算预算比较；
8. 原训练方案，以质量-总成本曲线比较；
9. 随机相同 edit norm 与 matched-rank edit，排除扰动本身效果；
10. 修复后的 frozen critic guard / full continuation recomputation 分开比较。

质量至少同时记录独立 task outcome、NDU各轴、calibration、old-task retention 与
不同市场/状态区间表现；成本包含 agent inspection、candidate search、probe rollout、
compiler、验证和推理增量，不能只计 patch 的毫秒。跨时间数据用 blocked/paired
evaluation，不将相关行当作独立样本；最终保留集不能反复用于候选选择。

## 7. 仍需真实证据闭合的事项

- pocket4 当前训练 PID、入口、model class、checkpoint 路径与稳定完整字节；
- checkpoint 到 feature/parameter/state/action schema 的真实映射；
- 给定历史 q145–q147 文件的当前位置与当前有效性；本次指定 `/tmp/wsp-q147-reachable-audit-custody-source-5177-v1.py` 在本地 executor 与 h 控制器均未找到；
- 从真实 checkpoint 提取的 edit / retention 特征，以及未参与选择的效果评估；
- 与同预算训练比较的实测质量和全部成本；
- HIA native 编译执行与现有 Rust owner/MCP 的 actual wiring。

可供恢复的历史 locator 来自已读取的仓内 `FINAL_SOURCE_READBACK.json`：
`ai395:/home/qq/HeptaRuntimeTasks/wsp-neuron-edit-3a475058/fit53-harness/src/mcp/weight_semantic/affine_qualification.rs`
和同目录 `src/main.rs`。这些是原始文档记录的位置，本次未验证它们仍存在。

## 8. 追加：已恢复真实 ACT 原字节并完成联合可达性审计

后续在只读历史工作目录发现 parent/source 两份真实 ACT NPZ，共60数组。本次直接核验其SHA、shape、dtype、有限性、manifest，并重构完整2×256 ACT矩阵逐字节匹配原capture。它属于Laya PRICE+ACT图，与Current100k769头、HCSN166、fit53的4324F64图分开。完整推导、输入SHA、计算结果和图映射见 `ACT_CURRENT100K_CHECKPOINT_ADDENDUM_20261217_ZH.md`。

新证据表明，四态source的64列ACT hidden精确rank4但条件数约2835。保留另外三态完整两通道logits时，原0.005相对ACT范数球只允许各态margin增加至多约0.0129–0.0507，连单态+1都精确不可达；fixed-A子族在保留任何另一个非零响应态的margin后全部margin自由度为0。脚本 `diagnose_actual_act.py` 与 `actual_act_joint_controllability_results_v3.json` 可复现。这些是四个既有训练态、末层冻结表示及声明实数算术族的结论，不是新heldout、端到端质量或全域物理FP32认证。

另已独立核验Current100k同54行的经验RMSE/MAE下界推导，以及实际Laya NDU桥：真实训练确实调用原生utility，但其instant是负PRICE Brier。只改ACT且固定PRICE时该请求不变。缺口是效用语义及消费者连通性，不能写成“未接NDU”。原ai395读取超时后，主代理已从ROG取得完整fit53 gzip并核验SHA；本地空的FIXED_CHECKPOINT.json没有被当作模型。
