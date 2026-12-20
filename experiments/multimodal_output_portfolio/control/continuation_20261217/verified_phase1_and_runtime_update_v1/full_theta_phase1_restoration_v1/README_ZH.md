# 全参数共同可行性恢复：固定单轮合同

## 状态与问题

这是独立新任务 full_theta_phase1_restoration_v1 的完整静态实现。作者没有运行 Python 源码、Torch、AST、编译器、求解器、模型或 H；ROOT 是唯一实际 launcher。三个新源码与九个原样依赖、INPUT、PROCESS、预算共同确定一次运行。旧 fullθ 一步实验及 selected=null、原门和正常负结果全部保留。

原独立接收给出的 train 原κ通过数，按 continuous / fine64 / Hamilton16 顺序为 baseline 16/16/32、mean 18/18/23、NDU 17/17/27。基线不是三law共同可行 seed。text 的八条κ=1位于质量上界，不能假设严格 Slater 点。数学稿 DELIVERY Git 2e4ef52df246e636d041c8f31985dab5a9ff56e5、peer db7ddcc706847685ef9d8d433dc6635e9efbb0ac 保持原字。

本任务只尝试一次共同 Phase I 恢复。方向不使用 mean 或 NDU 目标梯度；三个实际端点仍完整报告原三law×三profile。它不把质量恢复冒充目标提升，不从 heldout 选择方法、系数、步长或候选。

## 原输入与模型

读取原完整677d… F32 checkpoint、原bundle的mapping RHS、原训练bank八个context、旧正常baseline八份完整TREE/CALLS/76-media ZIP和原exact assessment。四份实际ROOT原接收记录逐字绑定，不重跑旧模型、旧receiver或旧baseline NDU。代理前向逐个核对baseline的initial/state/policy/head字节承诺。

同一θ含827123参数、16 block；policy的115参数显式解冻。输入仍是固定4×768预编码embedding和mask，没有基础encoder forward或训练。targets只进代理质量与真实评分，不进initial、advance、policy或公开历史。原c=initial的text-memory路由保持。

actual candidate使用原model、tree、codec、fee、Q32、三profile、Hamilton16和fine64完整定义。failure=-1、负net payoff及域失效保存原值；不裁剪、不平移，不借独立signed扩展改变本实验。

## 48条原生质量VJP

每context一份共享代理图，完整1 initial、8 advance、9 policy、76 head。actual baseline public feedback为图常量；不声称包含codec/feedback/partition导数。

非text代理对齐样本平方误差：image/video用(x+1)255/2，audio用32767x，再用原target和质量分母。text代理为已经实际核对的常量1，仍完整核对head；每候选必须重新核19个actual text payload/树与target字节相等，代理常量不代替κ=1。

continuous链为附着F32 p→F64 p/sum(p)→(1+11p)/16→完整73叶质量。legacy-cell用baseline实际count/1024常量，只微分内容质量。fine局部提案复用C梯度，自己的真实质量、κ、锚和residual独立验算；不对Hamilton整数分配作虚假连续微分。

顺序固定：context0..7，modality1,2,3，每种先C后L。48次autograd.grad均覆盖16 block。未连接的allow_unused=True返回None明确为structurally_unused_zero并保存完整exact-zero F32；其余标returned_tensor。保存前核CPU/F32、shape、finite。每行3308492 B，共158807616 B，先存原生F32，未先double后有损回转。旧平均F64目标梯度不是本次对象。

## 有穷局部模型

h_i=1当|θ_i|≤3，否则4−|θ_i|。σ_k是不小于max(1,||g_k||∞,8192||h g_k||∞)的最小二次幂；B_k=h g_k/σ_k。这些dyadic乘积/缩放可由F64精确表示；每个basis坐标≤2^-13并受box headroom限制。

固定4096参数词块收缩，202块、最后3827词，无padding。保存完整48×48 F64数值系数矩阵。每块Torch矩阵乘法归约只是实际使用的代理系数，不是精确实数Jacobian或actual serialized objective的证明。

模型97变量(u+,u−,t)、291条半空间：96quality epigraph，96 baseline nonregression，96 split非负，L1≤1、t≥0、t≤t0各一条。每行保存精确κ、Q0、b=max(κ,Q0)、deficit及实际F64表示。text边界等式不加违约容差。

方法固定16个t下降步骤，每步t减1/8，并进行16轮Hildreth sweep，按291行固定顺序，共74496次。保存iterate、dual和residual。有限迭代不保证已求得可行投影或抽象三层字典序问题的最优解；不假定新SciPy或未准入solver。

最后对split系数作精确有理归一和向零F64下舍入，再对实际F64差分系数严格核sum|c_k|≤1，无容差。direction按48次分开的F64乘法/加法构造，保存全部6616984 B。清理后96条proxy quality/nonregression residual独立重算，不能用清理前Hildreth残差替代，更不能当作真实门。

名义L2≤sqrt(827123)/8192<1/8。F64归约、box投影和F32 RNE另行处理：每个checkpoint从全F32词的整数单位2^-149精确算编辑平方和，要求实际L2²≤1/64。此门单独记录，不由名义证明预填；帽不通过仍保留该端点真实科学评估。

## 三个完整实际端点

同一direction按λ=1,1/2,1/4形成三个完整F32 checkpoint/layout，每block顺序为单独F64 multiply、F64 add、box4、F32 RNE。三份checkpoint在第一个新actual tree前全部冻结；不根据λ=1的结果修改后续方向、步长或费用。

每端点从完整frozen checkpoint加载，生成全部八棵树，共24棵、1824次head，emit/decode/feedback/quality各1824次。每棵保存TREE、CALLS和76媒体原字节。三law、三profile、原96个质量位置、相对Q0的96个不回退差逐项保留。某law/profile不可用时保留具体unavailable/domain/failure，不能删除菜单。完整结构及count/partition报告先于NDU profile可用性判断。

分区诊断由literal root/branch public keys构建，既比较各context child成员，也比较cohort root context classes及child的(context,leaf)成员。跨context root合并不会误报不变。public字节值改变而成员关系未变，仍按“成员不变”单列，实际头/反馈/分数全部重建。

Hamilton count cell变化标CELL_EXIT；全公开成员变化标PARTITION_CHANGED，表示固定局部分析不能直接使用，不改变actual科学真值。本新合同经ROOT冻结前确认：通过真实硬门与残差下降的候选可跨cell保留。旧设计的固定cell接纳限制在此明确放开，未声称参数连线跨cell的导数或全程可行性。

## 真实选择与负结果

每位置目标b=max(原κ,Q0)，Ψ=(max(b−Q)+,sum(b−Q)+)。partial点必须完整、原域有效、全部text equality、五合法action、96个baseline nonregression、实际编辑帽通过，且Ψ严格字典序下降。选Ψ最小者；平局按精确F32编辑平方和，再按冻结λ顺序。NDU不参与恢复排序。

只有actual Ψ∞=0才记COMMON_FEASIBLE_CHECKPOINT_PENDING_ROOT_RECEPTION。Ψ仍正是PARTIAL_RESTORATION，不能充当共同可行seed；无合格下降点为NO_ACCEPTED_RESTORATION_DIRECTION。原训练门（原κ、域、原主NDU未量化严格增益）另报，不被Phase I质量可行性替代。这里“可行”仅指已保存F32参数/actual codec与三分配律的有限实验接口，不是全神经实数运算的区间证明。

ROOT独立接收后，未来另合同才可从同一θF开始公平mean/NDU目标臂，分别保存θ0→θF、θF→θarm、θ0→θarm。无共同可行θF不启动两臂。本轮不做cold/heldout/部署/自动续轮；旧heldout已经评估，未来复验不能冒称全新未见泛化证据。

## 预算和接收

总工作180 CPU/240 wall秒，出版终点189 CPU/250 wall秒；实际cgroup 1GiB、swap0、单核CPU0、nice15。单件8MiB、总256MiB、出版预留8MiB。48梯度、O(48²P)收缩、74496访问、24实际树与全部exact assessment算在同一帽内，不保证完成。

正常路径预期105件（含manifest）。全部参数、梯度、direction、媒体、JSON须完整接收，不能只收摘要。exit0表示完整固定实验，候选全部失败也能正常exit0。资源/准入异常exit1保存前缀；manifest不全则出版未知，不自动重跑或缩菜单。

最新ROOT普通evaluate确认Colab三账号metadata-ready，Kaggle仍HTTP_ERROR。ROOT随后正常读取当前绑定协议：private-cpu-process-60-v1固定wall60秒、CPU软45/硬46秒、RLIMIT_AS 1GiB、单文件4MiB且不执行所需cgroup；外层3600秒profile不会覆盖private child。协议源15695 B、SHA c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae。这与本任务真实cgroup、180CPU/250出版wall及6616984 B direction文件不兼容。因此ROOT已授权沿用本包已核验desktop Torch2.14.1+cpu fallback；没有绕过或修改云profile，也不重放旧UNKNOWN作业。metadata-ready与本任务协议兼容性分别记录。作者不发送任何H作业。

原件身份见INPUT/DELIVERY；PROCESS不是已执行H回执。独立接收范围和仅SHA不能证明的部分见RECEPTION_PLAN_ZH.md。原公共helper中未调用的compare_original_baseline/compact分支只是继承残留；不得据此声称本轮重跑baseline、cold或双目标臂。
