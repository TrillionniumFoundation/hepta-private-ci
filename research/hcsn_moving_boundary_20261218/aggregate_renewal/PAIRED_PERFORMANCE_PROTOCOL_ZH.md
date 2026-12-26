# 聚合更新：冻结成对性能协议

本面板只比较旧 cohort API 与新的 aggregate API 在共同接受域内的 CPU FP64 成本。
先决条件是已经发布的前向 15 项资格和独立 VJP 资格均通过，且摘要 SHA 与原科学源码未变化。
协议 JSON 已单独发布于 `a1c4b81b5cfc064c5185731616c721f693aacffe`；启动器发布前未运行计时。

## 比较什么

同一条分段线性宏观边界取 N=8、32、128 个时间区间，空间节点均为 M=256。
固定初始 margin、reset margin、漂移、扩散、延迟、截断和各自 64 MiB 数组预算。
每点先同时经过旧、新预算及数值门，再核对完整 J、原时间梯形 count、带正负权重的混合目标和全部输入梯度。
前向容差为 `atol=rtol=2e-12`，梯度为 `1e-10`；失败点保留并取消该点计时资格。
不会为让某个规模进入面板而改输入、放宽质量门或绕过旧预算。

主指标是每次重新构造 tape 后调用手工 VJP 的合计耗时。
两个次指标分别是当前前向 API、以及在已接受 tape 上执行手工 VJP。
旧反向的 cohort 重放和保存仍在计时内；新反向使用的 density history 已由前向支付成本。
旧前向还计算原逐 cohort 的辅助诊断，新前向保留聚合历史和另一组局部门。
因此比较的是输出/梯度达到共同容差的现有 API，不是完全相同的辅助工作量。

count 上游采用实际 canonical times 差分生成的梯形权重，预先合并成同一个向量 v。
两个 VJP 都收到同一个 v，新 API 的 `count_upstream=0.0`。
不把固定 dt 梯形公式的舍入差混入目标定义。

## 运行与证据

每个新进程在导入 NumPy 前将 OpenBLAS、OMP、MKL 线程数设为 1，并用 threadpoolctl 再限为 1。
启动时确认实际线程数与空的 quadrature cache，冷网格、两种 profile 构造和预建 backward tape 分别记录。
每块按 old/new/new/old 预热，保留但不纳入统计。
已冻结的 9 块各有 8 对调用，每块 4 对 old-first、4 对 new-first，共 72 对。
顺序完全取自已发布 JSON；不在观察到计时后重新洗牌。
每对前做 GC，两臂调用结束后才核对输出和释放结果。

启动器要求新的输出目录，原子 mkdir 拒绝任何已有目录或文件。
每个 preflight、warmup、pair、block 都用独立 `x` 模式 JSON 保留；部分摘要在同一新目录中原子更新。
末尾即使源码、manifest 或既有资格摘要读取失败，也会写失败的最终摘要。
源码或先决结果变化会令 `performance_claim_valid=false`。
300 秒墙钟预算包含导入后的 setup/preflight；只在完整 pair 之间停止。
不完整块不生成速度比摘要，所有已执行样本与失败仍保留，无自动重试或慢样本剔除。

发布完整启动器及 frozen manifest 后，协调没有其他团队科学作业的时间窗，再运行：

```bash
PYTHONDONTWRITEBYTECODE=1 python -B aggregate_renewal/paired_performance.py \
  --source-commit <完整已发布源码SHA> \
  --output-dir aggregate_renewal/results/paired_performance_v1
```

工作目录为 `research/hcsn_moving_boundary_20261218`。
正式运行应另保留进程启动/退出收据及 console；不得复用同名输出目录。

## 允许怎样解读

按每个 N、每种指标分别报告两臂中位数、成对 old/new 比值、中位比值、范围、线性插值 IQR 和先后顺序分层。
保留变慢结果，不跨规模合并，不将单次共享主机观测解释为总体置信区间。
记录 Python/NumPy/SciPy/BLAS、线程数、CPU/affinity 数和各块前后 load average。
没有独占宿主机的保证，不读取完整环境、账户或凭据。

命名数组字节按生命周期分别报告：旧、新 forward tape 的数组；旧反向重放保存的 mass；新前向已经保存的 density；各 profile 的预算估算。
旧 retained forward tape 可能比新 density history 更小；这不否定旧反向需额外重放保存历史。
上述字段不等于进程 peak RSS，也不能用彼此的比值声称实测 RSS 节省。
本面板不覆盖 cusp 修正、跨窗口流式执行、GPU、神经形态能耗、全网训练或 BP 替代。

## 文件

- `paired_performance_protocol_v1.json`：已发布的输入、目标、质量门、全部调用顺序及保留规则。
- `paired_performance.py`：正式启动器，只在新的输出目录运行。
- `paired_performance_frozen_sources.json`：启动器、协议及所依赖科学源码 SHA。
- `paired_performance_static_checks.json`：静态解析、scoped Ruff 与仓规格式化收据；科学调用为 0。
- `paired_performance_ready_v1.json`：发布准备清单，不是计时结果。
