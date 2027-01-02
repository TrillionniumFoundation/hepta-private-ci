# 预声明 image 支持与资格边界

本轮按固定顺序报告 original_common_value_guard 的 [-4,0] 与 bounded_sigmoid_MSE_mathematical_contract 的 [-5/4,-1/4]，不根据第一种符号决定是否计算第二种。唯一主判据是第一种。

**第二种只作为条件数学报告，实际支持资格 disabled。** entry、SOURCE_FREEZE 和结果均记录 narrow_support_actual_qualification_enabled=false。其较窄区间及有限步证书不得替代主结果，不声明已经给未知 image atoms 建立逐值资格。

e470 源级接口已核对：HCSNImage 的末层为 Sigmoid；原 target 来自 uint8，经 float32 除以 255 再转 FP64；cache_original 用 NumPy 逐坐标平方差及 784 坐标均值，atom 为 -1/4-loss。理想算子语义给范围 [-5/4,-1/4]。e470 collect 本身只验 shape/dtype/device，不能写成逐值范围 guard。

为定位实际 F64 范围桥，已只读下列对应版本的一手源码。本轮不把这些局部源码观察推广为已装 wheel 完整 scalar/vector 链的实际范围资格；后续继承窄支持资格时须明确可信实现边界，或提供同一固定 image 原件的范围/矩证据。

| 项目/版本 | 路径与 Git blob | 已见内容 |
|---|---|---|
| NumPy v2.3.5 | numpy/_core/src/multiarray/number.c；de4012641684a1357e739b49e75ff6f481daf2b4 | ndarray 整数指数 2 转到 square |
| NumPy v2.3.5 | numpy/_core/src/umath/loops_unary_fp.dispatch.c.src；85f74839eba722add538b76d7f4790027d5e4bf1 | FP64 scalar square 为乘法 |
| NumPy v2.3.5 | numpy/_core/src/common/simd/sse/math.h；b51c935afeb2b8dd81cd84fcc928e740edbee8ec | FP64 SSE square 为乘法 intrinsic |
| NumPy v2.3.5 | numpy/_core/_methods.py；21ad7900016b5f97f3c084ea21829dfa7b62de98 | mean 为 sum 后 true_divide |
| PyTorch v2.9.1 | aten/src/ATen/native/cpu/UnaryOpsKernel.cpp；23154b636addfd6fd074fa36c4aa62c5c5a688ea | sigmoid scalar/vector 为 exponential 加 1 后倒数 |

固定 image 原子仍未知。不从旧 826554 的 Torch reduction 或舍入 summary 倒造 e470 NumPy atoms，不做额外 image forward。两报告的有理算术分别计账，条件标签保留至发布。

本轮没有权重写入或模型回放。若数学证书返回 alpha=1，该头就是已知未采用的原 CANDIDATE，不是新候选；不得据此重跑已完成的验证或测试。
