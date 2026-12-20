# Native portfolio bridge 独立静态审阅

## 结论与审阅身份

结论：在已声明的固定有限模型、Linux x86-64 ABI 和全新子进程条件下，未发现阻止冻结与首次执行的问题。本结论是源码、数据绑定和数学语义的静态审阅，不是运行通过回执。审阅者未导入待审模块，未加载 ELF，未调用 native choose，未生成轨迹。

| 待审文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| `verify_native_bridge.py` | 11252 | `a840f6aa6e94f3bc9df9962a55a4db67f2d82780ff55b148a5fc3072650bd262` |
| `PROTOCOL.json` | 2997 | `d9ee7b6f961e23be4f7520ffdd6f91c9f47ed848c289d75cb90b75639c908c4c` |
| `METHOD_ZH.md` | 3712 | `0e36ad516c669d3c898ed0c9276e69dfd18c694bd0bf9d29ce788f27edb0741f` |

另逐项静态核对了协议中的 15 个输入文件摘要，全部与协议相符；Python AST 和协议 JSON 可以解析。以上检查没有执行科学工作。冻结提交由根代理另行建立并发布，运行必须绑定那一提交，不能把本表当成已发布提交证明。

## 1. Native 返回值确实控制整条轨迹

`native_paths` 的 component 直接来自 `choose(words[0], threshold, first, second)`。之后每步都访问 `policies[component][node]`，且没有重新选择 component。参考分支的 component 数组只在轨迹完成后比较，未传入 native 分支的控制逻辑。因此这不是只调用函数后丢弃结果的占位接线。

合法输入域由同一冻结路径上的 `compile_lottery` 和先行 `sample_lottery` 联合保证：计数是非负 Python 整数、和为 `D=2^40`，至多两个正质量分量；draw 是 `[0,D)` 内整数。桥接额外限制目录最多三个分量，故 component ID 小于 3。ctypes 的两个 uint64 和两个 uint32 参数及 uint32 返回值与已保存 build receipt 的 ABI 一致。

设正质量索引为 `i<j`。原完整 CDF 在 i 前累计质量为零，在 i 至 j 前累计质量恒为 `counts[i]`，在 j 后为 D。因而原采样器的 `sum(draw >= cdf)` 恰在 `draw < counts[i]` 时取 i，否则取 j。只剩一个正质量分量时阈值为 D，两个 ID 相同；所有合法 draw 都取该分量。零质量分量无整数 draw 区间，两支持压缩不改变执行分布。

HIA 源码分别检查 draw、阈值和 ID 的 unsigned 域，然后以严格 `<` 分支；这与 NumPy CDF 比较以及 Python `bisect_right` 在端点上的语义一致。特别是恰等于阈值的 draw 属于第二个分量。

## 2. 后继解释器与参考执行的对应关系

两支从相同的根 node、state 和四个调用计数开始。固定相同的 component 和 draws 后，按深度归纳可知：动作 CDF 查询相同，STOP 在同一步发生；非 STOP 的 kernel CDF 查询相同；同一动作的计数增加一，图索引使用相同 `(calls,state)`。因此每步 node 相同，最终 terminal ID 相同。

参考采样器显式检查 horizon 节点的 STOP 质量为 D。两支都执行最多四次动作/后继查询，最后的确定性发射无需额外随机 draw。保存的完整候选目录按其 policy count 摘要复核，环境 kernel 也按校准记录复核。`cdf_counts` 的已修正精确有理累积取整保留原零坐标，从而不会把 kernel 的结构性零误采样到图外后继。

独立性边界清楚：向量参考采样器与 scalar native 路径使用不同路径执行代码，但共享已冻结的 policy/kernel 数据和图。本桥接检验的是实际加载、ABI、根决策接线及逐条终态一致性；它不重新证明旧环境生成器、校准界或整张图的数学正确性。

## 3. 字节绑定与依赖闭包

主入口先读取协议，再将三件源码/协议/方法及 15 个输入逐字与指定 Git commit 的 `git show` 比较；输入还须匹配协议中的 SHA256。此后才导入 NumPy、参考执行模块并加载 native ELF。首次执行后再次复核全部已绑定文件摘要，任何变化使本次尝试失败。

本调用路径使用的仓库内 Python 依赖均已列入输入：`verify_execution.py`、`portfolio_executor.py`、`calibration_core.py`、`constrained_generation.py`、`learned_control.py`。后三者的其他读取/求解逻辑位于未调用的独立 main 或函数中；本桥接实际读取的学习协议、候选/鲁棒结果和校准结果也均在清单中。审阅到的导入目录没有同名仓库模块遮蔽。运行应采用协议预定的全新子进程，不能复用可能已缓存别处同名模块的交互解释器。

ELF、Core、HIA 源、build receipt 与机器码证明 evidence 均被绑定。保存的 evidence 明确绑定同一 Core、build receipt 和 final ELF，并限定在单个 unsigned scalar acyclic 函数及 caller/loader/stack/模型假设内。桥接复用这一已保存证据，不宣称重新运行 SMT 检查；生成 native image 时使用的 object 不被本桥接加载，因此不是执行依赖。原始 object 的归档存在性及服务端接收过程属于前一阶段记录，不由本次运行重证。

## 4. 科学口径与失败保留

模式、种子、样本数和查看点来自逐字绑定的原执行协议：128 个 context、两个 profile、查看点 32768、每个合格组合 8192 条轨迹。原校准拒绝保留在结果中，不在本桥接重新优化或改用另一查看点。

相同 draws 是配对的符合性检查。不能把这批轨迹算作新的独立校准样本，也不能因此收紧置信界、证明收益提升或宣称实际多模态模型训练。源码与方法均未作这些主张。成功时每条被接受的完整轨迹恰有一次 native 调用；component 和 terminal 不一致数量必须均为零，并检查 128×2 的完整选择/拒绝账目。

结果保留每个组合的根计数、两分支输出摘要、draws 摘要、直方图及 mismatch 数量，失败异常写入不可覆盖的尝试 artifact。原生崩溃或外部 timeout 无法由 Python 异常处理器保证善后，可能只留下 running 索引；方法已经明确须恢复原尝试身份，不得静默重试或记为成功。

300 秒墙时、2 GiB 和一核是 launcher 应实际施加并回执记录的资源约束。进程内部只在 context 边界和最终接受前检查墙时，因此不能单靠这些检查声称操作系统已强制限时。CPU quota 也不能替代实际线程数记录。首次科学执行及真实资源限额仍待冻结后的 runtime 回执。
