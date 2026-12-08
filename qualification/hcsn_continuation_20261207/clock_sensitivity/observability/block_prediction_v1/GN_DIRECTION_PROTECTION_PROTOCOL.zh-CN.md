# 原八个 GN 方向的保护项导数：只读诊断计划 v1

状态：**待审计划，0 数组数值执行**。只读准备程序已经核对原 JSON
与逐数组描述符，没有打开 NPZ。此文件不授权新优化、方向、拟合、
候选、future 或采用；实际执行前另封实现及 source pins。

## 1. 唯一问题与固定范围

原 GN/BCD 在同一 K20 起点降低了原完整 J，但部分终点的个别
`view × family` TRAIN 风险或 weighted mesh 增大。仅凭终点，无法判断
原 GN 方向在起点是否已显示保护项上升，还是近似起点导数与有限步
的变化符号不同。本计划只计算**已经保存的原 GN 方向**上的导数。

全部八点固定为两个数据 seed `930823, 930827`，两个模型 seed
`860201, 860203`，两个 backend `hcsn, ordinary_linear`，循环顺序也按
这个三层顺序固定。每点使用原 `capped_direction`，它们原 radius_scale
均为 1；不再生成方向，不作截断、缩放、求逆、换基、回溯或试探。
每点全部报告四个 view×family 项、mesh 和总 J；不按已知坏点筛选。

原 `cac92e1c7db727f80934fe5a2bda2404bbc24b49` 的全部 16 个终点及其
接受规则保持不变。端点变化只从已封 JSON 引用，不重新 forward。
本诊断不运行 BCD、不推断 BCD 路径的一阶方向，也不把对 GN 的诊断
改成两种算法的同预算获益试验。

## 2. 精确同点、同 chart 的原件

准备输入清单 `GN_DIRECTION_PROTECTION_INPUTS.json`：297,432 B，SHA
`d17a35a109ba0846d2c2afddee20a3210061d426117533a2203d9d30ef20cc6d`。
完整八点各有四个原 checkpoint 的 manifest/intent/record/NPZ pins。
准备程序已核：原 curvature 与 GN initial 的 K20 manifest 相同；QR
指向同一 curvature manifest；QR 与 GN 保存的 T 逐字节相同；原 Qperp
及总梯度 descriptor 与 GN 方向输入相同。仍须在实际读数组时逐字节
验证这些清单，而不是把描述符本身当成读取结果。

每点只解码下列八个完整 FP64 数组：

| 别名 | 原 checkpoint / key | 原 shape | raw bytes |
| --- | --- | --- | ---: |
| Qa | curvature / `a_QR_return_0` | 994×26 | 206,752 |
| r | curvature / `r` | 3976 | 31,808 |
| Fh | QR / `F_T` | 3976×75 | 2,385,600 |
| Ch | QR / `QaT_Fh_reshaped` | 26×300 | 62,400 |
| Dh | QR / `Tt_D` | 75×104 | 62,400 |
| d | GN direction / `capped_direction` | 75 | 600 |
| q | GN initial / `frozen_units__target_scale` | 4 | 32 |
| u | GN initial / `frozen_units__output_scale` | 4 | 32 |

每点 2,749,624 B；全部 64 数组共 **21,996,992 B**。四个 checkpoint
分别位于原 curvature、QR、GN initial 与 GN direction；全部 32 个原
NPZ 需完整读并验证总 SHA，共 **48,806,968 B**。解压仅选择这 64 个
数组；不读取 original TRAIN features、truth、已揭晓 future 或其他
模型参数。NPZ header、dtype、C-order、shape、raw bytes/SHA 必须全验。

原完整证据已在 ROG 持久保存，本地为已核 metadata；本计划没有声称
新取回这些 NPZ。原完整档案引用、所有成本和 UNKNOWN 仍沿
`GN_BCD_COLLECTION.json`，SHA
`b8b834338e8a9aeed528c448a3cfd366c3ef7d39c04760f267221a246954dbd6`。

## 3. 固定残差 Jacobian 收缩

记 G=a⊗I₄、Q=Qa⊗I₄，û 为原 K20 的近似已消元 head。这里 q/u
专指上表原目标单位，不是 head 参数；以下用 β 表示 head。
原推导在精确 β*(B) 和满列秩 G 的条件下给出

\[
J_{r,h}=(I-QQ^T)F_h-QD_h^T,
\qquad D_h=T^TMR^{-1}.
\]

完整 M 含 data、mesh、ridge 的双线性残差项，不得删掉。
本计划使用保存的近似构件计算

\[
\hat v=F_h d-Q(C_h d+D_h^Td).
\]

`Ch` 以 C-order 从原 26×300 reshape 为 104×75，其原意义为
`Qa.T @ Fh.reshape(994,300)`；**不是** `(I−QQᵀ)Fh`。原 `CF_T`
也不是残差投影。本次选上述 direct horizontal contraction，选择在
读取任何新结果前固定，不在两个关联次序间挑更有利的符号。

无需显式生成 3976×104 的 Q。四个乘法按固定次序执行：

| 次序 | 运算 | 输出 shape | 标量乘法数 |
| --- | --- | --- | ---: |
| 1 | Fh @ d | 3976 | 298,200 |
| 2 | Ch.reshape(104,75) @ d | 104 | 7,800 |
| 3 | Dh.T @ d | 104 | 7,800 |
| 4 | Qa @ (结果2+结果3).reshape(26,4) | 994×4 | 103,376 |

最后 `v = 结果1 − 结果4.ravel(C-order)`。每点四次乘法、417,176 次
标量乘法；八点共 **32 次乘法、3,337,408 次标量乘法**。两次加减的
数组位置分别为 104、3976。没有新的 QR/SVD/eigh/Cholesky/三角解、
线性 solve、head 修正、模型 evaluate 或方向 Hessian。

原有限试探是 B₀+αTd 后的 QR 和 head 重拟合。精确同函数 QR 换基
不会改变约化风险，因此以上是其原固定 affine chart 的起点导数。
这不把近似 `lstsq`、QR 重构误差或 α=1 的有限变化替换成精确导数。

## 4. 风险单位与归约，不能用总目标包络抵消

将 r、v 按 994×4 C-order 看待。原增广残差的三段为：

- 前 512 行：`data_residual_q / sqrt(512)`，包含两个 dt 视图。
- 接着 256 行：`sqrt(10/256) * mesh_prediction_q`。
- 最后 226 行：`sqrt(1e−4) * 原物理 penalty`，按 population、channel、
  output 和两 slow 量的原次序排列。

每个视图有 256 个 time×context 行。L 对应输出 `[0,1]`，N 对应
`[2,3]`。设 `w_o=(q_o/u_o)^2`。原 evaluate 的每个 view×family 风险是

\[
R_{vf}=\frac1{256\cdot2}\sum_{n\in v,o\in f}
\big(\operatorname{dataResidual}_{no}\,q_o/u_o\big)^2
=\sum_{n\in v,o\in f}w_o\,r_{no}^2.
\]

右式没有额外的 1/512：原 r 已经除过 sqrt(512)，两因子恰好抵消。
所以四个导数固定为

\[
\widehat{R'_{vf}[d]}=2\sum_{n\in v,o\in f}w_o r_{no}\hat v_{no}.
\]

mesh 保留原完整 weighted mesh 单位：

\[
M=\sum_{n=512}^{767}\sum_o r_{no}^2,\qquad
\widehat{M'[d]}=2\sum_{n=512}^{767}\sum_o r_{no}\hat v_{no}.
\]

另外计算同点 `J_saved=r·r` 和 `J'_saved=2 r·v`。这是 **8 次新的
原残差二次归约和 8 次导数归约**，不是新的模型 forward，也不是
“完全没有目标计算”。将它与原 J、原 cached_gradient·d 并列。
对单族或 mesh 不能用 `2 Fh.T @ W r` 冒充导数；必须包含 head 重拟合
贡献 `−Q(Ch+Dhᵀ)`。总 J 的包络抵消也只在精确正常方程成立时成立。

用上述同一旧 r 重新归约四风险/mesh/J，是单位与 row-map 检查。
与清单中的原 initial 数值比较，冻结 identity 容差
`2e−12 + 2e−11 * max(abs(reconstructed), abs(original))`。
这是浮点一致性检查，不是风险不增容差或导数符号证书。检查失败时
保留实际数组/数值并标为 `IDENTITY_UNRESOLVED`，不修单位、不换数组。

## 5. 固定操作上限与监督账

除第3节四个乘法外，每点固定进行：4 次 q/u 除法、4 次平方；
形成 2048 个 weighted data residual；形成各 2048 个 data baseline
和 data slope 乘积；各 1024 个 mesh baseline/slope 乘积；两个 3976
长度的 dot。最后给六个导数乘 2。

| 项 | 每点 | 全八点 |
| --- | ---: | ---: |
| 核心矩阵乘法调用 | 4 | 32 |
| 核心矩阵标量乘法 | 417,176 | 3,337,408 |
| 其他数组乘法及两个 dot 的标量乘法，不含最后六个乘2 | 16,148 | 129,184 |
| 上两项加六个乘2 | 433,330 | 3,466,640 |
| 单位除法 | 4 | 32 |
| baseline/slope 归约输入位置，含两个 dot | 14,096 | 112,768 |
| 原数组有限性校验位置 | 343,703 | 2,749,624 |
| 新 head fits / 新方向 / 候选 / future | 0 | 0 |

矩阵、dot、elementwise、reduce、finite check 的时间/CPU、实际次数和
原始返回分别记录。另有不超过每点 200 次 metadata 标量检查/差值/比值；
它们不进入矩阵运算。不得调用数值 norm/SVD 等来偷偷新增诊断。

读取旧 r 并不等于不接触监督信息。每点前 2048 个 r 元素直接带原
TRAIN 标签的残差，共 16,384 个模型/视图重复残差位置；q/u 与其余
构件也来自过去已付的监督过程。它们不是新独立样本。分别计已解码
原残差位置、目标相关缓存位置、归约次数和实际 wall/CPU；不称
0-label computation。原两个目标 seed 共 2048 个独特原 scalar 位置，
配对两个 dt 后 4096 个 residual 方程，八个模型的重复访问不增加 N。
本计划 0 新 truth 数组解码，0 teacher/future 查询。

实际执行解码、SHA、header 校验、完整 checkpoint、压缩和回读均计费。
每点保留全部八输入及全部中间/输出数组，上限 raw 4 MiB；八点
32 MiB。源/metadata 与数组成本分别列明，不拿这份上限当实耗。

## 6. 解释规则在读数前固定

输出每点四风险/mesh 的原 baseline、原 finite endpoint、原变化、
本次 raw slope 及 slope/baseline（baseline>0 时），并逐项显示 raw
正/负/零。这个符号判断不设事后 epsilon，不声称机器零为数学零。

- 原 finite endpoint 上升且 raw slope 为正：记录“起点数值导数与
  有限变化同为上升”。可以提出一阶保护冲突假说，不能叫严格证明。
- 原 finite endpoint 上升且 raw slope 为负：记录“起点数值导数与
  有限变化符号不同”。这与有限步越界、非线性变化或缓存/消元误差
  相容，不能单独断定某个原因，也不保证原六个 α 含有保护成功点。
- raw 为零、数值非有限、单位检查失败，或符号对误差敏感：明确
  `UNRESOLVED`，不得补算新梯度、改变 α、修正 head 或挑另一个 chart。

所有八点都报告，不以 ordinary 的很小正值宣称统计显著退化。
同组四成员、相关轨迹与两个 dt 都不能当作大 N 独立样本。

保存的 β̂ 不是机器认证的精确 β*；r 的 assembly、历史 Fh/Ch/Dh
计算、有限精度消元和本次收缩都有误差。旧 QR 的 rho=0 条件估计与
stationarity 仅作为历史上下文引用，**不把旧 eps_H 当风险导数误差界**。
本阶段不生成新的 interval/FP64 误差证书，故不能严格区分“一阶冲突”
与“有限步越界”，不能宣称鞍点、方向可行性或任何未来收益。

## 7. 执行、失败与完整成本

只在实现/源 pins 审核后，于 ROG 原 Python3.14.4/NumPy2.3.5 的单 BLAS
环境执行一次新 create-only 目录。CPU 200%、内存上限 2 GiB，原数组
在本机读取。Colab 原 allocation UNKNOWN 和 Kaggle 原403的最新
同 key 观察请求遇 MCP timeout，结果仍 UNOBSERVED；本诊断不会重发
它们、创建 allocation/kernel、换账号或 release 不明归属资源。

先完整核源与 32 个旧 NPZ SHA，再逐点固定次序读算。每个原返回和
中间数组完成 create-only checkpoint/回读后进入下一点。单点错误只
保存该点错误/已付成本并继续剩余预定点；不修复原点、不再算该点。
总目录冲突或输入/source pin不一致属于 preflight refusal，0 数值
执行；异常 handler 只可写本次真正创建的目录，禁止向旧目录落失败件。
若 launch/terminal UNKNOWN，仅核原身份，不更换身份重复执行。

报告同时给出：本次 incremental 实际成本；依赖旧 curvature/QR/GN
方向缓存的 conditional 成本；原全 16 终点实验和命名上游学习账的
完整引用。按每点展示时，沿用原 collection 已冻结的 actual branch
和共享费用分摊，加本次对应点与共享费用；同时保留原 BCD 八支实际
已发生费用，不把它们从整轮成本抹去。cache 条件与首次获取不能混。
所有此前 UNKNOWN/MISSING、网络运输和未计时部分显式保留，不能称
为整项目完全成本或依据 fits 数宣称同计算预算。

最后只封科学诊断，`authority=UNANCHORED`、`adoption=HOLD`、
`retention=NOT_ASSESSED`。没有 D 结构发育、自动后代算子 E 或 RSI
结论。任何新优化或 future 需要后续独立预冻结，不从本计划自动取得。

## 8. 本轮已发生的准备

`pin_gn_protection_inputs.py` 只用标准库，159行。100 个原 JSON 共
2,362,282 B 已按原 archive/manifest 检查；wall 0.068654991s、CPU
0.051319343s（到 receipt 前），NPZ 打开 0，array decode 0，数值
矩阵操作 0。原 receipt 为 `GN_DIRECTION_PROTECTION_PREPARATION.json`。
协议和脚本静态检查不是数值诊断结果；尚无本计划的导数数值输出。
