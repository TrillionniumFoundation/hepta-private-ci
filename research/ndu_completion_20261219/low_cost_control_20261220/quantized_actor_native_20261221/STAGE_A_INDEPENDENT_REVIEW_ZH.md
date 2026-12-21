# 真实整数 actor A 组：独立静态审核

## 结论与范围

本次逐行读取 `native_identity.py`、`kernel_codegen.py`、`build_native.py` 及同批 `PROTOCOL.md`，合计 377 行；四源字节、行数、SHA256 均与作者冻结候选 `STAGE_A_MANIFEST.json` 一致，三份 Python 源通过独立 AST 解析。**在指定范围内，未发现确定的数学或实现错误。**

本审核没有导入候选模块、生成 Core、调用编译器、运行原生核或模型，没有读取样本、标签或原 NPZ 数组。B 组 loader/整数 worker、C 组真实路径以及正式外层调度不属于本次已完成审核；全部源冻结、发布及每个真实 profile 的实际资格不能由本结论替代。

作者候选清单 SHA256：`03fc7dc18be49ba19473b725da6c60a7263d6138b607b4ef50f61bbc43209103`。`AUDIT.json` 保存逐文件身份、读取依据及静态操作范围；`sources/` 保存四源原字节，末尾再次核对工作副本未变化。

## 精确整数与算术域

`program()` 要求 `weight[96][3]`、`bias[3]`、96 个坐标界；系数、偏置必须是精确 Python int（不接受 bool），位于有号 i64 范围；输入界也必须是非负整数且不超过 `2^38`。从 profile 到 Core 的常量不经过浮点转换。

逐列重新计算 `A_j=|b_j|+Σ_i Q_i|W_ij|`，要求与保存值相等且 `A_j≤2^62−1`。当 `|q_i|≤Q_i` 时，每个乘积绝对值及任意累加前缀绝对值均不超过 `A_j`，所以每个 checked mul/add 安全。任意两路分数差至多 `2^63−2`，仍在 i64 内。零界坐标允许较大有号系数，但其乘积仍为零。

固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580` 的 const 经精确整数及 64 位掩码交给 `Code.mov_imm`，后者用完整 `<Q` 编码，只有精确非负 u32 可取短编码。i64 compare 使用有号条件码，checked mul/add 检查有号溢出；此路径未把大负数转成 F64 或 i32。

以上是静态推论，尚非真实 actor ELF 实测。已有 18-profile 独立审核记录完成全部 2,790 个格式候选及所选界复核；本次只读其保存结果及身份，没有再次执行，也未重新解码原 NPZ。

## 借用 ABI 与写入顺序

入口先检查 input 恰为 768B、output 恰为 24B，然后读取 96 个 u64 并 wrap 成 i64，按各坐标 `[-Q_i,Q_i]` 检查。全域通过才进入 dot；三路共 288 个乘法与相应累加全部完成后，才执行输出 store。因此长度状态 10/11 和域状态 12 均在任何输出写入前返回。正常域内算术界排除了溢出，写入偏移 0/8/16 均位于 24B output 内。

输入只读、输出 mutbuf 贯穿各分支；拒绝分支不创建 owner、不向外泄漏 loan。固定 foreign wrapper 在 Core 前检查 extent/null/地址加法/可变交叠，失败不触碰调用者字节。返回值为 u64，高 32 位 ABI 状态、低 32 位 Core 状态；唯一 export 名和 extent 768 与之相容。B 组仍须实际验证完整返回值和 owned-buffer 全字节。

这里假设调用者分配存活、足够大小且符合独占要求；数值检查不是任意指针真实性证明。异常 checked trap 也不是可恢复的 Core 状态。

## Profile、源码和 v2 整体资格绑定

`profile_input()` 从指定 SHA 的成功 prepared manifest 出发，检查 before/after identity、原量化 freeze、当前五源和父源摘要。profile 的完整 bytes/SHA 必须属于 prepared manifest，family/seed/arm 必须属于保留集合；NPZ 摘要必须对应该 actor 的冻结资产项。

build 的 `format_check='recompute'` 从 F64 hex 重建参数，调用固定 `quantization.build_profile()`，要求完整 profile 重算相等。该函数仅依赖保存权重、公共域和固定候选规则，不读取样本或标签。原 NPZ 绑定依赖已经成功的 prepared 产物及独立权重审核；本次没有重新解码 NPZ。

`abi_gate()` 要求 v2 schema、outer/driver 两个退出码 0、passed/output_complete=true、timed_out=false，且 cleanup complete=true、final_waitid='ECHILD'、observed=[]。它逐项核对指定 SHA 的完整 v2 manifest，确认 outer 属于该清单，再检查 inner passed/0、437 次调用与前后固定 Hepta HEAD。

本次核对的实际 v2 RESULT SHA 为 `2889a5df669017f6b2c4d3701827679d4f2d64fc64726ad7948b94e33de8f48f`，MANIFEST SHA 为 `1f43acb8beb1f01629b8c1f5496183184464225ac4ce15e6ed1811cefb6989f7`，均与协议相同。该门不接受 v1 的 inner pass/outer failed，也没有将一次正常结束后的 ECHILD 宣称为所有超时情况的通用回收保证。

正式执行计划必须预先固定各 expected SHA；这些函数不是自行认证任意调用者提供的摘要。A 组要求最终七源 freeze 精确一致，故仅 A 组候选本身还不是完整可执行冻结。

## 构建、产物与失败记录

输出须是 compiler checkout 外的新目录。程序记录源、输入、解释器、linker、Hepta HEAD/tree/clean 状态；限定 Python 3.12.16、Linux x86_64 little-endian，拒绝 HEPTA_HIA_* helper 选择，核对固定 GNU ld 2.44 SHA、固定 clean HEAD 及关键八源。

实际调用 `hia_core_api.build_core` 的 native object/shared 两条路径，foreign export 名与 extent 相同；分别保存 commands/elapsed/原 receipt。两 receipt 的 object SHA 必须等于实际 object，两 artifact SHA 各自绑定落盘字节；exports 必须恰为约定函数，direct-machine-code=true、self-hosted=false。

主 try 失败后保留异常，并继续核对源、输入、Hepta、linker、ABI 清单；缺 before、末尾读取失败或任何漂移都使整体失败。RESULT 后写产物 manifest。目录创建失败、最终文件无法写入或进程被强制终止，仍须正式外层保存真实退出码和原 stdout/stderr，不能凭缺失的内层 RESULT 宣告通过。

固定 backend 自身保留 native_execution_qualified=false 等边界，A 组也不执行产物。本审核不证明加速、生成质量、旧 F64 softmax 动作等价或全局 NDU 最优；B/C 和正式外层资格须分别提供对应证据。

## 封存

未提出必须修改 A 组的确定错误。作者源码未改、候选未执行；本目录清单写完后停止写入。如后续被审文件发生修改，须用新摘要重新界定审核范围。
