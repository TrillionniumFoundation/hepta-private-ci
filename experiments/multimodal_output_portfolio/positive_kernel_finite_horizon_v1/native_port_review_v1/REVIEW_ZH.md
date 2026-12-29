# Positive-kernel、B2 与 HIA/native 的实际接线审计

## 结论与范围

最小可直接推进的实现是一个**独立的、给定期望表的 Rust F64 positive-table worker**。它接收固定的 `q[j]`、`a[i]`、`b[j]` 和参数词，计算有限 hard/soft 博弈、C0 反解及对 `q` 的局部导数。Gaussian 积分、整域误差证明、策略损失界、B2 的真实状态与硬输出生成先保留在现有 host 层。这个新 worker 需要新请求类型和运行 profile；不能改名冒充旧的两事件 scalar worker、多噪声 stencil worker 或 Learned22 N2 worker。

当前已保存的 HIA backend 观测只有整数、布尔与字节资源操作，没有 F64 算术、`sqrt`、`tanh`、`exp`、`log` 或 tensor 内核。把 F64 词放进 `u64` 或 byte buffer 可以保存原字，**不能提供浮点计算语义**。现有 `SignedQ32NearestTiesEven` 与 `SignedQ24NearestTiesEven` 也不是该 F64 程序的替代品。因此本报告提出 native 数值层的最小实现路径，同时明确真正 HIA 浮点 lowering 仍缺的接口。

本轮只读取本地已保存源码、元数据和历史审查报告，做身份、manifest 成员及 Python AST 检查；没有导入候选、执行数学函数、Rust/cargo、H 请求、科学、模型、媒体、目标或 CI，也没有 Git/ref 写入。仓库阅读锚点为 `73d8db04659bb8df13aada7ab6f213bc08a90d66`。HIA 观测是归档历史，不能描述为本次最新 live inventory。逐件 SHA、语义阅读范围、实际 AST 和成员核验见 `SOURCE_PINS.json`、`STATIC_CHECKS.json`；部分文件仅阅读指定段落，未扩成全文件或全仓审查。

## 1. 已有真实算子与调用边界

| 已有实现 | 实际可复用的功能 | 当前明确不提供的功能 | 接线证据 |
|---|---|---|---|
| B2 `NativeClient` → `ndu-finite-law-numeric` | 固定两事件的原始权重、增量、子效用输入；加权 population 矩；实际协方差与 cross moment；Cholesky 回归 `Z`；同一私有 factor 的局部 VJP | 非线性 C0 的 tanh、系数、求根、费用；Gaussian 积分；状态/头/encoder；完整 B2 反传 | `B2_BINDING`、`B2_CLIENT`、`SCALAR_WIRE`、`WEIGHTED_MOMENTS`、`FINITE_SENSITIVITY` |
| `hepta-ndu` 有限 law 数值库 | 一般维数的 weighted moments、full-rank scaled Cholesky、固定支撑 JVP/VJP；明确 Increment/RatePerSecond 存储语义 | 外部接口并未因此自动开放一般维数；无伪逆/ridge；无 source/authority 证明 | `COVARIANCE_PROFILE`、`COVARIANCE`、`FINITE_SENSITIVITY` |
| 独立 multinoise C0 Rust worker | `m=1..8` 的 `2m` 等权子值、component/radial 风险、固定 F64 `h`、完整 children/ell/beta/kappa/nu VJP、有限 MAX 与 tie 规则 | B2 非等权二事件与 host 系数图；Gaussian positive drift game；异质费用；HIA float kernel | `MULTINOISE_C0`、`MULTINOISE_WIRE`、`MULTINOISE_DYADIC` |
| BoundedNumericWorker + main receipt types | 已有真实进程入口、artifact/source 身份、完整两流、运行回执与结果引用的绑定模式 | 当前 admission 限定 Learned22、batch=2；不是任意科学函数注册器；receipt 不能代替数值/归档验收 | `RUNTIME_WORKER`、`RUNTIME_ENVELOPE`、`MAIN_EXECUTION_TYPES` |
| 已保存 HIA direct backend | 有界整数/布尔表达式、字节 buffer/chain 所有权与 checked arithmetic | 没有上述 F64/transcendental 数值能力；没有整图正确性或统一 backend refinement 证明 | `HIA_BACKEND`、`HIA_MANIFEST`、`HIA_LANGUAGE_PAGE` |

### 1.1 B2 原 native 身份闭合到源码，但不是新可用性探测

`B2/bindings/NATIVE_ORIGIN.json` 固定原二进制为 593,656 B，SHA-256 为 `45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972`；build source manifest 为 `59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551`。本地保存的该 manifest 与所读 Rust 成员相符。原远端路径写在绑定里，本轮没有重新探测它是否存在或可执行。

两事件 wire 的布局是 **minus、plus**。原始权重是保存的 `q = F64(1-p)` 和 `p`，增量由 host 计算 `-sqrt(p/q)` 与 `sqrt(q/p)`；native 从实际词计算协方差，代码明确禁止把它当作恰好 1。`duration_micros=1,000,000` 表示此模型的单位参考时钟，既不是 QVI 的物理步长，也不是运行耗时。标准化增量对 `p` 的链式导数仍在 host。

`LINEARIZE` 只返回矩、Z、诊断与私有 factor handle。`ModalNativeAdapter.forward` 随后在 Python 中计算 coefficients、`mean - amplitude*tanh(Z)^2`、cubic 反解、导数分母和费用。旧 worker 的 `VJP` wire 只开放 mean-utility 与 Z 两个 seed，虽然底层库支持更多 seeds。保存 handle 的 JSON 不能在新进程中伪装成仍然存活的原 factor。

B2 保存的实际 `RESULT.original.json` 明确为 `native_LINEARIZE=16`、`native_VJP=0`。源码对应 baseline-score/shared 两个各 8 次 LINEARIZE 的 session。训练中的两个 critic partial pullback 不是 native C0 全局 VJP；本轮不把“库具有 VJP”写成“B2 已执行 VJP”。

### 1.2 多噪声 worker 与 B2 不能按数组长度替换

多噪声新 ABI 的每坐标顺序是 **plus、minus**，均值是 `1/(2m)` 的均匀平均，`z_j=(c_plus-c_minus)/(2 sqrt(m h))`。它将风险、cubic 和一阶隐式 VJP 放在 Rust 中；这比 B2 scalar wire 的 native 范围宽，但 law、时钟和 coefficients 含义不同。

其严格有限域包含 `m=1..8`、`2^-16 <= h <= 1`，并以最多 166 个有效 numerator bits 的三 limb 实现，比较输入二进制词的精确不等式 `16*m*nu^2*h <= 27`。这不是普通 F64 CFL 比较，也不证明其余 `sqrt/tanh` 和求根的全 IEEE 误差。radial 的 `z=0` 分支返回零风险导数；MAX 同值选择最小索引，返回完整 active set。原 ABI 明确 `HIA_float_kernel=false`，MAX 不包含异质 outside fee。

历史独立审查报告记录了 16 组 Rust 测试以及另立的 2 个 wire session、14 条 request。本轮仅核该报告身份，不重放测试，不把测试内部 forward/VJP 次数当成 wire 调用数。

## 2. B2 哪些工作仍在 host

| 阶段 | 当前源/API | 运算与导数范围 | 实际费用/证据边界 |
|---|---|---|---|
| embedding → 400 state | `modal_execution.prepare_root`、input/initial/readout/head | NumPy F64/F32 输入与 full state；不是 scalar worker 输入自动覆盖的计算 | 原 owner/kernel/observation identity 必须保留；本轮不读 encoder 或目标 |
| actor/kernel/paid physics | `modal_execution.paid_branch`、`natural400_kernel`、`qvi_batch.step` | actor 特征、二分 law、drive tanh、16 ticks、readout/head/actuator 均在 host | 已执行所有 signed branches 的离线工作不能按最终 policy 质量为 0 免单 |
| local physical PB | `pullback_paid_physics`、`qvi_batch.pullback` | 有 local continuous state/body carry；调用方还要合并 initial/input/kernel/critic/C0 条 | 不等于当前训练已经做全局 NDU/物理 VJP |
| critic/policy | `visible_modal_critic.forward/soft_policy` | 22 个 visible features → 5 values；固定 allowed 支持上的 exp/log softmax；本地解析 PB | `uniform_error_proved=false`；disabled log 是合法 `-inf`，不能通用地要求全部 log finite |
| C0 非线性部分 | `modal_native_adapter.forward`、`ndu_weighted_driver._solve_cubic` | host 系数 sigmoid、tanh 风险、最多 128 步且可 midpoint 停滞退出的求根、误差诊断与状态系数条 | ordinary F64 residual 不是实数 residual enclosure；与固定 64 步新核不同 |
| action/context CE | `modal_finite_objective`、原 `_ce` / `_context` | 保存 raw log words 后，用 exp/log/稳定求和计算固定风险参数 4 的 CE、posterior | 原 raw log mass 不一定恰好规范化；root 正另做 Fraction 区间层，本报告未认证其新实现 |
| 两候选训练 | `mm4_training` | fixed-step actuator/critic 局部 surrogate；shared 41、Direct 18 个 named calls | 原记录明确 global physical VJP、native VJP、FD、LP、encoder 为 0 |
| 费用与收尾 | `mm4_fees`、`modal_recording`、`mm4_archive` | Fraction 规范价格，调用 intent/return/ACK、typed 保全、streaming SHA/CRC/EOF | 规范单价不是已测硬件时间；实际失败/返回/ACK 分开保留 |

费用有三个不同位置：terminal cost 在 C0 子值内；current fee 和 dynamic-root fee 在动作的反解之后；共同 critic fee 在 action CE 之后。`F^-1(S)-c` 不能改成 `F^-1(S-c)`。共同真实费用可以在同表 direct regret 中抵消，只有一侧存在的 raw-log mass 偏移不能伪装成共同费用。Stop 仍付已经执行的 critic；free static 没有因此自动付同一笔费。规范 path tariff 与全部离线枚举工作是两套账。

## 3. Positive-kernel、Gaussian 余项与有限时域的准确接点

当前 `positive_kernel.evaluate` 的 expectation callback 对每个 `b_j` 给出

\[
q_j=E[u(x+h\sigma b_j+\sqrt{h}\sigma\xi)].
\]

callback 在 host；样本均值不能无证据当成该数学 Gaussian 积分。`evaluate_expectations` 只处理给定 `q`，并计算

\[
e_{ij}=q_j+h[-\nu\tanh^2(a_i)-b_j a_i],\qquad
S_H=\min_i\max_j e_{ij}.
\]

soft 内层用温度 `h^2/(100 log n_b)` 的 log-sum-exp，外层对负值再 soft-max 得 soft-min。代码对每个 `q_j` 的梯度是外层权重和内层条件权重的混合；它不是对协方差、控制网格、积分器、sigma 或模型权重的梯度。固定 64 步求根后再减 `h*cost_rate`。最小 port 应原样声明这一个有限表问题，不暗中把正核定理、radial stencil 或 B2 action CE 合并为同一 API。

已有 Fraction 层可直接复用其准确函数签名：

```text
proxy_constants.action_error_arguments(budget, *, rho_lower,
                                      true_root_residual, post_fee_error)
  -> pre-root score kwargs
error_bounds.action_error(h, rho_lower, integral_error, payoff_error,
                          game_error, true_root_residual, post_fee_error)
  -> value-level epsilon and continuation_lipschitz
error_bounds.backward(stages, terminal_errors)
  -> complete finite-layer value/regret envelopes
action_ce_error_bounds.node_envelope(...)
  -> fixed-five-action CE comparison envelope
```

`action_error` 只在 score 总误差上乘一次 `L=1/(1+h*rho_lower)`，post fee 系数是 1。它接受的 Fraction 前提并不由函数自身证明。`backward` 要求整个后继层上的非负、精确规范化 kernel；Stop 的 sensitivity 精确为 0。连续 Gaussian 不能只凭几个 sample points 伪造成已经覆盖完整有限状态层。

Gaussian 新常数源码的 `score_budget` 和接口区分：direct moment-risk、entropic、positive drift、有限 grid、soft。其差可能包含真实的一阶风险模型项，不能将所有差都写为随着 h 细分消失的数值舍入。两侧 rho/kappa、law、控制域不相同，需要另外的扰动界。`C_b^4` 包络应覆盖真正被查询的 continuation；经过 max、inf–sup 或反解后不能自动继承光滑性。硬 codec 与局部 FD/VJP 通过都不是该包络证明。

## 4. 最小新 native port：准确到实现文件与请求

完整机器合同在 `PORT_CONTRACT.json`，状态为 `DESIGN_ONLY`。建议另建 crate/profile，不改任何旧 worker：

| 新文件（尚未实现） | 核心接口 | 精确职责 |
|---|---|---|
| `positive_table_contract.rs` | `PositiveTableRequest::validate` | 固定新 domain、shape、finite words、CAS artifact 身份、source/law/fee 关联；拒绝旧 profile/tag |
| `positive_table.rs` | `forward(&TableInput) -> TablePrimal` | e 矩阵、hard/soft 值、权重、两个真实 raw roots/outputs/residual/slopes、全部中间数组 |
| `positive_table.rs` | `vjp_q(&IssuedPrimal, soft_seed, hard_seed)` | 固定输入/网格/参数的 q 条；hard tie 按已保存 first-index selector；不伪装其他参数已可微 |
| `positive_table_wire.rs` | `HELLO/TABLE_FORWARD/TABLE_VJP_Q/QUIT` | 新 namespace、单调序号、同 session primal handle、错误后的原返回/终态、无自动 retry |
| `positive_table_runtime.rs` | 新 typed request → `RuntimeToolIntentV1` | 新注册/admission；复用真实 receipt 绑定原则，但不放宽当前 Learned22-only worker |
| `positive_table_readback.py` | 全字读回 + admission | 完整 numeric arrays、请求/返回、source-after、normal、typed/close/frontier、两层档案相符后给成功 |

第一版只处理标量 `a,b` 与 supplied `q`。建议明确新域：`2<=n_a<=257`、`2<=n_b<=129`、`2^-16<=h<=1`、`|q|<=4`、`|a|,|b|<=8`，nu/rho/kappa/cost_rate 在 `[0,8]`；任何结果或 bracket 不满足就保留返回再拒绝。它是新有限 profile，不能宣称覆盖 Python 函数允许的全部有限输入。sigma、x、Gaussian law 是上游 q 证书的一部分，本 worker 不计算它们。

最大两矩阵 `energies` 和 `conditional_weights` 共 530,448 B；因此不能塞进已有 multinoise 的 32 KiB JSON 行。采用小的 canonical control + 完整 little-endian F64 artifacts，full request/result catalog 与数组原字同存。artifact 的原字 identity 可在整数/字节类型里传递，但浮点运算发生在真正 F64 核中。返回 raw root 要在计算当场保存；不能用 `net_output + fee` 的第二次舍入重建。

数值实现须冻结求和顺序、FMA 策略、编译器/目标/libm 与根更新规则。Rust compensated sum 不保证与 Python `math.fsum` 逐字相同，`tanh/exp/log` 也不能只凭函数同名假定同字。比较目标应是同一实数有限映射和显式数值容差/外包；若要求旧词完全相同，必须另证明或实际逐字比对。soft 权重下溢为 0 是普通 F64 现象，不能把返回词自动当严格正实数 kernel；数值和/漂移应原样报告，不通过事后偷偷重规范化掩盖。

## 5. HIA 与产品 Runtime 的最小边界

保存的 HIA backend `hepta.hia.program.direct-linux-x86_64.v1` 对外 ABI 是整数/布尔 scalar inputs，最多一个 scalar/unit result。catalog 中的 core v1–v8 不含浮点。历史 language 读取有分页，当前只保存第一部分；本报告只依据完整 backend opcode 列表做这个限定结论，不补造后续页或当前 live 能力。

可先复用 HIA 的整数/字节描述符和资源所有权模式来设计 shape/size 检查，但这仅是控制层。SHA 身份校验、本地 CAS、F64 数值、归档真实性与 RunStart 授权仍需各自真实实现。核心 catalog 没有因此获得 SHA/F64 或外部调用能力。要称作真正 HIA 数值 port，至少还需：新 F64 numeric profile、有限值与舍入语义、transcendental 与 root 的定义、lowering/ABI、数组布局/alias、内存/循环界、导数的实数表达式范围，以及每个阶段的真实 backend 验证与执行原件。Q24/Q32 与 F64 间的量化误差必须独立证明。

当前 `runtime_envelope.prepare` 和 `join_terminal_return` 已使用真实 main 类型。它们绑定 operation/generation/host scope/request digest、完整 stdout/stderr 和 result/source-after/index/close/readback/receipt 引用，且 authority 保持 DENY_ALL。它们不验证被引用科学结果的数学正确性。当前 `bounded_worker` 对 Learned22 N2 的 admission 是硬门：新 positive-table 任务必须新类型和显式注册，不能借输入 descriptor 的 hash 字段绕开 shape/profile。

本轮没有最新生产 HIA 注册/主仓 CI 证据。CPU/GPU 只是执行设备；“F64 Rust native”“HIA integer backend”“T4 torch encoder”三个标签不能互相代替。

## 6. 完整返回与未来验收

每次操作至少保存 request 原字、输入数组、实际 returned 数组/标量、数值拒绝原因、attempted/returned/recorded/durable 计数、primal handle、source-after 和完整两流。保存失败与数值失败不能混成未调用。成功须 normal terminal、RuntimeReceipt、完整结果目录、GROUP_CLOSE/readback frontier、所有数组 bytes/SHA/shape、归档全成员 size/SHA/CRC/EOF 联合一致。marker 存在或 returned=true 均不能单独替代 ACK。

原 B2 streaming archive 的 1 MiB 分块验证可作实现参照，但新 profile 要重新声明文件/字节/目录深度上限；不能把历史通过自动移植成新格式通过。既有 UNKNOWN、FAILED、旧 SOURCE_MANIFEST 和两层归档全部保持；本轮没有恢复或重试远端。

`ACCEPTANCE_MATRIX.json` 给出有限的未来新资格：真实 wire + shape/profile 拒绝、两个原表的 hard/soft、tie、零风险、完整 q-VJP、wrong handle、非有限与 bracket 拒绝、返回保全/残缺档拒绝，以及积分/误差证书层不得越权。它们均未执行，且不需要模型、目标、硬 codec 或重新跑旧资格。未来若添加参数/积分梯度，应另版扩展矩阵与计数，不能把本 q-only VJP 外推。

## 7. 已保存 B2 policy/critic 原字定位的限制

`B2_PRETARGET_WORD_LOCATORS.json` 区分完整 typed capture 与 summary projection。Stage A 的 `mm4.stage_a.complete_generation_return` 保留真实 `rows[i].critic_return.values` 与 `policy_return.policy/log_policy`，其 original journal、logical index、close、readback 身份都来自本地已有 RESULT。根可沿已授权原件恢复，不必重新计算 policy。

本地 B2 RESULT 还有 baseline/shared 的五项 `routing_log_words` 投影。这能定位保存 log 词，不能从 log 反推出原 critic 五值或证明 policy 的理想 softmax identity。当前没有确认本地已展开的那份 pre-target critic capture；此缺口明确保留。本轮不读取远端 journal 或目标，也不以目标后的 action_values 替代 pre-target critic。

## 8. 交付含义

本片闭合了“哪个现有算子真正 native、具体在哪里接、哪些语义不能混用”的源码范围。它没有完成新 port 的实现、编译、安装、数值资格或 HIA 注册。可直接安排的下一开发项是上述独立 positive-table crate 与严格 runtime admission；Gaussian/finite-horizon/action-CE 的证明层继续使用已冻结 Fraction 合同，待真实输入证书齐备后再组合。
