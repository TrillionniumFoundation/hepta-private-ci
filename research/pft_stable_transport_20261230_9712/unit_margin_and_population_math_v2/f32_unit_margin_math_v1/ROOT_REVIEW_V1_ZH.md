# 单位 margin 数学结果：主线程审阅

原稿与独立 peer 已全文读取并接受。原二分支定理、subnormal 指数、截断移位、负号 floor/ceil 交换及新增单调扩展均成立。扩展完整证明在 peer 第 5–6 节；原稿保持原字节。

本提交完成有限 binary32 的 a−b≥1 精确整数化约及 u64 范围论证，不是任意阈值差、KL 或平方范数的实现。NaN/Inf 仍须独立拒绝。实现须满足单 scalar 返回、u64 cast、checked-shift trap effect 和现有 64 源码操作/256 展开操作 profile；数学接受不等于 Core admission 或机器码 refinement 通过。

前一比较器的首个 source-artifact 请求仍为 UNKNOWN，后续 context、candidate、emit、verify、evaluate 未进入。原目录缺失只说明现时观察失败，不证明历史零执行。此数学提交不改写该状态。

原稿 4819 B，SHA256 4c6848af7eed1a2ba8a78c56fc45ead3bc38b3d7e9f9c3d868409d1d1aae2163。
peer 9166 B，SHA256 0e91c2ad48cd4b564153548957d800f129eb52ff12a5b21ffcb82fa77efa5ca0。

保留并行主线 a45cd28a8d5aae5c2651f5af32323ad9d24926c7 的全部文件；另一条 soft-L2 数值基修复与 CPU 验证加速的适用范围保持独立。
