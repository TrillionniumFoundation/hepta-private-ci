# 已验 HIA 整数 actor 接入实际 full400 lazy 路径：执行前冻结方案

本包在实际新模型执行前冻结。目标是让已通过 HIA Core、ELF、VM 和独立 lowering 检查的 `floor_actor` 真正选择原 400 维 NumPy 路径的 Emit/A/B 动作，并把其预算返回值与实际执行账本逐次核对。当前文件是待独立审阅的实现与资格协议；计划数均不是已经获得的执行结果。

本目录是独立 v2 host-compatibility 修订。v1 唯一实际资格已 failed exit 1：本 Python 没有导出 `F_SEAL_WRITE` 等六个名称，失败发生在 `ctypes.CDLL` 之前，实际物理路径、ELF 函数调用与 q.step 都为 0。v1 源、输出和退出回执保留在原目录；`PREDECESSOR_FAILURE.json` 保留精确身份。v2 只把 seal 命令与位值写成已安装 Linux UAPI 头中的 `1033/1034` 和 `1/2/4/8`，继续调用同一 `fcntl.fcntl` 并核对实际 seal mask，未修改旧 ELF、模型、费用、工作量、容差或资源上限。Python 如提供同名常量，其数值必须与冻结 UAPI 相同；内核拒绝仍直接失败。

## 1. 固定输入与比较对象

物理来源是 Git `8f2a8e11a1ccb1fcbb25c561d0cd15ae75a4779e` 对应的恢复包，其 ZIP 为 9,047,641 字节，SHA256 为 `dabd78d6b1fe55c0f56210396271f54b8b3b01a09074e126e075e7b4c111b269`。本任务复制并逐字冻结全部公开参考闭包，没有改动原件。`INPUT_MANIFEST.json` 列出 138 个输入文件，共 14,928,629 字节；复制阶段没有导入或调用模型，也没有加载 HIA ELF。

使用的是原 selected 模型的完整九块参数、原 mean、原 visible innovation law 和原来两组 masked observed64。其模型 ID 为 `d306732754ad041be15fb9f360b9ca7f81413b3691ca8dd39006e7799d5763f9`；查表参考 policy ID 为 `cab6665c8753aa58e7739ee3c3a7782bb29d089f54e486156b927b0785136f74`。两组上下文各有 21 个实际物理节点、5 个非终端可见决策键。选择结果中的两个 decision word 都是 `(0,0,0,0,0)`，因此所有非终端键对应同一精确策略 `(14,1,1)/16`。

原 actor 参数保持原字节，但新执行入口不调用原 softmax actor。HIA 执行的是精确整数桶映射。另一项 finite-logit 神经 actor 的参数或近似概率不进入本包。

比较基准是恢复包已经保存的 `MODEL_EXPORT.json`、`REPLAY_ARRAYS.npz` 和 `RUNTIME_QUALIFICATION.json`。资格过程读取这些原件作为固定参考，不在线计算全树。原 lookup 的实际结果包含外部 moment `0.12832875312368433`、net CE `0.5132899809861702`、平均工作 `6.53125`、最大工作 `40`；这里只把它们作为预先固定的比较值，不把读取旧结果算作新执行。

## 2. 实际调用接口

`native_lazy_runtime.run(model, policy, observed, native, actor_buckets=(b0,b1), result_uniforms=(u0,u1), budget=40)` 接收一个固定模型、一条 N=1 输入、两次潜在非终端随机桶，以及两次潜在创新均匀数。所有随机数在输入合同中明确给定。未执行到的后续数值不消费；叶节点没有随机决策，给 native ABI 的 bucket 固定为 0。

每次决策先计算原公开键：masked observed64、generation、决策前剩余预算以及实际完整 400 维状态的精确字节。原不可变策略表只作已知可见状态的准入核对。没有量化状态，也不把隐藏创新符号或 target 放进 key。通过准入后，动作只来自实际 ELF 返回值，查表返回的概率不参与另一次 Python 抽样。

实际 ELF 为原 v2 的 13,720 字节 `native.so`，SHA256 为 `d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68`，唯一入口为 `floor_actor(u8)->u32`。`native_binding.py` 校验字节、Linux x86_64 标量 ABI 后，把同一字节复制到 sealed memfd，通过 `ctypes` 绑定并调用。记录每次真实调用的输入码、原始返回字、调用序号及 FFI 时间。没有 Python fallback 或重新生成 ELF。

完整路径的 `(h,B)` 只能依次为 `(2,39)`、`(1,21)`、`(0,3)`。输入编码沿用已经资格通过的 v2：`bucket + 16*h + 64*c`。返回字仍由原冻结 `consume_word` 先拒绝 `UINT32_MAX`，再核对动作、下一 horizon 和剩余预算。它没有扩大旧 HIA 的浮点能力或 proof 范围。

## 3. 费用与物理执行账本

| 操作 | 实际收费时点 | 抽象费用 |
|---|---|---:|
| Encoder 与初始状态 | `prepare` 和 `initial_state` 前 | 1 |
| 可见状态准入与 HIA controller | 查表和 ELF 调用前 | 1 |
| 已选 innovation kernel | 只调用选中 A/B 的概率核前 | 1 |
| 一次 QVI tick | 每个真实 `q.step` 前 | 1 |
| 两个 terminal heads | 实际矩阵读出前 | 2 |

所以一次 refinement 的完整费用是 `1+1+16=18`，Emit 的完整费用是 `1+2=3`，全路径为 `4+18N`，`N` 为 0、1、2。保留完整剩余路径及最终 Emit reserve。HIA 输入使用 controller 收费前的 `B`；其返回预算是**动作完成后的预算报价**。Python 逐项付账，动作完成时才比较剩余预算和报价，绝不再扣一笔 18 或 3。

如果准入、native 返回合同、所选概率核或 tick 失败，已开始的收费操作保留在账本中，未开始的后续操作不收费。未知公共输入会先实际初始化，再在付过 controller 后被可见键检查拒绝，因此保留 2 单位支出、剩余 38，且不调用 ELF。新 profile 固定完整 policy ID，删掉一行的另一张表直接不被准入；它不冒用旧 profile 的 paid missing-child 测试。

报价校验本身不证明物理动作发生。本次新增资格依赖实际函数调用计数、实际状态/输出数组和逐项账本来核实发生了哪些操作。所有费用仍为原协议中的抽象单位，没有时间、能耗或硬件速度含义。

## 4. 完整随机桶枚举

`WORKLOAD.json` 在执行前保存全部 172 条资格轨迹，包括实际消费的桶前缀、创新中点输入、native 输入码、期望返回字和固定路径质量。中点根据已保存的创新概率构造，实际运行仍必须先计算当前所选 kernel，并与固定概率逐字相等后才接受该路径的资格。

每个 context 的支持枚举如下：

| refinement 次数 | 具体支持 | 实际运行轨迹 | native 调用 |
|---|---|---:|---:|
| 0 | 初次 bucket 0..13 | 14 | 14 |
| 1 | 初次 A/B 与正负结果共 4 支，再取 bucket 0..13 Emit | 56 | 112 |
| 2 | 两次 `(A/B, sign)`，共 `4×4` 支，叶节点强制 Emit | 16 | 48 |
| 合计 | 只枚举已消费前缀 | 86 | 174 |

两组输入共 172 条模型路径、348 次实际 ELF 调用、176 次选中 innovation kernel、2,816 次实际 QVI tick、172 次初始化和 172 次 terminal heads。完整正例验证的非加权总工作为 3,856；另有 1 条 paid unknown-input 失败路径，多付 2 单位，合计 173 次实际 prepare/initial-state 尝试。10 个非法参数准入案例预计在模型和 native 前拒绝。

每个实际消费的非终端桶给路径质量一个 `1/16` 因子，再乘实际选中创新符号的条件质量。叶节点强制 Emit 的 bucket=0 不是随机样本，不再乘 `1/16`。每个 context 的 86 条带桶路径应折叠为原来的 21 条物理路径，质量总和为 1。条件均匀的桶假设下，`P(N>=1)=1/8`、`P(N>=2)=1/64`，所以 `E[work]=4+18*(1/8+1/64)=209/32`。这是有限支持枚举，不是 Monte Carlo 样本量，也没有 RNG 认证或统计置信度。

## 5. 通过标准与边界

每一条实际完成的路径先保存原始状态、输出、native 返回和账本，再作比较。每次访问的 full400 状态字节必须与固定导出和原 N=1 replay 数组都相同；最终输出字节必须与原 replay 相同；所选 innovation 的概率必须完全相等。保留原 `2e-13` terminal CE 误差容差和 `2e-12` 全局指标容差。状态键和输出字节不使用浮点容差。

运行期间通过原 profiler 逐路径检查 prepare、initial_state、lookup、选中 kernel 和 q.step 的实际调用数。线上调用 actor、full-tree forward、q.rollout、target-law bind、terminal-risk oracle、adjoint 或 weighted implicit solve 均失败。目标 law 只在运行器外的资格比较阶段使用，不传给生成运行入口。

全部轨迹折叠后的质量与已有 42 条参考记录比较，并再按两 context 等权计算 global moment、external net CE、gross CE、平均/最大工作。若通过，结论是“这份整数策略 ELF 已实际控制固定模型的这些 lazy 路径，并与原精确 floor 策略的轨迹和分布一致”。不把既有合成收益重新记成新收益，不推出新任务泛化、自然媒体效果或一般最优性。

## 6. 资源、执行身份与保留

当前 workspace 的只读环境检查与原恢复记录相符：Python `3.12.16`、NumPy `2.3.5`、Linux `6.18.64`、x86_64、glibc `2.41`。本包选择这个现成 CPU 环境，保留并记录当前 NumPy 线程环境，不使用另一个自然任务的 Python 3.13.18/NumPy 2.4.6 环境冒充原路径。没有为此申请新的云资源、安装依赖或访问认证。

`launch.py` 在一个新子进程中运行资格：wall 600 秒、CPU soft/hard 300/310 秒、虚拟地址空间 4 GiB、单文件 64 MiB、禁止 core dump。模型执行前校验外部给定 SOURCE_MANIFEST SHA、全部执行文件和 138 个输入文件，结束后再次校验。输出目录必须全新；已有目录拒绝覆盖或自动重试。正常异常保存 partial arrays、失败账本、traceback、stdout/stderr、退出码及 terminal receipt。若进程级崩溃导致未落盘，未确认的中间成本保持未知，不写成零，也不重新提交同一身份。

当前 `STATIC_PREFLIGHT.json` 仅记录源码语法检查、基于旧 JSON 的桶表展开和计划计数；没有导入新 native binding、没有加载 ELF、没有导入原科学模块、没有运行 full400。源与协议冻结后由 code_audit 独立审读，再由 root 决定首次实际执行。
