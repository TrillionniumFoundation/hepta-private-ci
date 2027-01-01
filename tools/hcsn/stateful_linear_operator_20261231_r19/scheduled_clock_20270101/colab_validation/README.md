# Scheduled clock v2：真实 Colab CPU 资格

本次单次资格 **3300 / 3300 检查通过，25 / 25 案例完成**。实际进入 78 次调用：25 次候选、32 次参考、21 次预期拒绝；57 次返回与 21 次预期异常逐项对应，未自动重跑。

## 原件与参考范围

science_bundle.tar.gz 保留全部 114 份原始科学文件，包括每案输入、候选输出、窗口计数、参考输出、完整 CALLS/CHECKS 流水、环境与 RESULT；同时保留 8 份冻结输入，共 122 个成员。仓库的 scientific_result/ 额外展开 RESULT、环境、调用流水及精选机制/误差锚点，其余原件仍完整包含在 archive。全部分块和整文件 SHA-256、归档成员身份及运行前后源字节均已核对。

| 面板类别 | 案例数 | 参考调用 | 参考边界 |
|---|---:|---:|---|
| 常数时钟 | 17 | 17 | 与候选共享同一冻结 R19 底层函数，分别加载模块；不宣称底层算术独立 |
| 非常数预定时钟 | 7 | 14 | 独立实现核，使用固定 sin-squared Gauss–Legendre，48 阶与 96 阶各一次 |
| 确定性原子 | 1 | 1 | 精确原子参考 |

CASE_SUMMARY.json 汇总每案检查数、原件哈希、质量、矩、原子、实际窗口计数及参考差异。归档包含全部原件，不只摘要。

7 个分段参考案中，只有 two_event_fast_then_slow、two_event_slow_then_fast、three_event_piecewise 三案实际消耗正数量求积节点；其余四案退化为解析首达函数，不能计作求积收敛证据。固定面板的最大完整事件界为 3，不将实现上限 8 当作已覆盖的事件层数。

## 冻结误差门与实际最大值

检查采用 abs(actual-reference)/(1+abs(reference)) ≤ 2e-8；原子字典、完整事件上界与标签还要求结构完全一致。

| 比较 | 最大 scaled 差异 | 对应绝对差异 |
|---|---:|---:|
| 候选与参考 | 3.841405531656452e-12 | 8.631761971855667e-12 |
| 参考 48 阶与 96 阶收敛差异 | 1.880051139530214e-8 | 6.767965254894648e-8 |
| 总质量与 1 | 1.354472090042691e-14 | 2.708944180085382e-14 |
| 直接 erfc 时钟锚点 | 6.596332354500742e-17 | 1.1102230246251565e-16 |

参考收敛的最大差异发生于 three_event_piecewise 的 second_moment，约占冻结门槛的 94%。它通过了既定有限面板；这不构成严格向外误差界、全参数相对误差保证或更高事件阶数的资格。误差门没有放宽。

含既有 refractory 年龄的同总操作时间例中，两个首次事件概率分别为 0.08196618674694876 和 0.27615638282589505，差异 0.19419019607894628，超过冻结要求 0.001。大绝对起点的时长保真和直接时钟锚点也通过原定检查。

## 时间字段差异与真实运行限制

冻结 INPUT_MANIFEST.json 同时保留旧 scientific_wall_limit_seconds=600 和新 science_wall_limit_seconds=540。原件完整保留，没有把两者改写成一致。QUALIFICATION_PROTOCOL.json 使用 science=540/provider=600；本次真实 capsule 中主科学 proc.wait(timeout=540)，provider 请求 timeout=600，匹配 public-ml-600s-work1g-art32m-v1。另有 5、10 秒仅用于终止本任务子进程组的清理等待。

RUNTIME_LIMIT_METADATA_NOTE.json 记录原字段、协议字段和实际 capsule 语法核对。该元数据差异没有引发重复科学派发。v1 保持零 plan、零 execute；v2 首次计划曾因容量读数矛盾被拒绝，确认 REQUEST_NOT_FOUND 后，只做了一次新的只读容量核对，再完成同一 v2 请求的计划。

## 执行与释放

请求 hcsn-f7fe-scheduled-clock-colab-v2 实际使用 Colab CPU、CPython 3.13.18、NumPy 2.4.6、SciPy 1.16.3。科学 wall time 为 13.996783704999984 秒，CPU time 为 14.394213178 秒。计时范围包含验证、导入、参考与候选调用、拒绝检查及证据写入，不包含资源启动和回收。

HeptaRuntime 是编排者；process_local_cpu 是 Colab 执行进程的设备标签。RECEIPT.json 保留 provider、adapter、各编排阶段、原始产物哈希和同一 provision 所有权验证，省略账号、端点及私有主机路径。

请求最终为 COLLECTED；自有 runtime/kernel 已 released，release effect confirmed。临时上传目录已清理，持久请求日志与产物保留。没有修改其他 runtime，也没有用本结果替代旧 arbitrary-prior v3 的未知请求。

输入 manifest SHA-256：980fa0b98ad459d05d977c8c160492c619429cba4f7af4f0d905b793682c20bf。
原始 RESULT SHA-256：73d4310720663f58ae5513ee29c1a602304dc79c06daa82fa3e2e421622b9962。
原始 archive SHA-256：31e6a080098f4e14dd611e3568f511ae8a34f6d348bc978488d81955bc2968a3。

