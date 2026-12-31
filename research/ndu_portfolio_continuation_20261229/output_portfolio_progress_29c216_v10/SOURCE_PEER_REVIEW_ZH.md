# 联合策略与参数有限搜索 e9a5：独立源码同行审查

## 结论与唯一身份

**ADMIT_CONDITIONAL_SOURCE_ONLY；本次完整读本内未发现确定必须修复项。** 本结论准入的是固定数学源码，不能替代新载体、来源、预算与实际结果准入。本次没有导入项目模块、构造图、调用 Fraction 数学核、求根、执行负例、调用 H 或读写 Git；新实验 actual 仍为 null。

唯一源目录为 `/workspace/library-files/hepta_private_ci_29c21622_work/ndu_theory/q4_joint_policy_parameter_v1/source_package`。SOURCE_MANIFEST.json 为 4,521 B，SHA256 `e9a5a915998c62bdf8c2d69990de6cfb7633554c38cf54c56d3bcef3bd61142f`。完整 SOURCE_ORIGINALS.zip 为 634,575 B，SHA256 `c36e049e8fdca58f2e7f2d717fa6ee787d74b603cec0374260db0c5e18107bc4`，37 payload 加 manifest 共 38 成员。完整原字保存在本 peer 的 readset 与 SOURCE_ORIGINALS.original.zip。

已全文读八个新增活动模块，共 62,369 B；并全文核对相关十四个继承 Python、三个固定输入、理论、实现/资源合同、16 负例登记、profile 和完整方向适配差分。两个方向父稿按原 ZIP/完整差分逐字接回；不是仅依据作者汇总。24 个 Python 的 AST 只用于元数据核验。独立核对的 1,853 项字节、ZIP、AST、来源与计数关系通过，不能把这个数量当数学证明或运行次数。

## 1. 两种值表和真正可行下界

`jp_suite.produce` 对每个登记 θ 真实调用一次 `physical_model.build_graph`，然后依次调用 `dc_control.evaluate(..., choices=None)` 与 `dc_control.evaluate(..., choices=optimal['choices'])`。13 点共 26 表，基点另加旧 fixed-own，合 27 表。旧 graph 中 γ=4/5 保留为物理父身份元数据；新 `dc_control` 的所有效用 Flow 使用 K.GAMMA=1，Reset 为 1，time fee 来自固定 H 与实际时钟差，未混入旧折扣值。

关键不是文件名而是递推变量：`dc_control.evaluate` 为每张表独立建立 values；其 `action_values` 读取本次 values 的每个 child，own 表只在全部动作已用这些 own children 计算之后选固定 label。因此 own 可行下界没有偷用 optimal children。`dcr_control.table` 用自己的 values 重建相同依赖，逐状态、逐动作核 child、post fee、风险端点、原始包围、域交、选择与 root，不导入 producer。

有限 rank 为 2n+k。Flow 降 n、Reset 降 fuel，终端 n=0 的合法 Reset 也完整保留；Reset 回同 θ origin，carry raw/history/n/已付费用，不把已付费再减一次。Stop 支付 1 单位且不折扣。Flow 的随机 post fee 位于 G+ 内，只有确定性 pre fee 与 h·C_T 在外。本登记 setup fee 及其导数均严格为零，完整源与 reader 都核了该前提；本结论不推广到未经改稿的非零 setup 分解。

G+ 的正概率分布约束给坐标单调性和现金平移，因此可对 lower/upper 端点分别求值，再对 max 取 max(lower)/max(upper)。独立保存 reader 仍核每个完整值并列组支持前缀和 Q96 平方见证。表的 first-max-lower 只作为完整可行策略提示；不是精确 argmax 证明。

每点 gap 使用 `[max(0, optimal.lower-own.upper), optimal.upper-own.lower]`。由可行性与包围可知真实 gap 在内；reader 另核上端不小于下端。两请求固定 μ=(1/2,1/2)，没有训练初始权重或逐请求归一化。

## 2. 接受门、状态和登记集边界

producer 的 `select` 与 reader 的 `expected_candidates` 分别重建全部 12 个参数候选。严格参数门正是 `candidate own.lower > baseline optimal.upper`，而非与原较差 fixed-own 或 baseline selected-own 比。该门证明候选可行策略超过基点全部参考策略的最优值。最大 gain.lower 获胜，精确相等保留登记先后；两套实现分别使用稳定 max 与严格替换，语义相同。

没有参数候选通过时，基点 selected-own 只有严格超过 `min(old fixed-own.upper, baseline optimal.upper)` 才允许 POLICY_ONLY_IMPROVEMENT；参数状态仍 HOLD。其他情况保持原完整参考状态。这里收紧 fixed-own upper 合法，因为旧 fixed-own 本身属于同一有限可行类；空交拒绝。参数通过或策略单独通过时还重核相对旧 fixed-own 的严格正 gain 下界。

13 点登记集的下界是这 13 个可行 own 下界的最大值，上界是 13 个 optimal 上界的最大值，故真实登记集最优值被包围。提交策略 gap 上界是该统一上界减提交 own 下界。它不覆盖连续 [-1,1]^3 的全局最优，不是共享神经 actor 表达性结论，也没有将 NDU gain 等同于质量 gain；候选 quality、compute、duration、time fee、risk 的有利和不利变化均保留。

STATE_BEFORE 是这个新实验声明的 θ0 与旧固定历史策略参考状态，不是父实验或项目文件的当前状态观测。policy identity 覆盖全部 564 项 choices 的 canonical JSON，而非只对 reachable 子表做摘要。`jpr_main.verify` 返回的 commit 明确尚须所有 negative 与 reader 外层生命周期通过；新载体必须在这些门之后才发布成功状态。数学 API 自己不写项目权重，也不负责外部原子提交。

## 3. 冻结策略梯度与切换边界

producer 的 moment 路径使用原始一二阶矩；reverse 路径使用 pairwise variance 和中心化 law cotangent。reader 分别用自己的区间原语和保存平方端点验证。两方向父稿适配差分只改变允许的完整可行策略身份及结果 policy pin，没有改变数值公式。

对固定完整策略，净 child 为 v，m=Σp v，S=sqrt(1+Var/h)。其实际链式法则为 q_i=p_i[1−β(v_i−m)/S]，ψ_i=v_i−β(v_i−m)^2/(2S)，dG=Σq_i dv_i+Σψ_i dp_i。Σdp_i=0 允许从 ψ 减去其 p 均值。moment 路径的 dmean、dsecond、dvariance 给相同导数。随机 post fee 的 law 影响保留在净 child 与 ψ；固定单价和时间没有直接参数导数，但期望成本的 law 导数并未消失。

原物理 dp/dquality 已是固定历史上同一共享 θ 的总导数。新 reverse 只沿 NDU scalar continuation 累加 omega，重复 child 的 incoming 采用加法；没有再做一次物理 parent pullback。Reset 的 scalar adjoint 为 1，同 θ origin 导数已包含在 child primitive 总导数中。μ 固定；setup 直接导数为零。所有未到达状态的表仍保存，不能据此把它们误称实际路径采样。

本图全部参数盒的费用域给净 child 振幅至多 803/800，β=1/2 时 signed density 下界 797/1600>0。加上 p_i≥23/128 与平滑物理多项式，固定策略在相邻参数域内处于严格 full-support，G+=G0；程序还对实际 outward boxes 再核同一域。此项是固定策略可微性的理由，不能用仅 13 点数值代替。

一般 max 并列处只可用有限策略的方向 Danskin 公式，不存在任意方向共用的普通梯度。代码仅当**全部多动作状态**的所选 action.lower 严格大于所有竞争 action.upper 时，才额外标记 Bellman 梯度资格。这是保守充分条件：它证明全状态唯一最优且连续邻域内不换策略。否则结果一直明确 FROZEN_SELECTED_POLICY，不会把展示标签当最优梯度。

## 4. 独立 reader、完整变异和类型

AST 递归进口闭包为 `asr_exact, asr_support, dc_contract, dcr_control, jp_contract, jp_registry, jpr_directions, jpr_main, jpr_negatives, q4_read_exact, q4_read_graph, verify_gplus`。没有 physical_model、producer 数值核或 isqrt。`q4_read_graph` 会做独立 primitive 关系算术和完整历史重建；这里的“没有 builder 调用”不能解释成没有验证计算。

严格 tagged Fraction、拒绝 float/nonfinite/重复 JSON key、递归类型比较，保持 bool 与 int 区分；只允许 tuple/list 作为同一保存数组的表示差异。完整 canonical policy SHA 由同一身份模块编码，reader 再从实际核验的完整 choices 计算，不依赖候选自己宣称的 pin。

16 负例不是任意异常即通过。producer 保存完整原 base 的一次确定变异；reader 重新从 base 原字重建整个变异 JSON，要求字节相等且非 no-op、完整 lineage/pin 相同，再真正调用对应 saved verifier，只捕获登记的 Rejected 类并精确比对 code/path。纸面逐条跟踪如下，尚未运行这些负例：

|编号|变异与实际核验入口|固定拒绝位置|
|---|---|---|
|N01|optimal γ 改 4/5；C.table header|P00_opt.gamma|
|N02|own root A 首个 child interval 平移；完整 own action join|P00_own/x0/root::A|
|N03|optimal root 少一个动作；完整 action inventory|ALL_ACTIONS / x0/root|
|N04|own choices root 非法标签；整表 choices join|P00_own.full_policy|
|N05|root A 的 θ2 law JVP 清零；RG.verify 原 primitive 重建|x0/root.complete_actions|
|N06|reset 后 budget 退还为 8；同父历史预算|x0/root/reset.b|
|N07|reset clock 改 1/4；零时长 reset|x0/root/reset.clock|
|N08|Flow time fee 清零；完整费用 ledger|x0/root.complete_ledger|
|N09|root nominal quality 平移；独立完整分解|x0/root.full_nominal_decomposition|
|N10|root risk interval 平移；独立完整分解|x0/root.full_nominal_decomposition|
|N11|首候选 eligible 翻转|joint.complete_candidates|
|N12|baseline optimal interval 平移|joint.complete_candidates|
|N13|少最后一个候选|joint.complete_candidates|
|N14|selected_id 非登记字符串|joint.complete_candidates|
|N15|pending 完整 policy SHA 损坏，包括 HOLD 分支|joint.pending_state|
|N16|连续参数全局最优声明改 true|joint.complete_summary|

除 N03 的 ALL_ACTIONS 外，登记错误码均为 EXACT_SAVED_JOIN。前三类核验会先完成前序有效关系，允许的额外平方检查上界另计，不能把错误路径检查直接写成已经 actual 拒绝。

本轮具体 13 图 p 全正且所有 history child 独立；零概率/重复 child 是继承核可处理的接口范围，不是本次联合 13 图新增的实际覆盖。完整保存不能用前代边界测试替代本轮执行。

## 5. 计数、执行外层和云边界

源码结构数已独立核对：13×564=7,332 physical nodes，13×814=10,582 actions；27 表共 15,228 rows、21,978 action slots。每表 104 Flow，各两端 point，合 5,616 value/root calls。每图至多 52 个被选 Flow；moment 与 reverse 每个各两根，总方向根≤2,704，positive 总根≤8,320。基点 KernelBudget(1024) 最坏 832 根，其他每点≤624。negative N02/N03/N04 各最多额外 208 平方对，合≤624；reader 构根数为零。这些都是源级结构界，尚不是实测计数。

输出是 101 positive 加 MATH_INDEX、16 完整变异加 NEGATIVE_INDEX，恰 119 逻辑文件。数学单件帽 32 MiB、总帽 512 MiB、名字帽 128，均须由新 owner 写前不可退款执行；数学包本身只检查单次 canonical 编码 cap，不能独立承担总写量、wall、CPU、AS、fsync、失败关闭、外部来源与回收责任。

因此本 peer 不准入尚未提供的执行载体。正式执行前至少要核：新任务/source/input/实际 normal 绑定；两个独立进程及完整 stdout/stderr/exit；source 与 input 前后全字；load/read_raw 与 119 原件的逐字 pin、精确 namespace；所有负例通过后才发布成功 reference commit；错误与超帽保留完整已经写入的前缀。

当前已审官方 CPU600 的单工作文件上限 4 MiB、artifact 总量 96 MiB、最多 32 名含两平台 attestation。不能把本数学包单件 32 MiB/总 512 MiB 直接写到该工作路径。3 MiB 分片按数学最坏界可达 289 片，也超过平台文件数。新载体必须使用已独立审查的完整无损 stream/压缩/分片封套及明确超帽失败合同；没有足够实际/格式界时不得声称所有合法结果一定能收齐。完整压缩后的成功不足 96 MiB 也不自动证明所有失败前缀可保全。此项是显式后继工程门，不是要求改本次数学源码或省略不利候选。

## 6. 静态证据与关闭范围

独立 metadata 脚本 VERIFY_METADATA.py 仅调用标准库 AST/JSON/hash/ZIP/diff，实际 exit0；STATIC_METADATA_VERIFICATION.json 为 83,626 B，SHA256 `049d12fcf67ac126ecd56962233cd7bfd97446f51dc97d79bd2aaabbd85db3d9`。38 个源 ZIP 成员全字/CRC/单盘 EOCD/EOF 相等；30 个父 ZIP 成员与完整父 manifest 相等；16 个原父 payload 原字继承；两个方向 preimage 与完整 patch 相等；审后源字节不变。所有原工具读取封套另存，不只保存摘要。

结论限定：本数学核心可交 root 继续新载体审查与首次有界执行；没有 source must-fix，不预填实际候选、实际改进、独立 reader 成功、云分配或模型训练通过。仍需实际才能知道参数强门、仅策略门或 HOLD 的哪一种结果成立。
