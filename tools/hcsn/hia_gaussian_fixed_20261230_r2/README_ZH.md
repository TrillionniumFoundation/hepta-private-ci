# Q58/Q62 HIA Gaussian：原生数值资格与同机性能

本单位将 Gaussian CDF / 密度的 Horner 运算改为固定精度整数 HIA。选定后端只有整数运算，因此用 Q58 参数、Q62 系数和准确的 128 位分解乘法计算，再作最近偶数舍入得到 binary64 位模式。已完成源构造、Core 准入、编码检查、实际 ELF 执行、独立高精度数值验证，以及与上一版软件 binary64 HIA 的同机配对计时。

## 数学及接口

输入域为 [-8,8]，每个单位区间使用中心化 Gaussian Taylor 多项式；详细推导见 [THEOREM_ZH.md](THEOREM_ZH.md)。外向区间构造给出的统一绝对误差界为 CDF **5.752265399555021e-17**、密度 **6.096228218897708e-17**。系数表必须按原始 JSON 字节保留，其中 Q62 整数超出 JavaScript 安全整数范围，不能经 binary64 JSON 解析后重新编码。

误差界覆盖系数舍入、参数向下量化、Horner 截断及最终编码，依赖声明的整数语义和外向区间算术。分段量化程序不是处处可微函数；密度导出近似理想 Gaussian 的导数。该绝对误差界也不能直接当作尾概率、log-CDF 或完整 R11 的相对误差界。

[service.py](service.py) 加载固定 SHA256 的 HIA 源与 ELF，仅接受 Linux x86-64 小端平台。公开入口检查实数、有限性和输入域；没有宿主 CDF 回退。宿主仍承担装载、数组遍历及 u64 位传输。

## 实际资格

源及构造冻结于 [1acaa46d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1acaa46d2c36b9f6704f4d4c79587266fef4a7c9)。原生构建的不可变提交为 eb50e90f946b92a33e02d828fc5c1c75c595abe3；并发更新导致首次 main 租约未通过，完全相同的文件随后以 [4e08fb16](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4e08fb16c62eede6af93b2a24442fa2c74f16582) 推入 main。实际运行记录继续绑定当时的不可变源对象，未改写成事后提交。

两个导出各完成 59 项服务工作负载，另在 ROG 上执行独立资格，执行 ID 为 870faa9f-e2a8-41f1-a577-dcd7be052b9b。科学程序耗时 0.5630993669910822 秒，每个导出共 8,138 次调用；7 项总体检查全部通过。完整数据见 [NATIVE_NUMERICS.json](NATIVE_NUMERICS.json) 和 [NUMERICAL_EXECUTION.json](NUMERICAL_EXECUTION.json)。

| 验证 | 实际结果 | 判定依据 |
|---|---:|---|
| 原生结果对准确整数 Horner | 每导出 2,084 点逐位一致 | 位模式相等 |
| 独立高精度 CDF | 846 点最大绝对误差 5.5636e-17 | 不超过逐段推导界 |
| 独立高精度密度 | 846 点最大绝对误差 2.7261e-17 | 不超过逐段推导界 |
| 27 个 R11 案例的函数值 | 最大绝对差 7.9581e-13 | 原限值 1e-9 |
| 同一 R11 面板的缩放 Jacobian | 最大绝对差 1.2952e-9 | 原限值 1e-7 |
| 6 项双步长有限差分 | 最大相对 L2 误差 3.5305e-9 | 原限值 2e-5 |

R11 验证只替换隔离实例中的 Phi/logPhi 通路；exp、log、sqrt、ODE 和参数场仍由宿主计算。当前结果因此不等于整个 HCSN 或 R11 已全部 HIA 原生化，也不建立全域 R11 误差定理。

## 同机配对性能

原计时源固定在不可变提交 27b7dbaf4dfd200adc70ce3e5aaf3b70905bc3ce；同字节源随后进入 main 的 [c7cb5432](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c7cb5432f34f13e47f51e9ffda1ff997ba549302)。实际执行 ID e02d571e-5bcb-424b-a6f7-f003e8477b75。同一 ROG 进程加载新旧 ELF，预热 256 次，使用 2,048 个固定输入，按轮换顺序计时 9 轮。原始每轮耗时、最大误差和全部比值保存在 [PAIRED_LATENCY.json](PAIRED_LATENCY.json)。

| 标量路径 | 旧 HIA 中位 ns | 新 HIA 中位 ns | 旧/新加速比 | 对应库中位 ns | 新/库耗时比 |
|---|---:|---:|---:|---:|---:|
| CDF 公开入口 | 4127.636 | 1317.437 | 3.133 | 303.543（SciPy） | 4.340 |
| 密度公开入口 | 4020.909 | 1306.493 | 3.078 | 395.575（NumPy） | 3.303 |
| CDF 已打包 u64 ABI | 3444.715 | 666.132 | 5.171 | — | — |
| 密度已打包 u64 ABI | 3365.280 | 666.196 | 5.051 | — | — |

公开入口包含域检查、计数、位转换和 ctypes；u64 ABI 行从已打包输入开始。所有行仍包含 Python 列表遍历。固定整数 Horner 明显减少了上一版软件浮点开销，但公开调用仍慢于对应库函数。共享主机负载与轮换顺序余差仍存在；这里没有向量化、GPU/NPU、整网、群体密度或训练总成本优势的实证。

下一项性能决策应根据具体调用规模选择批处理 ABI、算子融合或具备原生浮点指令的后端，保留当前误差与输入契约。不得把单次 ELF 导出、算子加速或数值通过写成通用模型训练加速。

## 复核入口

- [coefficients.py](coefficients.py)、[emit.py](emit.py)：离线外向界和 HIA 源生成。
- [cdf.hepta](cdf.hepta)、[derivative.hepta](derivative.hepta)、[SERVICE_BUILD.json](SERVICE_BUILD.json)：精确源和构建身份。
- [qualify_native.py](qualify_native.py)：独立原生数值与 R11 面板。
- [benchmark_paired.py](benchmark_paired.py)：原配对计时入口。
- [PROTOCOL_ZH.md](PROTOCOL_ZH.md)：事前冻结的域、误差和拒绝条件。

当前资格只覆盖上述固定源、制品与平台。完整后端精化、其他 ABI、尾相对误差、全 R11 原生化以及整网性能仍需各自的证明或实验。
