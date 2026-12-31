# HIA 常量右移 32：隔离源码补丁与第一阶段实测

## 结论与范围

已完成原发行源码定位、最小隔离补丁和一次有资源上限的非 SMT 控制。九个测试方法全部通过，17 份冻结文件执行前后完全相同。补丁尚未部署；当前服务的发行 profile 没有改变。宽 `u64×u64` 的 128 位乘积比较仍未完成完整验证链。

本机没有 Z3；随后仅一次远端 Python 环境进程确认 `x230` 的 `/usr/bin/python3` 也未找到 Z3。这不排除节点上存在原 proof 专用解释器。后续需定位并核验该解释器及原发行要求的 Z3 4.15.4，再运行独立符号资格。此缺口没有用其他版本、配置修改或有限样例代替。

## 精确来源与修改

固定 Git 版本为 `TrillionniumFoundation/Hepta@809f3523b585a33f2229db941de052cce9b35be8`。原 `hia_safe_core.py` 与 `hia_safe_core_x64.py` 分别为 SHA `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78`、`dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9`，均与上一轮真实 HIA 链保留的发行 source inventory 相同。该绑定是对历史记录的核对，不能解释为新观察的 live 安装身份。

补丁在 `patched/hepta/` 内，原件在 `original/hepta/`。统一 diff 为 `HIA_SCALAR_CALL_SHR32_V1.patch`，10,170 B，SHA `5575e682991c9ced3dccc58ad7c2cf51e1a1904ecea4f64b3bc3a0a1a0869813`。

| 新源码 | SHA256 |
|---|---|
| hia_safe_core.py | `04721073e033eb47e4f40b8b0ad7ab7de7e9493053b43008028eadbdfe2e42eb` |
| hia_safe_core_x64.py | `8566837f0221779b6ccede9d04c85fe7e6cf193818923d8783080ec679bb35d4` |
| hia_safe_core_discovery.py | `4a79f06dd5c002e1aac116729a1679f14820c9b59fde747ba8dce7caba3ac000` |

源侧仅 scalar-call 路径接纳 `int.shr.checked`：输入和结果必须是 u64，计数必须是同函数此前定义的 u64 整数字面量 32。独立 Core 模型再次核对计数和类型后采用逻辑右移。默认单函数操作库存和全部预算保持原值。

机器侧仅新增 `48 D3 E8`，执行时要求前态 `RCX&63` 可化简为常量 32。结果、ZF 和 CF 分别是逻辑右移值、结果是否零、原 bit31。OF 不被设成确定 false；现有 decoder 继续拒绝 OF/SF/PF 条件及 LAHF/SAHF 等未建模标志观察。没有增加 RFLAGS 的返回保持主张。

固定版本的 Python reference producer 确实以 RCX 传 checked-shift 计数，并发射该 D3 拼写。但本次未运行 producer、未产生新 object/ELF，也没有观察新的实际宽乘法镜像。该源码事实不能替代未来最终工件的精确字节绑定。

## 首次非 SMT 资格

冻结清单 SHA `40937b19dcaa1b660f7586a123096e687f0912268a429ad4b7e5c46c67b73f3a`，含 17 份源、计划、历史契约和固定 proposal。测试实际加载 source profile 函数的 AST 片段及完整 x64 decoder；fixture 只提供内部形状，不通过或模拟 whole-program admission。

| 观察 | 实测 |
|---|---:|
| unittest 方法 | 9 / 9 成功 |
| profile 调用 | 20：3 返回，17 预期拒绝 |
| decoder 调用 | 45：21 返回，24 预期拒绝 |
| Executor 无 scalar 上下文调用 | 1 次预期拒绝，尚未进入理论执行 |
| 冻结文件前后相同 | 17 / 17 |
| SMT 调用 | 0 |
| whole-checker import / whole-program admission | 0 / 0 |
| HIA 请求、build、native 镜像装载或执行 | 0 |
| 模型、NPZ、权重计算 | 0 |

九类测试覆盖原源拒绝、受限 literal32 接纳、重复 helper 的 hygienic 展开、原 wide proposal 的 scope、计数/类型拒绝、默认库存与静态预算、精确新机器编码与错误字节、未建模标志、旧立即数 C1 移位解码。

原 wide proposal 仅在内部 scope 上确认 34 个静态操作、50 个展开操作、5 个源 shift、10 个展开 shift。这不是 admission、全输入证明或真实执行。

实际子进程 affinity 为单 CPU，地址空间上限为 536,870,912 B，CPU soft/hard 上限为 30/31 秒；operator 的等待上限为 60 秒。本次 launch 至结果核验 wall 为 0.620049201 秒，唯一子进程 CPU 为 0.521377 秒，峰值 RSS 为 19,616 KiB。测试方法内部 wall 为 0.012125733 秒，嵌套在前述时间内，不再次相加。

结果 SHA `4ed1a3a163d94064e57850c2d892760b653bb3f5ada05c88a847c4755653c92b`；operator SHA `3860da2f0855db612fc182022670f25891067813dfa5308ed595b2e044855e84`。真实 stdout、stderr 和源前后身份均保留，未重跑这九项。

## 有界远端环境探测

首次以命令名 `python3` 提交时，运行时在参数验证明确返回必须为绝对路径，无 job 身份。随后以 `/usr/bin/python3` 修正同一稳定 task key，获得一次新进程。终态 `succeeded`、退出码 0，stdout 完整 56 B，stderr 0 B，未重试执行。

该进程只打印 `sys.executable`、`find_spec('z3')` 和在可导入时的版本；实际输出解释器为 `/usr/bin/python3`，`z3_spec=null`。资源请求是 CPUQuota 100%、MemoryMax 268,435,456 B、timeout 15 秒。请求和成功的 systemd launch 已保留，但 probe 没有自行读取 cgroup，因此这些值记为请求值，不作为独立实测资源门。过程成本的 CPU/RSS 未返回，保持未知。

没有 pip、部署、配置修改、shell 执行、模型或 native 镜像调用。完整 runtime 回执保存在私有包；公开摘要仅保留 task key、job/request 身份及解释器观察。

## 尚需闭合的检查

后续符号资格必须绑定原发行要求的 Z3 4.15.4 及其 Python/native library 身份。独立 oracle 使用 `Concat(0_32, Extract(63,32,x))`，并让人工编码的机器程序直接观察 ZF/CF；同时涵盖有效计数 32/96/160、错误或符号计数拒绝、最高位为一、错误算术右移和 stale flags 的可检测反例。完整测试计划另附。

即使这些符号单元通过，仍须独立完成原 Core admission、最终 object/ELF 绑定、全部完整工件义务、正式工具发行与有界 evaluate，才可称宽 u64 原语接通。源码补丁和数学说明没有授予这些后续执行权限。未来发行必须重新绑定修改后 checker 的源码身份；不能沿用旧 profile 摘要宣称新能力已上线。
