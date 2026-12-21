# RoundContext 驱动的下一轮 F64 Phase-I：方法与边界

## 1. 当前事实和本轮目标

ROOT 已将上一轮 5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22 半步接受为新的 partial anchor。依据是原 producer 的完整正常输出、独立冷进程对全部三个候选和 24 棵树的重建，以及 ROOT 对全部 288 个原质量坐标、H/S、筛选和排序的有理重算。正式接受记录为 d54a1cd95d4458ca5a66766aa799078bcdf5d7fb；完整冷结果为 9618ba3e26a19c462160a77c9a179296d31ffa74；冷比较为 52360b4bd4ac45bd1d933e5863f7813a86402101。

该点满足 80/96 原始 κ，H 约为 1.8722181397144548e-8，S 约为 2.0730075509569484e-7。这里仅引用上述原件中的已经接受的数据，没有重新计算科学结果。θF 仍为空。本轮只尝试从该点继续恢复共同可行性，不能启动共同 θF 的三臂训练，不能把 H/S 的改善称为全局递归 NDU 的优化。

本轮是新的源、输入和请求身份。原先 anchored round2 的 UNKNOWN 及其退役历史、旧 F32 功能的 13 项失败、receiver v2 的名称覆盖失败均保留，不由本轮改判。作者没有调用 H、模型、codec、VJP、LP、接收器、AST、import、compile 或 Git ref 修改。

## 2. 三个参数身份必须分开

| 角色 | 固定身份 | 用途 |
|---|---|---|
| 原始 θ₀ | 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 | 总 L2 半径、四保护块、原 q₀ 诊断的唯一原点 |
| 历史功能验证点 | d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b | 已执行的 F32 primal/F64 adjoint 216/960/24 功能证据；不冒作新点的前向容器 |
| 新生成锚点 θbar | 5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22 | 新代理、全部 48 梯度、2304 收缩和真实 H/S filter 的参考点 |

RoundContext 不是任意未经审查的 checkpoint 路径。其 11 个完整原件包括 ROOT 接受记录、producer result/manifest/terminal/decision/当时锚点状态、被选 endpoint、cold result/manifest/comparisons/terminal。程序先通过 label 与 checkpoint SHA 找到唯一候选，再核 source_index。索引只是一项校验，不能把任何数组的 [1] 自动称为已接受半步。

parent_anchor_status 绑定旧 decision 的 anchor_residual；该旧 filter 参考 d082。新 filter 参考 5f668。总范数始终参考 677d。完整原 κ 和 q₀ 与新锚点 96 行逐坐标比较；当前通过数从原件推导，不硬写 79、80 或 96。source 中不再消费上一轮旧 PARAMETERS 的 index1 作为当前范数。

本轮接受的范数是冷进程直接从完整 checkpoint 词相对原 θ₀ 计算的 exact original-origin norm，并与 ROOT、endpoint 原记录逐字段相等。适配器明确 candidate_generation_RNE_independently_recomputed=false：冷载入证明实际参数与媒体行为，不声称已独立重证上一轮系数到候选的每步生成运算。

## 3. 当前公开 DAG 的准入

旧 joint API 的可执行范围仍是八个相异 literal root、每 context 七个已观察的 child 公共类，其中文字两条 first branches 共享同一类。新代码不会因为历史 d082 是这个拓扑就假设 5f668 仍然如此。

具体检查从当前完整八份 ZIP 的真实字节构造 root 和 child keys，核全部 76 个 payload、9 个 state/policy 节点、73 叶与 8 个 first branches。随后比较全部 cohort 的 root classes、跨 context child membership，以及冷验 endpoint 的 after_root_context_classes / after_global_child_members。root 与 child alias 都由真实可观察字节定义，不能由 latent 相似或 opaque 标号替代。

public_skeleton 返回的是叶编号组，不是 branch 编号组。本轮静态自查曾发现早稿错误地用 (0,1),(2),… 比较它，已保留 a2d1954 前像和独立修订 77229b91aec252f3f01709579aebea9ce99a64dc。最终版本比较首组 1..18，随后 n=2..7 的 1+9n..9+9n，恰好覆盖 1..72。原函数源码 bcdbd667b56a6ae5ea01c13283308801ca33bbc1 已完整读取相关定义；该修订未执行过科学任务。

如果新当前 cohort 不满足这个后端支持的结构，明确返回 UNSUPPORTED_PUBLIC_COHORT 或原件不一致，不执行梯度。这个出口表示接口范围不足，不是原非线性问题不可行。真实新候选依旧逐个重建全部公共分组；CELL_EXIT 或 PARTITION_CHANGED 如实保存，不偷偷变成额外科学拒绝门。

## 4. 冷原件到 joint 构图的适配语义

本轮不伪造一个旧 independent receiver 的 JSON wrapper。round_context.leaf_record 是明确标识的派生适配对象：

- 四模态逐叶质量来自完整当前 TREE.json 内的 payload quality，并绑定同一完整 ZIP。
- complete cold process 已重新执行相同 checkpoint 的全部媒体/codec，并逐字比对全部原 ZIP、完整 assessment、endpoint 和 decision；ROOT 已接收这一结果。
- 连续和 legacy 两套叶概率来自同一完整当前 assessment。joint.admit_archive_context 再从原 F32 actor 词、原 Hamilton 1+11 规则和物理路径独立重建概率并逐行对齐。
- 原 terminal 是 sum(q)/8 + min(q)/2 减一次原 fee，再执行原 Q32 ties-to-even。没有第二次扣费、平移失败值或更换 joint quality。
- 派生对象明确 quality_evidence_kind 为 separate_full_cold_reexecution_byte_equal_plus_ROOT_acceptance，new_independent_codec_reexecution_here=false，independent_algorithm_claimed=false。

旧 API 字段 media_quality_independently_redecoded 在这里指已经实际执行的独立冷进程；不声称是第二套不同的 codec 算法，也不把新的派生 JSON 说成原始接收报告。该语义在源码、INPUT 和本文件共同保留。

## 5. 全新梯度和数值方法

16 个共享参数块、827123 个参数不变；四保护块 291920 个词只参与导数图而不更新，自由词 535203。共享 canonical state、policy、反馈和各模态 head 的 F32 primal/F64 adjoint 链继续使用已经冻结和验证的 joint_ndu_bundle / primal32_adjoint64 源。

每个 context 重新构图一次，固定 6 个非文字质量 scalar，合计 8 图和 48 次原生 F64 VJP。完整 48×827123×8=317615232 B 保存，没有旧梯度复用、没有 F64→F32 压缩。全部原模型前向共 608 heads；参考捕获复用同一已计费图，不增加隐藏 forward。

新 primal 在当前 checkpoint 上必须符合当前档案的 76 head SHA、state、policy、初始值和反馈约束。保存全部新的八份前向容器、1696 段和 29182848 B。旧 d082 的 16 份容器只属于历史功能准入；不要求新点与旧点容器相同，也不声称新中间词已被另外一套计算独立重建。每个最终生成候选仍要经过真实 codec 后验和全量冷载入。

原 F64 norm 算法、五 limb int64 分桶、represented v 的 exact dyadic 平方和、21 个 shift 菜单、下溢记录和 2304 个新 GᵀB 收缩没有改公式。8 个原 norm fixtures、56 总 norm 调用和 286440 bins 保持。保存原 g 和各阶段 underflow；非有限拒绝，结构性未使用块显式全零，全零列保留，不以静默归零掩盖错误。

## 6. 原 θ₀ 球和新的剩余预算

令已接受的 exact qbar=||θbar−θ₀||²。原规则不变：

n=ceil(1024 sqrt(qbar))，ρ=(127−n)/1024。

n 由原有整数上界算法在唯一执行时从当前 exact pair 计算；作者不另跑一个候选、norm 或求解器。若 ρ≤0，原固定规则停止。对每列 Bᵢ，原 dyadic 归一使 ||Bᵢ||₂≤ρ 且逐坐标不超 box headroom。保存的 represented 系数精确满足 ||c||₁≤1，故名义方向的 L2≤ρ。n/1024 是当前锚点距离的有理上界，剩余 1/1024 沿原证明保留给 F64 形成误差和最终 F32 写入误差。

这一三角界不是实际接收的替代。三份 checkpoint 均从 θbar 出发，保护词逐字复制（包含 −0），自由词按原 F64 分开乘加、box clamp、F32 RNE 生成。每份最终 θcandidate−θ₀ 的 exact squared norm 必须重新验 ≤1/64；冷进程再从整份 checkpoint 对原 θ₀ 重算。不能把每轮半径重新置为 1/8，也不能以比较上一步 edit 代替原点距离。

## 7. LP、真实门和选择

单次原 HiGHS-ds 继续使用原 195×97 represented system、96 signed κ−Q 行、L1 帽、同一 γ/正 dyadic 行尺度和 4 秒/10000 iterations/1e−10 两容差/1e−12 small-matrix 设置。全部 2304 收缩必须来自本轮新 48 梯度。parent 的 4608 primal 乘项与 child 的 32931 原单位有理验算不变。

solver status 不替代 exact 原单位证书；exact d 与 upper-F64 dbar 两套 flags 分开。两 proxy flags 不短路三个真实端点的生成、全模态 assessment 或最终选择。legacy 的 anchored continuous proxy 仍不是 Hamilton quota 跳变的导数；fine64 亦须实际独立验收。

三个 λ 固定为 1、1/2、1/4，全部完整 checkpoint 先冻结，再分别执行 8 棵真实训练树，合计 24 树、1824 head/codec、288 个原 κ 位置。八个训练 context 和原 κ 不变；不加载 heldout，不加额外 nonregression 门，不改变 Q32、门槛或 NDU profile。

原实际筛选保留：H≤Hbar，且 H≤15Hbar/16 或 S≤Sbar−Hbar/16。通过必要实际域、完整性、文字精确、五动作、保护块、原点范数后，按 exact(H,S,norm²,固定λ顺序)排序。通过数更高的候选仍可能输给 H 更小的候选；本轮不追溯改判 81/96、80/96 或历史 86/96 与 79/96 的排序。这是当前已冻结的 feasibility filter，不是 NDU 或通过数最大化。

完整正常退出仅表示固定菜单完成。θF 一直由 ROOT 在全部 96 原门和全部三个候选冷验接受之后判断。无被接受方向、部分改善、未完成预算或不支持当前 cohort 都有原样保留出口。

## 8. 资源、运输和验收

科学 work 180 CPU /240 wall、出版累计189 CPU /250 wall、1GiB swap0、CPU5、nice15、每文件8MiB、总科学产物512MiB不变。parent 的 whole cgroup CPU 包含同组 LP 子进程运行及退出之后的累计值；child 预算不额外加在 parent 上。输出 stdout/stderr 的终态1MiB检查沿用已审源。

本轮继承成功 direct-H bootstrap，只对自己新 H unit 设置 MemorySwapMax=0，不设置已知不受支持的 RuntimeMaxUSec。H supervisor 255 秒仍是外层硬墙钟边界。新 contract nonce、root、idempotency key 和完整 request 已单独冻结；原 native job nonce 仍由 ROOT/H 实际分配，不预造。

新科学 staging 为 37 件994713 B，其中27件从明确的原路径逐字复制、10件内联。完整序列化 stdin 实测314574 B，低于固定524288 B运输帽；完整紧凑H请求350888 B。另21份既有输入26708511 B只读核。复制和写入都先核完整身份；新目录exclusive，缺原件不再生、不填假终态。作者没有执行stager。

替换的旧证据组为1599542 B，新11原件+RoundContext为356316 B，单次唯一字节减少1243226 B；新源和合同增加另行计入。这里是 metadata 字节计数，不是性能测量。上一轮相同主菜单实际104.960677 CPU/118.500507 wall说明曾正常完成，但不能保证新点或当前载体完成；预算不得自动延长。

冷验是独立新进程，仍完整读取全部三 checkpoint、原点范数、24真实树、完整有理 assessment/endpoint/decision，与 producer 全字节相等。cold source 同样消费冻结 RoundContext，取消硬79，并保留90CPU/140wall work与99/150出版、H155。未来实际terminal/manifest/result到达前，冷INPUT模板不宣称可执行。

## 9. 已闭合与未闭合

静态交付闭合的是明确的前驱证据图、current archive准入、原有数值算法的最小source delta、具体新INPUT、同预算运行请求和固定全三候选冷合同。源码与差分的完整Git读回不等于程序执行。

尚未闭合的是本轮是否完成、是否降低真实缺口、是否找到共同θF，以及新梯度与矩阵的独立完整数学证明。历史小型functional结果、原子树冷验和represented LP证书各有自己的范围。既不由局部LP失败推出原非线性不可行，也不由一个近零模型slack或continuous lift通过推出硬codec/Hamilton的96门通过。

