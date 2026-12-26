# 精度与执行模式诊断：独立冻结审阅

审阅者：`cache_experiment`。结论：在本次源码、代数、生命周期和本地验证范围内，没有发现阻止已注册首次实验执行的缺陷。未运行真实 Torch、模型、私有样本或远端实验；`torch.func.jvp` 在目标 Torch CPU 环境上的兼容性及实际数值结果仍须由首次实验给出。

## 冻结身份与验证

最终 `SOURCE_FREEZE.json` SHA256 为 `67e1262c687cc9d28575f076c3f0de476146b21f2efefd1e32afca6b48242876`。独立重算了其 19 个源项，并核对原全参数实验的 11 个源项均未改变。部署 ZIP 为 62,031 字节，SHA256 `86d86dbfe7c128d88affd4710aea8542aa81af85b75efeb883a508eb1a018c6d`；20 个成员逐一核对名称、字节数及 SHA，无缺失、额外项或重复项。

核心 `diagnose_modes.py` 保持 `fd23d0068c9d0a39972a62fcceef9e3aae004bb9e7d81b0978a70eca91c600cc`。最终 `run_diagnostic.py` 为 `d8bbac6f8ab011df664d3439394f8f2791b2028a3e5b5a0cc19927b4770368bb`；最后补丁仅加强 JVP 开始、完成和不可用状态的计数一致性，没有改变科学观测定义。

独立复跑作者最终 9 项本地测试通过，测试自身计时 0.699 秒，包含解释器启动的外层计时 1.41765 秒。测试包括 19 源准入后才启动隔离模拟子进程、篡改源拒绝、原 J 文件及数组身份与 F64 准入、18 次前向及 JVP 计数门、精确 20 文件解包和重复目标拒绝、紧凑结果引用，以及三项代数检查。源码前后 SHA 不变。

另外独立编写并实跑 5 项检查，耗时 0.21262 秒：真实 NumPy RN32 非对称正负安装的解析二次函数余项；非恒定模式偏置分解；实际核心在明确模拟依赖下的 18 次调用与同状态成对观测；JVP 不可用时不追加替代求导；候选 inference 前向异常时写部分结果并恢复参数、buffer 和标志。模拟检查不是目标模型实验，也不证明 Torch JVP API 可用。

## 数学与计数

普通前向安排为父状态开始的两轮双模式观测 4 次、三个固定 epsilon 各正负两点且每点双模式 12 次、恢复父状态后的双模式观测 2 次，共 18 次、36 个 prompt、4,608 次输入 token 访问。一次 JVP transform 中的功能模型调用单列为 2 个 prompt、256 次 token 访问；加载器的两次探针另记。没有重新计算 reverse AD Jacobian。

每一成对观测使用完全相同的参数与 buffer 字节状态。开始的首个已注册父状态观测用作基线，重复观测全部报告，不按结果挑选或平均消除差异。三个 epsilon 和原 inverse 系数均来自固定原结果；正负安装各自从父状态出发，不累积舍入。

安装与原实验一致：父 F32 参数提升后执行 F64 加法，再 RN32 写入；读回得到实际增量 u+ 和 u−。中心差分与 `J(u+−u−)/(2 epsilon)` 比较；偶差使用 `F+ + F− − 2 F0 − J(u+ + u−)`，因此移除了非对称 F32 安装产生的一阶项。观测余项包含有限精度与执行模式因素，不能单独命名为纯 Taylor 曲率，也不能作为严格 Hessian 上界。

JVP 使用一次 RN32 后的完整 F32 切向。原存储 J 对照也对同一 F32 切向提升到 F64 后收缩，没有暗中改用理想 F64 方向。所有 canonical 参数及 buffer 都进入严格 functional_call；另行比较 JVP 的 primal 与普通 grad 模式父基线。JVP 不可用会明确保留不完整状态，已注册普通观测仍可完成；不会把缺失导数结果记为通过。

## 状态、来源及生命周期

模型状态保护覆盖 canonical 参数、全部 buffer（含 nonpersistent）、requires_grad、grad 槽与训练标志。每个安装上下文以及诊断最外层都有恢复路径；失败记录区分恢复已验证和恢复失败。正向安装还核对原实验候选的完整状态 SHA。原始 JSON、J 文件、父观测和原源文件只读准入并在结束复核；新输出采用 create-only，不改写原实验结果。

19 源与原输入 SHA 准入发生在 ML 导入之前。所用两行观察输入来自已暴露 calibration 的固定行，不是新的留出集。父 checkpoint 的常规文件目标而非未核对 symlink 被读取。目标 CPU 环境、线程和 attention 实现固定；来源审阅不替代真实环境资格验证。

外层从 preflight 起计入 900 秒预算，并复用原已审监督器 `cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27` 的进程组生命周期。leader 通过 WNOWAIT 保留至清理结束后才回收；信号以待处理标志表达，避免中断清理与回执。资源门为每进程 8 GiB 地址空间限制加进程组 RSS 采样，不能表述为 cgroup 的硬聚合上限；清理可另用最多 4 秒。

## 证据文件

- `INDEPENDENT_PRECISION_DIAGNOSTIC_REVIEW.json`：最终冻结、19 源、原 11 源、ZIP 和复跑回执。
- `INDEPENDENT_PRECISION_DIAGNOSTIC_FINAL_TESTS.txt`：最终 9 项测试的完整输出。
- `INDEPENDENT_PRECISION_DIAGNOSTIC_LOCAL_CHECKS.json` 与 `verify_precision_diagnostic_independent.py`：5 项独立代数/模拟验证及可重建代码。

本审阅没有给出模型精度改善、全参数全局最优、泛化、训练加速或实际 JVP 成功的结论。
