# Centered CE 严格内区修正复审

前项审阅 e5f27d570305e68367e63a6d01e5ba9ecc28a6e4 指出的 scalar clamp 边界导数问题已静态闭合。

实际复审 source f76908e043e7814a233dd35685198e48a9aa5e77：safe 现在使用 max(abs(update)) < 40.0，等号进入未裁剪原 logsumexp fallback；relative_change > -0.5 保持严格。因此被选中的 clamp 分支始终在内部，不依赖 PyTorch 边界次梯度惯例。

实际复审 tests c4977a2e5a3550d43e8745818dc1e129679f86c8：覆盖 exact ±40 以及两侧 nextafter 值，分别使用真实 torch.clamp 和自定义“边界导数为零”的替身；每项均比较 centered 加回常数的值和完整 CE 的梯度。这个强制零导数 oracle 使回归不依赖当前机器恰好安装旧版 PyTorch。

本复审未运行 PyTorch 测试；最终 20 项是否通过仍以 hia 的真实资格回执为准。没有变更模型、数据、优化目标、收敛阈值或预算，也没有重新解释原失败回执。新源码未发现新增数学阻断。
