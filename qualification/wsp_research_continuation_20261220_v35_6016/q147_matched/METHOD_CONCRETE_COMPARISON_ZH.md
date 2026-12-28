# Q147 同安全目标：历史直接编辑与一次固定 Adam 的最小合同

2026-12-20；新训练及新Actor/DP执行均为0。此合同接已通过的939b路线，不再拟合被排除的BP4/B49 2271标签，不读取Fresh6。原33+已曝光16共49世界、20,592状态全部是已曝光设计数据。

## 1. 复用什么，新增什么

直接臂复用唯一已完成的939b构造及独立同点验收，不重新求LP，不重选target/witness。939b完整候选SHA 939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff，162027B，只作为比较对象与后验基准，不交给训练器、不用于初始化或标签重生成。

新增仅一个Adam训练臂，编辑同一Q147，起点为原R3完整模型90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff/162023B。Belief49、W1/b1、表示删除及全部非Q字段逐字固定R3；所有原价值门保持。原目标rank2/world1/state86 READ=2，路径0→4→12→37→86的四个WAIT=1，不换目标。

这里复用历史臂只能做透明的历史对照。原direct拥有479/480 CPU、540wall总封套，solver60秒/5000迭代；不能声称它与新45/46秒封套是前瞻相同硬预算A/B。必须分别报告：直接冷构造33.970952 child CPU、独立同点验收15.372276、合计49.343228；直接点复用的新增优化成本0；Adam真实新成本。若要严格新平台同硬预算配对LP，需要根节点另行批准一次不同研究目的的direct arm；本合同不自动增加该调用。

## 2. 完全相同的接受目标与可变域

原19,959条旧比较（含原16目标/路径）及16,404个固定Belief trust保持。新增保存的10,322条比较来自4,448个witness组，其中4,300条含Q变量、6,022条为精确常量门；旧19,959中8,865变量、11,094常量。因此全部30,281比较和原trust不漏项，实际梯度仅使用原13,165条非零变量行。

普通组仅让冻结safe witness压过unsafe，其他safe动作可自由胜出；五个target/path组比较全部其他合法动作，保留可达根收益。复用首次LP前保存的NEW_WITNESSES和NEW_COMPARISONS，禁止重新max选择、排序目标、改safe集合或只训练历史失败行。

Q空间沿原精确量化内盒。parent中心、完整196半径4及固定B占用不变；原b、147个delta与有向F64 lower/upper直接读取ORIGINAL_QUANTIZATION_BOUNDS原件。每次Adam更新后逐坐标clip到原数值内盒，因此迭代搜索域与原LP的Q部分一致。初始R3必须实际位于该内盒；若不在，准备门明确失败，不能静默投影改初值。原记录只证R3在外盒，内盒检查尚未执行。

唯一末点147字通过原RN-even F32转换并精确提升到F64，写回原完整R3模型。全49 Belief字及所有非Q字不变；原完整196 R4、内盒/RN误差与30,281比较全部独立精确验收。原36,364检查口径和新增10,322口径分别保留，不能以数值loss替代。

## 3. 冻结训练目标和更新规则

直接LP最小化相对R3的Q坐标L∞变化，硬约束同一充分witness系统。Adam优化标准pairwise logistic排序损失，不冒称相同优化objective，也不称全网络CE训练：
L(q)=mean_i softplus(rhs_i−A_i q)，i遍历原13,165变量行。
A/rhs与原LP数值问题逐字对齐，rhs含原margin、RN reserve、guard和向上F64舍入。原常量门独立通过才允许训练。

梯度为−A^T sigmoid(rhs−Aq)/13165。采用稳定softplus=max(r,0)+log1p(exp(−abs(r)))和分支sigmoid；温度固定1。Adam为1000次全量更新，lr=.01，beta1=.9，beta2=.999，epsilon=1e−8，初始一二阶矩全0，无RNG、mini-batch、权重衰减、学习率扫描或best iterate选择。仅第1000次更新后一次最终loss和一次RN候选；任何超时、非有限值或源/输入差异均保留失败，不提前取一个更好的模型。

这精确冻结1001次Aq、1000次A^T梯度、1000次147维投影和最多一个完整模型。每次比较前向含13,165个线性差分；应计入训练工作，不称零模型计算。body、H、sigmoid-Belief或NDU均不在训练循环重算。

train_same_rows_adam.py为可调用的纯内核源码，当前只AST/compile。完整worker还需包输入codec、原件恢复、资源封套、输出与root准入；目前不是可执行READY。

## 4. 实际与价值门

末点先通过原精确旧门、新增精确门及完整196 R4，才允许实际Actor与DP。原验收为49世界20,592次predict、98次候选两law DP、41,184次状态价值更新；baseline DP不重做，R3/576保存值须验证Bellman等式。全部状态V_new≥V_R3且≥V_576；旧33的原reference门、旧选定root/law正收益、新world1两law相对R3/576严格正均保留。所有零/负结果全量报告。

若新平台不同于原资格平台，不能把历史939b和新Adam默认为同平台。应先冻结配对后验，实际读取同939b与Adam，固定原world/law/状态集合；直接臂新调用只作平台桥接，不再优化。若原动作和价值算子逐字同一，可严格继承该臂旧DP；否则计新DP并保留差异。此桥接未运行，不能藏在训练预算内。若完整恢复原数值profile并核验身份，则可复用已资格direct值。

939b已通过49世界共享theta连续law的精确Bernstein，41184差多项式全非负：R3为4正root/45恒零、576为3正/46恒零；8 OOD roots仍零。新Adam不继承该资格，连续law后验在候选冻结后单独批准。矩形law、新独立世界、parent全状态/连续支配、未来交易和生产晋升不由本实验取得。

## 5. 已恢复原件及具体输入

两个Library原包现位于独立/tmp/wsp601614-q147-matched-recovery-20261220-v1。原LP尝试31981672B/a856e5b04a242e380f8ec5170a3d8d88edb1289f20212759475f38933cd1eba0；同点验收38450433B/2acc6df8fdbd2964ee9fd3a6afc7630c5fde32c88f0bfacbd49cf96ee54a0b65。外包30+272条完整SHA通过；原LP预启动453条全SHA通过，嵌包36d93e099db4146847f788b1890ca167d16d9a68ae513c4f6da172f52ff71bed。首次嵌包metadata解析误用path字段，在任何成员核验/提取前KeyError；保留后按真实archive_path修正，0科学。

必需训练工件为原R3完整模型/parent/reference头；8202组H与19943旧行加16附加行；147原box/delta/F64有向bounds及19959个E；保存的4448 witnesses、10322 comparisons、7140×49原H/mask/offset；原exact/RN/完整模型冻结源码。原939b参数仅交比较后验，不交优化器。

原PROBLEM_NUMERIC.npz为8941019B/8a32a4ebda6377bfbbc19049bd2e8a302f0a72387ca48f65df407c6f311f4053；EXACT_COEFFICIENTS为2101594B/9107a3620c87fd2d4fbb02a6ead13e94655de289e22af2d40a48d734dde0fe37。不得把NPZ原样声称符合v14每件4MiB/总8MiB。下一输入codec只能无损保留原使用字或可逆块字典；删去字段必须有实际调用图依据，不能近似重算H或目标。实际压缩尺寸与最终manifest仍待冻结。

## 6. 资源、停止和比较边界

新proposal拟用标准Colab private child：CPU45/46、wall60、AS1GiB、单CPU/nice15及原FSIZE/NOFILE；内部科学CPU40秒留封包余量。只一个训练进程、1000步、一次末点RN/完整模型。矩阵加载/必要编译、训练和RN全部计入cold成本；若精确末点门拆成独立有界阶段，必须单独计账，不写成训练免费通过。正常Colab/Kaggle优先；场地未准入。

每步只保证参数盒，比较目标可暂违约。因此“同域”指原参数盒/固定Q147和相同最终接受约束，不表示Adam每一步在LP可行多面体内。原LP目标L∞与Adam排序loss的差异必须保留。

这与历史direct硬授权不同，只能比较同目标参数域下实际cold CPU、wall、梯度/参数转换、retention及root/NDU结果。不拿direct复用点的0优化成本对比Adam冷训练宣称一般更快；也不由一次1000步设置推断普遍BP劣势。失败原样保存，不加学习率/seed/target/witness扫描，不扩大本次预算。

已经实读原compile_lp、compile_extension、exact_check、freeze_lp_rounded_Q和load_saved_inputs。旧exact_check在multipliers=None分支不消费C/k/groups/curvature数组，原fixed-B compile只使用C的Q147切片作原字一致性门；这给最小输入codec提供具体调用图依据，但尚未制作/验收codec。新fresh变量行可按保存witness的canonical member取原H，直接用保存upward_F64_RHS，不重选目标或新算其E；所有对应常量门须保留。

当前是最小具体方法与可调用训练内核，不是科学READY：仍缺无损输入codec、完整绑定worker/封套、冻结profile/输出以及根节点一次准入。附所需工件清单与原包pins，后续工作由这些具体缺项驱动；0新训练/solver/Actor/DP已经执行。
