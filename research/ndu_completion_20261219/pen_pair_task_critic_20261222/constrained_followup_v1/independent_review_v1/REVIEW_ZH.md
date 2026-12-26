# PEN constrained backoff 保存数据消费者：独立限定审阅

## 结论与范围

对最终 DELIVERY_INDEX **0c19f9c3a84e30f97569278b2974f78991405c36**（10,622 B，SHA256 d444388b1a2f76fda0a27f8b06ee8ad80a552581b4e1e4c0d97424ca4e12c65b）及 MANIFEST **3b5b70bf1b18165682e92906b1308974c35c13b5**，本次源码、符号推导和固定数据身份审阅未发现新的确定正常路径阻断。无需因本审修改已冻结四份 Python。

这不是新八例、消费者、native actor 或物理运行已通过的声明。本审未执行候选、Python 编译、资格、模型、H、宿主、HIA 或 ref 操作，只读取 Git、核对保存字段与有限整数账、创建不可变审计原件。未来实际调用仍须由 Root 绑定当前 runtime、真正的读写回调和最终收尾；core_completed 不能代替这些门。

最终包是 **15 payload / 125,664 B**，另有 index 和 manifest。新四模块与五个原样复用模块共 **90,103 B**。本审自己的 36 个不同 Git 对象共 **836,478 B**，首末全文读取一致；具体清单在本审 READS.json。全字节读取不表示对每一份大历史结果中的无关字段重新作科学验证。

## 1. 精确父子与证据边界

四份新源如下。

| 文件 | 完整 blob | 本审重点 |
|---|---|---|
| pen_constrained_backoff.py | bf08e33166929c42cb980e983518fd22f1d3eaaa | 16 规则、F64 字到精确有理数、同 μ 门、选择与相位准入 |
| pen_backoff_saved_inputs.py | f8016216c5a33ba22081cfa8009e50ba7d6dbd8e | 37 原输入、已知 H1 的严格接合、已接受 reconciliation、原始 shard/receipt |
| pen_backoff_saved.py | 46b1b5775f00a31af5398e1afbdb5c233175467c | FAMILY/SELECTION 两屏障、cal-only 选择、单次 test 分支、失败前缀 |
| backoff_cases.py | ffb676278bdb64a0b9bbadafc87fa0cd9b4bdbbc | 8 个新纯算术及顺序案例的固定预期；本审未运行 |

输入适配相对原 actor v4 的 pen_pair_rank_saved_inputs.py（c6008558c18a0b5b4e5059c7e88ee2b13cd8be8f），由补丁 0017bdc0cf56562593e35110445bb8dd5e0cfbac 精确给出：**8 hunks，+117/−18**。独立逐字应用正向重建新文件、反向恢复旧文件均相等，包含原 EOF。不是只比较规范化后的行。

首批 CORE_INDEX db078a12ff935990e4901c77ba4d562c0d85b5fe 的九件在最终包中原字不变。最终新增的是补丁、身份/静态/接口说明等，不是未审代码 delta。原 actor 的 α=1/8 更新未被调用，也未在此消费者中改写。原 critic、Teacher/Test 校验、数据与 transport 五个复用模块的 pins 已逐件接合。

实际父证据保持两层：

1. 原 NumPy science RESULT 6df71836c23d6b26547db0adfb5523dda73b57aa 仍 completed=false、QUALITY=false。固定科学工作已返回，唯一 entry_cleanup 为 actual_Owner_receipt_full_join；没有被重新标成 H0。
2. 已接受只读 reconciliation 的 RESULT 0f18bfd577b5caa3ef1f8f5c25df7e0c4a29d09b / MANIFEST 0954fdfe292e118a83feeec93564a1f078ad25a3，来源 publication 09b8d148ba24ffdeb92530a4bbefe520a3a14cf7。其 H 为 1a2b1d54a3a-d253-2e6c2，request digest d91b61c95dc282f206f3b42addebb295c84a2a88ab9156c66094375dc2f09eaa。独立读取 H_STATUS、H_READ 与 Root review，H0/完整/持久/终态及双 EOF 相接。

本审核对了 reconciliation 的 38 原文件首末身份、40 归档成员描述、13 源/授权文件与 runtime 首末，以及 teacher 1,280 行、test 1,024 行的两个原 stdout 摘要和唯一 samples 长度 1→2 差异。原 work_summary、5888 sessions、35328 points、5888 paid heads、1 ridge 和 2 个认证 exp 的字段保持原值。

这是对已接受保存证据的接合，未在本审重新运输 19.7 MB 的所有 shard 或解压归档。接口明确把原 H/Root 接受认证留给调用者；一份 accepted_reconciliation 字典本身不产生授权。历史 Root review 中 archive_full_bytes_collected_by_Root=false 字段不被这里改写为 true，也不被本消费者推论为新运行完成。

## 2. 固定 16 规则、可见信息与相位

pen_constrained_backoff.py 8–15、37–79 行固定：

- 三菜单为 (8,4)、(6,6)、(4,8)，baseline=2；
- 两个非 baseline action 各用阈值 0、1/32、1/8、∞，共 16 个按词典序编号的规则；
- 先按原三个 score 的最小值和原 action index 作确定 tie-break，再比较 baseline score 减被选 score；
- 阈值相等时保留被选 action；∞ 对该 action 总是退回 baseline。

F64 score 先按原 little-endian 64-bit 字精确解码为 Fraction；拒绝 NaN/Inf、长度和非小写十六进制错误。比较不经新的浮点减法，避免两个大 F64 数相减溢出或把相近值提前舍入。正负零在数值规则中相同，原字的来源仍保存。这只是固定有界来源上的比较接口，不是对任意未受限 Fraction 输入的通用复杂度保证。

pen_backoff_saved.py 的 FAMILY 写屏障先于 read_saved 第一次调用。calibration 阶段重算原 critic 的 128 个三-score 字并逐字对照原 FIT，16 规则仅从这 128 行选择。确定规则及 cal 结果 pin 经 SELECTION 屏障后，才允许进入 test shard。

无任何 cal 规则同时通过严格 moment 改善和两输出硬门时，返回 rule15 baseline、certified_improvement=false，status=no_certified_calibration_improvement；不把 baseline 的自差 0 写成严格收益，也不进入 test shard。若有通过，只检验已冻结的一个规则；test 失败不返回重挑规则。

“0 test 读取”的精确范围是 **0 test shard 尝试/0 test row 消费**。元数据阶段仍读已曝光的 QUALITY 汇总和完整 LABELS 以核身份和分割；INTERFACE_ZH.md 已明确这点。因此算法顺序成立，但不能宣称这个 test 重新变成独立未曝光留出。选择函数的输入是 score 与冻结阈值，不接 ID、真标签或未来输出。

两个写回调各最多尝试一次、16 KiB 上限；需要原 create-only writer 真正保存、fsync、全读回后返回 pin，不能只在内存计算 hash。未知写结果不得重试。异常消耗尝试，原 first_error/phase 和已返回前缀保留。

## 3. 原 critic 的数值语义和付费输出复用

原 pen_pair_critic.py 6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad 中 predict_words 使用保存的 7776 B critic，192 个 mean、192 个 scale 和 3×193 权重，逐坐标执行原 F64 减/除以及每 action 的乘后加序列。新消费者直接调用这个原实现；没有把另一个 BLAS/GEMM 结果当成原 score。

原 FIT 身份为 883596f7e9f2c6d9f8fb2eb9d8114c2ee9f26c2b，critic SHA256 e437d644c9182c5c2a28857ab8356acb685876959265258cb50f449641593aa0。fit512、192 维特征+截距、λ=1、不罚截距、一次 solve、没有 cal refit 的门保留。

原 Teacher 校验 1,280 行和 stop4/6/8 paid prefix，common-four 的 96 字必须与三个对应前缀一致；组成 pair 的 192 字保持原顺序。原 Test 校验 256×4 输出、三 action 与旧 learned actor、共同前缀、paid mask、余额、15 维成本和 native score words。

此消费者所做的是：在原先实际付费枚举过的三个固定完整菜单输出之间，按新冻结规则选择保存行，再计算离线反事实指标。它没有新 native actor，也没有把 teacher 的 Emitted session 恢复为免费 Ready。原 point emit/emit_inner 的 paid head、sum/8 readout、永久 Emitted 与失败前缀语义未改。

真正部署后仍须检验新控制器与同三个 score words 的 tie/阈值相同、同一 Ready 状态和不重置余额、实际选择后的 paid 输出相同，并计入 critic、比较、加载、调度等额外工作。本次 15 维原 point/head 差值投影不能把这些开销设成 0；完整物理价保持 null。

## 4. 同 μ 质量门、共享指数相关性与 CE 下界

设 n=128 或 256，ε=1/512，
μ_i=(511/512)U_n+(1/512)e_i。
每行两个错误指示为 e=(e_L,e_R)，correct count k=2−e_L−e_R。固定 reward=k/2，η=5，三个指数原子为 A_0=1、A_1=exp(−5/2)、A_2=exp(−5)。

原两次认证 exp160 区间通过原 RESULT.exp_work 和 QUALITY.certified_atoms 绑定；这里没有调用新 exp/log。对候选减 baseline 的同一原子总计数差 ΔN_k，顶点 i 的系数为

    c_ik = [511 ΔN_k + n(1{k_new(i)=k}−1{k_base(i)=k})] / (512 n)。

先把同一指数原子的带符号系数合并，再用 c≥0 取 [c lo,c hi]、c<0 反向取区间端点，是正确的相关外包。baseline 自差因此严格为 0，不被独立两矩区间宽度污染。

对每一个输出 j，d_i=e_new,ij−e_base,ij，最坏同 μ 误差差为

    S_j = [511 Σ_i d_i + n max_i d_i] / (512 n)。

通过条件是所有顶点 moment 差上界严格小于 0，且 S_L≤0、S_R≤0。joint moment 的改善不能覆盖任何一个输出硬门的失败。moment 的 lower-max≥0 时，所有顶点严格改善已被排除；其余未决区间不冒称通过。

设 U 为全部顶点差的最大上界，U<0。线性推广给整个同一 μ 凸集 ΔM(μ)≤U。因本 profile 的 reward∈{0,1/2,1}，0<M_base(μ)≤1。令 t=−U/M_base，正矩条件给 0<t<1，则

    CE_new−CE_base
      ≥ −log(1−t)/5
      ≥ t/5
      ≥ −U/5 >0。

所以 same_mu_CE_gain_lower=−U/5 无需新 log/exp，方向正确。原 uniform_CE_bounds 保留均匀根的语义，没有冒充 worst-μ。若未来 reward 加入尚未定价的费用，M_base≤1 不可默认继续成立，这个常数下界要重新证明。

## 5. 恒定 whole-policy 混合的不可改善结论

从原 QUALITY f36d3dbe294a8e453b3d9c6bd4ef9549ebffaca5 独立汇总保存的 binary error 字段，四列两输出计数为

    a0=(59,232), a1=(230,232), baseline2=(230,41), learned=(144,120)。

第二输出相对 baseline 的均匀差系数为 c=(191,191,0,79)/256。均匀测度属于这组 μ 的凸包。若恒定完整 policy 权重 w≥0、Σw=1 满足第二输出硬门，则 c·w≤0，非负性直接强制 w=(0,0,1,0)。所以该四列恒定混合没有严格新增收益；不是一个 solver 近似结论。

对于 min ΣM_a w_a，λ=256/79、z=M_2 给出有效对偶：
M_a+λc_a≥z，baseline 为等号；其余列因 M_a>0、M_2≤1 严格满足。若只使用 256 个 robust 顶点，每顶点 λ_i=1/79 聚合成同一均匀约束。对偶符号与缩放正确。

这个结论只限这四列的恒定 root 权重。它不排除输入前缀相关规则、不排除别的策略列，也不排除更换真实 readout 后的新 law。当前 16 规则仍要按独立的 cal/test 门验收，不能从恒定混合证明直接得到其可行或不可行。

## 6. 工作上限、收尾和运行前置

独立静态复算与最终 PLAN 相接：

| 项目 | 固定上限/数量 |
|---|---:|
| 保存输入 | 37 件，19,707,891 B |
| cal 无通过时逻辑输入前缀 | 29 件，0 test shard |
| 37 各成员 cap 之和 | 50,814,560 B |
| 原输入完整首末两遍 open | 74 |
| 正常完整首末预约字节，含逐件 EOF | 101,629,194 B |
| 正常 block 读调用上界 | 206；按实际固定大小整读为 148 |
| 原 score reference | 384 次，1,152 个 F64 score words |
| 16×128 cal +256 test 顶点 | 2,304 |
| 共享指数系数项 | 6,912 |
| 两输出误差项 | 4,608 |
| 原 logit 比较 | 52,992 |
| 原旧 test 计数复核 | 2,048 |
| selected-menu 15 维差值项 | 3,840 |

52 MiB 是 reader 的逻辑 payload 准入上限，不是完整外层首末读取总额。上表两遍预算之外，调用者还须计源/runtime、输出读写、失败收尾与真实短读的预约。206 是正常路径的块数界，不能代替原 Reader 对每次实际 read 的硬上限。最终 PLAN 的 wall/memory 仍未填，本审没有据此宣告实际资源足够。

八个新纯例仅作源码/手算审阅：6 次 gate 共 15 vertices/45 系数/30 错误项；8 次 word decode、23 次 choose、6 次 phase guard 的固定结构相接。没有运行这些例子，也没有把预期异常转换成实际通过。

run_saved_backoff 的工作在正常分支或 baseline fallback 都在成功 checkpoint 后才记录 core 完成；异常报告保留 phase/类型/消息与尝试前缀，再上抛给原外层。原 callback/Reader 和外层 cleanup 仍需真正执行，不能靠这里一份完成对象假定最后 Epoch、首末源和输出保存成功。

## 7. 剩余算法缺口：joint critic 不识别逐输出风险

仅学习 joint reward moment 不能恢复两输出风险。例如 deterministic correctness (1,0) 与 (0,1) 的 reward 都是 1/2，moment 都是 exp(−5/2)，但两个输出错误完全相反。因此 joint critic 排序下降既不能保证 S_L≤0，也不能保证 S_R≤0。

当前消费者通过真实保存输出的两个硬门防止这项错误，所以这不是要求改动本轮冻结 16 规则的阻断。真正后继应另立固定训练 epoch：fit-only 训练两个逐输出风险目标；保留 joint moment 目标；校准和最终接受仍逐门核实，风险点估计不能自动当置信上界。

早停 readout 也应独立研究。原 head 训练/完整八点合同与中间 sum/8+last 特征可能有分布差异；当前错误计数只能提示问题，不能证明它是观察到失败的原因。若另训 stop-conditioned head，就改变了 decoder 权重、终端输出与 law，必须重新保存其真实输出、费用、数值身份及后续 critic 目标，不可继承旧列或本轮通过结论。

两折 cross-fit 可以减少自拟合目标的乐观性，但两折头与最终全 fit 头是不同目标。若最终头重新训练，旧 cross-fit 风险不能直接给它上界。要么把它仅用作训练提案并对最终固定头独立核验；要么预先固定 fit 内 decoder/critic 分段并永久冻结前段训练出的头。任何方案均不能恢复已暴露 test 的独立性，也不随本审改写现有 α、split、菜单或质量门。

## 最终可据本审声称的事项

可以声称：固定源码/数学/身份接合已完成限定独审，未见新的确定正常路径阻断；未来调用可沿已列接口接受或如实拒绝。

不可以声称：新消费者或八例已实际通过、新条件策略已改善、旧 QUALITY=false 被修复、物理控制器已经执行、一般递归 NDU/连续 QVI 或非凸神经网络全局最优已经解决。所有这些新实际字段继续为 null，原不利结果保持原字。
