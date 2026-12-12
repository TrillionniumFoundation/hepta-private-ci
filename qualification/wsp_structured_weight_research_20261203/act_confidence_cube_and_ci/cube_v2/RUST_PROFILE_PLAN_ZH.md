# 原生 ACT 联合 scorer/readout 立方体证书：独立 profile 实施方案

状态：设计与源码准备；本文件不授权新数值资格，也不扩大 PR304 的声明。基底为 PR304 精确 head `e2fd68d325ceb783010cfc66ba0e7e74c3c185d7`，在独立源码目录和独立分支追加。既有 exact-real 与 fixed-H factor-F32 profile 保持原语义。

## 1. 要闭合的实际能力

当前 Python 精确资格 v2 已从实际 ACT slice、当前六张量 adapter、42 份完整原始 feature 重建全部界。四组预注册 `(B, epsilon_G) = (1,0),(1,1),(2,0),(2,1)`、两个 stored-word 中心共 336 项条件下界全部为正。原始结果 SHA 为 `85b9a5f6efaa8cebfa11aaf558f406138ae9eaa8faaeb561dbbcf22b50969f89`。新原生操作要独立重建这些量，供 Agent 在符合本 profile 的编辑族上先证明无收益方向，避免实际候选前向和训练。

输入不是调用者自报的 margin、范数、H 或区间。原生程序接收完整 SHA 绑定的原 ACT request（head、current adapter、parent adapter、两份语义 source、42 份完整 safetensors feature），另接完整 `upstream_laya_common` source witness。只支持固定的四组条件，不能由调用者提供更有利的 epsilon 或缩小 cube。

parent 的用途仅是记录原 scorer-only 来源及独立 schema；current 的完整 SHA 指定本次参考中心。两者 scorer 字不要求相同。任意候选 scorer 仅在 pooled768、W1、b1、k 保持固定且输出的三个置信特征在所声明 cube 内时被定理覆盖。

## 2. 独立请求与声明边界

拟新增 schema `hepta.laya.act.confidence-cube-stored-f32-request.v1`，字段为 `schema`、`model_request: Pinned`、`upstream_source: Pinned`；使用 `deny_unknown_fields`。`model_request` 仍调用已有完整字节 admission。upstream witness 绑定已审源 SHA `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`。证明文件 SHA 绑定 `debd9ada54d7bc4a20dacfd75b8bfeb0feff311ede0b163101737aa88386d6b5`。

保留 k=7 全有效 mask、固定 F32 k/255 字 `0x3ce0e0e1`、P64=`0..63`、rank1 ACT adapter、F16 W1/W2 和 F32 adapter 形状约束。已有 input admission 的固定输入 dyadic 分母不超过 64 位、非置信坐标绝对值不超过 8192，是实现的算术准入域，不能称为所有 Laya 输入的性质。

声明是：给定 42 行固定 pooled/W1/b1/k，任意有限 F32 的 rank1-P64 readout 因子，只要其精确 stored-word 有效矩阵位于指定中心球内、最后两个输出有限、各运算符合声明的 RNE32 表达式、GELU 实现满足整个区间上的所列误差条件，则 ACT 输出 0 仍严格胜过输出 1。无额外 A/B 各自范数上界。

输出永久保留下列 false：opaque backend conformance、whole-interval activation error proved、历史 F64 norm filter 等价、PRICE quality improvement、pooled/W1 可变族证明、production eligibility、PR304 claims expanded。source/hash 一致不等于上游执行真实性。结果不注册 MCP、不修改权重、不提交生产 pointer。

## 3. 精确参数舍入，不扩大 exact core

新模块实现整数版 F16→F32 精确拓宽、F32 乘加 RNE、subnormal、ties-to-even、signed zero 和 overflow。对非负有限 F32 字的单调数值顺序做至多 31 次整数比较的二分；比较相邻格点的精确距离，平局选偶数尾数。最大有限字以上单独比较 overflow midpoint `2^128 - 2^103`。舍入函数可返回 infinity 字用于控制；实际 current stored center 必须再经过有限词 admission。

`Integer` 现有加减乘、左移、顺序比较已经足够。无需给共享 8192-bit kernel 增加移位截断或未经审查的通用除法。原始 A/B/W2 tensor 字另从已验证 safetensors 读取，避免 `Word` 数值归零后丢掉 signed-zero 的参数舍入语义。使用独立 midpoint 验证和边缘控制核 quantizer，而不是只自我重放。

## 4. 固定公共分母，避免无约分 Ratio 累加爆炸

旧 `Ratio` 不自动约分，因此不对 772 项或 256 项反复调用 `Ratio::add`。W1 固定部分用 checked i128 公共 dyadic 尺度 `q = 24 + input_power <= 88`。每单元只重建固定 pooled768、固定 k 一项及 bias，三个 confidence 系数保留为自由 beta，不计算新的 scorer/GELU。

令 `K1=1546`，`d=2^24-K1`，`D1=d*2^126`。若固定尺度上的绝对和为 S_num，完整 W1 误差分子为：

`E_num = K1*S_num*2^(126-q) + K1`。

精确端点 z_star 的公共分母分子为 `z_num*d*2^(126-q)`。有限中间量门等价于 `(S_num*2^(150-q)+K1) <= Fmax*D1`。从这些整数得到两端点，再直接形成所有 H 下上界，公共分母仍是 D1：`L_num=max(0,Zlo_num)-D1/2-epsilon*D1`、`U_num=max(0,Zhi_num)+epsilon*D1`。

H64 的平方和用一个公共 `D1^2`；W2/current C 统一至 `2^-298`；256 项 box margin 与 absolute base terms 各自先累加整数、再构造一次 Ratio。所有 norm cap 使用既有精确 ceiling-grid binary search。1e6/1e18 网格的 cap 必须在已支持整数搜索范围内，超域返回算术 profile 不可验证，不能产生权重族不可能结论。

桥半径只涉及固定数量的 Ratio 运算。实现时逐条记录中间整数位数上界，验证其低于 8192；checked arithmetic 仍是最终保护。不能因为实际 42 行数值小就把未证明的全域溢出行为当作成功。

## 5. 输出与完整比较

输出所有四组、42 行、两个中心的结果，包括 domain 不可用或非正的结果，不筛选成功行。中心输出完整 stored reference words SHA、D/C/e 的精确平方范数、ceil cap、stored radius、BA bridge radius。每行输出 H64 平方和/cap、两个 absolute base terms、box margin、matrix loss、两个 readout error、最终 exact lower bound。

为跨实现核对提供公共分母的紧凑 affine、W1 interval、hidden-box 整数 trace，避免反复展开巨大的有理分母。完整响应仍受现有 16 MiB 限制。不能把 parsed JSON 等值误写成任意数值的字节相等；所有精确数须还原为整数/有理数比对，stored 参数词及源字节做完整 SHA/逐字比较。

预计工作计数与 Python 资格不同但语义相同：原生仅重建 769 个固定乘积/单元，共 8,268,288 个精确 W1 输入乘法；Python 另计算三个已观察 confidence 乘积以核旧 attribution，因此为 8,300,544。仍有 10,752 单元、21,504 W1 cube 界、43,008 H box、336 行/中心界、128 参数 RNE32 乘法和 128 加法；0 新 NN/GELU/backbone/gradient/DP/optimizer。

## 6. 必要验证与执行顺序

先写源码、静态比较和 source manifest，发 root 全文独立审查。只在审查后冻结构建/资格 owner；严格区分 build、manufactured tests、一次 actual request 的成本。沿已锁 Cargo.lock、安装 registry 和独立 target；不重建整个 Runtime。

必要小测试覆盖：RNE subnormal 与正常 midpoint、正负 overflow、signed-zero 乘加/抵消、有限词拒绝；W1 正负 beta 的完整 cube 端点和跨零门；epsilon=1 对 epsilon=0 的单调性；original/current stored 中心区别及桥误差；parent/current scorer 允许不同但各自 schema/SHA 仍验证；unknown fields、错误 source pin、k/mask、非有限数、范围/算术域拒绝；非正 margin 必须报告 INCONCLUSIVE。

实际资格只读取原冻结 42 行及原参数，完整对比现有 Python v2 所有 affine/区间/box/336 row 标量与参数舍入字。Python v2 已执行，不为这个 gate 重跑它；新的 request、ELF、source、比较 owner 和预算在执行前独立冻结。负控是本次资格的私有拒绝输入，不是实际权重编辑。

实际资格完成后再提交独立 stacked draft PR，附公开可审源码/协议/聚合结果及私有原件 SHA。完整 checkpoint、feature、trace 留在私有证据，不进公开 Git。既有 owner/MCP 路径是否接入此新 profile 另外陈述；standalone 证明器不等同完整生产 Agent 子系统。
