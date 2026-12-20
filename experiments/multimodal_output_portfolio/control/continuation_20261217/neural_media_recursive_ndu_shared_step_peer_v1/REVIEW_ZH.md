# 全 θ 双目标递归 NDU 实验：独立静态审阅

## 结论与审阅边界

本轮没有发现阻止按冻结合同启动这一次实验的源码或数学接线问题。此结论仅为静态审阅：三份新源码 shared_ndu_step.py、actual_ndu_assessment.py、run_full_theta_pair.py 已逐行完整读完，均与冻结 DELIVERY d459ddb3964dc2d7c609bc07b48460bc25fcc99d 的不可变 Git 对象相同。未修改任何候选、合同或原依赖。

这里不认证实际终态、模型梯度数值、运行成本、质量门、heldout 门或部署。准备者和本审阅者均没有为本审阅运行 Torch、模型、科学程序、AST、compile、项目测试或 H。ROOT 仍是唯一实际 launcher/receiver。ROOT 报告的 staging 正常是 ROOT 的外部观察，本报告没有把它重命名为训练成功。

三份新源的完整身份：

| 文件 | 字节数 | Git blob |
| --- | ---: | --- |
| shared_ndu_step.py | 25353 | bcdbd667b56a6ae5ea01c13283308801ca33bbc1 |
| actual_ndu_assessment.py | 21617 | 496220f29ebef58f818ae9a0331ce38c8f664295 |
| run_full_theta_pair.py | 44736 | c15b0e2cb483a6f1932d2d1f3ed611daeec93a3f |

INPUT 是 4b2ff676adb7845fbf51e4bb12a1091f53c8fdc5，PROCESS 是 9ab7c2a1c3ba2738a1c0b7d2e5c2aefcd40da0c8；本结论只适用于这些确切版本。SOURCE_IDENTITIES.json 给出完整 SHA256、字节数、实际全文读取范围，未把仅获得全文字节但只读入口的旧大模块算作完整语义覆盖。

## 1. 同初值、同 θ、同预算确实接在一起

trainable_checkpoint 从固定 677d… 完整 3308492 字节载入，随后解冻全部 16 个 block。原 from_checkpoint 本来冻结 policy_w/policy_b 的 115 个词；这一步明确解冻，不会退回仅训练 generator 或仅替换 policy 的旧实验。总参数数 827123，原 layout/完整 checkpoint 有往返核对。

每个 train context 构造一次含 76 个 head、9 个 actor、8 次 advance 的共享图。mean 与 implicit 各自从该图调用一次 VJP，共 16 次；mean 的第一次 retain_graph=true，第二臂释放图。所有 16 个参数按同一个 SHAPES 顺序传给 autograd.grad，allow_unused=false；各处复用 θ 的贡献由同一图累加。F32 VJP 再固定顺序汇总成 F64 并除 8，不能把这段浮点实现称为精确实数梯度。

两个候选都 deepcopy 同一个未修改的 baseline；各自仅取一次最大化方向更新：scale=(1/8)/max(1,||g||₂)，再投影原 box [-4,4]，最后转换到 F32。原 from_checkpoint/checkpoint 均保证起点在 box 内。没有 line search、额外修复、根据分数换步长或独给 NDU 一臂的预算。zero gradient、RNE 后无编辑、mean 更强均保持原样。

完整 F64 梯度每臂 6616984 字节，完整 F32 checkpoint 每臂 3308492 字节，均低于固定单件 8 MiB 限额。最终 F32 编辑以 2^-149 整数单位逐词累计平方范数；文档正确地把名义半径限制在舍入前，没有将其冒充最终 F32 严格半径证书。

## 2. 归一化权重和共享参数梯度没有漏掉外层质量

每个公开组 G 内部用 raw weights μ_l，根的同一组权重为 W_G=Σ_(l∈G) μ_l。新图的 80 个 raw-weight 条目同时包含这两处。它们都来自 attached Torch 张量；inner μ 或 outer W 并未被单独 detach。

原 bridge.evaluate_outputs 对每个节点独立归一化 raw weights；其 cotangent 含归一化项。设 local m=Σp_i x_i、s²=Σp_i(x_i−m)²、S=Σw_i，则固定 child values 时：

∂R/∂w_i = [(x_i−m)−α((x_i−m)²−s²)] / [S F'(R)]。

叶 cotangent 与全部 80 个 raw-weight cotangent 一起传入 VJP，因而 actor 对内条件分布和外 reach mass 的影响都会进入同一个 θ 梯度。actor 又显式执行 represented p 的归一化以及 q=(1+11 pbar)/16，所以没有把 q 的导数错误替换成裸 softmax p 的 score。

Profile 仍固定。mean、recursive mean-variance、implicit cubic 全部计算并记录；只对 mean 与 implicit 两个预先指定目标反传。无 profile 参数学习或高阶梯度声明。

## 3. 代理目标的范围被正确标出

soft_graph 的 text head 始终读本次 h0，其余 head 读当前 state，保留原 text-initial-memory-v1 路由。baseline 的原 head F32 承诺与 state/policy 词逐项相等门在已必要的 forward 上完成，没有为核词额外增加 forward。

advance 的 feedback 是 baseline 真 codec 的 16 维输出常量。targets 仅进入 soft_quality，不进入 initial、advance、policy、feedback 或 public key。原实际树也先完成生成，再调用 evaluate_tree 处理 targets。

这个目标是固定公开观察和分组下的软效用代理。即使两个不同 raw head 被 codec 映成同一公开输出，其 soft_quality 仍可能不同；因此它不是实际离散输出效用的精确可微表示。THEORY、PAIR_FROZEN 和 RESULT 已明确否认 codec/partition 导数与实际序列化目标精确梯度。本点不是冻结包的新 blocker，但必须在实验结论中保留。

同样，本轮只在 preencoded 4×768 bank 上训练 adapter/flow/heads/policy。原输入 encoder 没有 forward 或权重更新；不能据此宣称基础全模态 encoder 端到端训练已经完成。

min 和 soft_quality 的 clamp 可能使代理目标非光滑。文档已将 Torch 结果界定为规定的局部 AD/次梯度选择，并记录 min 并列，不声称所有点都有唯一普通导数。

## 4. 实际候选重新建立公开分组

实际 hot/cold 都使用原 build_tree_text_memory，重新执行模型、UTF-8/PNG/WAV/AVI emit/decode/feedback，再评分。Capture 只包裹并返回原值；核过原 codec 的 emit/decode/feedback/quality 调用关系，它们不会内部递归调用被计数的另一项而使预定 76 次计数翻倍。

每棵树的 76 payload、9 节点、73 叶全部保存，包含零概率路径、STOP 和失败。public key 使用原 root state/mask、动作和真实媒体字节，未以 innovation、context ID 或 hash 近似代替实际等价关系。

snapshot/recursive 针对本候选重建组；同 public key 必须有同 actor 信息。若多个 context 的 root key 恰好相同，它们按 1/|A| 合并条件分布，最后以 |A|/8 加权。由此保持本合同定义的可观察信息集，而非强行保留 baseline 的 7 个组或把 context 标签泄露给 actor。

训练 soft graph 固定 8 个不同 root、每 context 7 组，是 baseline 局部代理的显式准入条件；实际评估允许组变化。这两个范围没有混称。

## 5. 实际三个 law 与三 profile 的区间逻辑

实际 evaluator 不导入 Torch。它从真实 F32 policy 词以 Fraction 重建归一化概率，核原 Hamilton16 计数、73 叶质量总和，以及连续 q 和 fine64 law。fine64 的 latent largest-remainder 使用 N=2^60，按固定 tie 顺序；5 项 Hamilton 舍入的 TV 上界经 11/16 混合系数变为 33/(40N)，源码直接核该界。

所有原 quality、net reward、Q32 值和结构失败都保留。递归 NDU 的域检查同时要求原未量化值与 Q32 φ 在 [0,1]；不是删去负叶、只平均好 context 或偷偷 clip。原 legacy entropic 目标独立计算、单列报告，不与新递归 NDU 混用。

对 x∈[0,1]，m−(1/4)Var(x)∈[0,1]。局部 child 导数 p_i[1−(x_i−m)/2]/F'(R) 非负，导数和为 1/F'(R)≤1。mean/MV 为精确有理值；implicit 的 F(u)=9u/8+u³/64 用固定 80-bit 整数二分位比较求相邻端点。比较多项式 (72kG²+k³)/(64G³) 与 rhs，G=2^80，正确；没有 binary64 根冒充严格包围。

内部 group 用区间后，外层分别代入所有下端和所有上端，依据单调性包围结果。丢弃区间相关性只会放宽包围。64 个 child group、8 个 root 的最坏菜单给 implicit 每 cohort 至多 240 个逆根，6 cohort 至多 1440；各 profile 的 local 总上限 4032 与源码计数一致。

原 Q32 ties-even 的单叶误差≤2^-33。在两个叶域都有效、固定实际 law/分组时，sup-norm 非扩张将该误差传到根；两模型差值最多增加 2^-32。comparison 只有 lower(after−before)>2^-32 才标记未量化严格改善。原 κ 的 RHS 独立从冻结 mapping 读取，不因这个 margin 改变。

## 6. Heldout 隔离与选择规则

load_bank 的 split 检查发生在读取/解码该 packet 的模型数据之前。train/eval 的 8+8 participant 顺序固定；新入口只在一开始调用 train load。全部候选 checkpoint、梯度、PAIR_FROZEN 和训练推荐均先落盘，然后才加载 eval 模型输入及 targets。读取完整 manifest 和历史元数据不等于将 heldout 张量送入训练。

train eligibility 对两臂完全相同：完整叶菜单、域有效、每个 law 的原 32 个 quality κ 全通过，且主目标 continuous_q/implicit 对同 live baseline 有严格未量化改善。两臂皆过时，区间必须严格分离才选择；若 mean 更强，直接记 mean。heldout 只检验冻结选择，不改选另一臂、不换 step、不重做训练。

heldout 的逐 context×modality 32 项是相对同 live baseline 的 nonregression；它们未冒称 train κ。原 strict CE 与 uniform-path content B 全部保留为独立标准。deployment_accepted 始终 false。因此正常完成实验也不能代替原生产采用门。

## 7. 冷加载、完整归档与失败处理

两个候选分别从保存的完整新 checkpoint 重建 cold 模型；原 loader 推理时再次冻结 policy 不改变其数值。cold 对 train/eval 共重建 32 棵树。源码不是只比较 summary：双方 ZIP 全字节、各自 pins、完整 TREE/CALLS 和 76 个媒体成员必须完全相等，才复用 hot 的同一数值评估。

80 棵实际树、6080 个媒体 payload、16 个 VJP、6 个完整评估 cohort、576 条 quality、32 次 cold 全字节比较均有明确最终计数门。正常产物为 111 件；它们要由 ROOT 独立完整回读，不从 producer 自报布尔推导成功。

运行资源是两臂和评估共用的 180 CPU/240 wall 工作上限，189 CPU/250 wall publication deadline、189/190 RLIMIT_CPU、255 service、单核 nice15、1 GiB/swap0，没有每臂各给一份 180 秒。静态审阅没有测量这些上限是否足以完成本菜单；超限必须保留原失败，不缩小菜单后宣称本次成功。

partial actual tree 的异常保留实际调用前缀与已经发出的媒体，不补造不存在的叶；domain failure 保留原值；manifest 不完整时报告 publication unknown。main 中 RESULT 的 publication_complete 不能单独成为接收依据：完整 manifest、正常终态、逐件原字节和 unit 停止证据仍是外部门。这一要求已写在 RECEPTION_PLAN。

## 8. 仍然不能从这次静态通过推出的结论

本报告没有证明一步上升对真实 codec 目标必改善，没有保证硬 κ 可行，没有保证 fixed feedback 代理与变分组目标的一致性，没有完成全局神经最优、自然总体泛化、基础 encoder 训练或随机部署。

新的 generator/encoder-adapter 参数会改变 catalog；原 fixed677d catalog 的上界不得拼接新结果形成虚假 gap。冻结合同对此明确拒绝，审阅认可该边界。

建议 ROOT 按原版本执行一次并完整接收，允许结果诚实地是域失败、质量拒绝、mean 更强或无推荐。无需为取得静态通过修改菜单、预算、φ 域或科学正文。

## 审阅方法记录

只做源文本逐行阅读、代数推导、JSON/字节身份核验与不可变 Git 保存。没有 import、AST、compile、模型 forward、VJP、采样、solver、项目测试、H 调用或 ref 修改。原大模块只审相关调用闭包，详见 READ_LEDGER.json；没有新增整个仓库覆盖计数。
