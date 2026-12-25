# HIA 整数策略已接入原 full400 lazy 生成路径

独立 v2 的唯一首次资格执行通过。相同的 `floor_actor` ELF 实际决定 Emit/A/B，原 NumPy 后端随后只执行选中的 innovation、400 维 QVI 更新或 terminal heads。两组既有公开合成输入的全部有限桶支持已经运行：172 条完整路径、348 次实际 ELF 调用、176 次选中创新核、2,816 次 QVI tick。没有训练、没有新增上下文，也没有把既有风险指标重新算成新收益。

## 实际结果

| 检查 | 观察结果 |
|---|---:|
| 完整正例路径 | 172 |
| 不同物理路径，折叠随机桶后 | 42，两组各 21 |
| 真实 ELF 调用开始/完成 | 348 / 348 |
| 选中 innovation kernel | 176 |
| 实际 QVI step | 2,816 |
| 正例 prepare / initial_state | 各 172 |
| 包含付费拒绝后的 prepare / initial_state | 各 173 |
| 保留 full400 状态数组 | 348 |
| 保留 terminal output 数组 | 172 |
| 零物理/零 native 的前置拒绝 | 10 |
| 未知输入的付费拒绝 | 1；已付 2，剩余 38，native 调用 0 |
| 两组路径质量总和 | 1.0 / 1.0 |
| 折叠路径质量与旧参考最大差 | 6.938893903907228e-18 |

所有状态和输出均与冻结的原 N=1 lookup replay **逐字节相同**。每次实际创新概率与原导出相等。实际 terminal CE 最大误差为 0。另一次纯原件读回核对了全部 348 个状态数组、172 个输出数组及 348 行 native 输入/返回；该读回没有运行模型或 ELF。

| 汇总量 | 实际值 | 与既有 exact-floor lookup 的差 |
|---|---:|---:|
| 外部 exponential moment | 0.12832875312368433 | 0 |
| external net CE | 0.5132899809861702 | 0 |
| gross terminal CE | 0.5165810725529202 | 0 |
| 平均工作 | 6.53125 = 209/32 | 0 |
| 最大工作 | 40 | 0 |

每次 controller 先付 1 单位，再做公共状态准入和实际 ELF 调用；refinement 随后付所选概率核 1 与 16 个 tick，Emit 随后付 heads 2。HIA 返回的 18/3 聚合费用只用于动作完成后的对账，没有第二次扣费。正例完整验证的非加权总工作为 3,856，另一个未知输入拒绝保留 2，合计 3,858；这不同于单次生成的期望工作 209/32。

## 两个版本的事实分别保留

**v1** 的 SOURCE_MANIFEST 为 `9d41e644e3d59f91777abde050b90276221fc4979f2673f5caa42974a2c12427`。唯一运行 failed exit 1，launcher wall 0.5213937170010468 秒。当前 Python `fcntl` 没有导出 sealing 常量，构造 `F_SEAL_WRITE` 掩码时抛出 `AttributeError`。失败在 `ctypes.CDLL` 前；它导入了原模型模块并核过参数身份，但实际模型路径、ELF 函数调用和 QVI tick 都为 0。原目录没有改动或重试。失败 qualification SHA 为 `7b0ce21a1c08c0ae0ca9eea715201c6c38af1b842cfc307d4ee954ece016d5a1`。

**v2** 为独立 host compatibility 修订，SOURCE_MANIFEST 为 `8a86fc814bb83cfd71b7989d3a517eb42281aef827a2d23b7b59c748d5c9d56b`。它仅按已安装 Linux UAPI/glibc 头明确 `F_ADD_SEALS=1033`、`F_GET_SEALS=1034` 和 seal 位 `1/2/4/8`，继续走同一标准 `fcntl.fcntl` 接口并严格核对实际 mask。Python 如导出同名常量，数值必须一致；内核错误仍直接失败。实际 observed seal mask 为 15。科学输入、策略、费用、工作量、容差和资源上限完全沿用 v1。

v2 唯一首次执行 succeeded exit 0，child 已回收；launcher wall 3.452167396000732 秒，qualification wall 3.1946521760000905 秒。这是一次有大量证据采集的资格运行时间，不是性能基准或加速结论。实际 Python 3.12.16、NumPy 2.3.5，Linux x86_64。未申请云资源，未使用其他自然任务的环境或数据。

## 精确身份与原档

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| 相同 HIA native.so | 13,720 | `d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68` |
| v2 完整 qualification | 1,030,726 | `bdb26335234f522cf9204358fdd9e5e425857dd1170028f301dd33da4da11960` |
| v2 520 个实际数组 | 666,946 | `37f74d9a9ea8c7ac3bcbbb62233c6a24bcc421f938935e09330619a0db4328b7` |
| v2 terminal receipt | 1,207 | `994db40984b99d5efa65214434cb268c7dcb950bcdaffecf064030e15871319b` |
| v2 stdout | 817 | `c57702abd13d2721796fdaa5614b655c7378f7afbfda0b724fe3278c976fc3d6` |
| 上游完整公开模型闭包 ZIP | 9,047,641 | `dabd78d6b1fe55c0f56210396271f54b8b3b01a09074e126e075e7b4c111b269` |

stderr 为 0 字节。两版本的执行源和 138 个输入在执行前后、以及最终原档读回时全部通过字节身份检查。两份独立静态审阅和原始 v1 失败均随包保存。

完整归档把共同上游闭包只保留一次，另存相同 native 输入和两版本的全部执行源、协议、运行日志及 v2 数组。`RESTORE_INPUTS.py` 是归档后添加的纯文件恢复工具：从已验 ZIP 给两版本恢复相同的 138 个输入，已有不同文件直接拒绝；它不会导入模型或加载 ELF，也不是新资格结果。原版本输出目录已包含首次执行原件，不能覆盖成新的成功。

## 适用范围

这个结果闭合的是**已验整数策略 ELF → 已有 full400 lazy 物理循环**的实际接线。非终端策略精确为 `(14,1,1)/16`；叶节点固定 Emit，不增加随机质量。它与另一项 finite-softmax 神经 actor 近似属于不同部署 profile。

HIA 执行了整数策略和预算接口，400 维浮点动力学、encoder、创新概率与 heads 仍在原 NumPy 后端。该结果不证明完整浮点神经模型已经降到 HIA，也不证明一般状态空间最优性、硬件加速、随机源正确性、新数据泛化或自然媒体质量提升。

账本包装目前显式捕获 `ValueError`、`FloatingPointError` 和 `AssertionError`。其他 Python/FFI 异常或进程级崩溃不能保证保全最后一条完整物理账本；未确认的成本仍应记为未知。v1 恰好在物理生成前失败，其零物理调用由原 traceback 的位置和空运行记录支持。
