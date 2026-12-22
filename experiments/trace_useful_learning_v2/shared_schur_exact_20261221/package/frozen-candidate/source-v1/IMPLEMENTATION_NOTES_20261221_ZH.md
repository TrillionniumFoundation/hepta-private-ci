# 共用 Schur 精确实现说明

## 原实现复用边界

原完整 SSE 包的 PACKAGE_MANIFEST SHA256 为 8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581。reference/original-sse-package 保存该 179 文件的原字副本，所有读取逐文件核原 size/SHA。旧 source/launcher/执行产物不改；本事件没有调用旧 main、旧 run_face 或旧 fit。

shared_schur_v1.py 从固定原 gain_floor_sse_v1.py 的 AST 只编译 11 个命名定义：FaceRankFailure、fraction_from_record、fraction_record、power_two、npy_f64、load_cell_arrays、dyadic_columns、integer_moments、ldlt、solve_ldlt、moment_loss。其依赖显式提供；不会执行原 module-level statements 或 __main__。原函数文本与行号在 HELPER_SOURCE_MAP.json。旧纯函数 SHA 和完整原文件 SHA 共同固定，白名单之外无原函数被调用。

新 Book 接管计数、分阶段耗时、失败和 create-only 输出。原 read(path) 被绑定到已核的只读 reference 目录；原 OUTPUT/主机常量不参与执行。

## 解算与验证分开

每 Cell 先解码原 NPZ 的 X/Z/y，X/y 与原 COLLOCATION 每行原字比较；重新形成原整数 K/q/c/24 个指数并逐字段等于旧 INTEGER_MOMENTS。这里不形成新特征或新目标。

求解阶段只做一次 21 维 H 精确 LDL、三个 21 维 RHS；新代码形成 2×2 S、2 维 t、scaled floor。mask 0..3 用固定闭式解，重建全部 23 维。H 与二维失败保留，不改次序、加 jitter 或用旧大分解回退。

验证阶段重新用完整 23×23 K·w 计算每面的 rho/SSE；检查自由正规方程、二维 rho/目标、原 KKT/dual，并逐字段比较整个旧 RATIONAL_SOLUTION。f64 系数按旧转换语义逐个生成，所有 16 组 184 字节都与旧文件相等后，再核完整 rounded rho/SSE 和旧 FLOAT_CANDIDATE。不是只比较最终 4 组。

旧 residual_stream SHA 不在本事件重算。本事件把新的 exact moment SSE 与旧 direct/moment SSE 相比，并在输入和系数原字相同后引用旧逐行残差证据；每面有 DIRECT_SSE_REUSE_PROVENANCE。不会产生或伪称新 PREDICTION/RESIDUAL_DISPLAY，也不重复旧 942080 个残差乘积。完整浮点记录保持原字段用于对照，direct 字段的继承边界由 provenance 明确记录。

选择仍为全部合法 f64 候选按精确 SSE 最小、同值最小 mask；预先核对的目标是 3/3/2/3。若失败或不同，不进行模型前向、调参或重新选择。

## 计数与成本

输入整数乘积 3072000 不变，其中 Gram 2826240、q 235520、y² 10240；dyadic 245760 次。主 LDL 4 次、pivot 84、三个 RHS 共 12 次。大 LDL 的 Fraction 乘法 12320、减法 6160、offdiag 除法 840；三角代回乘法 5040、D 除法 252。

S/t 形成乘法 504，常数 qFᵀv 84，二维 det 8，四面小解额外乘法 24、减法 16、除法 16；det 另 4 次减法。重建非gain乘法 672。原 floor 的 scaled 换算 8；有理系数还原 368；实际 f64 weights 回缩放 368。每面完整两套 K·w 分别 8464 个乘积，以及各 736 个点积。small positive-denominator 检查 16 次。

exact checks、JSON 的分数展示转换、IO、最大已约分分子/分母位长另计，不冒称测量 Fraction 内部 gcd 或机器指令。PHASE_TIMES 分开 input/Gram、shared solve、small solve、完整验证/输出；不把序列化构造放入 shared solve 阶段。进度记录/guard 属实际求解阶段微小开销，明确非纯内核计时。

旧一次 4.657355 CPU 秒与本次只能并列为两个实际事件；硬件、载荷、验证工作不同，不能用一次墙钟比声称稳定加速。这个复用方案不比较 BP，不改变原 fixed-lambda ridge 或 native226 结果。

## 准入及单次运行

run_once_v1.py 使用实际同一 parse_cli 进行 metadata 构造和 parse_args，显式导入 ZIP 的 cp437/UTF-8 编码。metadata 只加载函数定义、读取 ZIP header 和身份，不调用 Gram/LDL/解算或原生模型。RUNTIME_PINNED_V1.json 固定 CPython、stdlib 文件和实际映射库；实际运行新出现的模块或库拒绝，不用宽泛 allowlist。

执行为单一 Python 进程；1 CPU、RLIMIT_AS 512MiB、CPU180s、wall240s、H outer265s、单文件4MiB/全部16MiB、磁盘准入128MiB。每个事件 execution-v1 create-only，准入失败也保存并消耗此身份。原 event/output/source 不覆盖；无自动重试。既有 Colab/Kaggle 私有合同不符合本任务的事实保留，使用明确授权的小型 ROG 独立目录，不接触退役 target。

最终 FREEZE 固定源码、文档、完整原包副本、runtime/probe；发布可引用原包身份而避免重复旧大输入。此时准备冻结不等于计算已执行；必须由 root 审核并明确授权该 freeze 后才能执行。
