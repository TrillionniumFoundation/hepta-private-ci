# 显式特征增长：新增有效行为坐标，而不是消耗 gauge

日期：2026-12-29。独立 CPU 小实验已完成；本目录没有修改 v3 的 17 个冻结 Python 文件、原权重或既有证据。

## 1. 结论

新增行为可以与旧域保护并存，但需要扩展有明确信息来源的特征。旧全部算子已锁定时，增加同一算子内部的 base/delta 参数不能创造行为容量。本实验采用显式 profile gate：新增特征在整个旧输入域恒为零，在新的、有类型的元数据输入上才非零。

实际进行了两次增长：26→27→28 维，参数数 1,144→1,188→1,232。第一次增加“观测年龄超过两秒时观察”，第二次增加“动作耗时界超过剩余时间时等待”。旧算子全部系数保持，后一次也完整保留前一次算子。

元数据由调用方提供，规则由人明确规定。本实验不声称自主发现知识、学习视觉语义，或优于同信息的简单 if 规则。它验证的是有效参数增长、保护条件、显式迁移及 HIA 读出兼容性。

## 2. 来源、协议和实际权重

父模型为 qualification_v3/adopted，model_id：

    4b05deb1f1babdd4f7cb06c2ddcbca160cbf4e7636df0870d9751d7a84d3558e

运行入口：

    cd /tmp/hcsn_85cbbb4d4f72/feature_growth_probe
    OPENBLAS_NUM_THREADS=1 python run.py --output 新目录

run.py 在构造和评估前写出 protocol.json，固定规则、网格、反例、父权重、17 个父源码摘要和实际执行脚本摘要；结束时重新检查。依赖是现有 Python、NumPy 与 v3 已用的 SciPy 模块，没有安装新依赖。

主要证据：

- run_v1/protocol.json、result.json：固定协议与实际结果。
- run_v1/freshness-model/weights.npy：全部 1,188 个系数。
- run_v1/timing-model/weights.npy：全部 1,232 个系数。
- run_v1/parent-weights.npy：父模型真实系数副本。
- 两个 equations.npz：实际坐标约束、目标和物化场。
- evaluation-traces.json：旧任务、新规则和负例的完整数值记录。
- independence-witnesses.npz：相同旧物理观测所产生的独立新方向。
- negative-control-weights.npy / negative-control-equations.npz：故意失败、未采用的反例。
- exact_bounds.json：对实际 F64 系数的精确有理数分数间隔核对。
- hia_readout_v1/：另一次仅读出核的实际原生调用与比较证据。

本目录的 runner 依赖父 v3 冻结实现及原始载入路径，不声称是脱离父实现即可运行的独立通用框架。

## 3. 全旧输入域保护的充分条件

旧特征 \(\phi(x,h)\in\mathbb R^d\)，读出 \(y=W\phi\)。增长为

\[
\widetilde\phi(x,h,c)=[\phi(x,h);\psi(x,h,c)],
\qquad \widetilde W=[W,A].
\]

若旧状态生成器不变，且有可检查的合同保证

\[
\psi(x,h,c)=0\quad\forall(x,h,c)\in D_{\rm old},
\]

则

\[
\widetilde W\widetilde\phi=W\phi\quad\text{在整个旧域上成立。}
\]

旧可达特征空间 \(S_{\rm old}\) 被嵌入 \(S_{\rm old}\times\{0\}\)。本实验保护更强的超空间 \(\mathbb R^d\times\{0\}\)，直接固定全部旧坐标；不需要从有限样本推断真实可达空间。

同一个旧物理观测若因新元数据不同满足

\[
\widetilde\phi(x,h,c_1)-\widetilde\phi(x,h,c_0)=e_{d+1},
\]

则新方向严格在旧保护平面之外。实际保存的两个 witness 分别精确得到 \(e_{27}\) 和 \(e_{28}\)。这不是参数 gauge：新增方向会改变有效输出。

轨迹保持还要求：原动力学/时钟不变，新特征不反馈到旧状态，相同初值或明确迁移，以及相同外生事件历史。动作改变环境后，后续输入可能不同，不能推导闭环任务轨迹也完全不变。

代码对旧域复用父模型的原始运算路径，不改成不同宽度的浮点 reduction。这同时避免将解析上的零更新误写为必然逐位相同的任意浮点实现。


## 4. 两个新增特征与手工规则

原 Event 的五个信号和 dt 不变；元数据使用独立类型。

| 输入 profile | 新增数据 | 特征 |
| --- | --- | --- |
| legacy-v3 | 全部新增字段缺失 | \(z_1=z_2=0\) |
| timestamped-v1 | observation_age_seconds | \(z_1=\mathbf1[age>2],z_2=0\) |
| timed-action-v1 | age、remaining_seconds、action_worst_case_seconds | \(z_1=\mathbf1[age>2],z_2=\mathbf1[cost>remaining]\) |

未知 profile、缺字段、非有限/负值、把 bool 当秒数、向 legacy profile 塞入被忽略的新字段都拒绝。缺失年龄表示保留旧接口语义，不等于判定观测新鲜。

第一次仅在 Decision 与 ActionProposal 增加

\[
q_{\rm observe}^{(1)}=q_{\rm observe}^{(0)}+2z_1.
\]

v3 的原始观察评分为 \(2u-0.5-0.2e\)。当 \(z_1=1\) 时，第一代 OBSERVE 分数在声明的旧特征盒内对所有竞争动作的间隔均严格大于 \(59/100\)。verify_bounds.py 从实际已保存 F64 系数构造 Fraction，确认了两个角色的这个条件界。该分数结论不覆盖 \(z_1=0\)；实际选择 OBSERVE 还受原有 budget=0 强制 WAIT 条件约束。第二代若 \(z_2=1\)，则由下述耗时规则使 WAIT 优先。这是实数域有效系数的精确核对，不是机器码全域精化证明。

第二次仅在这两个角色增加

\[
q_{\rm wait}^{(2)}=q_{\rm wait}^{(1)}+4z_2.
\]

旧 27 列全部保持。当 \(z_2=1\) 时，即使 \(z_1=1\)，WAIT 仍比所有竞争动作至少高约 0.5；实际系数的精确 Fraction 核对确认两个角色的间隔均大于 \(49/100\)。当执行预算不足时 WAIT 优先于过期观测触发的 OBSERVE。原 Event 的 budget=0 强制 WAIT 保持。

第二代的旧域包括 legacy-v3 与 timestamped-v1 的全部合法输入，那里 \(z_2=0\)。更进一步，在 timed-action-v1 中只要 cost≤remaining，第二代行为也恢复为第一代行为。

这些元数据是新增信息。旧基线收到的是投影后的旧输入，不能把结果解释为同信息下模型学习算法更强。

### 坐标编译，不用行为样本拟合

把有效算子转置成 \(T\in\mathbb R^{d\times44}\)，新增零先验行：

\[
T_0^+=[T;0].
\]

以 \(H=I\) 的 CPU HardConstraintField 解

\[
[I_d,0]T^+=T,\qquad e_{d+1}^{\top}T^+=a^\top.
\]

\(a\) 是手工规则列：两个 OBSERVE 系数为 2，或两个 WAIT 系数为 4，其余为零。compile_growth 的输入只有旧算子和新规则列，没有行为案例、标签或推理输出。

第一次场为 27×44，第二次为 28×44；保存了完整 C、D 与解。每个新坐标被写满后，该版本再次没有任意有效输出自由度。持续增长仍需新的有效特征或版本化合同修订，不能声称获得无限容量。

## 5. 有限保护为什么不等于全旧域保护

若只收集有限旧轨迹特征矩阵 \(F\)，取

\[
P=I-F^\dagger F,\qquad\Delta T=PZ,
\]

只能保证 \(F\Delta T=0\)，以及它们线性张成空间内的保护。要对整个旧域保护，还必须证明全部旧域特征都在该空间内，或直接证明新增特征在整个旧域恒零。

一般编辑键为 K、目标残差 R 时，精确可行性要求

\[
R\in\operatorname{range}(KP),
\quad\text{即}\quad (KP)(KP)^\dagger R=R.
\]

这给出可计算拒绝条件，而不是只看“还有多少参数”。

### 实际反例

v3 的 54 个旧事件只使用 \(u\in\{0,0.51,0.6,0.7\}\)。故意定义

\[
\psi_{\rm bad}(u)=\operatorname{clip}_{[0,1]}
\left[
\frac{u(u-0.51)(u-0.6)(u-0.7)}
{0.25(0.25-0.51)(0.25-0.6)(0.25-0.7)}
\right].
\]

它在全部旧事件上为零，但在合法未见旧输入 \(u=0.25\) 上为 1。使用与第一种增长相同的 +2 OBSERVE 权重，旧 54/54 事件动作保持；未见旧域输入却从 ACT 变为 OBSERVE，违反旧行为合同。

对实际旧增广特征做 SVD，数值秩为 12。新单位坐标经旧锚点零空间投影后保持不变，旧锚点残差为 0；它仍然造成上述未见输入漂移。这个“12”只是本组有限事件的数值秩，不能当作整个 26 维模型可达空间的维数。

该反例有真实保存的权重、投影和未见特征，明确标注 admitted=false。它不是建议采用的拟合方法。

另一个拒绝实验把原 26 维整个算子固定，再要求同一旧物理特征给出新增观察评分；等式不可行，编辑被拒绝，场的权重、约束、目标和 generation 均未改变。新增信息与独立坐标才使本方案可行，gauge 无法解决这种冲突。


## 6. 实际结果与计量边界

主 CPU qualification 用时 1.7149420869973255 秒。

| 项目 | 结果 |
| --- | --- |
| 第一代旧域事件逐项保持 | 54/54；状态、旧特征、全部 11×4 输出和动作一致 |
| 第二代旧域事件逐项保持 | 54/54，同上 |
| 两代各自旧任务最终动作 | 各 27/27 |
| 新鲜度规则网格 | 旧信息基线 0/48 → 新模型 48/48 |
| 第二代保留第一代新规则 | 48/48 |
| 可负担耗时元数据保持第一代输出 | 48/48 |
| 新耗时规则网格 | 旧信息投影基线 0/72 → 新模型 72/72 |
| 第一代真实系数间隔，z₁=1 | Decision、ActionProposal 均严格 >0.59；零预算动作门另行适用 |
| 第二代真实系数间隔，z₂=1 | 两角色均严格 >0.49 |
| 没有增长的冲突目标 | 拒绝，原场不变 |
| 原 v3 源码与原权重 | 17 个源码和原权重摘要均未改变 |
| 构造方式 | CPU 等式求解；0 optimizer、0 backward、无 GPU |

检查还覆盖显式迁移、错误前驱/错误 schema 拒绝、状态数组不别名、非法元数据拒绝、零预算 guard、age=2 与 cost=remaining 的严格边界。

独立审阅指出，48/72 是预设元数据网格配置数：两种 stale age 被映射成同一个特征，因此 freshness 实际只有 24 个不同终态特征；timing 的不同超支金额全部映射成一个布尔特征，实际只有 6 个不同终态特征。旧 54 事件有 36 个不同特征。这些计数不能叫作 120 个独立任务或 120 种新知识。新规则实际只有两条。

## 7. HIA 实际读出接入

hia_readout_probe.py 只读复用原 v3 ELF，摘要：

    7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529

没有重编译或改写该文件。探针核对 ELF 与冻结 native.py 身份，复用原 NativeHCSN.readout 的量化、维度及 signed-i64 累加界检查，建立独立只读加载适配器。

固定新协议后，真实执行得到：

- 输入宽度 26、27、28，均为 44 个输出行。
- dense_readout 原生调用 330 次，其他 native kernel 调用 0 次。
- 14,520 项整数与独立 Python 任意精度累加、nearest-even Q24、向零除法参考逐项相等。
- 旧 26 维扩至 27/28 后，4,752 项整数保持相等。
- 第一规则继承到第二代，2,112 项整数保持相等。
- 330/330 次 native 动作与 CPU 参考一致。
- 最大 F64 读出误差 8.112712024388458e-8，低于预固定 4e-5 预算。
- 原 ELF、17 个父源码与全部输入权重文件均未改变。

输入/输出摘要、返回状态在 hia_readout_v1/native_calls.json，逐项整数在 readouts.json。新规则配置在 HIA 上仍为 freshness 第一代48/48、第二代保留48/48、timing72/72。它们不是新增独立任务数量。

**只验证读出核。** 新元数据谓词与这次特征的 HCSN 状态推进没有由该新增探针在 HIA 中执行；未做新一轮完整 GPU、生产 owner 或真实设备资格。不能写成“27/28 维完整模型已经原生化”。

将 age>2、cost>remaining 也编成 HIA 时，必须另定时间单位、量化与边界。F64 秒数与定点秒数在阈值附近不自动等价；可以使用有来源的整数时间刻度，但需独立验证。现有读出核兼容性不替代特征语义精化证明。


## 8. 接入当前 stem 的最小 API

### 8.1 有版本的 feature growth profile

新增独立 FeatureGrowthSpec / FeatureExtendedStem，不改冻结 v3 的 26 维 FEATURE_NAMES，也不把 27 列塞给旧 with_weights。

Spec 至少绑定 exact parent model_id、旧 feature schema、core/arithmetic、角色与修改掩码、新特征名称/单位/输入域/来源/缺失行为/实现摘要，以及旧域零支持合同。新权重与评估协议均绑定这个 schema。

当前探针的 protocol 固定实现源码，manifest 固定父身份、schema 和权重。生产接入时，metadata provider 与实现身份必须由真实 owner 固定，不能由模型自行声称可信。

### 8.2 显式提升约束维度

建议接口：

    propose_feature_growth(parent, spec, explicit_coordinate_rules)
    qualify_growth(parent, candidate, domain_certificate, old_and_new_cases)
    migrate_stateless_growth(old_state, exact_source, exact_target)

新场以旧参数加零列作先验，通过明确的嵌入映射提升全部旧约束。本例全算子保护对应 [I_d,0]。不能删除旧约束或重命名旧域以制造通过。

检查实际参数前缀与新列；新特征若仍在保护空间或目标矛盾，拒绝。提案、候选和采用同时绑定 feature schema，不能仅比较相同的 b/a 状态维度。

### 8.3 状态和消费者同步升级

本例新特征无状态，物理 core 不变，可以复制 b、ready、memory、clock，但必须显式迁移到新身份。代码已拒绝旧 state 直接传入新模型，并检查 immediate predecessor 与无别名复制。当前只有完整权重保存与进程内迁移验证，没有新增生产 owner 冷恢复或持久采用资格。

26→27/28 是特征接口改变。应使用新的 feature provider/schema 和 encoder_generation，确保旧 run 固定旧 encoder/head，新 run 使用明确后继；不能用 weight-edit generation 替代 encoder_generation。

现有 HIA dense kernel 已实际执行扩展权重。下一最小接线是版本化特征 provider、相应宽度的 CellHead/Population 导出及显式状态迁移。Agentd、journal、owner/selector 与 next-use 仍要按已有接入设计验证。

### 8.4 对下一轮分化与自编辑的意义

两列只作用于 Decision/ActionProposal，另外九个角色在新域也保持原算子。其他细胞只有在获得新的有效特征与明确合同后才增长；每次记录保护哪个旧域、允许在哪些新输入上变化，以及独立新方向的见证。

它解决的是“旧算子全锁定后如何诚实添加有限行为”的接口与线性可行性问题。它没有解决语义特征如何获得、自主规则发现、全成本净收益或器官闭环 RSI。真实 timestamp/cost 元数据的生产接线是明确下一步，尚非既成事实。

后续应保留同信息的符号规则对照。没有这项对照，不能以48/48或72/72声称权重方案优于更小的显式程序。






