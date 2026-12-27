# 固定 hard-codec 下界终端：独立源码审阅

## 结论与范围

**ADMIT_FIXED_PURE_8：在本包声明的条件内，未发现阻止固定 8 组合成资格的数学或入口接线错误。** 只准入 `run_once.py → qualify_lower → lower_math` 的既定 33 请求、25 成功返回、8 预期拒绝计划，不是资格已经通过。新 Joint/Direct live outer 的完整保全、总资源、正常任务和目标 export 准入仍未闭合，故 live 执行状态为 **NOT_ADMITTED_PENDING_OUTER**，与作者协议一致。

冻结 HANDOFF：2,157 B / `1fb0dc25ba17fbb4fb6e2608d30a95dd8fc5bb4c87e50eeed0e2aacb98df96a6`；SOURCE_MANIFEST：2,200 B / `2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479`。已实际核完 15 payload + MF、16 ZIP 成员 SHA/CRC/EOF/原盘一致及 24 依赖身份；6 运行 Python + 1 封包 Python 只做 AST/compile。新 6 运行源码、THEORY、INTERFACE、两协议、README、STATIC_CHECK 和 sealer 全文审阅；旧依赖的完整语义范围逐件记录在 METADATA_REVIEW。没有导入候选、调用数学函数、模型、codec、native、目标、H 或 Git。

## 1. 原 codec、长度及完整评分分母

完整阅读被钉住的 `memory_codec.py` 和 `neural_media_codecs.py`。

- `memory_codec.compose` 保持 observed memory 的字节 extent，仅在原 input-only missing offsets 上从 `head[offset,33:127]` 的 94 类取第一个最大者；visible 字节复制。此入口没有 EOS。另一个 `neural_media_codecs.emit(mode=0)` 有 256 EOS/自由长度，不能沿用当前证明。
- `quality(0,...)` 在整数 byte tuples 上做 Levenshtein，分母为 `max(1,len(values),len(expected))`，不是 Unicode 字符距离。新 binding 强制同非空字节长度 1..63、所有 visible 相同、全部 missing target 为 ASCII 33..126，此处分母才能等于 n。
- RGB/video 实际 Python 表达式为 `127.5*(value+1)`，PCM 为 `32767*value`，随后 `round` ties-to-even 和整数 serializer。没有额外连续→整数→连续转换。
- 数值质量原分母为完整 N·D²：N=3072/16000/12288，D=255/65535/255；不能换成 missing_count。PCM target -32768 合法，生成最小 -32767 与之相差 1，Q04 明确保留。
- 原 joint 是 `sum(q)/8 + min(q)/2`。新代码沿用，不是旧 normalized soft-min。

`lower_binding` 保留原 corruption、baseline close、release/generation、emission/连续输出对应检查，监督全部 missing text positions。它不增 T 参数、不把旧四槽 DP 标签冒充完整目标，也不改变生成 mask。固定 public binding 与 8 observed 的 bytes/SHA 钉住两条旧 dev。此次未读媒体或 target 正文。

## 2. 文本下界及所有 VJP 分支

令 d=max_other(logit)−target_logit，ell=max(0,1+d/256)。错误 argmax 必有 d≥0，包括目标并列但输掉首下标的情况，所以错误指标≤ell。同 extent、visible 相同给出 Levenshtein≤Hamming≤Σell；原硬质量非负，因而 `max(0,1−Σell/n)` 是下界。

EOS/不同长度时，合法编辑脚本上界还包含尾长 `|n_o−n_t|`，分母也须用原 max 长度。源码拒绝这些输入；不能只把 n 换成一个上限。多字节 missing target 被 ASCII 门拒绝，不能用字符数替代字节数。

|分支|核对结论|
|---|---|
|raw>0、活动 hinge、competitor 唯一|target +1/(n·256)，所选 competitor −1/(n·256)，其余 0|
|raw>0、hinge 严格不活动|该位置 bars 为 0；inactive max tie 不破坏当前 hinge 的导数|
|raw<0|raw 连续且局部为负，max0 局部常数；零 bars 并清除内部非光滑标记合法|
|raw=0|保守拒绝普通 VJP，保留 raw、分支、选择向量|
|活动 competitor tie 或 hinge=0|拒绝普通 VJP，不把首分支当普通梯度|
|硬 argmax tie、surrogate competitor 唯一|surrogate 可以普通可微，但不是硬 argmax 梯度|

`LowerTerminal` 在边界返回 `declared_boundary_terminal_rejected`。原 Joint `_call` / Direct `call` 先保全完整 provider return，再由 kind 门拒绝；没有暗中放行。joint 最小模态 tie 也保守拒绝。特殊复合点可能更光滑，不影响这种拒绝的正确性。

## 3. 数值误差、binary64 门与 joint

以保存 F64 output 的精确实数为 x。RGB 的 x+1 绝对舍入误差≤2^-53，再乘127.5误差≤2^-46，总和<2^-45，选2^-44安全；PCM单乘误差≤2^-39，选2^-38安全。条件是原 Python binary64 RNE、渐进下溢与固定表达式；这不是整个生成网络的 IEEE 包围。

最近整数包含 tie 时仍有 |round(z_hat)−z_hat|≤1/2。delta=1/2+epsilon，gamma=1/1024，Young 给 `(c−t)²≤(1+gamma)(a*x+b−t)²+(1+1/gamma)delta²`。对 missing 求和、visible 误差由准入证明为零，仍除以全 N·D²。硬质量非负使 max0 合法。raw>0 导数 `−2(1+gamma)*a*r/(N*D²)` 正确；raw<0 零；raw=0 拒绝。导数针对 post-tanh 输出，末端没有再乘 tanh 导数。

`binary64_dyadic_in_unit_box` 对约分 Fraction 要求范围 [-1,1]、分母为2幂且指数≤1074、分子绝对值 bit length≤53。这在有限范围内既拒绝非 binary64 有理数，也覆盖 normal/subnormal/±1/0：significand≤53位且最低位不小于2^-1074即可准确表示。此次是表示条件推导，没有调用候选枚举浮点。Fraction 不区分±0，但完整 output arrays 原字仍保存，局部实数公式对两种零一致。

四下界均在[0,1]，原 mean/min 单调给 `0≤G_lower≤G_hard≤1`。唯一最小的 quality bar=5/8，其余各1/8，总和1。原稿对 normalized soft-min≥min 的方向正确；不能把旧 normalized 结果改名成下界。

## 4. 实际 live ABI 与同 law 比较

完整对照 `StateStep`、`NativeScalarStep`、`mm4_live_reverse` 和 `direct_live` 的实际源。`LiveTape.native_steps` 是两 row 的 tuple，每 row 4 个 `StateStep`；`step.steps[0]` 确实有 coefficients/weights/increments，外层有 current_fees。因此 `preferences_and_event_words` 的投影没有字段或嵌套 ABI 错误，比较前先保存完整返回。

此投影只覆盖实际三系数、native 归一权重、increments、current fee 原 hex 词，不是独立全目标准入。目标律、root/encoded/owner、policy、terminal/static/dynamic/critic fees、source/normal/target export 及共同域仍须未来 outer 绑定。它不证明全盒单调，也不提供全图 IEEE allowance。旧 `whole_box` 诊断或成功 normal 不能替这些门通过。

新 provider 返回原四个完整 cotangent arrays 和 Fraction value。旧 full reverse 的 value/policy、paid trace、root carry/readout、系数链沿原实现；本包不重写。Direct 固定 mask15，逐行先扣 static fee 再 context CE；独立梯度只更新 8 个生成块，3 控制块为零方向且字节不变。起点/terminal/step 在显式 gate 核同，不复用 Joint AFTER 或 Joint 梯度。

逐 θ 的递归下界要求 hard/lower 使用同 conditional law、同 actor/raw log words、同 rho/kappa/A、同费用位置，整个比较盒 C0 对 child 非减。则叶下界→同 terminal fee→C0→同后置费→action CE→context CE 逐层传递，不扁平化为路径 CE。同一 raw 正权内部也单调，但不抹 raw mass 偏移。该命题不推出 lower(new)>lower(old) ⇒ hard(new)>hard(old)；Q02 保留反例。

未来验收仍需完整新 hard before/after。若仅以界接受更新，须可信 lower(new) 下端严格超过 hard(old) 上端，并同目标语义。margin、FD、非零 bar、lower 上升均不能替代此门。

## 5. 固定8组与保全范围

Q01..Q08 请求数静态核为3/2/5/3/3/6/5/6，总33；Q03两拒绝、Q06两拒绝、Q07四拒绝，总8，其余25成功返回。覆盖分支FD、lower改善但hard不动、hard tie与surrogate tie区分、hinge/floor/min、半格/PCM -32768、完整尺度梯度、extent/visible/ASCII/type拒绝、四模态与独立整数/byte编辑参考。Q08是有理 nearest-even参考，不是实际codec；IEEE局部误差另由条件证明。

它不是穷尽binary64/Unicode/全live图资格；完整数组→terminal→11块反传、真实目标释放、全树共同域、新outer容量均未被这8组合成案验证。作者已分层声明，本收据不要求为有限源码准入扩为重复矩阵。

runner先写request，完整return/failure先于资格检查，每组完整observation先于assert；第一非预期异常保留FAILED_PREFIX并停，不自动重试或改参数。SOURCE_BEFORE/AFTER重新核同一完整MF；ZIP成员全读CRC/EOF/字节相等，preservation不成功时最终receipt不能passed。正常作业状态另由root独立获取。文件fsync+读回不被本收据扩大为任意掉电下的目录持久性证明。

资源为CPU40/45秒、math wall40+seal15、AS256MiB、记录2MiB/raw16MiB/ZIP24MiB、起始磁盘64MiB。未实测性能。未来640 payload、32LINEARIZE+8VJP仅是路径设计，不是全部named/typed/retention资源闭包。

冻结候选、旧实验和共享ledger均未修改。源码准入、实际资格、真实收益及泛化须分别登记。
