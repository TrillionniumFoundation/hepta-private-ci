# Fresh18 参考归约的 NumPy 2.3.5 源码补充

## 范围与结论

这份补充只读官方源和已绑定的 `checked_replay.py`，不导入 NumPy、不执行其函数、不生成 seed/图、不重放神经网络或 DP。此前全支持理论 `683f0a88…` 原字不变；本补充也没有修改 Fresh18 v2 的 `CI=false`。

已具体定位原概率参考路径：`checked_mm` 实际返回的是逐元素乘积后 `np.sum`，或 `np.einsum(..., optimize=False)`。后者在绑定的 NumPy Python 源直接进入 `c_einsum`，不进入依赖优化 contraction path 的 `tensordot` 分支。下游双精度 sum-of-products 源使用 binary64 标量/向量加法、乘法或 FMA；该参考路径并非把外部 BLAS 的输出当作返回值。单独的 `np.matmul` 只用于审计比较。这个分层缩小了要绑定的数学前件，但尚未把任意现成 `.so`、CPU dispatch、编译选项和舍入模式自动认证为这些源码。

因此可以把原定理的概率算术条件 P 具体写成：所声明实际参考实现遵守这里的双精度正项归约结构，执行 RNE64 的加/乘/FMA，不对中间值降为 F32；参与概率算子的非零项处于原定理已证的 normal 域，输出对应固定 source/profile。任意 BLAS 后端全输入逐字相同仍未证明，也不是定义这个参考潜在函数所必须的命题。

## 完整来源

官方仓库为 `numpy/numpy`，完整 commit 为 `c3d60fc8393f3ca3306b8ce8b6453d43737e3d90`。已读取的 commit 元数据将其绑定为 NumPy 2.3.5 的 release preparation。五份源码的完整 Git blob SHA1 以 `blob <length>\0<bytes>` 独立核对；完整内容及 GitHub 响应保存在 `PRIMARY_FETCH_RECEIPTS.json`。`SOURCE_BINDING.json` 同时记录本地完整 SHA256，避免仅凭文件名或版本号。

| 主源 | 被读取的具体结构 | 本补充使用范围 |
|---|---|---|
| [einsumfunc.py](https://github.com/numpy/numpy/blob/c3d60fc8393f3ca3306b8ce8b6453d43737e3d90/numpy/_core/einsumfunc.py) | `optimize is False` 的直接 C 入口 | 区分参考 contraction 与优化 BLAS 路径 |
| [einsum_sumprod.c.src](https://github.com/numpy/numpy/blob/c3d60fc8393f3ca3306b8ce8b6453d43737e3d90/numpy/_core/src/multiarray/einsum_sumprod.c.src) | double 类型展开、一般双操作数、连续/广播/输出 stride0 专门化 | `npy_double` 累加与 F64 SIMD/FMA 的正项算术结构 |
| [loops_arithm_fp.dispatch.c.src](https://github.com/numpy/numpy/blob/c3d60fc8393f3ca3306b8ce8b6453d43737e3d90/numpy/_core/src/umath/loops_arithm_fp.dispatch.c.src) | DOUBLE 元素乘法与 ADD reduce 到 pairwise helper | 乘积数组和正项求和路径 |
| [loops_utils.h.src](https://github.com/numpy/numpy/blob/c3d60fc8393f3ca3306b8ce8b6453d43737e3d90/numpy/_core/src/umath/loops_utils.h.src) | 小于8标量和；至128的8路和、树归约、余项 | 概率维度至33时的有限求和 DAG |
| [meson.build](https://github.com/numpy/numpy/blob/c3d60fc8393f3ca3306b8ce8b6453d43737e3d90/meson.build) | Clang strict FP exception 的有条件构建设置 | 说明构建 profile 仍要独立绑定；不以该选项代替 RNE64 证明 |

原 `checked_replay.py` 的完整 SHA256 为 `d0922ab0c458d9d382e1f9c851c52731c4a71256870000862dbebf5d38366b24`。其所有四种维度分支均已静读：1×1、1×2、2×1 用独立乘积与求和；2×2 用关闭优化的 einsum；不支持维度明确拒绝；审计误差超过 `2e-12*(1+max(abs(ref)))` 时拒绝，否则返回 `ref`。

## 为什么宽松的 κ 可覆盖概率参考算术

只讨论原全支持理论中的概率点积/求和，内维最多33、项非负。这里不把 85维隐藏层点积、signed 49维读出或任何通用 einsum 归入同一个结论。

DOUBLE pairwise helper 在 `n<=33` 时最多8个累加器，各自处理不超过5个输入，再进行三层成对和与少量余项；若其他 stride 分支退到逐项相加，最多33项。sum-of-products 的双操作数专门化按实际 striding 使用标量乘加、SIMD FMA、短向量水平和，或者先求一个正项和再乘同一个广播标量；都保持非负结构。在保守的132次舍入依赖深度上包下，令 `u=2^-53`，有 `gamma_132=132u/(1-132u)<2^-45=κ`。FMA 可以减少一次乘加的舍入次数；不用据此声称其与非 FMA 逐字相同。

原定理在第一次严格正 transition 后给出各坐标与观测乘积的 normal 下界；初始 prior 的零项乘积是精确零。因此没有以普通相对误差式掩盖可能的 subnormal 概率乘积。正项归约没有抵消，可相对同一精确正点积 `s` 写成 `|ref-s|<=κs`。

若实际审计用 `np.matmul` 的固定后端另外也满足相同正点积误差界，两个输出的差满足 `|product-ref| <= 2κs <= 2κ/(1-κ)*|ref|`，严格小于既有容差。这只是有明确后端前件的通过证明。当前补充没有取得或证明所有 BLAS/编译器实现的这一性质，不能把它扩大为任意 `np.matmul` 永远过门。

## 不改变的统计与执行边界

潜在目标函数与执行观察门需要在新研究的熵生成前明确分层。可以声明固定参考概率 profile 与固定 Rust 原语策略的全支持潜在值；若完成时逐字/精确验证表明得到它的值，则一批全完成给预定 CI，任意技术失败给整个参数域或无结论。无条件 noncoverage 是完整样本 CI 失败事件的子集，不要求 OS、磁盘、BLAS 审计或 wall 门对所有 seed 都完成；也不产生“条件于完成仍95%”结论。

这里尚未认证 C einsum iterator 与完整已安装二进制的逐条构建映射，也没有完整审计所有 SIMD intrinsics 的跨架构定义。若新 protocol 要把具体 wheel/扩展 SHA 作为函数定义，它必须绑定实际 dtype/dispatch/rounding 语义；若采用一个另行明确的参考实现，也必须在抽样前公开此 estimand，不能悄悄改旧 v2。纯源码对应不能代替这个运行身份绑定。

此前原生 tanh 粗有限界仍只是有限性；`evaluate_hidden` 的 `abs(H)<=1` 观察门不由该粗界推出。失败 seed 不补零、不删去、不换 seed；新总函数声明不能把旧 research profile 的 gate 静默取消。本补充不批准或执行新的统计批次。

## 实际工作量

本阶段只有官方文本读取、Git blob/SHA256 与封包校验，0 新 seed、0 概率/模型函数调用、0 NN、0 RN 重放、0 policy DP、0 solver、0 参数写入。没有将 metadata hashing 称为科学数值复现。
