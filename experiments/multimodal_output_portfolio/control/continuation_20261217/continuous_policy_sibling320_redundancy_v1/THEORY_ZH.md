# 320 条 sibling coupling 为既有等式的重复：零 LP 证明

本件针对原固定 catalog、原 box4 的共享 115 参数头及其等价 90 参数表示。结论是：计划加入的 320 条同可达概率 sibling 不等式，全部已由原 COUPLED_MATRIX 的 160 条等式蕴含。追加它们不改变可行域，不能作为全局上界改善。

本文件只记录静态数学证明和原件逐字审阅。独立核验源在 ROOT 唯一正常执行并接收全部输出前，不是已完成的运行证书。旧源码、旧阈值、旧输出及旧 Git 身份均不改。

## 1. 原对象与权威输入

原 bundle 为 shared_policy_ndu_training_v1/original_inputs_v2.zip，670503 字节，SHA256 74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d。COUPLED_MATRIX.json 为 378114 字节，SHA256 1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7。

原系统有 360 个 occupancy 变量、232 条等式 E、2112 条大于等于型不等式 F。E 分成 72 条 flow、40 条 public alias、120 条 feature alias。F 分成 360 条 minmass、32 条原质量门、1440 条 latent ratio21、280 条既有跨 context 根层 Lipschitz。当前上界所用 inner-variance LP 为 424 变量、232E、3624F；它保留全部原 E/F。核验器同时读取这个已保存 LP_SYSTEM，而不启动 LP。

变量索引为 v(c,n,a)=45c+5n+a，其中 c=0,…,7，物理节点 n=0,…,8，动作 a=0,…,4。STOP 为 a=4。每个 c 的 j=0,…,3 根动作有两个物理子节点 n=2j+1,m=2j+2。

## 2. Lipschitz 系数及可达概率

原头对 action a 使用 q_a=(1+11p_a)/16，其中 p=softmax(ell)，ell_a=(3/2)tanh(t_a)，t_a 为共享 affine 输出。所有原 115 参数绝对值不超过 4。

softmax 单坐标的梯度行绝对和为 2p_a(1−p_a)≤1/2。tanh 的导数绝对值不超过 1。因此

|q_a(t)−q_a(t')| ≤ (33/64) ||t−t'||∞。

在相同 budget 和四个相同 mask 下，bias 与 budget/mask 项抵消，且 |w_ai|≤4，故

|q_a(h)−q_a(h')| ≤ (33/16) ||h−h'||1。

这里比较条件动作概率 q，而不是直接比较不同可达概率的 occupancy。

同一根动作 j 的两个子节点都有 W=q_root,j/2；原 flow 等式分别是 sum_a ν_n,a−u_root,j/2=0 和 sum_a ν_m,a−u_root,j/2=0。因此若 D=||h_n−h_m||1，

|ν_n,a−ν_m,a| ≤ (33/16) D W = (33/32) D u_root,j。

33/16 是乘 W 的系数；33/32 是乘父节点根动作 occupancy 的系数。两者不能互换。

## 3. 原 32 对的真实 feature 关系

逐字读取原 controller/tree 后，所有 32 对的完整 actor feature 都相等，长度为 88 字节。其前 64 字节分别等于对应 tree 的 16 个有限 F32 state 字；后 24 字节为

0000003f0000003f0000803f0000803f0000803f0000803f

即 budget=(1/2,1/2)，四 mask 全为 1。相同有限 F32 位串表示相同实数，所以此处 D=0 是字节相等的数学后果，不需要 float 范数、区间 exp、模型前向或新科学计算。

j=0 的两个 public history 也相同；j=1,2,3 的 public history 不同，但 actor feature 仍相同。不能把“public history 不同”误当成“神经头观察不同”。固定共享头只看到给定 feature，在完全相同输入上产生完全相同 q。

所以每个动作都有 ν_n,a=ν_m,a。这个结论对原整个共享参数域成立，并不只对已训练候选成立。

## 4. 160 条既有等式的完整索引映射

令 e(c,j,a) 为原 E 中的行号，采用零起始索引：

- j=0：e=14c+2+a，kind=alias；
- j=1,2,3：e=112+15c+5(j−1)+a，kind=feature_alias。

每一行恰为 −ν_n,a+ν_m,a=0，即两个非零系数 −1,+1，右端 0。八个 context、四对、五个 action 共 160 行。

拟议 320 条不等式为 sign·(ν_m,a−ν_n,a)≥0，sign∈{+1,−1}。核验器保存每条拟议行的完整稀疏有理系数、对应原 E 行号及等式乘子 sign，并逐字有理比较。既有等式允许任意实数等式乘子，因此每条不等式都是有效的等式后果。

若 P={x≥0:Ex=b,Fx≥d}，令 G 表示这 320 条零右端行，则

P∩{Gx≥0}=P。

这同时证明旧与“新增”LP 的最优目标相同，任意 objective 都成立，而不只对当前 implicit profile 成立。没有新 LP 需求。

重求一次数值 LP 可能产生不同的浮点 dual 或更小的舍入修复量；那属于数值证书变化，不能声称来自新增共享关系，更不能用它掩盖可行域完全未变。

## 5. 全原系统和当前上界的接续检查

独立核验源只使用标准库，不导入任何项目或科学源。固定菜单如下：

1. 核 16 个原 archive member 的完整 hash、checkpoint 和 catalog 合同。
2. 核全部 72 节点的有限 F32 位、feature 拼接、budget、mask、public key 及 32 对相同输入。
3. 有理解析全部 2344 条原 E/F，核 360 列物理索引和所有原质量行保留。
4. 有理解析已保存 upper LP 的全部 3856 条 E/F；逐项核 232 原 E 和 2112 原 F 在前缀中完全相同。
5. 核全部 280 条跨 context 根 Lipschitz 已存在，不把它们列成新工作。
6. 核全部 64 个子 flow 行具有相同 half-parent reach；核 160 条原等式与全部 320 个符号方向证据。
7. 接续已正常接收的三 profile 上下界，精确核旧 U 与新 lower 的已有 gap 表达式，没有新 R 或 inverse。

本核验不重新证明原所有 dual、Taylor 包围或三角色训练；这些以已完整接收的 ROOT_NORMAL 及对应 RESULT 为权威上游。所有引用都固定 bytes/SHA，且工作结束重读输入和自身源确认 postimage。当前包不能覆盖原 32κ、不能给 upper 加 δ、γ 或 P15。

## 6. 当前实际结果保持原身份

严格实数三角色包由 ROOT 76c38e→session32288→de8dc1 exit0 执行，a3bac8 独立完整接收。其 ROOT_NORMAL 为 10497 字节、SHA256 5012bdfcc9ec413773de718760466143449d08c0599c6caaa0d7b85e92b1bd38。

现 implicit 的已证 lower 是

6101950862283476080337319 / 9671406556917033397649408，

约 0.630926931504015144896。已证 upper 保持原 root-variance 来源：

12159079480581321264830514791237118100401762150448237877 /
18886930054297507557115751900455072581932501472116736000，

约 0.6437827347073094。已保存 gap 为 [0, 0.0128558032032942675875…]。本包不改善这些值，也不声称全局最优、F32 Torch 操作语义或 Hamilton16/fine64 部署闭合。

## 7. 对下一步的约束

继续扩大共享耦合应先消除上述 160 alias 和已有 280 root 行。不同 reach 节点的真实关系为 ν_n/W_n 与 ν_m/W_m 的关系；直接把 ν_n−ν_m 套进同-reach 不等式是不成立的。需要安全的条件概率 lift、McCormick 外松弛，或其他对原整个共享参数域成立的关系。

同一 Lipschitz 推导也对任意 action 子集的概率总和成立。这提示一个无需不同-reach lift 的小扩展：在原 28 对 root 上，增加双动作子集的 560 条有理 TV 必要行；已有 280 单坐标行保留。它不是本零 LP 包的执行菜单；独立研究文档将证明和说明其潜在收益与局限，待 ROOT 审阅后才准备新的实际求解合同。
