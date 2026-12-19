# 宿主时长到 affine-y 递归标签：最小来源接口与全路径误差界

范围：对照已发布 duration 提交 `5532c4e34e92d9a0604642964ff186eb56e0234f` 及其父 L1 `956a8b507ccd01921ff3516f84fb9bd109b0afe5`。本文增加时钟、单位、终点和数值误差的桥接条件；沿用原 `AFFINE_Y_RECURSIVE_TARGET_COLLECTION` 的 affine-y 乘积及 tower 论证，不把它重列为新算法。原稿 SHA256 为 `54489108445799ad284843846aa0eb6cc70f641b6c582a5b82d4cdb4f3c82ddf`。未修改冻结 Rust 源码、未运行拟合、采样或原生门；下述新接口尚未实现。

## 1. 现有观测到哪里为止

| 源码定位 | 实际内容 | 不能由它推出的事实 |
|---|---|---|
| [S1] `native_turn_duration.rs`，28–67、101–201 | 私有、不可反序列化的 `NativeObservedDurationV1`；原 request、connection、terminal correlation；checked 纳秒时差；authority 为 DENY_ALL | 物理时钟校准、GPU 忙碌时长、账单、跨重启时钟 epoch |
| [S2] `native_terminal_learning.rs`，285–361 | 从原 durable native record 精确核输出、request/worker/model/thread/turn，构造 terminal 签署材料 | 这份公开材料本身是当前已认证效用；原 terminal 签名包含新 duration |
| [S3] `native_terminal_capture_protocol.rs`，34–185、198–325 | 原 Decision/episode、Memory、run、Observer Outcome/关系及原 ACK；独立签署的终局效用 | 连续 cost rate、discount profile、successor、时钟；ACK 是训练或 FinalUse 权限 |
| [S4] Ledger `model.rs`，117–177 | 已认证 Decision 与可更正 Outcome 的 value、unit profile、terminality、成熟时窗 | Outcome Unix 时间与宿主 Instant 可相减；终局 value 已扣了哪些费用 |
| [S5] `cell_terminal_cohort.rs` | 每个 episode 一个 Decision、唯一当前 terminal Outcome，原 selected-action、scope 和完整来源 | 多个 episodes 是连续 transition；旧 selected-mean scope 已允许更换目标 |
| [S6] `hepta-ndu/src/recursive.rs`，14–32、62–138 | 最多 512 段的 Q32 `instant + discount × continuation` 与投影；明确来源由上游认证 | 指数、积分、合法时钟或连续路径由数值核产生 |
| [S7] `hepta-ndu/src/fixed.rs` 与 `cell_terminal_head.rs`，309–319 | checked Q32 最近偶数乘法；原 terminal Q32→Q24 先拒绝 ±8 外值再最近偶数取整 | 对未知真实质量的编码误差界；新的 B+Dξ 可以走旧 terminal freezer |

新起点是 **FinalUse 已进入后、宿主提交函数开始前** 的采样，终点是原 opaque event 已通过原 terminal correlation 后的采样。它测量此宿主定义的区间，包含该区间内的网络/排队/处理/交付等等待；既非 socket 写出时刻，也非远端设备执行边界。原来的取消、失败、owner loss、reconcile、未知状态和原 ACK 不因“测到了时间”改变。[S1–S3]

纳秒是整数表示，不能推出误差小于一纳秒。Rust 官方 `Instant` 文档明确不保证时钟匀速，休眠是否计入也有平台差异；`checked_duration_since` 用于报告顺序/单调异常，而非校准误差。[R1]

## 2. 先选择模型时钟，再冻结目标单位

存在两个不同、可以明确选择的目标：

- **宿主观测时钟目标**：直接定义 \(\widehat\Delta=n/10^9\) 个“本 profile 的宿主时钟秒”。这个有理数相对该操作性定义是精确值；不能把“表示精确”改称物理测量无误差。以后换计时边界、平台语义或时钟比例，必须使用新的目标 profile。
- **指定物理时钟目标**：真实 \(\Delta\) 落在可信的 \([\ell,u]\) 内。该区间需要独立的校准/误差/对时依据；现有 duration 字段与 deadline 没有提供它。未知时长也不能靠 deadline、updated、Outcome.observed_at 或典型耗时补成区间，更不能补成零。

若只是改单位 \(s'=k s\)，相同目标要求 \(\Delta'=k\Delta,\ \delta'=\delta/k,\ c'=c/k\)。\(D,B\) 随之不变；只把纳秒换成秒而不换参数会改变目标。

| 仍需冻结或真实取得的输入 | 单位及约束 | 最小实际来源 |
|---|---|---|
| \(\Delta\) 与 clock profile | 宿主模型秒，或明确物理秒及校准区间；有限实际 horizon | 本次 opaque live observation；物理解释另有校准来源 |
| \(\delta\ge0\) | 该时钟秒的倒数；不是 entropic risk 参数 η | 使用前冻结的 objective/preference profile，明确适用 clock、policy、状态/动作域 |
| \(c\) | 同一 utility unit / 该时钟秒；可正可负 | 已声明的效用流。若称真实账单成本，还需实际 meter、计费单位和到 utility 的映射 |
| \(\xi\) | 与 \(B\) 相同的 utility unit | 原 Observer 完整签署 Outcome、原 terminal 关系、当前修订与单位 profile |
| 单次/离散费用 | utility unit，发生在段首/段末或独立事件 | 原实际费用事实及明确事件位置；不能不经定义混入连续 \(c\,dt\) |
| 初始信息态与动作 | frozen encoder/features、真实 selected action/propensity、policy 版本 | 原已验证 Decision↔实际输入关系；Native 文本 payload 不自动是 Cell feature 行 |
| successor 或 terminal | 同 episode 的因果关联、事件顺序、tail 语义 | 新的真实转移关系，或严格单终局分支；不能从相邻记录/episode 序号推断 |
| continuation（未来多步才需） | 同 utility unit、同目标、相同信息态、冻结 policy/head/encoder/profile | 当前被验证并实际求值的 artifact；不是任意下一条预测 |

把 \(c=-k_{\rm host}\) 定义为“每宿主秒的偏好惩罚”是可行的目标选择，不需要冒充实测金钱费用；它仍须由实际目标 profile 声明。若 \(\xi\) 已经包含同一成本，不能再扣 \(c\,dt\)。起点前已付费用、终点后的费用和 admission 时间不在现有窗口中；忽略或另计这些量会得到不同目标，必须说明一次且仅一次的口径。

若 profile 明定段首、段末各扣一次费用 \(k_{\rm start},k_{\rm end}\)，在段首扣费前的值为
\[
T=-k_{\rm start}+c\,h(\delta,\Delta)+D(\delta,\Delta)(\xi-k_{\rm end}).
\]
两项费用须有各自真实来源、相同 utility 单位及明确事件位置；段末费用随 \(D\) 折扣，段首费用不随 \(D\) 折扣。若原 \(\xi\) 已扣这些量，不可重复扣减。这是显式事件约定，不是从费用摘要反推 rate。

## 3. 物理终局、效用成熟、签署时刻必须分开

完整 affine-y 表示要求 terminal payoff 对真实终点的信息可测。Native 的“模型物理终局”、实际结果达到 terminality 的“效用成熟”，以及 Observer 生成签名的时刻，是三个事实：

这里的 \(\mathcal F_t\) 必须是事先声明的信息滤过。“由物理输出或隐藏 target 已决定”不能自动推出对 actor 所见信息的可测性。若用更大的物理滤过 \(\mathcal F_t\)，而 actor 只见 \(\mathcal G_t\subseteq\mathcal F_t\)，控制仍须对 \(\mathcal G_t\) 适应，encoder/critic 使用相应观测或后验信息态；不能把隐藏标签作为 actor 输入，也不能把较大信息集的无约束最优控制当作小信息集可行策略。以下可测性前提必须在所选滤过下逐项成立：

1. 若已经证明 \(\xi\) 对上述 \(\mathcal F_{\tau}\) 可测，Observer 只是之后认证由终局输出/当时状态决定的分数，则晚签署不改变这项可测性；在明确 payoff/information profile 下可以使用该终点。不能仅凭晚到的签名就推断这项前提。
2. 若 \(\xi\) 包含后来实际发生的效果，它通常不是宿主终局信息中的随机变量。此时 \(B+D\xi\) 仍能作为被明确规定的未来结果预测标签，但不能直接称为“在宿主 terminal 时终止的 BSDE”的 payoff。
3. 一种足够的扩展是把真正的可测 terminal 时点延长到 \(\sigma\)，并明确规定原终点至 \(\sigma\) 期间 \(a=c=0\)、没有新增动作/费用，且满足原表示所需的停止时点/可积或有界 horizon 条件。于是新增尾段 \(D=1,B=0\)，代数标签不变。**尾段零 discount rate \(\delta=0\) 是新的合同条件**，不能暗中保留原正 \(\delta\) 却仍取 \(D=1\)。当前 duration/Outcome 类型没有自动证明这些额外事实。

一个精确反例说明遗漏尾段不是计时舍入误差：取确定 \(h,q>0\)、\(c=0,\delta>0\)，物理终局为 \(h\)，未来效用 \(\xi=\mathbf 1_{\{W_{h+q}-W_h>0\}}\) 在 \(h+q\) 成熟。在自然 Brownian 滤过下它不是 \(\mathcal F_h\) 可测；完整目标 \(U_0=\tfrac12e^{-\delta(h+q)}\)。只用宿主窗口 \(h\) 的标签均值为 \(\tfrac12e^{-\delta h}\)，差 \(\tfrac12e^{-\delta h}(1-e^{-\delta q})>0\)。把尾段 rate 明确改为零可定义另一个目标，但时钟精度提高不会消除这项目标差异。

**起点同样不能前移。** 若 critic 或 encoder 初值定义在更早的 Decision/信息时点 \(\sigma_0\)，而实际宿主捕获从 \(\tau_0>\sigma_0\) 才开始，则完整路径标签还需要
\[
T_{\sigma_0}=B_{\rm pre}+D_{\rm pre}\,T_{\rm host},
\quad
D_{\rm pre}=\exp\!\int_{\sigma_0}^{\tau_0}a_sds,\quad
B_{\rm pre}=\int_{\sigma_0}^{\tau_0}\exp\!\left(\int_{\sigma_0}^{s}a_rdr\right)c_sds.
\]
原 host duration 不识别此前真实计算、排队、效用流或折扣；从更早时刻取 feature 不能补齐这个前缀。把此前 driver 明确规定为零是一组充分条件，可得 \(B_{\rm pre}=0,D_{\rm pre}=1\)；没有这样的合同或其它真实依据，不能暗中省略原目标仍收费/折扣的前缀。单独预测 \(T_{\rm host}\) 的条件均值是另一个可以声明的目标，不自动等于完整 Decision 起点的值。

即使每段都 Observed，现有类型只保存时差，不保存可冷读的时钟 epoch 或相邻段起止。它不能证明多窗口之间没有遗漏、重复、并发重叠或等待空档。若规定模型时钟为“顺序执行窗口之和”，这是显式的新时钟语义；不能把并发窗口简单相加称为共同物理时间。下面的多段界以已验证的完整路径为条件，当前可考虑的最窄实现仍是一个明确终局的 live 区间。

## 4. 单段数值与 duration 区间

以下限定为原 affine-y 的常系数段 \(a=-\delta,\ c\)，\(\delta\ge0\)；每段系数在开始时已固定并保持不变。定义

\[
h(\delta,t)=\int_0^t e^{-\delta s}\,ds
=\begin{cases}(1-e^{-\delta t})/\delta,&\delta>0,\\t,&\delta=0,\end{cases}
\quad D(\delta,t)=e^{-\delta t},\quad B(c,\delta,t)=c\,h(\delta,t).
\tag{1}
\]

随机 duration、cost、terminal/next state 仍使用同一真实路径；本节不把它们独立化。

**区间包络。** 若可信输入为 \(0\le\ell\le t\le u,\ 0\le\delta_-\le\delta\le\delta_+,\ c\in[c_-,c_+]\)，则

\[
D\in[e^{-\delta_+u},e^{-\delta_-\ell}],\qquad
h\in[h(\delta_+,\ell),h(\delta_-,u)].
\tag{2}
\]

证明：\(D\) 对两个非负参数均单调递减；\(h\) 对 \(t\) 递增、对 \(\delta\) 递减。\(B\) 的包络由 \(c\) 与非负 \(h\) 的四角乘积取最小/最大得到。用包络做保守运算不假设这些变量独立，也不把不可实现的角点说成真实轨迹。

**duration 误差。** 对固定精确系数和代表值 \(\hat t\in[\ell,u]\)，令 \(r_t=\max(\hat t-\ell,u-\hat t)\)。由 \(D_t'=-\delta e^{-\delta t}, B_t'=c e^{-\delta t}\)，

\[
|D(t)-D(\hat t)|\le\delta e^{-\delta\ell}r_t,\qquad
|B(t)-B(\hat t)|\le|c|e^{-\delta\ell}r_t.
\tag{3}
\]

若保留同一 continuation 值 \(v\)，还有更紧的一次误差
\[
|B(t)+D(t)v-B(\hat t)-D(\hat t)v|
\le e^{-\delta\ell}|c-\delta v|r_t.
\tag{4}
\]
这比较同一路径资料的两种时间表示；不是令物理执行时长改变而保持未来结果不变的策略导数。未知 \(v\) 只有 \(|v|\le M\) 时，可用 \(|c|+\delta M\) 代替 \(|c-\delta v|\)。

**系数表示误差。** 若两套数值输入均满足 \(0\le t,\hat t\le H,\ 0\le\delta,\hat\delta\le A,\ |c|,|\hat c|\le C\)，逐个参数插值并积分给出
\[
|D-\hat D_{\rm exact}|\le A|t-\hat t|+H|\delta-\hat\delta|,
\quad
|B-\hat B_{\rm exact}|\le C|t-\hat t|+H|c-\hat c|+\tfrac12 CH^2|\delta-\hat\delta|.
\tag{5}
\]
这里的 \(\hat D_{\rm exact},\hat B_{\rm exact}\) 是近似输入的精确函数值；之后的指数/算术误差另计。若 \(\delta,c\) 原本就是精确有理 profile 参数，这两项系数误差可为零；没有实测 rate 时不能把“未核实”填成零误差。

## 5. 指数近似须给真实余项

单凭调用 `exp` 或用高精度重算得到很接近的数，不是经过证明的绝对误差界。一个可显式核验的数学方案是：令 \(x=\hat\delta\hat t\ge0\)，固定整数 \(m\ge0\)，对同一近似输入的精确函数 \(D=D(\hat\delta,\hat t),\ h=h(\hat\delta,\hat t)\) 及精确实数多项式

\[
D_m=\sum_{k=0}^{m}\frac{(-x)^k}{k!},\qquad
h_m=\hat t\sum_{k=0}^{m}\frac{(-x)^k}{(k+1)!}.
\]
Taylor 余项与其积分直接给出
\[
|D-D_m|\le\frac{x^{m+1}}{(m+1)!},\qquad
|h-h_m|\le\frac{\hat t\,x^{m+1}}{(m+2)!}.
\tag{6}
\]

这是误差预算公式，不表示当前 Rust 已有认证指数核，也不表示任意 \(m,x\) 都能在现有整数上界内计算。实际实现仍要累计多项式计算、输入转换、\(c h_m\) 乘法和编码的可验证误差；可用固定参数域、区间算术或有界精确有理运算。接近 \(\delta=0\) 时使用 \(h\) 的连续形式或稳定的 expm1/φ₁ 实现，避免 \((1-\exp(-x))/\delta\) 的消去；稳定性本身也不是误差证明。

把以上来源汇总为 \(|\tilde B_i-B_i|\le b_i,\ |\tilde D_i-D_i|\le d_i\)。若之后确实执行无溢出的最近偶数 Q32 编码，则 \(\epsilon_{B,i}\le b_i+q_{32},\ \epsilon_{D,i}\le d_i+q_{32}\)，其中 \(q_{32}=2^{-33}\)。实际传入原核的 \(\hat D_i\) 仍须满足 \([0,1]\)；一般正 \(a\) 导致的 \(D>1\) 不能靠裁成 1 变为这个子类。

## 6. 全路径误差：数值误差与来源误差分开累积

给定一条真实完整路径，\(N\ge1\) 有限；复用当前数值核时还要求 \(N\le512\)。参考值 \(T_N=\xi,\ T_i=B_i+D_iT_{i+1}\)，\(0<D_i\le1\)。设已证明 \(|T_i|\le M_i\)；例如原稿的 \(|\xi|\le M,\ |c|\le C\)、剩余时长上界 \(H_i\) 给 \(M_i=M+CH_i\)。若另有离散事件费用，须把它们的绝对值界及编码误差也按事件位置计入，不能仍只使用不含它们的 \(M+CH_i\)。终局编码误差为 \(|u_N-\xi|\le e_N\)。

与当前原核逐式一致的计算是
\[
v_i=\hat B_i+\operatorname{RN}_{32}(\hat D_i u_{i+1}),\qquad
u_i=\Pi_{[L,U]}(v_i),\qquad 0\le\hat D_i\le1.
\]
定义 \(p_i=|\Pi_{[L,U]}(v_i)-v_i|\)。只要所有 checked 运算成功，原 Q32 乘法的舍入误差不超过 \(q_{32}\)，因而
\[
|u_i-T_i|\le e_i
:=\hat D_i e_{i+1}+\epsilon_{B,i}+M_{i+1}\epsilon_{D,i}+q_{32}+p_i.
\tag{7}
\]

证明：在 \(u_i-T_i\) 中加减 \(\hat B_i+\hat D_i u_{i+1}\) 和 \(\hat D_iT_{i+1}\)，对每项用三角不等式。它是逐路径界，不需要 duration、terminal 或各段独立。若已另证明 \(T_i\in[L,U]\)，由投影的非扩张性可直接省去该步的 \(p_i\)，即便数值候选偶然触发投影；这项结论不能从某个历史 receipt 的 projection_count=0 推到未来状态。

展开 (7)，令 \(P_i=\prod_{j=0}^{i-1}\hat D_j,\ P_0=1\)，得到
\[
e_0\le P_N e_N+
\sum_{i=0}^{N-1}P_i
\bigl(\epsilon_{B,i}+M_{i+1}\epsilon_{D,i}+q_{32}+p_i\bigr).
\tag{8}
\]
没有严格折扣下仍有线性累积上界。若统一 \(\hat D_i\le d<1,\ M_i\le\bar M\)，局部括号至多 \(\varepsilon\)，则
\(e_0\le d^N e_N+\varepsilon(1-d^N)/(1-d)\)；\(d=1\) 时为 \(e_N+N\varepsilon\)。现有 Observed 可以为零时长、profile 可以 \(\delta=0\)，不能默认 \(d<1\)。

若只在最终导出标签时把 Q32 \(u_0\) 转成 Q24，且转换前通过原 \([-8,8]\) 域检查，则
\[
|\operatorname{RN}_{24}(u_0)-T_0|\le e_0+q_{24},\qquad q_{24}=2^{-25}.
\tag{9}
\]
当前递归核逐段使用 Q32，不应误算成每段 Q24；若未来另一实现把 Q24 每次反馈，则其每步误差必须另外加入 (7)。若模型 \(\xi\) 就定义为 Observer 原 Q32 score，\(e_N=0\)；若声称逼近其背后的连续真实效用，需要独立误差依据，不能自动加一个半格就当质量认证。

原核还单独要求每个 \(\hat B_i\in[L,U]\)，故“最后标签在±8内”不足以通过全部输入门。最窄桥接可拒绝任一 projection/out-of-domain，保留实际来源与原 ACK；不得裁剪标签再宣称同一原始目标。更一般情况下 (7) 可显式计投影量，但是否允许这种近似还取决于新目标 profile。

若这些界在相同固定 policy/law 下成立，则条件期望误差满足
\(|E[u_i-T_i\mid\mathcal F_{\tau_i}]|\le E[e_i\mid\mathcal F_{\tau_i}]\)。
这要求所声称 law 上的相应 target 都有定义并满足条件；只在成功捕获子集上成立时，不能自动得到原未筛选 policy law 的条件均值。

这不包含固定 feature 表示误差、有限样本误差、正则偏差或 head 部署参数误差；已有各项证明只能在其原假设下另加。换成 bootstrap 的 \(B+D\bar U\) 时还需加入 \(D|\bar U-U|\) 及真实 successor/artifact 绑定；\(\bar U\in[-8,8]\) 本身不能保证 \(B+D\bar U\) 在域内。

## 7. 最小下一接口：真实来源先 join，再形成只读标签

推荐先做一个明确标为 **live、单终局、只读** 的 adapter，不能直接将新的数值装进旧 K freezer。以下是待实现接口设计，均不是现有 API：

- `PinnedAffineYTerminalProfileV1`：外部 owner 已固定的 profile 与实际内容，含 clock 语义、\(\delta,c\)、unit/fee 口径、terminal 可测性、horizon/输出域、数值误差预算和 policy/feature/action 绑定。摘要用于精确匹配，不能自行产生授权；旧 Replay scope 未包含新目标时须走既有批准流程。
- `AppServerModelDriver::observe_live_affine_terminal_v1`：消费实际 `NativeRunWithDurationV1`，并通过原 control/Agentd/Ledger/Memory owner 检查原 terminal 来源、原 Observer evidence 与当前有效 Outcome。输入公开 ACK 仅定位原事实；方法不能把 ACK/普通 DTO 当成不需复核的私有 verified handle。
- 结果 `NativeAffineTerminalTargetObservationV1`：私有构造、DENY_ALL，保留原 output/ACK、原 profile/source closure、Observed 的实际量、数值 \(B,D,T\) 与完整误差预算；Unknown/未完成/来源变化/域拒绝保留明确状态，不填 scalar=0。即使数学失败或末端当前性失效，原 ACK 仍应可收取、查询及原语义 reconcile。

目前可以精确关联的键是 `duration.request_id == observation.operation_id`、`duration.request_digest == observation.codex_request_digest`、`duration.correlation_digest == observation.correlation_digest`；再核原 durable dispatch 的 connection 与完整 output、worker/run/Decision/Outcome 关系。[S1–S3] 仅三个摘要相同不是权限；原 source/type 边界和当前 owner 读取仍必需。现有 ACK 的签名域没有 duration，新的 live join 也不能宣称旧 Observer 已签署这个纳秒值。

原 runtime 现有 Prepare/Commit 与 HistoricalOutcome；后者经原 admission 后查询历史 append，没有重新闭合当前 Memory、原 native relation 与当前有效 terminal 的全部关系。[S9] 因此最小 adapter 还需要在原 owner 内补真正的当前只读验证入口，复用原 source/账本/签署验证逻辑；不能仅给公开 ACK 包一层私有类型就宣称已验证。

依赖方向是 worker-host 使用 agentd；Agentd 对 worker-host 的现存依赖在 dev-dependencies。[S8] 因而最小 live adapter 放 worker-host、调用现有 owner 入口，比令生产 Agentd 反向依赖 worker 的 opaque 类型更合理。现有 `PreparedNativeTerminalCaptureV1` 是特定 runtime 的准备句柄，会在 Commit 复核；它不是已完成且可无限冷读的训练标签许可。

该 adapter 至多形成带来源的 live 观察。若下一步要求可重启训练数据，仍需在原真实 writer/日志或新的正式签署关系中保存 prospectively produced duration 与同一 terminal closure，并给版本、容量、fsync、冷读、更正/撤回和未知恢复协议；不能让 caller 任填数值/hash 冒充生产事实。未留存的 duration 在重启后继续 Unknown，不能重新跑模型来“修复”同一历史样本。

## 8. 本轮可关闭与仍未关闭的边界

此处已经给出：时钟/效用单位的精确定义；duration 和系数区间到 \(B,D\) 的确定性界；一个有余项的指数近似方案；与现有 Q32 运算和 Q24 label 一致的全路径误差递推；以及可利用现有 opaque duration、原 capture 和 owner 读取的最小 live 接口边界。

仍须由后续实际 producer 闭合：profile 与真实单位/费用语义、原当前 terminal 及可测终点、可训练初始状态/动作来源、需要时的持久 duration、真实 successor/完整段序列。物理失败/取消的 capture 本来也可能因前置取消、时限、来源或配置拒绝，不能把只取得标签的样本视为无选择性的全终局 dataset。当前没有据此实现四模态 selected-path producer、GPU/计费归因、一般 NDU 训练或 policy activation。

## 来源索引

[S1] [固定 duration 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5532c4e34e92d9a0604642964ff186eb56e0234f/codex-rs/hepta-infer-worker-host/src/native_turn_duration.rs)，blob `9e0c8bea248740702ec45cbcf839515be36ff863`。

[S2] [L1 原 native terminal 提取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs)，blob `01f5f2095c414e8f56b011d017ba0af92b96394b`。

[S3] L1 [capture protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs) 与 [原 owner 验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-agentd/src/native_terminal_capture.rs)，blobs `1ba49ba3a0a7cf900d2cd43cdfd460a2e131b3e4`、`ddb47127755547b6f964e838f5a37ce503bf690a`。

[S4] [L1 Ledger model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-learning-ledger/src/model.rs)，blob `ebdec3db9e6c28a7abacffc332d37c0fd6e2e22d`。

[S5] [L1 terminal cohort](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-agentd/src/cell_terminal_cohort.rs)，blob `fb6df7d37c6d9b715cc183a1a37052d44be97e46`。

[S6] [L1 recursive 数值核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-ndu/src/recursive.rs)，blob `e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d`。

[S7] L1 [Q32 乘法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-ndu/src/fixed.rs) 与 [原 terminal Q24 转换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-agentd/src/cell_terminal_head.rs)，blobs `eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a`、`2667756f1e6e0c603cfc805096dcad0c4600ecbb`。

[S8] L1 worker-host/agentd `Cargo.toml`，blobs `758c2aed704a8a71b5f4514a010d0deb5add0790`、`75b207828f8d29d9eab70aed62ece44ddbf05337`。

[S9] L1 [原 typed runtime 请求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs)，45–74；[原历史查询分派](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/956a8b507ccd01921ff3516f84fb9bd109b0afe5/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)，349–360。

[R1] [Rust 官方 Instant 文档：OS behavior、monotonicity、checked_duration_since](https://doc.rust-lang.org/std/time/struct.Instant.html)。只引用 API 语义，不将当前文档页面版本当成本项目已执行的工具链版本。
