# 2288 必要外域诊断：准备恢复 v2，科学问题与唯一预算不变

## 恢复事实与范围

原 v1 准备协议为9510 B、SHA256 `10fffd5aef7aac92f769c30a80a1c8a18ddb9bfa598eadaa6fa1599fbab546ee`。工作区离线后 `/tmp` 被清空，原协议文本、唯一请求和部分准备元数据没有完成Library保存。原科学启动次数为0，执行目录从未创建。本v2如实保留这一损失，不冒称恢复了原协议全文。

执行worker21037 B、SHA `99b494744d48e39c574408f4380df6191013df37b992e56c44e1504421c4f8ae`，launcher4225 B、SHA `83ff2c27bc649a32aaf8228a1a289f38c1ef5feedb971849a688a5598c7810f3`，已通过已发布旧源加已知差异的纯字符串重建，完整SHA命中后存Git并回读。v2执行源与v1完整字节相同；四helper也保持已发表版本原字节。科学算法schema仍为v1，另以preparation_revision=2明确准备恢复版本。

真实16H和2288输入从Library固定版本完整恢复：外包1154832 B、SHA `52071b1b84afb0c20498a349feaae0960acafd198f6ef730897864596a5885e8`，27内容逐SHA通过；内包1057876 B、SHA `c7868951c1863349ff2f25831b39457e10ebd0a27207b33755484717877e57a9`，47原内容逐SHA通过。没有重捕获H、Actor、value/Boolean DP、world或entropy。

933616 B的新2288输入SHA仍为`02713e60d9a4bad094adbb36e48ae9fbbb96b82d47694303e12f4c68434200cd`。只有iid17/root和iid60/root的两个旧标签替换，追加16个真实H行；其余原2272非标签字节不变。旧2272不可行结论保留，不把旧99支持直接用于新问题。

准备比较索引由原mask/标签和已保留的21行差异清单重建，完整20504 B NPZ严格命中原SHA `57d71ec860934efd697599c2b98e28fcead7ed590bacff5d8abfe19ebc5e7cd0`。该恢复做7582次保存标签分类、0新score argmax、0head/Actor/DP/优化。原v1预检的CPU/wall等仅保留为历史字段，新恢复成本另记；v2的RESULT元数据不声称与丢失的v1 RESULT逐字相同。

## 原数学问题

固定body和Belief49为BP4原字节；p=BP4的Q147、r=R的Q147，完整196维相对R的L2预算仍≤4。剩余Q半径平方为ρ²=16−||B_BP4−B_R||²。输入2288行，5760可编辑比较和1822固定比较，21处期望动作与BP4不同，均不重新选标或放宽。

对期望w与合法竞争u，A为可编辑动作1/2/3（WAIT/READ/REPAIR）的带符号h49块，x=q−r。保存BP4分数差为g，m为可编辑块数1或2，S_old和S_R是对应h与p/r的加权L1。原F64执行合同γ100=100/(2^53−100)下，所有持久化有限F32原R4解必须满足

`A x ≥ c = A(p−r) − g − γ100 [S_old + S_R + upper_sqrt(ρ² m ||h||²)]`。

sqrt以80位二进制Fraction外包并验证平方不等式。已存F32没有再次cast误差；必要外域去掉正semantic/numerical margin，严格first-argmax只在必要外域放宽为弱比较。fixed/fixed仍使用保存terminal原字，竞争索引更小时必须严格，大索引时非严格，不能给合法零平局添加正margin。

H原字最低非零dyadic power−69与F32网格组成2^-218网格；49项有限F32×|h|≤1绝对和<2^134。γ100仍是明确的原算术执行合同，有限样本对账和image SHA不单独构成普适BLAS定理。证书限定固定H/terminal及这一合同，不对jointB的np.exp作任何新误差假设。

## 单次LP与独立精确证书

唯一Phase-I LP为min e，`A x+e≥c,e≥0`。数值c向下舍入，逐坐标box为向外±rho_upper，包含原欧氏球。固定highs-ds；time_limit30s、maxiter100000、threads1、parallelFalse、seed0、presolveTrue、两个feasibility tolerance均1e-7、steepest-devex。没有QP、旧乘子初始化或原HiGHS私有QP接口重试。

仅从这一次inequality marginals取λ=max(0,−marginal)，非有限置0，再除以最大正值。原Fraction重算n=Aᵀλ、B=λᵀc、S=upper_sqrt(ρ²||n||²)。只有B−S>0才证明当前固定2288/H/B/R4的F32目标不可实现；LP success/objective不是证明。非正只记本次诊断未解决，数值零slack也不是原球、严格tie或实际F32可行。LP primal不保存为Q/权重候选，不做额外乘子搜索。

## 数值平台、唯一身份与限额

沿用原5860 B local profile `e681c2b211ca3ee86c05a02bc42ba8ec596803129b754dc4b1af5b98572ef222`；v2只恢复文件，不把它声称为新平台动态观察。原worker将在导入后、LP之前和证书之后比较完整实际profile；漂移则0LP或保留明确失败，不静默改profile。NumPy2.3.5/SciPy1.17.0/bundledHiGHS1.8.0的原module与library image pins保留；没有安装。这个local search平台不等于原desktop Actor平台。

保留原科学key `wsp601614-closed2288-necessary-outer-local-20261218-v1` 和原create-only execution_root；原v1从未发启动请求，因此v2是同一项科学预算的准备恢复，不增加调用额度。新唯一请求绑定新的v2协议SHA和原执行源SHA，完整root及peer审阅后才能启动。

worker hard60CPU/75wall/512MiB/CPU0，唯一LP30s；supervisor OS hard70CPU、独立10CPU timer和90wall。supervisor timers在初始完整pins读取后开始；worker和parent的Python wall alarm不是恰到秒的内核kill保证。新/tmp执行前仍需32MiB空闲，不修改这个门。

worker计数产物总量≤8MiB；child每文件RLIMIT_FSIZE≤8MiB也约束stdout/stderr，但不把各个stdout/stderr、launcher receipt说成已包含在worker8MiB总和。写满可能缺RESULT，必须保留外层exit与全部部分原件。未知或失败不自动重跑、不加预算；技术/资源失败不是不可行证据。

本恢复未启动科学执行。全部旧失败、不可行证书和新准备损失保留；有限数据目标已曝光，任何后续结论不称泛化或NDU全局不可改善。
