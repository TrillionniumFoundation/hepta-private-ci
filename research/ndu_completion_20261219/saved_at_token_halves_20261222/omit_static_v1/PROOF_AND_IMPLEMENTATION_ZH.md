# 固定 Q52 at 控制的静态神经头消除

## 结论与范围

在固定 mean600、同一输入、CPU F64 原算子和已准入的有限值域中，at 的一次神经调用是可消除的。这里的 at 指 A0=T 后、已实际生成 token j 后的一次 actor 调用，不是删除共享 actor 参数。a0 和 ai 仍使用 alpha/beta/mean/scale，必须保留。固定 Q52 的低桶/高桶控制取代这次 at 选择；p0、a0、pt 及此前的票不变，第 4 张原内部票仍消费。这个证明没有执行新生成器，也没有把新的费用 profile 写成旧九目录的最优策略。

## 精确父源码

single_path_generate.py：blob a5ef311c7052799e3eab4f40e8d53ebe7cb82589，9288 B，SHA256 f58ac7ba96e7087a3ab7213fd95d853690993900a8c963f3edd686f8c122cdbc。
single_path_support.py：blob 0183c495b13dfe7f70befbcfb17aeb629ebb6c78，6598 B，SHA256 7cf7d0e2fc58926c07ec75b8b5eb9bde4da7f5fba399e20950ede6dbbdad61aa。
positive_midpoint.py：blob 7817e79e8239b2efc169a26463853c06221b6636，4051 B，SHA256 5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8。
原正常 ref 764de3baa974d82fc7f8a144705c51b1d9d0dfe0；路径 research/ndu_completion_20261219/root_moment_eta5_training_20261222/shared_ti_v1/source/。

## 数据依赖证明

原 generate 的 T 分支先执行 text_refiner、pt/add、pt/softmax、第三票选择 j、token(j)、context(tj,image0)。后续 actor(ctx_t,pt,tj,...) 只读取这些值及模型 actor 参数；它产生的 scores/softmax 只送到 at 节点选择。没有原位修改 ctx_t、il、pt、image0 或参数。

在同一 Q52 控制表下，最后动作只依赖可观察的 j 和原第 4 张票。低桶 j<5 的计数为 (4500126212962605,0,3473414407891)，高桶为 (4503599627370496,0,0)。因此固定控制不读取 at 网络输出。TI 分支使用原 ctx_t 和 il 加 image_refiner；T 分支保留 image0。旧 at 导出的 feature_hex 是诊断记录，不参与这些输出计算。删除 at 调用及其旧概率编译不会改变这个依赖图。

此论证不把有限值拒绝行为推广到任意坏输入：旧 at 可能因非有限 scores 拒绝，省略该调用会省掉这个检查。新 profile 必须绑定固定模型/输入域、明确异常行为范围。也不能借该证明跳过实际逐字输出对照；它不是对所有数值内核的正确舍入证明。

## 计量差量

每条 T 或 TI 路径删去 actor 的 15 个 Ledger 事件，再删去原概率 export/compile 的 2 个事件：
linear_mac 288，linear_bias_add 3，softmax 3，sub 97，div 96，sort 10，gather 1，copy 107，predicates 3，float_export 99，scalar_flags 2，q52_calls 1，q52_ratio_reserved 3，q52_div_reserved 3。
所以 prospective T 线性 MAC=9280、TI=14208。STOP=6080、I=11296、IT=14496 不变。旧 ROUTE_MAC 必须在显式新 profile 下分支，不能把旧值全局改掉。模型 costs buffer 仍是旧模型身份的一部分，不得修改它冒充历史成本。

内部票数仍 STOP2/T4/TI4/I3/IT4。高桶 Emit 也消费第 4 票。旧 select_cell 只接受未修改的 compiler 输出，因此新固定控制须独立记录 fixed-table provenance，不能把覆盖后的 counts 伪称为原 softmax 的编译表。keep_at 可以保留原神经/概率编译作为有费用的诊断，但实际动作必须由同一固定表产生。

整数控制的参数核验、阈值比较、计数表构造、回执写入必须单列。这里没有把它们的 wall、resident memory、全物理成本或 selector 开销填成 0。模型装载、decoder、外部票条件均匀性仍在原未闭合范围。actor 参数与其他头共享，所以不能删除参数文件或把驻留费用按一次调用直接扣除。

## 保存值条件计算

STATIC_LINEAR_ANALYSIS.json 用原完整 mean P0/P1 law 和已验 Q52 law，仅做保存整数有理运算。删去 288 的概率是 Pr(A0=T)，不要求 AT=I。P0 该概率约 .253682722559630357，P1 约 .210962945403939944；对应期望线性 MAC 减少约 73.06062409717354 和 60.75732827633470，均值约 66.90897618675412。它们是条件结构计算，不是已测性能。

若只采用原固定线性费且输出/law 已实际验证不变，所有 T/TI 叶的 reward 增加 288*fee，指数乘同一 exp(-1440*fee)。静态分析只用了可证明的初等有理外包 1-x <= exp(-x) <= 1/(1+x)，x=1440*fee，未运行新 exp。实际评分后继应单独认证该共同因子并保留来源，不可直接把原 exp160 当新 reward 指数。该新 profile 的最优性未证明。

## 最小实际验收义务

先在同两个固定训练 context 上，给 keep_at/omit_at 相同原前三票与第 4 票边界，核 p0/a0/pt、ctx_t、token/image、票消费逐字相同，并核全部 Ledger 差量及原非 T 路径。再在同两 context 上完整枚举新的正支持 terminal law；零概率的高桶 TI 显式保留为零质量，不借不存在的正票执行。原九目录、LP、Q52 保存结果不修改。任何不相等或费用越帽都保留首错与已付费前缀。

本包只封存证明、保存值有理计算和后继计划。新生成源码、Python测试、模型运行、H、宿主写入和 ref 修改均未发生。
