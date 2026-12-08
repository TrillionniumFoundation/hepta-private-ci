# K20 同起点的单方向 GN 与三周期块坐标：执行前冻结设计

状态：数学与执行设计，**没有执行新的优化、拟合或 future**。
本文件固定候选算法、有限失败规则和会计口径；源码、输入 pins 和操作
预算还须另封后审查，不能把本文件作为已完成实验的证据。
起点仍是原 K20 的全部八个终点；原 K3/K20、曲率和 QR 窄界原件不重算。

## 1. 此阶段回答的问题

检验在同一共享 rank3 约束和同一 TRAIN 目标下，一次固定的约化
Gauss–Newton 方向及有限缩步，是否比三个既有 B→QR→A 周期有更好的
实际下降–成本关系。两方法都可能失败。此处不要求为了耗尽预算而做
无意义计算，也不把相同 fit 数量称为相同计算量。

全部配置为 `{930823,930827} × {860201,860203} ×
{hcsn,ordinary_linear}`，固定逐 seed/model 的 H、ordinary 成对次序。
每对内部先计算 GN 再计算 BCD；两个方法的原参数副本独立，不能把一方
的改善作为另一方的起点。一次运行的墙钟比较不提供重复运行的统计显著性。

保留 B 为 28×3、A 为 8×3×4、C 为 2×4，总 188 个存储系数。
GL(3) 换基冗余存在，188 不等于严格有效自由度。原固定基底读出为
104 个存储系数，完整读出为 904。此阶段没有 split/merge、容量增长、
自动生成改进算子或任何 D/E/RSI 证据。

## 2. 完全相同的目标、尺度和起点

原通道尺度 c、特征尺度 d、目标尺度 q、输出尺度 u 均由既有 TRAIN
阶段冻结。当前阶段不重估尺度、不再中心化/白化，也不挑子集或 family。
令 z 为原 fast/c、s 为原 slow，L_p=diag(d_p/c)、L_s=diag(d_s)，
Y 为原 target/q，物理对应两 dt 的差记为 Δ。原目标为

\[
 J(B,A,C)=\frac1{512}\left\|\sum_{p=1}^8 Z_pBA_p+SC-Y\right\|_F^2
 +\frac{10}{256}\left\|\sum_{p=1}^8\Delta Z_pBA_p+\Delta SC\right\|_F^2
 +10^{-4}\!\left(\sum_p\|L_pBA_p\|_F^2+\|L_sC\|_F^2\right).
\]

代码锚点为原 `block_math.geometry/evaluate/block_design`。岭系数 λ 为
`1e-4`，增广设计中的行幅度为 `sqrt(λ)=0.01`，不将 λ 再平方。
512 训练行含同轨迹的两个 dt 与自相关时间点，不是 512 个独立样本。

直接恢复原 K20 最终 B/A/C、最后 A 的完整 solve 返回及原快照。
不额外先拟合一次 A/C，不把 K20 之后的族风险当起点选择器。
每配置只做一次共用的完整目标重算，保存预测、数据残差、mesh 残差和
正则参数，并与原最终原件核验。浮点同点误差超过原相应核验容差即
停止该配置的两方法，保留成本，不用较松容差启动新优化。

目标与风险分开：接受门只使用完整 J。仍完整报告 data/mesh/ridge、
两 dt 下的两个 family 风险及原 full/old-CV/K3/K20 参照，不以任何
某 family 的更好值决定接受、缩步、停止或推荐。

## 3. 近似梯度、精确下降定理与实际接受门

定义精确约化目标 `f(B)=min_(A,C) J(B,A,C)`。在唯一线性消元且满秩
的精确算术情形，水平梯度为 g，完整约化残差 Jacobian 的
`H_GN=2 J_rᵀ J_r` 半正定。冻结 μ=λ=1e-4，若
`P=H_GN+μI` 且 g≠0，则

\[
 d=-P^{-1}g,\qquad g^Td=-g^TP^{-1}g<0.
\]

本实验实际复用曲率阶段保存的 `horizontal_gradient`、
`Hh_reducedGN_unsymmetrized` 和原 `Qperp`，按原定义对矩阵对称化。
它们来自原近似消元和 FP64 运算，
因此 `g_hatᵀd<0` 只说明缓存二次模型中的方向下降。即使已有条件估计
`||g-g_hat||≤eps_g`，也只能写

\[
 g^Td\le\hat g^Td+\varepsilon_g\|d\|.
\]

由已封 QR 窄界分量可计算的 rho=0 梯度污染量只是诊断：
`eps_g=2(Fh_norm*eps_r+r_norm*eps_Fh+eps_Fh*eps_r)`。
它不含完整残差组装和机器区间认证；不据此宣称真实导数符号已证明。
本阶段不重解起点 u*、不重新构造曲率或换缓存矩阵。

每个 trial 都真实拟合 A/C，再用原 `evaluate` 在实际返回参数处计算
完整 J。以下两条件须同时满足，且不添加可允许目标上升的容差：

\[
 J_{trial}<J_0,\qquad
 J_{trial}\le J_0+10^{-4}\alpha\,\hat g^Td.
\]

`J0` 和 `Jtrial` 是两个实际参数状态处的完整 FP64 目标值；后者不冒充
精确消元的 f(B_trial)，前者也不冒充精确的 f(B0)。这两个实际检查
避免凭近似梯度采用一个已观察到目标上升的候选。它们仍是浮点检查，
不是严格机器证明或泛化保证。不得在结果出来后去掉任一条件。

## 4. 唯一方向求解与明确数值失败规则

对原 75×75 `Hh_reducedGN` 先验证有限性与相对反对称量不超过
`2e-12*(1+||H||F)`，再设 `P=(H+Hᵀ)/2+1e-4 I`。
每配置仅调用一次 `numpy.linalg.cholesky(P)`，保存原 L。
显式前代入 `L y=-g_hat`，显式后代入 `Lᵀd=y`；各 75 个标量循环，
每行只有该行已有分量的点积。不得用 `numpy.linalg.solve` 隐藏额外 LU。

固定检查有限性、L 对角严格为正，并检查

\[
 \frac{\|P-LL^T\|_F}{\max(1,\|P\|_F)}\le2\times10^{-12},\qquad
 \frac{\|Pd+\hat g\|_2}{\|P\|_F\|d\|_2+\|\hat g\|_2}
 \le2\times10^{-12}.
\]

零分母只在分子也为零时记零。Cholesky 失败、非有限、残差失败、
零方向或实算 `g_hatᵀd>=0` 均保留起点并终止该成员的 GN 分支。
不更换 μ、求解器、精度或矩阵。Cholesky 成功与这些实测检查不形成
完整 FP64 的严格 SPD 证书。

求解后固定 `d ← d*min(1,1/||d||2)`；保存原 d、缩放因子及缩放后的
方向，接受门使用缩放后的点积。该几何半径上限为 1，不改变数据、
参数单位、目标或正则强度。新的方向不再求解或自适应更新。

NumPy 2.3 官方文档说明 Cholesky 不检查输入的对称性；因此上面的
显式检查与对称化不可省略。官方文档同时说明一般 `solve` 使用
`_gesv`，故本设计明确把两个三角代入写出而不暗藏其分解成本。[N1][N2]

## 5. 固定 chart、QR 和同一物理惩罚

使用原 `T=Qperp⊗I3`，按原 C-order 将 `Td` 变为 28×3 的 D。
固定六个 α：`[1, 1/2, 1/4, 1/8, 1/16, 1/32]`。
每个 trial 都从同一个 `B0+αD,A0,C0` 开始，失败的 trial 不污染下一个。
只接受第一次通过的 trial；此后不再做剩余 fit。

每次调用原 `qr_transport`，包括 28×3 的 rank-SVD、原数值 rank 门、
reduced QR、原符号约定、重构/乘积/正交性门。若
`Btilde=Q R`，同步换 `A'_p=R A_p`、C 不动，则精确算术中

\[
 Btilde A_p=Q A'_p,
 \quad L_p Btilde A_p=L_p Q A'_p.
\]

所以预测、mesh 预测和正则项同时不变；QR 没有偷偷把函数尺度归一化。
R 可逆时，`f(Q)=f(Btilde)`，因为 A 的可行集合一一对应。之后在 Q 上
真实求 A/C，仍用原 Lp/Ls 和同一目标，而不是在换基后对 A 使用一个
新的各向同性惩罚。

理想 B0 正交且 D 水平时，`(B0+αD)ᵀ(B0+αD)=I+α²DᵀD`，故满列秩。
若 `||D||2≤1`，最大 principal angle 不超过 `atan(|α|)`。实际 Qperp/T
只有浮点正交性，仍执行原 rank 与重构门，不拿这个精确恒等式跳过检查。
一次接受后不在新点更新 chart，因为本设计只有一个方向。

对每个完整 trial：先检查 QR；在 transport 后的 A0/C0 处重算 warm J，
供原 A-block 增广恒等式检查；再真实 A/C solve；最后重算完整候选 J。
任一数值/来源/秩失败终止 GN 分支，保留起点及所有已付工作。
正常有限的 Armijo 拒绝才允许继续下一个预定 α。六个全拒绝则保留起点。

精确平滑模型和精确梯度下，足够小 α 的 Armijo 下降存在，但这不保证
六个冻结值包含可接受步。此阶段刻意保留有限预算下全部失败的可能。

## 6. 固定 BCD 对照

每配置从同一个原 K20 副本独立执行三个 B→QR→A 周期。
直接复用既有 `solve`/`qr_transport` 和 K20 接纳规则：B-fit 的完整
pre-QR 目标及 post-QR 目标都不超过当前 J；A-fit 的完整目标不超过
当前 J；原 rank/identity/finite 门全部保留。没有额外起始 A-fit。

每次先保存真实返回的参数、残差、谱、rank、检查和成本，再改变当前
已接纳状态。失败提案不重启；仅保留此前明确接纳的状态。UNKNOWN
不得重放同身份。旧方差、已揭晓 future 或单族风险都不能用来择点。

## 7. 新计算上限与标签访问账

以下为全部八配置的最大上限；提前合法停止时报告实际发生数。

| 新操作 | GN 分支 | BCD 分支 | 全部上限 |
| --- | ---: | ---: | ---: |
| 75×75 Cholesky | 8 | 0 | 8 |
| 75 维显式三角代入 | 16 | 0 | 16 |
| 原 Qperp 与 I3 的 Kronecker 积 | 8 | 0 | 8 |
| A/C fit，994×26 / 4 RHS | 48 | 24 | 72 |
| B/C fit，3976×92 / 1 RHS | 0 | 24 | 24 |
| 28×3 rank-SVD | 48 | 24 | 72 |
| 28×3 reduced QR | 48 | 24 | 72 |
| 完整目标 evaluate | 96 | 72 | 168，另共用起点 8 |
| 新最终完整解析梯度 | 至多 8 | 至多 8 | 至多 16 |

总新预测拟合最多 96 次。上述分解数不包括 `lstsq` 内部使用的工作，
不能把内部算法成本当零；单独记录实际调用的 shape、rank、谱与时间。
既有 328 次 block solves、原基底/读出/CV 搜索和所有失败仍在累计账内。

单个方向的显式额外矩阵乘法：`LLᵀ` 为 75³=421875 个乘法位置，
`Pd` 为 75²=5625，未缩放与缩放后点积各为 75，`Td` 为 84×75=6300。
原 T 未作为数组保存，新 `Qperp⊗I3` 另记 28×25×9=6300 个乘法位置。
前后代入分别
2775 个点积乘法位置，合计 5550；另有 150 次除法与 150 次行减法。
对称化、加 μ、范数、缩放、copy/encoding/验证都计入操作/实测时间；
这些外部算术计数不伪装为 LAPACK 内部精确 FLOPs。

每次真实 fit 的 RHS 有 2048 个标签方程位置，前置 design identity
残差另访问 2048，后置 solver residual 另访问 2048。每次完整 evaluate
有 2048 个目标残差位置。因此最大分别为

- RHS：196608；前置 residual：196608；后置 residual：196608；
- 完整目标 residual：176×2048=360448；合计 950272 个上述代数位置。

这些计数尚不包含最终解析梯度对保存残差的重用，后者按原
`diagnose_final_gradient.gradients` 的完整 residual/parameter contraction
计数另列。逐项原目标账见 `GN_TRAIN_LABEL_ACCOUNTING.json`，只读原
K20 `array_reads` 元数据得到，0 新 target 解码。两个 seed 的目标 SHA
不同，各自原 shape 是 `(64,4,4)`；并非两个 seed 共享一个目标。

| 原目标 key | FP64 原位置 | 原 bytes | 同 seed 广播成两 dt 后 residual 位置 |
| --- | ---: | ---: | ---: |
| `930823__target_10` | 1024 | 8192 | 2048 |
| `930827__target_10` | 1024 | 8192 | 2048 |
| 两 seed 合计 | 2048 | 16384 | 4096 |

`geometry` 将每 seed 目标从 `(64,4,4)` 广播到 `(2,64,4,4)` 再变为
512×4。唯一位置按原 `(seed,index0,index1,output)` 坐标定义，不是
不同浮点值的集合大小或独立样本量。跨 model、dt、trial 的重复访问
不是新独立样本，也不是“零监督计算”。
每次失败 fit、rank 失败之前的工作和接纳后最终诊断都按实际记录。

原 TRAIN geometry 的新解码、哈希、shape/dtype 校验和所有原 residual
访问也计费。此阶段 0 新 teacher、0 新 reservoir/kernel/encoder 推理、
0 新 future/cohort、0 额外网格；已有 target 与完整状态是固定输入。

## 8. 成本分摊与改善–实耗 Pareto

同时输出三种互不冒充的账：实际物理执行总账、缓存已存在的增量比较、
以及以既有 K20 为起点的 conditional-inclusive 比较。所有实际 job
只记一次物理成本；下面的比较分摊不得再次相加回项目总账。

1. 增量比较：每个方法/配置使用自己的实际新增方向/拟合/诊断/持久化
   成本；新增共用准备与同点核验总成本固定 1/16 分配给两个方法×八端点。
   同时给出每配置原共用准备实耗，不拿平均分摊隐藏 H/O 的数据差异。
   新读取 GN 专属缓存的成本也只分给 GN（固定 1/8，另列实际逐点读取），
   不把这项读取假装成两方法的共用准备。
2. Conditional-inclusive：在增量之上，把**整个既有曲率缓存构造阶段**
   的可观察成本固定 1/8 分给八个 GN 端点，H/O 规则相同。BCD 不使用
   GN 缓存，不能要求它承担专属缓存以掩盖 GN 的前置成本。旧逐点原账
   与均分账并列，不能只挑便宜片段计入。
3. 已完成的 QR 窄界阶段是共同方法研究成本，固定 1/16 分给十六个
   方法/端点；其所有已观察分解前分析/归档成本也明确列出。各 named
   upstream 阶段保留单独原件和未知项，不把分摊后数字称全项目成本。

Pareto 至少比较 J 下降、目标/标签运算、fit 的实际矩阵尺寸和次数、
原语分解次数、driver/branch CPU/墙钟、读写与持久化字节。某项便宜、
某项更贵则明确为不可简单排序。不把六个小 A-fit 与六个含大 B-fit
称为相同 compute；不靠只报告成功 trial 的耗时获得优势。

历史未知与缺失继续保留：原 TRAIN launch 的执行/业务效果/成本
UNKNOWN，K3 未落盘逐步 timings 为 MISSING，旧 clock 5 observed+
1 UNKNOWN，云 allocation UNKNOWN/403 不重投。已观察的 named 分支
成本不等于完整工程、人类研究或全系统成本。全部结论条件于既有
K20/可读缓存和已观察成本，不得宣布预算完全相同或系统级净收益。

## 9. 持久化、部分失败与最终报告

原输入每文件及每数组 SHA/shape/dtype 在源码提交前冻结。新目录
create-only；source/protocol/环境/八配置顺序写入 INTENT 后才开始。
每个方向和每个 trial/BCD block 必须先编码并落盘完整 raw arrays、
JSON 返回及累计成本，再进入下一个动作；不是最后才把 NumPy scalar
转 JSON，避免重复原 K3 已计算后序列化失败的问题。

保存方向 P/L、两次代入结果、未缩放与缩放 d、T/D、验证残差；每个
trial 保存全部 QR/SVD、原 A solve 返回与前后目标原数组；BCD 复用原
逐步 journal。拒绝与 exception 的 partial capture 同样保留，绝不重拟
完成但结果不合意的步骤。终态不明只读核对，不提交重复身份。

最终解析梯度仅在实际状态改变时新算，复用原函数并保留 data/mesh/ridge
分项、完整 A/C/B 梯度、水平投影及 gauge 检查；未改变则引用原最终
梯度与明确 cache 标志，不假装做了新诊断。任何失败后的已接纳结果
与失败原因分别返回，不让最后分析错误抹掉已完成的数值工作。

报告列出全部八配置两方法：起点/终点 J 三项、每一次试探或 cycle、
累计成本、最终残差与数值 rank、原 full/old-CV 逐族风险。不因 GN
失败而只展示 BCD 或某 seed；不因改善而自动开放新 future。共享 rank3
缺少任务最优依据仍是可能解释，本阶段只能判断这一约束内的求解器。

## 10. 原 QR 归档计时的精确边界

原 QR archive 返回的 `seconds=0.4989396239980124` 在写 COMPLETE 和
构建 METADATA 包之前读取；它是归档脚本的已观察前段，**不是整个
归档 job 墙钟**。原数值 outer `1.1449287019786425s` 也是其记录代码
所包围的区间，不含所有源码准备、工具/网络或对话耗时。原 receipts
与原脚本保持不变，本附录补足解释，任何 inclusive 表必须保留这个
未完整计时边界。全包 SHA/成员回读通过不填补未观测时间。

## 参考与可审查代码

- [N1] NumPy 2.3 `numpy.linalg.cholesky` 官方文档：
  <https://numpy.org/doc/2.3/reference/generated/numpy.linalg.cholesky.html>。
- [N2] NumPy 2.3 `numpy.linalg.solve` 官方文档：
  <https://numpy.org/doc/2.3/reference/generated/numpy.linalg.solve.html>。
- 同目录 `block_math.py`、`continue_k20.py`、`k20_diagnostics.py`、
  `diagnose_final_gradient.py`：原目标、块解、QR 与最终解析梯度。
- `VARIABLE_PROJECTION_PROOF.zh-CN.md`、`QR_SENSITIVITY_AND_DESCENT.zh-CN.md`：
  精确约化 Hessian、近似线性消元与条件窄界；不以本设计回写旧结论。
- `K20_COLLECTION.json`、`CURVATURE_COLLECTION.json`、`QR_BOUND_COLLECTION.json`、
  `UPSTREAM_COST_LEDGER.json` 及各 complete INDEX/原 receipts：原输入和成本链。
