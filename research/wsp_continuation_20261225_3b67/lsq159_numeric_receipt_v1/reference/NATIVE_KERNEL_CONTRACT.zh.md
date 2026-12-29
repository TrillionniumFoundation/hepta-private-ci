# 原生三块 53×53 LDL：固定 λ 数值核合同草案

状态：纯推导与接口设计，未写求解器、未生成矩阵、未运行 RN/LDL/世界/拟合。未来实现须另行 source/protocol freeze；本文件不授权执行。新方法目录独立于当前 new_lsq159_package_v2，不替换其 spectral_lsq159 或 Adam 候选。

## 1. 当前科学合同逐字继承

已完整读取并核 v2 FREEZE 保持相同 SHA 的源码：

- candidate/solve.py，6529B，4d1d0fa997eefb35dc4969331c16dd85a145dfae79913c060f872ba64dccaddd。
- candidate/gram.py，4182B，7b6ac6658e250fc6dd429dfcecddf1e8b9b606413a3b60c2b2ba6ee4861e81a2。
- candidate/fit_worker.py，3809B，38adb47b180801bc84a56e97869a67217d36ce1bf2355588c1715d4e02185941。
- candidate/exact.py，12187B，7cdad79bab7313a0e67743dab3778999d8358587d8a1827896d84f2c534e1707。
- v2 PROTOCOL.json，15355B，a8eaa4b843834bffba62fcb8f339848be4e74a060cbc7483acc39d8b36f6b9bd。

设 G=diag(G0,G1,G2)，每块 53×53，b 有 159 个坐标。以已保存有限 binary64 字的精确实数值定义
F(d)=c+Σa[d_aᵀG_a d_a−2b_aᵀd_a]，||d||₂≤R。

原约束为：
R=708199901541993/1125899906842624；
reservation=1099511627775/1099511627776；
已编入 G 的 ridge=1/65536；
独立精确下界 m=1/131072。

G 已由原 gram.finish 对编译后的 F64 累加矩阵对称化并加入 ridge。新核不能重构所谓“更精确原始 Gram”、重复加 ridge、改变半径、白化坐标或更改 teacher 权重。λ 是约束乘子，并非 teacher 的固定风险 η=1，也不是修改 ridge 的权限。

当前 solve.exact_spd_certificate 对每块 G_a−mI 做精确 Fraction LDL，要求每个 pivot 严格为正。因此 G≻mI 是单独输入资格，不从本数值核的正 pivot 推出。当前 solution_certificate 使用完整原 G、b、c、R、m 和实际输出字计算精确球/残差/KKT 上界；本设计保留这一数学合同。

注意原 np.array_equal 和 Fraction 对称检验把 +0 与 −0 视为相等。“BIT_SYMMETRIC_GRAM”这个旧字符串不能被新实现误译为逐位对称要求。新核允许对称位置编码相同，或二者均为任意符号零；其余有限字必须一致。

## 2. 依赖和明确范围

RN64 加/乘/dot 的原冻结 HIA 为 25241B / 1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2，原生成器 16108B / 5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5。root 已报告其 480 oracle、960 Core、960 native 资格通过；本次只引用该既有结果，不重跑，也不冒充本代理独立审计原执行记录。

新除法 HIA 15719B / 81e610a175d8bd9fbeecc363c460929bd0437c2b45d391a7b9508cb97dac67db，生成器 6523B / 30ac98a8556e854afba928ddc29a1aa057a548a5ee9f3e924c001546779557ba，独立 Fraction 参考和 224 用例定义已冻结；准备本设计期间 root 报告唯一 q1 job1a2aff1681f-d253-2b01f 已 trusted succeeded0：224 oracle、448 Core、448 native 全字节相等，RESULT2669B/f32014cb0c47b19a964b1889e167496d65bb20d7db5578b45fd805a93a958a20，正式PROTOCOL52512B/0a9c6763393ae8d4946c238a68e6583b0946087b85b267b11d5f7310078829d2。本设计引用这项父代理回执，不冒充已独立审计原结果。

组合求解器应复用一套 pinned jam/pack/load 框架和 add_word/mul_word/div_word 定义，另行生成唯一 HIA 程序；不能直接拼接两个完整程序造成重复函数或 SSA 名称。原已合格工件保持不变。

设 RNadd/RNmul/RNdiv 是既定 finite/RNE/渐进下溢算子。减法定义为 RNadd(x, signflip(y))，禁止 FMA、BLAS、隐式重排、混合精度或并行归约。对非有限或中间溢出立即返回错误；不输出 Inf/NaN 参数，不钳制 pivot，不加 jitter，不自动改 ridge。

## 3. 一个固定 λ 的 buffer ABI

建议唯一公开数值入口：
ldl159_rne(readbuf input, mutbuf workspace, mutbuf output) -> u32。

输入固定 68696B，little-endian：

| 区域 | word 起点 | word 数 | 字节 |
|---|---:|---:|---:|
| G，C-order [3,53,53] | 0 | 8427 | 67416 |
| b，C-order [3,53] | 8427 | 159 | 1272 |
| 共同 λ | 8586 | 1 | 8 |

c、R、m、reservation 不影响固定 λ 的线性解，留在独立外层 manifest/certificate 中。不能因为不放入核输入就放弃对这些原约束的 provenance 绑定。

工作区固定 13144B，共 1643 个 word：

| 区域 | word 起点 | word 数 | 用途 |
|---|---:|---:|---|
| 当前块 L 的 strict lower | 0 | 1378 | 三块依次复用，diag 隐式 1 |
| 当前块 D | 1378 | 53 | 三块复用 |
| 当前块 y/z | 1431 | 53 | forward 后可原位除以 D |
| 全部三块候选 d | 1484 | 159 | 直到三块全成功前仅在 scratch |

strict lower 索引为 i(i−1)/2+j，只在 0≤j<i<53 调用；最大 1377。不得在 i=0 的无效路径先求 checked i−1 再选择。input G 索引为 a·2809+i·53+j，b 索引为 8427+a·53+i。所有 word/byte 索引及循环计数均为小整数，无隐式整数溢出。

输出固定 1272B，为实际候选 d 的 159 个 F64 字。输入、workspace、output 必须是互不重叠的存储；这是借用能力或实际调用包装层必须验证的前提。仅检查长度不能证明不别名。若现有 Runtime 不能建立该前提，应停在 ABI 缺口，不能宣称输出保持。

workspace 是显式可破坏工作区，失败可保留部分因子，不能被视为成功参数。每个 L/D/y 位置都必须在首次读取前于当前块写入，不能依赖 workspace 初始内容。完整输出仅在三块全部完成且最终 159 字有限后复制；状态非零的完成调用不写 output。外部中断最终复制不等于原子事务，进程/槽 UNKNOWN 仍交既有 lifecycle 处理；此核不直接写实盘或发布参数。

## 4. 拒绝顺序与状态草案

入口先验证 68696/13144/1272 三个精确长度，再扫描全部 8587 输入字有限，再检 λ≥0，最后检三块数值对称。λ 的 −0 可按实数零接受；新搜索器固定产出 +0。既有原语状态 1/2/3/4 保持语义，新应用错误建议分配 5/6/7，须由最终 ABI 冻结确认。

| 状态 | 含义 | 工作区 | 完成调用 output |
|---|---|---|---|
| 0 | 有限数值 proposal 完成 | 可变 | 候选 1272B |
| 1 | 任一输入非有限，或原语报告非法数值域 | 可不变/部分 | 原字保持 |
| 2 | 中间 RN64 溢出 | 部分 | 原字保持 |
| 3 | 三 buffer 任一长度错误 | 不写 | 原字保持 |
| 4 | 原语报告除零 | 部分 | 原字保持 |
| 5 | 有限负 λ | 不写 | 原字保持 |
| 6 | G 数值不对称 | 不写 | 原字保持 |
| 7 | RN 后 pivot≤0，包括 ±0 | 部分 | 原字保持 |

在正确实现和已通过正 pivot 的除法前提下，状态 4 不应出现；仍不能把内部状态字按 &3 译码。内部算术每一步先检查结果是否是错误字，再用于后续算术、比较或内存写入。因子正 pivot 是运行时拒绝条件；不是 G 真正 SPD、稳定性或正确 KKT 的替代证明。

## 5. 必须冻结的 RN64 算序

以下是数学执行顺序，不是已实现的程序。a=0,1,2 按序；每块 j=0..52 按序。

先将对角线的 exact 目标 Gjj+λ 变成数值输入 Bjj=RNadd(Gjj,λ)。非对角 Bij=Gij 原字。这一步的舍入必须算入之后以原 G+λI 为对象的残差；不能将 B 当成另一个已授权拟合目标。

第 j 列的 D：
从 s=Bjj 开始，对 k=0..j−1，严格依次
u=RNmul(L[j,k],D[k])；
v=RNmul(u,L[j,k])；
s=RNadd(s,signflip(v))。
保存 D[j]=s 前核 finite 且数值严格大于 0。

第 j 列的 L：
对 i=j+1..52，令 s=G[i,j]；对 k=0..j−1，严格依次
u=RNmul(L[i,k],D[k])；
v=RNmul(u,L[j,k])；
s=RNadd(s,signflip(v))。
保存 L[i,j]=RNdiv(s,D[j])。

这一区分很重要：不使用 RNmul(RNmul(L[i,k],L[j,k]),D[k])，后者实数表达式相同但 RN 算序不同。L 的对角线恒为 1，不存或更新。

前代 Ly=b：i=0..52，s=b[i]，j=0..i−1 时
v=RNmul(L[i,j],y[j])；
s=RNadd(s,signflip(v))；
最终 y[i]=s。

对角代换：i=0..52，原位 y[i]=RNdiv(y[i],D[i])，此后 y 表示 z。

回代 Lᵀd=z：i=52..0 倒序，s=z[i]，j=i+1..52 正序时
v=RNmul(L[j,i],d[j])；
s=RNadd(s,signflip(v))；
最终将 d[i] 存到全三块 staged output 的 a·53+i 位置。

所有零项也按这个顺序执行；不能未经 signed-zero 等价证明跳过。RN64 的加/乘/除只执行一次各自规定的舍入，绝不把有限中间结果放入 host F64 临时变量再计算。矩阵/向量/结果都保留完整原字，数值证书另用这些字对应的精确 Fraction。

## 6. 有限循环与成本上界

设 n=53。每块：

- diagonal Schur 项数 n(n−1)/2=1378；
- strict-lower Schur 内积项数 n(n−1)(n−2)/6=23426；
- factor 两者共 24804 项，每项 2 mul + 1 add/sub；
- 加 λ 为 53 个 add，L 除法为 1378 个 div；
- 前代/回代各 1378 项，每项 1 mul + 1 add/sub；
- D 代换为 53 个 div。

所以成功完整固定 λ 调用的原语次数精确为：

| 范围 | mul | add/sub | div | 合计 |
|---|---:|---:|---:|---:|
| 一块 | 52364 | 27613 | 1431 | 81408 |
| 三块 | 157092 | 82839 | 4293 | 244224 |

这不含 byte load/store、有限/对称检查、比较、循环管理，也不是 wall time。每个 RN 除法至多 158 次归一化/商循环；原加/乘也有自己的已证有限循环界。所有循环有源级上限，失败只减少已经执行的前缀，必须记实际停点和计数，不能把失败科学工作写成零。

该成本说明不能机械套用 RN64 单标量 224/480 菜单的执行预算。一次完整 LDL 已包含约 24 万标量原语；多 λ 与 Core 解释成本须另行批准。若复用初始 hi=1、最多 64 次 doubling、最多 96 次 bisection，最多 1+1+64+96=162 个 fixed-λ 点，即 39564288 个标量原语；这只是封顶公式，不建议在第一资格中执行此全菜单。

此数值核没有 eigendecomposition、sqrt、梯度或候选依赖 teacher 查询；求解也不加载 checkpoint、特征、标签、truth/TEST 或 policy PMF。其成功只提供一个待独立证书检查的向量。
