# 939b 固定 Q147 合同接入原生有限块规划器：静态审查

## 结论

原生 32 例资格已经完成。对 939b 原始编译源和已保存报告的独立静读表明：**不能把 46686 项完整验收数直接当成原生坐标器的变量行数，也不能把原 148 维 LP 直接装入 147 维 ABI。**

完整验收中的固定 Belief trust、常量动作比较必须保留；在固定 B49 的条件下，它们可作为不可变前置门单独绑定。原 Q 可变比较只有 13165 行。再把原量化内盒的 294 条上下界显式转为线性行，可得到 M=13459、d=147 的 Q 空间问题，符合当前已资格 ELF，无须改变 MAX_ROWS、1 MiB 缓冲区上限或重编译。

这里有一个必须公开的目标变化：原 LP 最小化相对 R3 的 L∞ 距离；已资格原生算法是欧氏投影 proposer。取 v=R3_Q 后，它处理同一 Q 可行域上的 L2 目标，不能声称复现原 L∞ 最优解或全局最优 NDU。

本次仅阅读已恢复源码、JSON 报告与原 ABI，进行符号推导。没有 import 原科学模块、构造新矩阵、计算新隐藏状态、选择新 witness、调用 solver/reference/native 或生成新模型。

## 1. 原问题的真实计数

| 合同部分 | 总数 | Q 可变行 | Q 无关固定门 |
| --- | ---: | ---: | ---: |
| 原19943比较 + 固定路径16比较 | 19959 | 8865 | 11094 |
| 新增暴露16世界比较 | 10322 | 4300 | 6022 |
| 合计比较 | 30281 | 13165 | 17116 |
| 原8202组双 trust | 16404 | 0（B固定） | 16404 |
| 全196头 R4 范数 | 1 | 非线性 Q 依赖；原 LP 用保守内盒保证 | — |
| 完整原验收 + 新验收 | 46686 | 不能作为一个同质矩阵行数 | — |

原保存 COMPILE_REPORT.private.json 明确记录：旧数值 LP 9159×148，新合并数值 LP 13459×148。新 LP 的 13459 行是 13165 条可变比较 + 294 条 epigraph 行；另外147个 Q 上下界通过 solver bounds 提供。新6022条恒定比较没有被塞进数值 LP；它们在原编译时按真实严格/非严格 tie 门单独核验。旧11094条常量仍在旧 A 的完整行记录中，但 active 列表不包含它们。[S1–S4]

因此，36364 + 10322 = 46686 是完整验收计数，当前内核确实不接受 M=46686。接入方案不修改 M，也不删除任何验收门；它显式区分“待优化变量约束”和“固定参数条件下已经独立验证的门”。

## 2. 变量、方向与舍入收紧

原 Q 向量采用 absolute coordinates，顺序是三个 Q 动作块，每块48个 w2参数后接1个 b2，共147个原 F64 数。基点 q0 是原 R3 的 Q147，而非已成功的939b候选。B49与所有非 Q 字面字段保持原 R3。[S2,S5]

对变量动作比较，原代码构造：

    A_i · q ≥ rhs_i

A_i 由 witness 对应的 +H49 和 competitor 对应的 −H49 组成，非 Q 动作只贡献终端常量。当前原生坐标器接受 a_i · x ≤ b_i，因此映射必须是：

    a_i = −A_i
    b_i = −rhs_i
    x = absolute Q

F64 数的单独变号可以按 sign bit 实现，避免引入额外舍入。不能只反转右端或只反转矩阵。

旧比较使用已保存解析终端区间，在固定 B49 下将终端下界移到右端，再增加事先固定的 RN32 误差界 E_i 和 guard 2^−36。新变量比较使用原保存 R3 terminal 常量：

    rhs_exact = margin − terminal_constant + E_i + 2^−36
    rhs_F64 = upward_F64(rhs_exact)

其中 competitor 索引优先于 witness 时 margin=2^−20，否则为0。新恒定比较必须使用原 constant_pass：较优先 competitor 要求严格正，其余要求非负；它们的 guard 与量化误差都是0。把 guard 统一施加给新恒定零 tie 会改变原合同。[S2–S4]

由于 rhs_F64 ≥ rhs_exact，转换后 b=−rhs_F64 是原 ≤ 方向上的内向收紧。后续必须绑定 exact RHS、保存 F64 RHS 字和符号映射，不能把普通浮点比较称为 exact 可行性。

## 3. 原归一化条件与内核兼容

原旧/新 H49 均绑定保存隐藏表示，最后一维为精确1；变量比较的非零块是 ±H49。若完整实际保存 H 字满足 |H_j|≤1，每个非零变量行便天然满足当前内核 |a_j|≤1 且至少一个分量精确±1。上下界行本身是±unit行。因此不需要数据依赖的行除法、重归一化或新的误差预算。

目前完成的是源码与保存计数的审查，**尚未扫描全部实际 H/A 原字验证 |H_j|≤1**。原源码对 H 的 finite/bias 断言不能替代这一步。接入冻结前必须逐原字检查，任何失败应按原合同拒绝，而不是先改行比例再冒称同一问题。

对于这些行，q_norm 是内核实际逐项 RN 平方和，1≤q_norm≤147；它的倒数仍按已资格 profile 得到 RN64(1/q_norm)。本次没有将其替换成理想精确行范数，ratio仍是 RN(r·RN(1/q_norm))。

## 4. 消去 t 的确切含义

原148维 LP变量为(q,t)，目标和约束是：

    min t
    A_active q ≥ rhs_active
    L ≤ q ≤ U
    q − q0 ≤ t·1
    −q + q0 ≤ t·1
    t ≥ 0

对任意有限 q，存在 t≥||q−q0||∞。因此，原 LP 可行集在 q坐标上的投影严格等于：

    D = { q : A_active q ≥ rhs_active, L ≤ q ≤ U }.

这允许一个新的 L2 proposer 使用 D，**不允许把原 epigraph的 t列删除后保留其余行**。后一错误会把 q≤q0 与 −q≤−q0 同时施加，强制 q=q0。

最小复用合同为：

    objective: 1/2 ||q−q0||²
    v = q0
    x_initial = v  (raw F64 words equal)
    lambda_initial = +0 for all M rows
    M = 13165 + 147 + 147 = 13459
    row order:
        all old active comparisons in original order;
        all new active comparisons in original order;
        upper box rows;
        lower box rows.

原 LP 与该接口碰巧都是13459行，但末尾294行的语义不同：原 LP为 epigraph，原生 Q投影为 box。行类型、顺序和完整 SHA必须显式区分，不能仅凭相同行数复用旧矩阵 pin。

这个 L2 objective 是明确的新 proposer方法选择。若要求字面重现原 min L∞，当前 ELF不支持该问题；需要另行设计并资格化 LP/epigraph方法，或另立有证书的固定t可行性序列。不能暗中改变维数或给 t加二次正则后仍称原 LP。

## 5. 原量化内盒与 R4

原 halfside h 为向内的128位 dyadic平方根，满足：

    147 h² ≤ 16 − ||B_R3−B_parent||².

每个坐标的事先固定 RN32 误差界为δ_j。原连续候选的 exact内盒是：

    parent_j − h + δ_j ≤ q_j ≤ parent_j + h − δ_j.

原 F64 solver bounds L/U进一步向内舍入。用这些相同 L/U构造±unit约束，比上述 exact内盒更紧。若最终连续 q确实在该盒，且原 exact RN32转换与邻居门通过，量化后的Q留在 parent±h 的外盒，继而满足原全196头R4充分条件；B49仍保持原字。[S2,S5]

这一内盒是原半径球的保守子集，不证明原球上的全局最优或全域不可行。固定 B的16404个 trust门也必须与原 R3和 reference的原字绑定，不能因这次只有147变量就省略证据。

## 6. 实际资格与新提案之间的边界

原 LP_REPORT保存了25个微小负 tightened浮点 residual，最小值约−1.4285754874×10^−15；原 solver数值门允许2^−42容差。原源码和报告均明确没有逐行证明连续返回点满足全部 exact robust tightened约束。[S6]

原939b量化模型通过原 exact比较/信任/范数门及实际模型和值门，并不能倒推这个更紧的连续内域已经得到 exact非空证明，也不能让新的 L2 proposal直接继承939b的收益。有限轮原生坐标更新返回“完成固定块”，只说明按冻结表达式执行了步骤。

新 proposer若将来获准执行，应将以下对象分开：
1. 原始 exact 问题和固定常量/Belief门；
2. native实际 F64轨迹与完整λ；
3. 连续末点对固定数值内域的 exact检查；
4. 原 RN32转换及量化候选的完整原验收；
5. 对新候选实际动作/价值的验收。

本次没有执行上述新流程。原已消费的 B49不可行问题、旧QP和旧32例资格均不重复。

## 7. 有限接口与后续准备量

在 d=147、M=13459、n=512 时：

    input_bytes  = 384 + 8*(2*147 + 13459 + 512*148) = 716616
    output_bytes = 384 + 8*(2*147 + 13459) + 512*128 = 175944

两者都低于原1 MiB每段上限。一个完整 sweep为26个512行块和末尾147行块，共27次目标调用。这只是静态次数推导，不是执行授权或已承诺的迭代预算；K、是否作末点 exact门和所有资源必须在新的 request中单独冻结。

最小数据适配器只应读取原 prelaunch数据、已保存 witness/quantization界、原R3头和实际行顺序，输出按当前ABI构造的完整 rows、L/U和 binding。不得重新选择 witness、改 margin/guard、使用939b成功点作为未披露 warm start，或借重新编译原流程去重跑模型、argmax或LP。

在具体冻结前仍需闭合：全部原件字身份、旧/新比较的完整 row map、真实 H/行的 unit约束、R3 Q原字来源、固定门原证据及新来源绑定、owner/problem/profile/generation摘要、单次执行预算和有界完整输出保全。这些是适配器准备缺口，不是32项原生算术资格失败。

## 证据与读过的原件

- [S1] COMPILE_REPORT.private.json，2503 B，SHA256 2ad1723153079f9a30b87e9d2df0523937b0274445149f8db3146a06274f0d59。
- [S2] source/upstream/quantization_robust_lp.py，9439 B，SHA256 4cd9c3b95d98d7e8ff2bb787ed265c30e2461c78d9d2244469b8bfecc796e3f8。
- [S3] source/upstream/fixed_belief_linf_lp.py，10117 B，SHA256 9c411a2d60beea61211c8af5c97e02de86f27c3444fd53aeb8876a0f2442f209。
- [S4] source/original_attempt/source/fresh_constraints.py，12221 B，SHA256 a5fdfafe7e498e3782c253e79fd437497231130ba37db0ab005a14f96184adc1。
- [S5] source/upstream/freeze_lp_rounded_Q.py，4691 B，SHA256 53410dd051b9bc027c552fa462637df591d68aab9155c88fd009e30779d7ae50。
- [S6] LP_REPORT.private.json，1005 B，SHA256 064f46d43c89126a56815707716ff7845d836e2604ad39d4adf69fa6ac06c195。
- 补读 source/upstream/compiler.py，13906 B，SHA256 c3aa2f9b40550a090ae0d1b1d05636e82473cab9d7a1367e80918f95cd542c66。
- 补读 source/original_attempt/source/load_saved_inputs.py，9255 B，SHA256 c9e3c09d6240721a96a711ef9ad27ac94e4029fe5672f3372eef5558ff266171。
- 补读 source/original_attempt/source/execute_once.py，12876 B，SHA256 a04ea33bf312901fa1278401c3c4c4e83db319aa160d576970e2bcf045ef0c6f。

以上原件均来自 /tmp/wsp601614-q147-matched-recovery-20261220-v1/recovered_sources/，由 Neuron从原两个完整Library包恢复后供只读。本人核了上述实际文件的字节/SHA并全文阅读，没有宣称自己重复核验了其整包所有成员。

现成原生资格：runtime commit 78b53d88975f51a45c88b5212172c01261dec525；ELF 75352 B / 47f4415cf7a44cf34f2a255f756f1c805c3f281c76178e453983f5ff9d950f28；完整32例实际 Library libfile_fde3_f-08881d2bb838819197d6adf6125f6dbe_8da960a3c0b48191a74898256d846263。

