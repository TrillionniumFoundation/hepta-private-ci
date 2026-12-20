# TV560 独立有理接收合同

## 1. 原件与状态

此包只接收已经实际返回的单次 producer，不重新执行 producer、不调用 LP、模型、R、逆函数或新方差菜单。固定原终态为 ebc20f → session 38368 → c89c73，exit 0；其原始请求和 stdout 保存在输入 ROOT_EXECUTION_OBSERVATIONS.json。producer 的八件原产物共 1,040,533 B。该正常终态不是本接收器的预填成功结果。

接收器有 26 个固定输入角色：producer 原13输入、producer 源码/INPUT/PROCESS、ROOT 真实 execution/preflight，以及八件 actual_one 原产物。源码只读取 producer 与 adapter 字节以绑定身份；不 import、exec、compile 或 AST 解析它们。旧 variance LP、旧 root floor 和新 strict lower 依赖各自已独立接受的 ROOT_NORMAL；本包不重做这些历史科学工作。

新源码 893 行、58,215 B，SHA256 9ab96182e3a39d36a4d29ee9f653ed4b847acc4810fe6003fe2905068144ccf6，Git blob bd6a34013dc182d220ada82fa3083b8c9c159767。源码已静态全文回读并与正常 Git fetch 全文相等；尚未执行。旧 producer 与所有旧结果不修改。

## 2. 从原始数据独立重建

原 ZIP 的16件内容逐字核验，不运行其中的模型源码。固定8 contexts、72物理节点、584物理叶、56公开组、原 Q32 payoff、四模态质量与原32个 κ 均检查。actor feature 的16 state words、预算和4 masks 与原 controller 原字节交叉核对。

原 coupled matrix 的232 E / 2112 F 与原 mapping 对应关系逐项保留。接收器读取旧已接受的424变量、232 E、3624 F 系统；全部原行不变，包括952条 inner variance tangent、136条根 tangent 和424条 unit upper。旧 inner variance 数值只按已接受的原件继承，不重算1920菜单。

从原 root 的128个 F32 words 以整数拆位解成 dyadic 实数，重算28对、448项 L1 差；核对原280个 singleton 方向。对每对 root 的10个二元素动作子集及两个符号重建560条新行，并核对全部4184 F、232 E、560 witness 和原行顺序。没有新变量，没有删原 κ，没有添加 δ、γ、P15 或训练 guard 到上界类。

每个 context 直接展开全部73叶，重建4质量行。9条 flow 的和必须等于全部 terminal leaf mass H，且 RHS 为1。每条质量行按 f'=(f−κH)/s 重建，其中 s 为该模态原支持跨度；text 跨度零时 s=1。32条变换与完整原尺度 RHS 一起核对。

## 3. 数值材料只提供有理对偶候选

NUMERICAL 的232 equality marginal、4184 inequality marginal 全部由 hex 字符串直接转 dyadic Fraction；不用 float.fromhex。辅助424 primal words、232/4184 residual words 和1个 fun word只检查有限表示，不当作精确 primal 可行或最优证明。

接收器以整数 ties-to-even 算法重建每个送入数值 LP 的 binary64 系数和 RHS，核对整矩阵摘要。该整数例程从已接受的旧独立 tangent checker 复用；完整物理 catalogue 检查也来自旧独立 checker。新增矩阵扩展、原尺度对偶核验、零 support 删除和 gap 链独立编写，既不调用 producer，也不依赖 producer 的布尔通过字段。

固定 primal 形式是 max cᵀx，E x=e，F x≥f，x≥0。设 y 为自由 equality 乘子、z≥0，必须逐列满足 d=Eᵀy−Fᵀz−c≥0，才有 U=eᵀy−fᵀz 为上界。

数值 equality marginal 取负；inequality marginal 取负后向非负半轴投影。质量行从 f' 回到 f 时 z_i=z'_i/s，相关9个 flow 乘子各加 κz_i。接收器独立计算两套完整424列和两套目标，必须完全相等。

对每一列令 ε_j=max(−d_j,0)，只加到既存 F[3200+j] 的 −x_j≥−1 行乘子。完整修复必须满足：

- 424个新列余量分别等于原余量加 ε_j，且非负；
- 全4184个 z 非负；
- 新 bound 与修复前 bound 的差严格等于 Σε_j；
- producer 保存的 y、z、before、epsilon、after 和 bound 与独立有理结果逐项相等。

## 4. 必须独立核验零 support，不能把微小变化归因 TV

本次 actual 的固定待验命题是所有新增行 F[3624:4184] 的修复后 z 精确为零。接收器不是读取一个 zero_support 布尔值：它由 NUMERICAL 的 hex 起算、完成原尺度还原和修复后，逐条核验560个 z。全部 signed、clipped、repaired 值保存为原件。

随后截去新增560行与零乘子，使用旧3624 F、全部232个 y、全部3624个 z 重新计算完整424列及目标。每个旧 LP 列必须与扩展 LP 修复列相等并非负；目标必须完全相同。输出保留全部旧 y/z/列和 bound，供下一独立读者直接验算。

若该检查正常完成，新 raw bound 同时覆盖整个旧 P 上的 sup Vν。本次较小 upper 因而是一份也适用于旧 LP 的更强对偶值，不能称为 TV560 的已证效果。本接收器不证明560行在整个旧 P 中冗余，不证明旧/新 LP 最优值相同，也不证明任一 LP 的全局数值最优。

## 5. 根扣除和全部9角色 gap

从旧 ROOT_FLOORS 和旧 ROOT_NORMAL 读出全部8个已证 ρ_c，逐个相等核验，重算 Droot=(2/75)Σρ_c。此为旧整个 P 的统一差值，因此既适用于 P_TV，也适用于经零 support 验证的旧 P。只对覆盖 Vν 的 raw bound 扣一次 Droot；不再扣 Dinner，不再加 tangent grid error。

三 profile 全保留。mean/MV 沿用各自旧 upper；implicit 取 min(旧 upper，新 raw bound−Droot)。三个 accepted strict roles A/B/C 仍来自已正常接收的同一115 F32参数→exact-real law证明。全部3×3角色同时报告 [0,U−lo]，并区分候选值差区间 [U−hi,U−lo]。后一项不是全局 gap 的正下界。

全部 C−A 区间从 A、C 已接受端点独立相减，不重新计算非线性函数。旧32质量门、24 lower guards、全部旧9角色/reference 比较与当前最强 lower 不改变。LP 与全共享神经策略的 global optimum、实际 Torch/Hamilton16 部署均不据此闭合。

## 6. 固定执行、完整产物和失败语义

ROOT 是唯一 launcher。固定 CPython 3.12.16，stdlib only，-I -B -u，无 __future__。工作25 CPU秒 / 40 wall秒；封装28 CPU秒 / 43 wall秒；CPU hard30/31、512 MiB AS、1 MiB单文件、4 MiB总输出、单核、nice≥15、45秒 alarm。不可增加精度、候选、LP 次数或重跑 producer。详细计数见 WORK_BUDGET。

正常状态必须为 COMPLETE_INDEPENDENT_ROOT_TV_DUAL_AND_ZERO_SUPPORT_RECEPTION，exit0，八件完整输出且 manifest 每字节相等，所有输入/源码 postimage 相等，再由 ROOT 保存独立正常接收记录。任何 UNKNOWN、异常、限额、缺输出或封装失败只保留真实前缀；不采用新界，也不改旧科学状态。

八件输出为 ADMISSION.json、MATRIX_CHECK.json、DUAL_CHECK.json、ZERO_SUPPORT_CHECK.json、GAPS_CHECK.json、RESULT.json、RECEIPT.json、MANIFEST.json。不输出巨大 public history 正文；只保留其原字节核验。所有源码和合同均在执行前固定，未预填本接收器通过结论。
