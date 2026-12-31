# Native HCSN 与 first-passage/reset：逐字段来源审计

状态：SOURCE_BACKED_READ_ONLY；0 native/model/provider、0编译、0训练。
本稿针对当前已取回的固定源码，不覆盖未取得全文的 Python oracle 或整个 HCSN 研究历史。
first-passage 理论与 native Euler/FIFO 两个对象保持独立，不将前者直接贴到后者。

## A0. 直接结论

HCSNQ001 的实际 Model::forward 是确定性的 f64 质量演化：
每 cell 40 个 active 槽、8 个 remaining-age 槽和 1 个 escape ledger，
另有 1 个可学习/反馈 boundary。它没有样本路径的首达时刻，也没有事件 quota。
下边缘质量以 Euler 通量进入 FIFO；旧 age[0] 在新 boundary frame 中 B3 投放。
没有对新发生的命中求 τ，再演化当前 tick 的剩余时间。

另一个真实源码 HCSNPD01 确实实现了确定性 ODE 的解析阈值时间和 reset 后余步演化。
因此“项目完全没有 first-passage/remainder 实现”不成立。
但 PD01 是 24-cell/f32/8-tick 的另一种模型，没有 QVI 40/8/escape law，
不能把其命中公式当成 HCSNQ001 已实现的路径核。

现有 QVI 可以合法继续做固定机器端点目标改善；那不要求连续 Brownian 首达定理。
要声明连续 first-passage/reset 资格，需要新模型合同及相应误差/边界资格。

## A1. 原件身份与读取范围

主原件：
/workspace/scratch/282018167c22/ndu_r372_native_head_colab/source/hcsn_qvi.rs
18313 B，SHA256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28，
Git blob 2494aed61430e9b3b712dd669d8b1e8de253cc67，541 行，全文已读。
UPSTREAM_PINS 与 SOURCE_PINS 中的该身份和实际字节相同。

同目录 capture.rs：4294 B / 7ca3708252675605cde915aaafbf8e3f40b42ab6db64da697c651d5ff72555c4，
102 行，全文已读。HEAD_MENU.json 4101 B / d585a67877db3642ca7966d644492d51049ffccac71da87b52146a5fb3ecf155。
其内容中的 SOURCE_ONLY 是冻结时状态；本审阅不改原件，也不将它覆盖到 Root 后续真实运行状态。

另全文读取本地 hepta-private-ci/codex-rs/hepta-neuron 下：
src/hcsn_pen_phase.rs，7863 B / 3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69；
tests/hcsn_qvi_golden.rs，10005 B / c566e0714ba6d8942f2f81b86e2d1205d969d220b1e523159ac7b624b59a28ba；
tests/hcsn_qvi_trained_predictions.rs，6451 B / b75cf9b2b1e91fe8df17622b85bd1b262b45405474d4d1feb823dba8a6a304eb；
fixtures/hcsn_qvi/{README.md,MANIFEST.json,TRAINED_EXPORT.json} 三原件。
这些文件完整源及各 pin 保存在本包 SOURCE_ARCHIVE.json；这里只读，不再次执行测试。

本轮本地 rg 未找到 tools/hcsn/first_passage_reset_20261229_r2/model.py、
direct_stem_20261227/upstream/model.py、qvi_sensitivity_20261221 或 linear_work_scan_20261228 源。
本地 hepta-private-ci/tools/hcsn 目录本身不存在。
这只说明当前已取回范围缺件，不声称它们不存在于远端或旧 report bundle。

## A2. 逐字段映射

下表 QVI 行号均指 A1 的固定 541 行原件。

| 最小 first-passage 字段 | 实际 HCSNQ001 | 结论及来源 |
|---|---|---|
| t / physical clock | DT=TAU/AGE，TAU=.1、AGE=8；forward 每输入一 step | 只有隐式 tick index，State 无 t。常量行7、17、24，循环305–334 |
| x，单路径距 guard | active[j] 是格中心距离 (j+.5)*SPACING 上的质量 | 没有一个 X_t 样本路径；观察场构造126–145，State363–368 |
| guard 边界 | boundary[cell]∈[LOW,HIGH]，由 sigmoid target 和 relaxation 反馈更新 | b 是移动绝对 boundary，不是事件距零的独立 sample；267–295、501–505 |
| chronological age a | age[cell][0..7] 为 remaining-age/FIFO 质量 | 不是单个“自上次 reset 已过多久”的标量；529–537 |
| event quota n | 无字段、无 admissible reset 次数判断 | event_count 是浮点通量累计，不是 quota；311、318、408 |
| run horizon/budget | inputs.len()，1…16384，结束后 readout | 是本次 forward 的序列/分配上限，不是控制状态里的 budget；11、305–308 |
| first-hit time τ | 无 τ、hit-time density、Brownian bridge 或 within-tick event mark | 529 只有 DT*kill*old_active[0] |
| reset | old age[0]×deposit(b_new) 加入 active | reset location 是常量绝对 RESET=.2，四槽 B3，不是即时单点 r；415–443、533–537 |
| reset 后剩余步 | 无新事件的当前 tick 余时；旧释放质量也不在当前 step 再 drift | active transport 先算，释放后加；512–537 |
| terminal / STOP | 无 STOP action 或 terminal payoff | escape 是 top loss 吸收账本；forward 固定最后输入后输出 logits |
| Brownian randomness | σ、μ 出现在离散 rates；forward 本身无 RNG | 给定 params/input/state 是确定性质量演化，不是模拟布朗路径 |
| joint eight-cell law | 每 cell 单独 marginal；跨层只传旧 boundary | 没有八 cell path copula/shared-noise law；260–261、276–288 |
| fee / recursive NDU | call/risk observations 参与 drive；无 β、h inverse、portfolio control | 这些物理观察不等于本项目其他包定义的全局 NDU；447–479 |
| full encoder initial state | θ[68..75]→boundary→B3 active；age/escape 清零 | 输入没有直接设置所有 state 初值；246–257 |
| downstream readout memory | 四个 upper boundary running sums + tick count | State400 足够单步给定 input，但单独不够恢复完整 forward 的均值 readout；310、327–338 |

“400 state”在此可精确数为 8*(1+40+8+1)。
若目的是完整 forward/output 动态状态，还要带输入游标、四个 accumulated 和归一计数；
若目标含事件费用，还要带完整收费或已完成事件统计。不能省略这些外层状态。

## A3. 实际单步更新次序与正确的离散概率解释

1. step 先验证输入五数 finite、旧 State 合法；未要求输入在有界归一盒。
2. 所有 cell 从同一个旧 boundary vector 算 normalized、observations、drive。
   下层输入 affine；上层读取旧四个下层 boundary，而不是下层的新 law。
3. 每 cell 得到 target=LOW+SPAN*sigmoid(drive)、v=RELAXATION*(target−old_b)。
4. law_step 先设 b_new=old_b+DT*v，再用 relative=MU−v 构造中心漂移/扩散 rates：
   D=σ²/2，right=D/h²+relative/(2h)，left=D/h²−relative/(2h)，kill=2D/h²。
5. 旧 active 质量做一次 explicit Euler：
   内点向左右转移 DT*rate，并保留 1−DT*(left+right)；
   最下槽向 guard 的通量 DT*kill*mass 写入 new age[7]；
   最上槽同样大小的 top-kill 通量写入 escape。
6. 以 b_new 算四槽 deposit，将 old age[0] 释放到 new active；
   old age[1..7] 原样移至 new age[0..6]。新 age[7] 保留刚算的 event mass。

在意向实数常量下 D=1/32、h=1/20、DT=1/80、kill=25，
所以单步 event mass=(5/16)*old_active[0]。
v∈[−3/5,3/5] 时 relative∈[−11/10,1/10]，
right∈[3/2,27/2]、left∈[23/2,47/2]；内点 stay=11/16。
边缘也有非负 stay。对固定 b/v，这定义每 cell 的 49 状态列随机转移：
40 active、8 wait、1 escape。
这是离散 intended-real 合同；f64 字面值、libm、舍入与允许容差必须另作外包围。
escape 在随后 law_step 中保留并只增加 top loss，不返回 active/age；
phase_observations 的 call/risk 求和没有直接 escape 项。
这给出吸收质量账本及局部观察的零直接贡献，不等于已经定义全局 NDU 的 terminal payoff。

从某一步末进入 age[7] 的 cohort，随后七步到 age[0]，
第八个后续步末才投放 active；与原事件被记在步末的时刻相隔 8*DT=TAU。
投放质量最早在再下一步参与 active transport。
这给出明确离散 FIFO 时序，不给出该 tick 内真实首达时刻。
不能将其称为“τ 命中后在同一 tick 精确走完 d−τ”。

本地 golden 测试源 reset_uses_new_frame_and_age_is_full_fifo 已显式断言：
old age[0] 的 release first moment 在新 frame 对应 RESET；
age[7] 按完整 FIFO 移动后释放。该测试保护上述离散语义，
并没有在证明 Brownian hit-time 核或固定事件 quota。

## A4. 不能以机器 validate 代替实数 probability theorem

State::validate（375–392）容许每个 active、age、escape 元素低至 −2e−14，
且总质量误差≤1e−9。boundary 同样容许 LOW/HIGH 外 2e−14。
这是一种浮点接纳容差，不是 p≥0、sum p=1 的精确概率声明。

forward 的 minimum_probability（320–325）只扫 active 和 age，未扫 escape；
mass() 则包含 escape。不能将该单一输出解释成完整 49 状态最小值证书。
这不等于已观察到了负 escape；本次不跑模型、也不捏造反例 trace。
如需严格概率 law，可另导出包含 escape 的全状态外包围，
说明是否进行有证误差的投影/修复；静默裁剪归一会改变当前模型。

deposit 注释中的 normalized 是浮点 partition 修正。
完整四槽实数 B3 拼接可 C²；floor 索引本身不证明整体非 C²。
与之相对，QVI 离散图的可微性不能自动延伸到 Brownian first-passage 或 PD01 的内部电压 reset。

## A5. 真实初始化、参数块与 anchored 区别

native 166 参数块：

| 索引区间（半开） | 作用 |
|---|---|
| [0,20) | 下四 cell 的 4×5 input embedding |
| [20,28) | 八 cell bias |
| [28,44) | 两通道 gains 的 softplus 原值 |
| [44,52) | 自身旧 boundary 权重 |
| [52,68) | 上层对旧下层四 boundary 的 4×4 权重 |
| [68,76) | 八 learned initial boundary |
| [76,156) | 8×10 feature-major readout |
| [156,166) | 十个 logit bias |

from_parameters 只要求参数 finite、转换后的 gain 正且 finite。
input 接口是 externally normalized 五特征，源码不做任何输入 transform；
“normalized”名称不能替代完整输入范围或 encoder 导数域证明。

initial_state 将 b=LOW+SPAN*sigmoid(θ[68+cell])，
并设置 active=deposit(b)，age=escape=0。每次 forward 都重新初始化。
因此改 initial-boundary 参数会同时改变 b 与初始 active 分布；
不能只把 θ[68..75] 当一个孤立边界偏移。

最后十 logits 只读冻结/当前 features 与 readout，head 不反馈到 body。
TRAINED_EXPORT 中 anchored 训练映射是
W_eff=W_prime/scale，offset_eff=offset_prime−phi_theta(anchor)@W_eff。
native 166 个 folded 参数并没有保存每次 body 变化后重算 anchor offset 的功能。
固定 native folded head 改 body，是合法的另一个 native endpoint 问题，
但不等于原 anchored 训练坐标中的 θ 更新。
当前 single-model trained_raw 路线避开了该 folded-map 混同。

## A6. capture 的实际可观测范围

capture.rs（全文 102 行）固定六个输入、四组80tick和两组16tick，
每个 endpoint 调 Model::forward(..., TraceMode::Omit) 六次，共352 ticks。
记录 parameters/input/features/logits 的 f64 bits、成功次数及失败 partial tick unknown。
它没有保存 State、age、escape、event_count、velocity 或 per-tick trace。

HEAD_MENU 明确使用同一个 trained_raw 模型，六等权条件输入；
dev_0000_a/b、dev_1494_a/b 是声明的重复源，不能声称六独立任务样本。
唯一内容数仍须从实际保存 input bits 核验。
其人工 payoff [0,−1/2,−1/2,−1]、β=1/8、δ=1、cost=0、identity h，
及十 logits→两 latent/两个二元 decoder，是另外明确建立的 joint output law 合同。
这是条件 NDU 的均值，不是把六输入混成单个风险 law。

因此当前 endpoint 证书可以基于真实机器 logits 的精确二进制实提升，
但单凭这些 capture 不能恢复真实触边 τ 或补齐未保存的 FIFO/escape trace。
拟议 body poll 由 initial_actual_peer 独立负责；本审计不新增候选或重复该菜单。

## A7. HCSNPD01 已实现的另一种首达

本地 src/hcsn_pen_phase.rs，行140–218：
每次 predict 清零24个 voltage、filtered、sum/output；只收8个x/y输入点。
每个 .2 长度步先固定 drive=.15+1.7*sigmoid(signal)。
实数意向 dynamics 为 dV/dt=drive−V，
free=drive+(V_old−drive)e^(−.2)。

若 free≥.5，代码行185 求 remainder=.2−log[(drive−V_old)/(drive−.5)]；
然后 V_new=drive*(1−exp(−remainder))，
filtered 在整步衰减后再加 exp(−remainder)，并将 spike_count 加1。
这正是同一步的解析 hit-time、reset V←0、余步流和事件脉冲衰减。

在实数域 V_old∈[0,.5)、drive∈(.15,1.85)：
命中分支有 drive>.5、τ∈[0,.2]。
reset 后最快再达阈值的时间是 log(1.85/1.35)=log(37/27)>.2，
因为 exp(.2)<1/(1−.2)=5/4<37/27。
故每 cell 每步至多一次事件，8×24使 spike_count≤192。
这是源码所用有界 ODE 模型的纸面不变量，不是 f32/libm 全域机器证明。

PD01 没有 Brownian σ、随机核、FIFO age、事件 quota 或上述 QVI 49态质量。
它使用不同的模型格式 HCSNPD01、16 raw coordinate bytes、f32 表插值/FMA，
且原注释明确 class tie 附近可能与 ATen 不同。
其内部 voltage 有 reset 跳变；不能仅靠 if/floor 判断最终 readout 的整体光滑性，
也不能把这段 ODE 公式插回 HCSNQ001 后仍称旧源/旧菜单同一模型。

## A8. 最小可实施改动：先区分语义层级

L0，保持现有 forward：
新增外部语义回执，不改166参数或算序。
准确声明 Euler/FIFO end-tick、per-cell marginal、无hit-time mark、无event quota，
保留 raw DT bits、tick index、源/模型/input pins、完整 readout accumulator 合同。
这能关闭“字段含义未知”，不能关闭连续首达资格。

L1，加法式可观测接口：
以已有 public initial_state/step/State/Step 逐步记录旧/新全态、旧 age0、
新 events/age7、new-frame deposit、escape增量、v、rates/stay 的捕获身份，
并新增 min_full_marginal（含 escape）与误差包围字段。
原 minimum_probability 的含义/字段不暗改。
若已有合格完整 trace 或原 fixture 可复用，应先 saved-only 接合，避免重复新模型调用。
当前 TraceMode::Omit endpoint 原件本身没有这些数组，不能重建。

L2，若真的要套 first-passage 值模型：
必须新定义含 quota/terminal payoff/clock/cost 的状态及 transition。
有限事件预算不能只在输出 event_count 上附一个阈值；
它需改变后续允许 reset/terminal 行为，或明确保持原无限quota有限序列模型。
连续 Brownian/moving-boundary profile 还需真实首达时间/位置核和余步处理，
与 Euler/FIFO 分开命名、单独误差资格；固定 dt=.0125 不能直接充当 dt→0 的一族。

L3，保持当前实际 endpoint 目标：
body 更新改变76参数，完整调用同一个 native forward；
head/input/payoff/weights固定，精确 endpoint NDU包围判正即可。
这条证书不需要 whole-body Hessian 或连续首达定理；
它证明本次机器端点、固定人工目标上的提升，不宣称路径/全局最优/语义泛化。
已向 body peer 共享本稿的具体物理限制，分工不重复。

## A9. 验收合同

本包 PHYSICAL_INTERFACE_CONTRACT.json 与 ACCEPTANCE_CASES.json 给出具体必填字段、
可复用原件、拒绝条件和范围。它们是可审的接口/验收输入，不是运行结果。
其中 continuous-first-passage=false 是当前源的肯定结论，不应作为一个“待测后可能通过”的字段。

最关键的拒绝边界：
- 将 event_count 当整数事件quota、将 age[7]当实际 elapsed age；
- 用旧 frame 投放、把刚发生event或刚release质量再推进当前步；
- 用 TraceOmit 输出重建未保存 τ/trace；
- 把分开8个marginal当唯一joint portfolio law；
- 将 tolerated negative mass 当精确概率；
- 把PD01余步公式或anchored-training-map自动套在QVI native参数编辑；
- 省略完整 readout mean accumulator、输入游标或实际费用。

本审计没有发现“必须停掉固定 native endpoint 研究”的源级理由；
它明确划出了该研究已经可证的机器目标和尚未建立的物理/语义提升之间的接口。

