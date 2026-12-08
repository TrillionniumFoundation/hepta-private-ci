# 六项共同保护方向：固定源码阶段协议 v1

状态：**实现中，未执行**。唯一执行必须另由 root 审完完整源码、pins
与最终操作计数后授权。本协议不授权新拟合、有限步或 future。
推导见 `COMMON_PROTECTION_DIRECTION_PROOF.zh-CN.md`；原全部40格
及历史成本保留，不以本阶段替代其阴性结论。

## 1. 全八点、固定原状态和完整输入

顺序固定 seed930823/930827→model860201/860203→H/ordinary。
每点仍是原 K20 终点，不用上轮选中的三个 H heads 作新起点。
基础 reader `gn_protection_inputs.py` 完全不改：32个完整原NPZ，
48,806,968B，全SHA/完整ZIP roster/原MANIFEST→INTENT→RECORD链
仍先核，再从同一已核buffer解码。原8数组每点加同一个direction
NPZ内原 `raw_cholesky_L`、`fixed_horizontal_T`、
`original_horizontal_gradient`，共88数组、22,764,992 raw B。
新补充plan 29,853B，SHA
`d1f0603e0cc6463fbac5fdc305ccdd26c023790e2fe1634930688f67d12b6a5b`。
metadata-only准备只读11份原JSON；0 NPZ/array/fit/direction。

所有source/input身份失败保留实际读/hash成本；不得换文件、补算或
改点。一次prepare尝试即消耗reader，失败也不能同实例再prepare。
每点一次decode，失败也消耗该点；返回的原数组先保留再有限检查。
无新增target加载，但原residual/curvature/head cache均源自监督数据，
原读取、各重用、导数和目标相关求解全部收费，不能叫0监督计算。

## 2. 原度量和范数固定

L必须原75×75 FP64有限数组，上三角（不含对角）逐元素为0，对角
有限且严格正；不修三角、不裁剪或重分解。Pᴸ定义为该原L的LLᵀ，
它只是提案度量，与原保存P的误差原件继续保留，不修改J或λ。
T为原84×75坐标映射，逐bit保存，不新求Qperp或旋转坐标。

半径 **Δ=1，按原75维水平chart的欧氏二范数**。
先求d_raw=−L⁻ᵀw，再s=min(1,1/‖d_raw‖₂)，d=s d_raw。
不改用P范数，不因结果改变半径。所有方向都是研究提案，不是状态更新。

## 3. 六个近似梯度及旧方向交叉核对

固定顺序 `[J,L0,N0,L1,N1,mesh]`。Z、E与六梯度由证明的四个
矩阵乘法生成，完整保留Dh项，不用总目标包络式替代分族导数。
先保留raw g，再按各自固定正baseline生成a；baseline非正/非有限
直接HOLD，不添加ε。原q/u仅按既定四输出换单位，绝不再除512。

六个g与原方向直接点积，和已封原方向的六个raw斜率逐项比较。
固定容差 `2e−12 + 2e−11*max(abs(两值))`；失败标识
`IDENTITY_UNRESOLVED`，该点不生成新方向。另保留新完整g_J与原
包络缓存gradient的向量差，不把二者的理论相等强加到近似原件上。
这些都是机器同一性诊断，不是梯度误差证书。

## 4. 白化和全部63个非空支持

用六个显式forward三角向量解得到V=L⁻¹Aᵀ，保留每行已完成数、
部分解、原L和残差。Gram K=VᵀV先保留raw，检查相对反对称残差
≤τ=2e−12，再对称化K_s=(K+Kᵀ)/2。
固定κ=max diag(K_s)，κ>0时Kbar=K_s/κ，κ=0时κ取1；
非有限或负κ拒绝。此整体正比例缩放只平衡KKT尺度，精确λ解不变。
它不改原目标/保护阈值；两份Gram、κ和误差全部保留。

按整数bitmask1…63依次枚举所有非空支持子单纯形。并不是声称
每个支持都是几何暴露face。每个支持在运算之前先写create-only
INTENT，构造(支持大小+1)方阵的固定KKT、调用一次
`np.linalg.lstsq(rcond=None)`，完整保存输入、solution、返回residual、
rank和所有singular values。所有63项都会记录，不能找到好点就停。

机器诊断规则事先固定：

- 需要返回full numerical rank=m+1；默认rcond阈值按eps×(m+1)×smax
  报告。秩亏记录为不合格支持，但不是数学不可行或精确秩亏证书。
- KKT backward residual采用 `||KKT*z-rhs||₂/(||KKT||F||z||₂+||rhs||₂)`，
  上界τ。零分母仅在零残差时取0，其余拒绝。
- 原λ每项必须≥0，正容差0，不裁剪负权重。sumλ需有限正，并与1
  的绝对差≤τ*(1+sum|λ|)。之后只作一次显式除sumλ，保留除前后值。
- 每个合格支持都计算完整75维w=Vλ和score=dot(w,w)并留原返回。
  按最低score选择；完全相等时最小bitmask。不按任一族或future选面。
- 数值异常、非有限或持久化失败保留所有部分返回，当前点HOLD。
  rank/负λ等正常不合格支持可继续固定序列，不换solver/重新起点。

全部63项的原返回必须先持久并回读，之后才允许选最终支持。最后
以Kbar直接检查所有六个global KKT margin，阈值
`−τ*(1+||Kbar||F+||Kbar*λ||₂+abs(λᵀKbarλ))`。
该机器残差门不是区间证书。若score=0、无合格支持或检查不明，
明确abstain，不能称不存在weak保护且J下降的方向。

## 5. 最后直接斜率与原坐标映射

仅选定支持后做一个显式backward三角向量解得到d_raw；同一τ对
forward和backward的实算三角残差作机器backward检查。之后按第2节
欧氏半径缩放，并对六个原单位gᵢ与六个相对单位aᵢ分别作直接点积。
要求每项满足预设机器角度margin
`dot < −τ*||gradient||₂*||d||₂`，两单位都检查；zero norm或非有限
拒绝。这是保守的提案机器门，不是实际梯度误差认证，也不允许绕过
未来的真实有限步全保护门。所有12个dot/norm及margin都保留。

合格才计算原T@d，reshape28×3作为唯一新方向提案。最多8个方向，
0参数拟合/0finite trial。没有合格方向时不改成弱QP/备用方向；
只有 `APPROXIMATE_COMMON_DESCENT_PROPOSAL` 或明确HOLD原因。
原完整KKT搜索成本不因最终HOLD删除。

## 6. 操作上限和持久化边界

核心梯度32矩阵乘法、20,024,448指定乘法；白化48个forward向量解、
最多8个backward向量解，共最多4,200三角行、155,400三角点积乘法。
8个Gram的21,600乘法另列。最多504个KKT `lstsq`，最大7×7；
这些是新目标相关小线性求解，不是predictive fits，内部LAPACK成本
进入每次真实wall/CPU。全部支持KKT矩阵累计8×1,119=8,952元素；
后续权重/组合/global/斜率/范数/映射/finite/复制和源读取的细分上限
必须由完整源码的计数表在执行前封存，不用这些核心数冒充总FLOPs。

每点gradient、whitening、每个支持、最终方向均独立checkpoint；
每次pre/post异常写入当前原事件，父checkpoint hash形成链。
最后summary失败也保留先前每个支持完整返回与当时累计成本；
不以只剩最后赢家的summary替代搜索原件。每点总原数组上限12MiB，
全run128MiB，持久化失败停止，不能为预算删掉拒绝/partial。

原32NPZ哈希/88数组解码、metadata、原标签相关缓存、所有gradient/
whitening/KKT尝试/失败和copy/compress/fsync/readback都记实耗。
新run内time与全历史条件inclusive分别列；原832 predictive fits、
上游基底/QR/曲率/40格和UNKNOWN/MISSING仍计入完整引用。
同8点同算法不等于同实际compute，ordinary和H都不能被删组。

本阶段不准新增future/teacher/encoder/kernel/science cohort、
不重拟原u*、不修旧阵、不增加支持搜索或finite α。出现UNKNOWN
只同身份对账，不换名重投。运行尚未授权，下一步是完整源码审阅。

## 7. 完整实现的预冻计数补充

`COMMON_PROTECTION_OPERATION_BUDGET.json` 和
`common_protection_limits.py` 固定全部八点的具名上限。代码在每项
受计费运算前检查剩余cap，拒绝不转移到其他点或支持。

| 具名类别 | 全部八点上限 |
| --- | ---: |
| 所有显式矩阵乘法/指定乘法 | 1,104 / 20,658,288 |
| 显式vector dot/指定乘法（包括三角行） | 4,712 / 193,248 |
| Euclidean/Frobenius norm/输入位置 | 2,232 / 127,584 |
| KKT lstsq/方阵元素累计 | 504 / 8,952 |
| 三角向量解/实际行数 | 56 / 4,200 |
| 数学输出finite检查位置 | 171,464 |
| input约束检查位置 | 47,344 |
| source NPZ数/完整读取B | 32 / 48,806,968 |
| source metadata数/完整读取B | 101 / 1,320,678 |
| 选中数组/raw B | 88 / 22,764,992 |
| stage checkpoints | 528 |

分母溢出拒绝已固定：每次machine backward test先保存实际分子与
分母两个标量，再单独finite检查；不能让有限norm的乘积溢出使比值
伪0。相比最初数学稿增加1,040个finite位置，无新拟合或算法阈值。
每point有gradient、whitening、63support、final direction共66个
checkpoint；每个stage另有create-only POST原件及readback，下一
INTENT同时绑定上一个manifest和POST的SHA。机器rank/负λ等正常
拒绝支持仍完整运行固定序列；异常整点HOLD，余下点不换身份重试。
若最后summary编码/写盘失败，之前的每个支持的原RETURN、pre/post
错误、checkpoint和累计成本已独立保存；外层还先向stdout打印原
failure/cost，再尝试保存未封数组，保存再次失败也原样报告。
极端进程瞬断后的未落盘尾部仍可能UNKNOWN/MISSING，不能由此源码
宣称不存在该窗口或把未知成本记零。
