# Colab Torch 资格封装

这是一次公开数字数据上的初态 autograd 资格验证。22 份科学源码、数值门槛、样本、模型快照及数据读取规则均保持冻结版本；本封装不训练、不测速、不读取自然数据 bank，也不自动重试。

## 原件与前置条件

科学源码闭包固定为 `16cbaa844f3f0e5dbcca39dd37b18a9a4be598e2a7703fa8813b9ef6d86eafb5`，公开提交为 `88236b4b16d2bdc7d8491dc396d6b329d1dfb0b1`。原始训练包和确认包分别按完整 SHA 固定；资格器继续调用旧 `inputs.load_context`，只解码 x/id。

VJP 前置条件使用公开提交 `1e9ec120ddf047d5be10d765e5be87a7940b1b36` 的完整独立审计原 JSON。容器 SHA、唯一成员名、401,122 字节原 JSON 的 SHA 都在协议中固定。不会把摘要或丢失的首次本地 VJP 产物当作这个前置证据。

Torch 独立原始 NPZ 审计器已在任何 Torch 结果产生前冻结为提交 `165905d3da20a9adb5cd19b9d2cde1fab393ff17`、闭包 `8782f890bfe93f414b9845d8d58a88784bf98d71acd3f7c33e35bf2de7fb8c3f`。封装通过不代替其独立数值审计。

## 环境与执行边界

使用现成 `public-ml-600s-work1g-art32m-v1` CPU 配置，600 秒，四声明输出合计上限 33,554,432 字节。公共包不包含自然 bank 或私有媒体。

入场先仅用标准库读取 Python 3.13.18 和 NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0、Torch 2.14.1+cpu 的分发元数据；不能把该读取当作 ABI 资格。随后在同一进程 runpy 执行冻结资格器，记录实际导入版本、入口文件字节数/SHA、CPU、线程、autocast 和确定性设置。前后四包实际入口身份必须相同，Torch 必须是 CPU-only 构建。

科学包完成门槛为 96 个数值案例、6 个 FD 基线、336 个方向/1,344 个 stencil、20 个结构案例、35 个非法输入案例，总计 493 个无损 NPZ 案例。完整负结果也会保留。独立审计前，不据这些生产者字段宣称数值已经获独立通过。

构建器把 IO 模块原文放在入口前部，将该模块注册为 `torch_cloud_io`，然后附加 runtime 原文；相同的 IO/runtime 原文也保留在嵌入源码清单中。其余验证 helper 和冻结科学源码按原研究目录两级布局展开。构建只使用标准库，并检查完整入口不超过已安装的 262,144 字节源码上限。

## 归档、失败与释放

四声明文件是 `torch_qualification_results.zip`、`execution_status.json`、`runner_stdout.txt`、`runner_stderr.txt`。两份文本是 Python stream 镜像；provider stdout/stderr 是完整进程文件描述符日志，收取时也必须逐字保全。不会把 C/C++ 的原生输出错误地说成一定被 Python 镜像捕获。

科学原 ZIP 逐字放入外包。科学 ZIP 缺失或损坏时，外包保留所有现存 loose prefix；已有完整科学前缀 ZIP 时不重复拷贝相同数组。源码/输入前后身份映射另存。若身份变化，状态必须要求保持运行时，不能因为存在诊断 ZIP 就自动释放尚未独立保全的变化原件。

资格器源码、异常文本、原始数组和精度都不为交付预算裁剪。静态容量证明只覆盖核心布局：23,321 个 NPY 字段、原始数组不超过 9,989,216 字节、条件核心 NPZ 预算 21,511,462 字节；这不是完整 32 MiB 证明。JSON、源文件、外 ZIP 和日志还有开销，异常文本没有硬长度上限。

最终状态用 fixed-point 计数把其自身字节纳入四文件总和。超限时保留原件并记录 hold；初始 envelope、主 ZIP 缺失、archive_failed、source/input identity 变化或未知状态均不得 ordinary collect。因为普通 collect 对失败任务可能允许缺文件并释放，必须先检查 terminal stopped、status、四文件 manifest、完整大小/SHA 和总和，直接保存到 ROG 持久位置并核第二份副本，再执行普通 collect。完整原件和日志到齐后才释放本次拥有的运行时。

## 离线验证

`test_torch_cloud_wrapper.py` 只运行标准库 synthetic 接口/失败案例，没有 Torch、NumPy、SciPy 导入，没有物理计算。假的 NPZ 内容只用于验证 envelope 协议，不冒充数值或独立 reader 资格。测试覆盖精确构建、嵌入源、前置审计、案例完整性、正/负状态、来源/环境变化、非零 SystemExit、异常日志、容量和初始阶段失败保留。

源冻结、root/peer 完整审阅、离线验证和具体唯一请求获准后才可派发。当前文件本身不授权执行。
