# 唯一 risk 候选保存门

选择协议预注册提交：d0e50abd9ff49c9e051262568d489b0da7a7cf83。本agent冻结前未接收待测优化器数值或候选。

直接用唯一COEFFICIENTS.npy与同cache P32/E8/variance/active16实例化Residual。先核request/result/source与系数字节；上游未numerical accepted则eligible=false，不替换候选。四个原模块逐字节复用；不调用construct、projection、优化或系数solve。

仅保存一次F64和一次F32，实际读回且按各自dtype计算head、Gaussian与logit加法。完整50304词表指标使用原replay_metrics；没有F32存储F64累加的第三模式。

| 门 | F64 | F32 |
|---|---:|---:|
| P最大实际logit变化 | ≤1e−8 | ≤0.0002 |
| 最小目标margin | ≥.99999999 | ≥.9998 |
| P argmax变化 / 目标正确 | 0 / 8 | 0 / 8 |
| fit平均ΔNLL / 文章季度CVaR | ≤0 / ≤0 | ≤0 / ≤0 |
| fit平均KL | ≤.01 | ≤.01 |

父原始字节与NPY、源码、缓存、上游及保存文件保持不变；父stream匹配原dtype第一次执行。先由target/P/fit写QUALIFICATION.json，再解码固定old128只读诊断。诊断值或失败不影响资格；后续身份损坏仍使资格失效。

原desktop NumPy1.26.4、现成只读parent、单线程、无SciPy/下载/安装。预计资格38次+诊断16次head调用；450秒软时限，600秒外层硬截止。父head是此前常驻输入，runtime分别报告原输入与本轮传输成本。

命令：python gate_driver.py --optimizer-request UNIQUE_REQUEST --cache-dir CACHE --parent-head READONLY_HEAD --old-diagnostic ORIGINAL_OBSERVED_NPZ --output-dir NEW_DIRECTORY。目录必须全新；失败保留原输出，不重试。

gate_receipt.json固定schema/version、eligible布尔、terminal_status、各门observed/threshold/passed、selection_basis=target+protection+fit、old_diagnostic_used_for_eligibility=false，以及request/result/coefficients/source/cache/F64和F32manifest哈希。fresh只接受eligible=true、完整F32门通过的唯一manifest；拒绝后不重选。

37个预声明纯合成检查覆盖阈值边界、逐项失败、身份、非有限值和诊断隔离，不加载真实候选/head。普通浮点重放不等于严格损失界或泛化保证。
