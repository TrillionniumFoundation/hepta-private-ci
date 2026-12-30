# 8cd860 联合 encoder／actor 梯度参考源：独立完整同行审阅

## 1. 结论与固定身份

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY_FINITE_AFFINE_GRADIENT_REFERENCE。** 在本包明确声明的有限 affine-data DAG、固定拓扑／policy／mask、严格正且归一化的参数盒概率、固定费用和正 q 值域内，没有发现必须修改四个新数学模块才能成立的确定数学或源码错误。q/g 两条链、共享参数累计、reset 不折扣、两种不同代数的方向导数、Q96 根区间以及统一 FD 余项均有相应依据。

这个结论不授权直接派发本包。它没有完整运行载体、正式 normal、完整保存 reader 或真实 400state／encoder／actor VJP adapter。源码中的 `actual=null`、`whole_saved_reader_admission=null` 和各未资格字段必须保持。有限参考实验可在补齐独立新载体、保存消费者和预注册负控制后进入根审；真实 DS 联合训练还有第 9 节列出的具体接口缺口。

两项文稿定位错误已确定，不影响数学和现有源码执行：`ds_value.value_row` 应为 `ds_value.one_class`；`aggregate` 是 `ds_value.evaluate` 内的局部函数，不是模块级 `ds_value.aggregate`。另有一项范围措辞宜收窄：参考源允许 leaf 的 affine offset 随 θ 变动，但非 leaf 费用 offset 被显式固定。完整勘误在 `LOCATION_ERRATUM_ZH.md`，原冻结文件未改。

| 固定对象 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 5,541 | `8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486` |
| SOURCE_ORIGINALS.zip | 89,902 | `4cf21af1dce9f6d24724811d8080b3168101b7596ccc7992a439bbec4432a5ff` |
| THEORY_ZH.md | 18,847 | `19a06f1949ff4b5efd883cabd53055b40d5a5f47cad6e4292e542f234d1acd69` |
| jg_interval.py | 2,493 | `cb4757139f5a42005e7b73d7723fbb1512c4a41e797ba6ab0de863123fa2ed5d` |
| jg_reverse.py | 14,373 | `eb8669410a975ed0a1f64a1e0c8d64ac549f1a73043ed3d6e097fb90f9c27d59` |
| jg_directional.py | 11,394 | `172f80214432cc57a61ed61f0f90c189e2e0661f0d671a18bf531026a20fbe84` |
| jg_local_interfaces.py | 4,006 | `2eede2ed295ece6ef4d9fc65a906ca4b84fdbea685a72f6237dba2da98c6837b` |

源位置：`ndu_theory/ndu_joint_encoder_actor_gradient_v1`；交付位置为同级 `_delivery`。本报告只绑定上述身份，不包含未来修改或运行结果。

## 2. 实际审阅范围及方法

全文读完 THEORY、四个新模块、IMPLEMENTATION_CONTRACT、FUTURE_EXPERIMENT_CONTRACT、REFERENCE_INPUT、README、作者自审和全部交付元数据。四个活跃模块合计 32,266 B。完整静读 11 份当前来源：`ds_value`、`dsr_value`、`jw_law_risk`、`jw_four_law`、`jw_adjoint`、`jw_projection_bridge`、`ds_mix`、`ds_transition`、`ds_contract`、`four_modal_law`、`ds_generate`。另外两份历史理论本次只核全字和原路径身份；不把作者 READSET 的全文声明继承为本次新全文审阅。

所有 26 payload 加 manifest 共 27 源 ZIP 成员，以及 delivery ZIP 的全部 7 成员，均完整读取、比对长度／SHA／CRC／EOF。15 个 Python 文件只做 AST；四个新模块无候选顶层调用，活跃导入闭包为标准库与本包 `jg_interval`。13 份 provenance 与 READSET 中的当前原路径全字相同。完整 active view 的 7 段也与原文件逐字一致。

静态元数据共 253 项关系通过。这些计数证明本次读的对象和依赖身份；不替代下文的数学审阅。核验脚本最初误将 active view 的 `END FILE <path>` 分隔符假定为空白，失败和原脚本已保留于 `verification_provenance/`；改为验证实际固定分隔符后完整通过。该错误属于本次审阅脚本，不属于被审源码或候选运行。

**本任务执行数：项目函数 0、候选／FD／checker 0、模型／native 0、H 0、Git 0。** 本地只做普通文件字节、JSON、AST、归档和结构计数。没有导入任何被审模块。

## 3. 风险行全梯度与概率约束

### 3.1 q 与 g 的角色正确

令 \(m=\sum p_i v_i\)、\(d_i=v_i-m\)、\(s^2=\sum p_i d_i^2\)、\(S=\sqrt{1+s^2/h}\)，且 \(\sum dp_i=0\)。独立展开可得

\[
dm=\sum_i p_i\,dv_i+\sum_i v_i\,dp_i,
\qquad
d(s^2)=2\sum_i p_i d_i\,dv_i+\sum_i d_i^2\,dp_i.
\]

对 \(G=m-h\beta(S-1)\)，所以

\[
dG=\sum_i p_i(1-\beta d_i/S)\,dv_i+
\sum_i\left(v_i-\frac{\beta d_i^2}{2S}\right)dp_i.
\]

THEORY 式 (3) 的 q 是子值种子，g 是 law 的切向余切。`jg_reverse.py:177–184` 分别把 \(\lambda\gamma q\) 接到孩子、把 \(\lambda\gamma g\) 接到各 affine p Jacobian，未交换这两条线路。`jg_directional.py:177–188` 从原始二阶矩单独构造同一总导数，没有导入 q/g 或第一条区间实现。

g 的常数 gauge 与 raw weight／softmax 链也正确：归一化正权重给 \((g_i-E_pg)/Z\)，固定温度 logits 给 \(p_i(g_i-E_pg)/T\)。`jg_local_interfaces.softmax_seed:54–61` 实现后一条线性映射。它接收的是已绑定的精确概率；它没有实现或验证实际 exp／logit→p 的机器计算。

现金平移给 G+c、q 不变、g+c；\(\sum q=1\)。固定 p,v 时的 \(\partial_hG=-\beta(S-1)^2/(2S)\) 与 \(\partial_\beta G=-h(S-1)\) 正确。当前源码没有将这些效用参数或温度列为可训练 owner。

### 3.2 正 q 值域和零支持的边界准确

在共同盒 \([L,U]\)、宽 D 下，\(|d_i|\le D\)、S≥1，因此

\[
q_i\ge p_i(1-\beta D).
\]

βD<1 保证正支持坐标的 q>0，结合 \(\sum q=1\) 得到保序、常数保持和 sup 范数 1-Lipschitz。当前 flow 的 D=17/16、β=1/2 给 15/32；initial β=1/4 给 47/64。原源码 `jw_law_risk.point:27–58` 也显式要求正概率和正 q。本包没有把这个局部正 q 分支冒充任意现金盒的截断 G+。

THEORY 对 p_i=0 的未截断 G 可行单侧导数说明成立：q_i=0 不意味着 g_i dp_i 可删除，开启方向须 dp_i≥0。**原型解析器比理论更窄**：`jg_reverse.parse:89–95` 和独立路径 `jg_directional:170–174` 都要求整个参数盒严格正支持；当前注册实验不覆盖零支持／支持切换。softmax 机器 underflow 也没有自动获得理论正支持资格。

### 3.3 符号反例复核

对 p=(1/2,1/2)、v=(0,1)、h=1/4、β=1/2，S=√2，g 的两个分量相差 1，而 q 的两个分量相差 −1/(4√2)。因此沿 dp=(−ε,ε)，正确值 ε，错误 q·dp 为 −ε/(4√2)。仅第二 logit 的链给正确 1/4、错误 −1/(16√2)。这不是数值精度或支持切换造成的差异，足以说明 q 不能替代 g。此处为纸面恒等式核对，没有运行负控制。

## 4. 十六原子、共有状态和 exposure actor

### 4.1 原联合 law 与新局部 VJP 对应

`jg_local_interfaces.law16:13–39` 的位顺序 T/A/I/V、MSB-first 十六原子、六对索引和系数 (−1/2,−1/16,…,−1/16) 与冻结 `jw_four_law`／`four_modal_law` 一致。对

\[
P_b=B_b\left(1+\sum_{a<b}c_{ab}(b_a-u_a)(b_b-u_b)\right)
\]

其 u 导数包含两项：B 的乘积导数，以及所有中心因子 z 的导数。源码没有因 c 固定而丢掉后一项。ΣP=1 及全部 du／dc 列和为零均有解析根据；代码还作逐列精确等式门。

在 u∈[1/16,15/16]，\(|z|\le15/16\)、\(\sum|c|=13/16\)，故修正因子至少

\[
1-\frac{13}{16}\frac{225}{256}=\frac{1171}{4096}>0.
\]

B≥1/65536，因而 P≥1171/268435456，与冻结 law 的正支持下界相容。`law_vjp:42–51` 在完整 16 个 law seed 后按 (0,2,1,3) 接回项目 T/I/A/V 顺序，没有对模态名称排序。dc 只输出诊断，`coefficients_trainable=False`，未假定 c 任意变化仍可行。

这条局部函数是精确有理 law 接口，不是四个 kernel 的实际 VJP，也不是 340-bit sampler／HIA 执行资格。后续训练要将四个 u 对应到同一次真实 kernel 返回、owner 和 tape，再接入其概率 VJP。

### 4.2 份额通过物理而非伪随机选择进入状态

`exposure_vjp:64–75` 对同一 held=Σα_m d_m 给 drive 余切 α_m ξ 和份额余切 ξ·d_m；softmax α 的 logit 余切为 \(\alpha_m\xi\cdot(d_m-d_{held})/T_a\)。这些是式 (8) 的全链，没有只保留 drive 或只保留 actor 的一边。

实际 `ds_mix.mixed:13–25` 是四个 binary64 乘积和三次固定次序加法，包括零份额；新参考函数明确标记 `actual_RN64_left_fold_reproduced=False`。实数 VJP 不能成为这个 RNE 程序处处的普通导数。`ds_transition.signals:23–52` 在当前 share 应用之前取得 current cache、encoded、reference clocks 和四个概率；`ds_mix.physics` 随后改变实际 16-step 物理和 ActiveStep。故本行 p 没有直接 α 输入，但后继 p 的状态链不能删掉。

current-parent、same-W origin 和 carry 分开：`ds_transition.reset:80–96` 复制本 endpoint origin 的 physical state，保留当前 raw/output，保持预算时钟合同；不能把 reset 误写成重置所有内容，也不能 detach origin 的 encoder 依赖。

### 4.3 全 Jacobian 与原语 VJP 不可重复累计

本包 affine-data Jacobian 已是数据对共同 θ 的总导数；真实 adapter 则应沿实际 state／encoder／actor 原语 tape 累计。将两者一起再加一遍 state 链会重复计数。四模块的实现选择前者，理论明确真实 400state 应选后者；本报告不把 affine-data 正确性升级为原语 Jacobian 资格。

有限 logits 的 softmax 不会逐字产生 TA/IV 的零坐标；连续 actor 与原三份固定 share 必须分开注册。若采用 simplex 投影，其边界 active set／单侧导数也需另有合同。

## 5. 共享 DAG、初始层、费用与接受门

### 5.1 每条来边相加，reset 无折扣

`jg_reverse.parse:59–64` 要求 child-before-parent 和有限深度；`reverse:162–191` 按逆序处理，`seeds[child] = I.add(seeds[child], seed)` 对每条边执行。重复 child／多个父和共享 θ 的贡献会相加，未以访问去重覆盖其中一项。leaf 的共同参数梯度、各概率 Jacobian 和各条路径都累计到同一参数向量。

reset 的 child seed 恰是 upstream；expectation 是固定 w×upstream；risk 是 γq×upstream。费用在参考输入中是固定合成 offset，不冒称重放原价格。THEORY 式 (10) 与 `ds_value.candidate:52–69` 的原位置一致：flow 费在 γ 内，entry 和决策费在外，reset 不打 γ，root common prefix 另扣一次。

### 5.2 fixed μ 不等于外层均值

已全文核 `ds_value.evaluate:124–178` 和 `dsr_value.verify:159–189`：当前 DS 的两请求以 μ=(1/2,1/2) 进入 initial G，而不是 μ·V。parent ν 是另存诊断。故对固定 μ 的根种子仍应是 q⁰；只有另行注册线性均值才用 μ。共同 W 接收所有请求、模态、law、物理、reset、actor 及初始路径之和，不再加已删除的跨请求 dν 直接项。

`jw_projection_bridge.backward:35–86` 的实际范围是两组 F64 embedding bar 按固定顺序相加、一次 F32 seed 转换、一次八输出 shared-W VJP。它明确 foundation tower VJP=0。分别 VJP 后相加一般不与该原机器次序逐字相同；本新参考没有产生任何机器 seed 或消耗真实 tape。

### 5.3 max／policy／hard quality 的分界保留

有限 C1 分支在唯一正 gap 下的 max 导数等于该分支；并列时方向导数是活跃分支方向导数的 max，任意 tie 分支只能代表固定 policy。当前 DS 的 max-lower 选择必须用自己的孩子重算 own value；原 reader 已将它与 optimal envelope 分开。理论没有把 shared actor 的非矩形可实现集合当成逐节点独立 oracle。

令真实 hard 表 H 随 θ 改变，条件反向只给 \(\partial_\theta\mathcal J(\theta,H)\)，不自动包含 \(\partial_H\mathcal J\,DH\)。THEORY 的连续反例和 hard argmax／RNE 边界说明正确。冻结 hard 表也不授权删除原 ordinary J 中仍依赖 state 的 ψ 路径；后者应保留一次。

新候选必须同点绑定原 ordinary machine paid-J 严格增加，以及新 own-U 的 lower 超过旧 own-U 的 upper。旧 own upper 不能用作“旧最优值 upper”。若 actor-only 变化不进入原 ordinary evaluator，固定 W 时 J 完全相同，不能通过严格双门；源码和文稿已经将这种阶段限制为接口／策略研究，未暗改门。

## 6. 根区间、独立方向路径与有限差分

### 6.1 原型中的根是显式平方根，不是一般截断根求解器

`jg_interval.sqrt_enclosure:94–103` 在 Q96 网格上计算下端 floor 和上端 ceil，并核端点平方方向。\(\operatorname{isqrt}(\lfloor x\rfloor)=\lfloor\sqrt{x}\rfloor\) 对 x≥0 成立，故先做有理缩放的整数商不会破坏下界；上端仅在不完全平方时加 1。

独立 `jg_directional.root_bound:74–91` 用整数二分和平方比较，没有调用 isqrt 或第一实现。它允许 radicand∈[1,65]；本 affine box 中 D≤2、h≥1/16，Popoviciu 给 variance≤D²/4≤1，所以实际真根 radicand≤17，声明的 65 上界有余量。搜索区间 [0,16×2^96] 与最多 101 步也足够。每个端点都经过独立平方不等式，不靠浮点 sqrt。

这里核的是正 q 分支的平方根区间，不是完整一般 G+ active-set／KKT 根、无限时域固定点或真实 primitive 的隐式 solver。不能把本包根区间的正确性扩展成那些不同问题的求解资格。

### 6.2 前向与 q/g 区间包含关系成立

`jg_reverse.forward:133–155` 在严格保序域分别用所有 child lower、所有 child upper 求值，构造风险值包络。seed variance 用两两差平方恒等式；独立路径用 raw second moment 减 mean²，再与 [0,D²/4] 交。两者都含真实值，尽管相关区间依赖可能使范围变宽。q 与理论范围相交、各值与全盒归纳范围相交，均不会删除真实结果；若产生空交集，直接拒绝。

区间反向允许依赖造成过估计，没有伪称求到了最窄导数区间。`jg_directional.compare:201–216` 只核同 spec hash 和方向结果与 reverse-dot 的必要 overlap；它不重核所有保存 forward／reverse 行、未绑定未来外层 theta actual、没有精度宽度目标，更不是完整保存准入。作者已明确这一限制。

### 6.3 统一 FD 常数的独立推导

沿 θ+td 平移子值 x=v−L∈[0,D]，设 P1=Σ|p′|、|x′|≤B1、|x″|≤B2，且 p″=0。则

\[
|m'|\le P_1D+B_1,\quad
|m''|\le2P_1B_1+B_2.
\]

写 \(M_2=\sum p_i x_i^2\)，有

\[
|M_2'|\le P_1D^2+2DB_1,\quad
|M_2''|\le4P_1DB_1+2B_1^2+2DB_2.
\]

因此对 variance=M2−m²，得到原稿的

\[
R_1=3P_1D^2+4DB_1,
\qquad
R_2=8P_1DB_1+4DB_2+2B_1^2+2(P_1D+B_1)^2.
\]

再用

\[
G''=m''-\frac{\beta}{2S}(s^2)''+
\frac{\beta}{4hS^3}((s^2)')^2,
\quad S\ge1,
\]

便得式 (13)。一阶界使用 q 是概率，以及切向 p′ 总和零：\(|g\cdot p'|\le\operatorname{osc}(g)P_1/2\)，\(\operatorname{osc}(g)\le D+\beta D^2/2\)。`directional_curvature:194–218` 的递推、discount、expectation 与 reset 常数一致。

式 (14) 为有界二阶导下的保守 O(δ) 误差，不是通常需三阶条件的 O(δ²) 宣称。中央差商等于导数的对称积分平均，用 \(|U'(t)-U'(0)|\le M|t|\) 积分即得 Mδ/2。`produce:236–250` 先保全两端完整 forward，再将值区间误差和上述余项一并纳入，未用一个点的 Hessian 值代替全段界。整个参数盒凸，±δd 合法且解析器已全盒归纳，故中间整段也在声明域内。

这些常数依赖 p″=0、固定风险参数／费用以及完整盒。真实 nonlinear kernel／actor／physical 二阶项、支持或 mask 切换不受此 FD 界覆盖。

## 7. 资源、有限计数与失败保存

REFERENCE_INPUT 结构为 10 节点、5 risk、4 leaf、1 reset、11 边、3 维共同参数、4 方向；共享 continuation 同时经直接与 reset 路径进入请求。只读结构计数与源码循环给出：

| 项目 | 原参考计划数量 | 含义 |
|---|---:|---|
| 主 forward | 17 | 1 初态 + 4 方向×2 δ×2 端点 |
| reverse | 1 | 初态完整共享图 |
| 独立 raw-moment JVP | 4 | 每方向一次 |
| forward risk 行 | 85 | 17×5 |
| producer sqrt 区间 | 255 | 每 risk 两端值 + seed 根 |
| 独立 sqrt 区间 | 20 | 4×5 |
| 独立整数二分步上限 | 4,040 | 20×2 端点×101 |

没有执行这些计算。通用 API 的 64 节点、16 分支、1,024 边、8 层、8 参数、4 方向、12,000-bit 有理数是明确有限帽；不等于声明资源内一定成功。局部 law／exposure／softmax API 需未来受界输入绑定，不可把外部任意 Fraction 对象当成经过 JSON/位数/输出帽准入的输入。

未来 60 秒 work、30 秒 close、90 秒 absolute、CPU 60/75、AS512MiB、input1MiB、single4MiB／total16MiB 只是文稿建议。当前四模块没有 setrlimit、wall guard、stdout/terminal 协议、归档、source-before/after 或失败前缀 writer；它们按声明是纯可调用参考源。**必须先实现这些门才能形成可调度 normal。** 运行时达到位数、时间或输出上限应保留真实失败／前缀；不能为避免失败截断全图。

八类 negative controls 现在是谓词清单，尚无执行入口、完整 fixture 和独立结果分类。特别是 correlation derivative、modal permutation、local exposure/softmax 不在这 17+1+4 图调用计数中；未来若把它们加入实验，需单列其调用和输出上限，不把主图计数当成全部负控总成本。宽区间 overlap、退化方向偶然一致或未分离负控不能记录成梯度资格 PASS。

## 8. 与最新 main 增量审计的关系

本报告引用已冻结 `runtime_hia/main_9733_to_2d7c_incremental_audit_v1/REVIEW_ZH.md`，SHA `e6cfe86b0a08220ecbc19ea113f59b9d9e57f696bc64d10f0b50229fb08388b1`；本次没有重新调用 Git。该报告比较 main `9733f3e4a13727dbd92070086aef744519ab544d` 到 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`：codex-rs 整树仍为 `899b9ba2c526fecd19c99c462736d79f7cbf3166`，研究目录新增不等于运行核心自动改变。

旧实际研究已有 encoder 输入参数变化、24 次更新和 384 次 backprop；不能说主线从未有 encoder 学习。新 E+C 资格包含真实 VJP／FD 检查，但未据此形成新训练质量改善。新增 selector 是每请求一次选择有限 frontloaded 计划，不等于当前 DS 的 current-parent 动态 share，更不等于本包提出的连续 actor。历史有限实例的 global task-law 梯度也不是非凸全参数全局最优。

因此 8cd860 的新增位置是：把 q/g、固定外部请求风险、真实 exposure 链与共享参数合流写成具体数学和可调用原型，并准确指出 DS 反向缺口。它没有推翻既有实际结果，也没有凭新增源码文件的存在关闭“同目标 ordinary paid-J + 当前父状态动态 actor + shared-W／encoder 实际训练 + 独立保存验证”的完整链。

## 9. 后续可启动边界与需要交付的最小项

### 9.1 有限算术资格：可继续准备，但当前不可直接 dispatch

先固定 REFERENCE_INPUT、四方向和两 δ，增加明确的 bounded outer、root 实际 normal、完整 source/input before-after、全部原始结果与失败前缀。正式 saved consumer 应独立核全图每行、平方端点、reverse 和、FD 常数、输入 θ 与 directions，而非只调用 compare。八负控有显式 fixtures、预期拒绝／不适用／未分离分类；精度目标若是实验结论的一部分，须预声明宽度门。根审后才能启动这一有限算术任务。

### 9.2 真实 DS 训练：以下为具体阻断，不应由参考实验替代

1. `ds_generate:23,74–75` 的 keep_live=False 与关闭的 ActiveStep 上下文，不能直接供未来 reverse。须新 profile 在 forward 保留实际一次性 tape，或另有同点重建准入和预算。
2. `jw_adjoint._physics:49–60` 固定 0.25，不适配 TA/IV 或连续 α；还缺 actor 可见 observation、真实参数 owner、forward 和 α/logit VJP。
3. 原 fixed-ν／learned-ν 继承反向不能代替本轮 fixed-μ initial q。所有 origin/reset/carry、kernel probability 和 physical 路径需同 endpoint 累计并独立消费。
4. Foundation encoder tower 的真实参数 VJP 未实现。shared W 的八输出 VJP 已有原范围，但不能借该名称声称全 encoder 训练。
5. 实数 seed→RN64/RN32、原语 VJP 误差及新 nonlinear FD 界仍未资格；0、null 和未测不可混淆。
6. hard codec 与普通 paid-J 接受、own-policy U 区间和原费用/Stop/reset 门都需新端点实测。理论梯度和有限 overlap 不能替代这两个严格门。

这些是作者已明示或源映射直接显示的未完工作，不是要求修改旧 DS／8cd860 去伪造已完成。旧 freeze、旧 actual 与根审批字段应保持原样。

## 10. 交付与最终范围

完整可复核原文在 `reviewed_originals/`：26 源 payload、manifest、整个原 source ZIP、完整 delivery 原件、已有 main 审计原文。`REVIEW_READSET.json` 区分全文与仅身份核；`METADATA_CHECKS.json` 保存所有 ZIP 成员／AST／父同字关系；`FINDINGS.json` 与 `LAUNCH_BOUNDARY.json` 给根可直接消费的范围。

本结论允许把这份成果称为**有限实数联合梯度参考的源码级条件准入**。没有新的运行通过、训练通过、真实 encoder／actor VJP 资格、DS 启动许可或全局最优结论。
