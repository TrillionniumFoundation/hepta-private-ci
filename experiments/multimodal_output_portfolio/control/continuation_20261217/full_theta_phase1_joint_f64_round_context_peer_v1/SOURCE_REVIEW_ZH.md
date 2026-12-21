# RoundContext 第二轮独立静态源码审阅

## 结论与身份

对修订 coordinator e68e71857d9b02b024f674750c0dcb3efe78b201、RoundContext helper 85370153210a426ae319f1c15f243a81ab45df21 及四个原像差分所覆盖的执行链，本次未见尚未解决的增量功能阻断。具体 INPUT 29d8b3fc1eaf8bc5465603af24eeb03904cb918d 已全文阅读并完成源身份核对。新 PROCESS、独立冷验源码及其具体模板尚待作者最终交付；本件仅给源码和当前 INPUT 结论，不是完整运行合同放行。

作者首先发现的叶组单位错误确实存在：旧候选 a2d1954d0e597a0512d03640716546a25285ac4a 在 load_joint_anchors 中拿 public_skeleton 返回的叶编号组与分支编号组比较，会拒绝本来合法的固定输入。本人随后独立全文读 shared_ndu_step.public_skeleton（bcdbd667…，96–131）：其返回首组 1..18、后六组各 9 个叶，覆盖 1..72。e68e718 的 993 B 小差分仅将比较对象改成这七个叶组，没有改变实际公共分组。已将修订与正常端点 5b78a82… 保存的全部 8 个上下文、56 个全局 child 组逐项核对相同。旧候选未执行；其错误及修订身份均保留。

本文作者 T 对 N 源码作独立静态审阅。所有计算仅为文本、字节 hash、差分重建及已存 JSON 身份/形状比较。没有执行 Python/AST/import、模型、VJP/JVP、范数、矩阵、LP、codec、科学接收器或测试；没有调用 H 或移动 ref。

## 三个不同参数身份

| 角色 | 完整 SHA256 | 本轮作用 |
|---|---|---|
| 原 θ₀ | 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 | 全部候选总 L2 半径 1/8、四个保护块及 Q₀ 诊断的原点 |
| 历史功能验证种子 | d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b | 原 F32 primal/F64 adjoint 功能和 v3 字节接收证据；也是父轮生成锚点 |
| 本轮当前锚点 | 5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22 | ROOT 接受的父轮 half；新梯度、线性化 RHS、固定 H/S filter 的参照 |

ROOT 接受 d54a1cd…及冷验 9618ba3…/52360b4…保存的是全部三个端点的完整冷重建和所选 half 的部分恢复。其记录仍为 80/96、thetaF=null、零 objective arms；本审阅没有重新计算这些科学结论。新代码从每行、选择记录和 ROOT 原件读取 pass count，不把历史 79 写死，也不把 80 改写成 96。

## 原件闭包与准入顺序

round_context.admit 明确固定 11 个 evidence 角色，要求 INPUT 与 ROUND_CONTEXT 中整个对象表相等；其中 ROOT 接受绑定 producer/cold RESULT、manifest 和两个真实 native exit.json 的完整 size/SHA。终态沿真实字段核 job、exit_code、cancelled/timed_out、durable/publication protocol 及完整 stdout/stderr byte accounting，不合成另一个包装器。

两个正常 manifest 的所有原名、唯一性、单件大小和总字节仍检查；三个 endpoint 的 checkpoint/layout/full assessment/full structure/full endpoint 逐项绑定父 manifest，后面三类也绑定 cold manifest；全部 24 个 archive 必须同原完整字节。所选点先由 label+checkpoint SHA 唯一定位，再检查 source_index，避免仅凭 index=1 推断身份。

父轮 filter 的 d082 与原 norm reference 677d 在决策和 CURRENT_ANCHOR_STATUS 中另行核对。父轮 CURRENT_ANCHOR_STATUS 原件 62,334 B/SHA6607229b…的身份已从完整 producer manifest 核出；本次未从 Git 取得其完整正文，不能计为本人全文读过。其生产者写入结构和新消费者字段已逐项源核；实际 staging 必须继续读取这个有界完整原件，不能以本报告代替。其余已读取的实际 evidence 身份均列入 READSET。

初始化在进入科学图前完成：完整 source pins → pinned round_context import → admit → RUNTIME.round_identity → 历史 functional admission → 原环境和 cgroup gate → Torch/其它 pinned modules。新 current_anchor_sha256 的调用均在赋值后；没有依赖模块级猜测锚点。

## 当前公共 DAG 与派生叶记录

load_anchors 只读取已保存 archive、feedback、quality 和树结构；没有重新生成旧媒体。它核当前 checkpoint、target/input、76 个 payload 的完整 raw 字节、73 个叶、9 个 policy 节点、152 次原文本等字节以及 Hamilton 叶质量对应。

load_joint_anchors 从全部 8 个真实 root key 和 child public key 重建全 cohort 成员。修订后明确支持已有的七类布局，并要求 8 个 singleton root 和没有跨 root child alias，随后与原 endpoint 保存的完整全局分区相等。不支持的分区会明确拒绝，不拆开 alias 后伪称支持一般公共拓扑。这是当前 joint backend 的预先固定可运行域，不是对所有神经候选拓扑的通用定理。

leaf_record 以冷验原件派生 73×4 质量和 continuous/legacy 概率表，明确标识为 adapter。它没有伪造旧独立 receiver 的 RATIONAL 文件；quality_evidence_kind 指向 separate cold byte-equal + ROOT acceptance，并声明本处没有新独立 codec 算法。随后未改的 joint.admit_archive_context 再核原 archive、五动作 raw probability 正规化、Hamilton 1+11 分配、完整叶概率、四质量、一次费用和 Q32 ties-even 净收益。本件不把该执行计划当成已完成的数据验收。

## 参数几何与 fresh F64 执行链

norm.remaining_radius 从完整冷验 original-origin edit 对象获得实际 F32 总距离，要求它与 ROOT 接受及原 endpoint.edit 全对象相同；保护块还直接按原始参数 bytes 再比较，包含 signed zero。新的 norm receipt 明确 candidate_generation_RNE_independently_recomputed=false，不借旧 PARAMETERS schema 冒称本轮参数生成舍入已被独立重放。

原 radius rule 保留：n=ceil(1024 sqrt(received exact squared norm))，名义余量 (127−n)/1024；无正余量仅拒绝该提案，不证明原问题无解。后续每个实际候选仍对原 677d 逐词计算总范数，并保留最终 1/8 门。更新中心改变不会改变总半径中心。

新 proxy 在当前 5f668 checkpoint 构图。四保护块等原 θ₀；16 个 F64 leaf parameters 和 827,123 词完整参与六次 reverse/context，共 48 条 6,616,984 B 梯度、317,615,232 B 原生 F64 字节。每行 dtype/device/shape/finite、allow_unused 的显式完整零块、无全局平均、无预投影和完整 writer postimage 保留。8 个 quality 图仍 608 个 head、72 次 policy、64 次 advance，6 条非文本 feedback 链各接受六次反传，总 48 forward/288 backward。

原 8 个 F32 forward 容器不能在新锚点与 d082 逐字相等。该错误约束已被明确移除；现在 joint graph 核当前 cold archive 的 76 head + 9 state/policy 承诺，并保存全部 8×3,647,856 B 中间容器。报告明确 intermediate_words_independently_reconstructed=false 和 historical_full_container_comparison_performed=false；不把较小的当前承诺范围宣传成全容器独立重建。

原 masked normalization、56 个 exact norm 调用（48 数据 + 8 固定 fixture）、5×1023 整数桶、2304 新 GᵀB、一次 LP、L1 cleanup 及固定顺序 direction 均保持原字或仅身份准入变化。child 从 cfg 读取并核相同当前 anchor/context SHA，仍固定 original θ₀，并接收完整 saved model；它不把历史 functional seed 或原 79/96 当作本轮锚点。

## 菜单、总预算与失败边界

coordinator 的科学门和固定三个 λ=1,1/2,1/4、三 law/三 profile、96 个原 κ/候选及总 288 行不变；proxy flag 不短路实际评估或选择；nonregression 仍仅诊断，原 finite H/S filter 与保持原件的历史对比仍有效。没有 heldout、目标训练、自动下一轮、重放未知请求或参数原点替换。

父进程工作 180 CPU/240 wall、出版 189 CPU/250 wall、RLIMIT189/190、1 GiB/swap0、单 CPU5 和 nice15 未改。一次 child 的 12/20 工作、15/25 出版预算包含在同一个父子 cgroup 总预算内；LP入口仍须先有足够完整 child envelope、同 cgroup/CPU 与明确终态。具体 carrier 是否忠实设置这些条件，待最终 PROCESS 及 ROOT 外层另审。INPUT 的 execute_now=false 是静态编制属性，不是对已授权 ROOT dispatcher 的科学结果或终态声明。

新完整差分已正向重建等于正常 Git 后像：coordinator 23 hunks/107+196−，proxy 5/18+15−，norm 4/21+21−，child 5/11+7−；叶组小修另 1/4+2−。简单顶层 def/赋值名称扫描没有发现函数名覆盖，但该扫描不是 Python AST、编译或执行证明。

## 阅读与局限

本人全文读新 RoundContext 292 行、proxy 200 行及所有新差分、INPUT 719 行、ROUND_CONTEXT 及关键实际原件。coordinator/norm/child 的未变部分以此前已审完整原像 + 本次精确全文差分重建继承；本轮另读准入、加载、半径、图构造、单 child、终态出版等实际受影响控制段。完整函数和范围在 READSET 标明，不把只做 hash 的大 JSON 当全文语义审阅。

当前 760 项仅文本与身份元数据检查，固定源图和科学计算执行次数为零。实际可行性、未来耗时、当前运行资产及下一轮输出均待 ROOT 独立启动与接收。原未知请求、旧失败和错误 draft 均未改变。
