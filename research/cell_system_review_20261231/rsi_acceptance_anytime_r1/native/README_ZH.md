# HIA 原生四资本顺序检验算术核

日期：2027-01-02。基线提交：`19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0`。

本目录实现并实际执行了两个 HIA 原生函数：四资本混合检验的单资本保守更新，以及有记忆的越界判断。它们补充上一层 `reference.py` 和统计论证，为每轮比较内部的任意停止提供可执行的数值组件。现有 `rsi_acceptance_r0` 的跨轮预算和 ledger API 保持不变。这里没有把数值越界接到生产采用入口。

## 已完成的验证

| 函数 | 不同输入夹具 | 合法 / 非法输入夹具 | baseline 原生调用 | candidate 原生调用 | 观测不匹配 | Core→最终 ELF 独立模型精化 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `rsi_capital_step` | 512 | 500 / 12 | 512 | 512 | 0 | 未建立：当前证明子集不支持本核的移位及 checked 乘法 |
| `rsi_crossing` | 512 | 498 / 14 | 512 | 512 | 0 | `lowering_refinement: proved`，限所列模型与调用前提 |
| 合计 | **1,024** | **998 / 26** | **1,024** | **1,024** | **0** | 不扩展到整个顺序检验或 RSI 系统 |

**实际记录的原生调用共 2,048 次，对应 1,024 个不同夹具。** 每个函数的 baseline 与 candidate 使用同一份实际 ELF；这是预先冻结期望值的资格验证，两侧是重复执行，不能解释为两个独立实现或 2,048 个不同测试。两次评估均返回 `outcome: unchanged`，且 `planned_workload_complete`、`report_complete`、`termination_confirmed` 为真。每侧 warmup 为 0、repetitions 为 1，退出码为 0，没有观测到原生 trap。

两个程序都通过 Core admission，并由实际 `hia-direct` 后端生成共享 ELF；均取得 `encoding_check: proved`。该检查比较同一实现重建的字节与符号/ABI 清单，不能排除共同实现错误。只有 `rsi_crossing` 另外取得独立 Safe Core 验证器对最终 ELF 的精化结果。

完整数值夹具位于 `workloads/`；全部原生返回值位于 `NATIVE_CASE_RESULTS.json`；源代码、Core、原生产物及证据摘要的 SHA-256、逐项证明边界和运行计数位于 `NATIVE_RESULT_SUMMARY.json`。所有 JSON 中的大整数均按精确十进制整数保留，不能经 JavaScript `Number` 重新序列化后当作原始输入。

## ABI 与数值约定

设 `Q = 65536`，分数 `x` 和固定改进阈值 `delta` 都是 `[-Q,Q]` 内的有符号整数。ABI 用 `x_offset = x + Q` 和 `delta_offset = delta + Q`，分别检查其位于 `[0,2Q]`。`inverse_alpha = D` 是 `[2,2^20]` 内整数，代表本轮错误预算 `alpha = 1/D`。四个资本从 `Q` 开始，固定下注系数为 `1, 1/2, 1/4, 1/8`。

```text
rsi_capital_step(
    capital: u64,
    x_offset: u64,
    delta_offset: u64,
    bet_index: u64,
    inverse_alpha: u64
) -> u64

rsi_crossing(
    c0: u64, c1: u64, c2: u64, c3: u64,
    inverse_alpha: u64,
    already_crossed: u64
) -> u64
```

对 `k = bet_index`，资本更新为：

```text
cap         = 4 * D * Q
denominator = 2 ** (17 + k)
numerator   = denominator + x_offset - delta_offset
next        = min(cap, (capital * numerator) // denominator)
```

`k` 必须为 0、1、2 或 3，输入资本必须在 `[0,cap]` 内。向下取整及逐资本截顶产生精确乘积资本的保守下界，不产生更强的统计声明。取整会损失检验能力，特别是资本接近零时；本目录不宣称任意小效应都有实用检出功效。

`rsi_crossing` 先验证四个资本及 `already_crossed ∈ {0,1}`，再判断 `c0+c1+c2+c3 >= cap`；合法的历史标志为 1 时保持 1。**返回协议必须精确处理：**

| 函数 | 合法返回 | 非法输入返回 |
| --- | --- | --- |
| `rsi_capital_step` | `[0,cap]` 内下一资本 | `2^62 = 4611686018427387904` |
| `rsi_crossing` | `0`：未越界；`1`：本次或历史已数值越界 | 同一 `2^62` 哨兵 |

调用方只能用 **`result == 1`** 识别数值越界。不得用“非零即通过”：非法输入哨兵也是非零，这种接线会把拒绝变成通过。`result == 1` 仍然只是数值条件，并不等于有权采用模型。

非法参数在参与危险算术前被替换为安全操作数；最终返回哨兵。因此超大 `u64` 参数不会先触发溢出或非法移位。合法情况下 `cap <= 2^38`、`numerator < 2^21`，乘积严格小于 `2^59`；四资本之和 **不大于 `2^40`**，上界可以取到。更新中的右移实现非负整数除法的向下取整。越界核中的 wrapping 乘法使用已经检查的 `D`，数值范围内不会实际回绕。

## 证明究竟覆盖什么

`rsi_crossing` 的独立结果属于 `hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`：一份确定的 Core、对象和最终共享 ELF，一个无环的无符号标量函数，六个参数，无 borrowed/foreign 入口。验证器在其 Core/x86/ELF 模型内检查所有输入的 return/abort 精化、模型内存边界、SysV 保存寄存器/栈状态与终止。使用的求解器为 Z3 4.15.4。

这仍依赖独立 Python 模型、Core 验证器与求解器正确运行，以及真实调用方遵守 SysV AMD64、提供有效栈空间、加载器按检查的字节与权限加载等前提。它不是 Lean 内核证明，也没有证明完整硬件 ISA、任意 FFI 调用方、并发、信号、硬件故障、时间侧信道、真实资源耗尽或整个 HIA 语言的安全性。详细前提与未证明义务逐项保存在摘要中。

`rsi_capital_step` 的 checked 乘法和移位已被实际编译并执行，但超出现有独立 Safe Core 子集。当前证据是源码数值界、精确参考对照、Core admission、同实现字节复核及冻结夹具上的原生结果。**不能把越界核的精化证明转移到资本更新核。** 这两个函数的编译验证也不证明数据生成过程满足条件均值零假设；该统计前提须由更上层试验协议保证。

## 复现与证据保存

先生成相同输入和期望值：

```sh
python research/cell_system_review_20261231/rsi_acceptance_anytime_r1/native/make_workloads.py --output /tmp/hepta-rsi-anytime-workloads
```

生成器使用固定种子，覆盖零因子、端点、截顶、最大 `D`、资本归零、边界越界、sticky 状态，以及各参数位置的非法值和 `u64` 最大值。生成的两个文件应与本目录 `workloads/` 中的 SHA-256 一致。

在具备 HIA 服务的环境，实际流程为：读取 manifest 和语言/工作负载/验证契约；将 `.hepta` 和冻结 workload 按原始 UTF-8 字节留存；用服务返回的 profile 身份创建不可变 context；导入 Core；验证 Core admission；生成共享 ELF；对两核做 encoding check，并仅对越界核请求 lowering refinement；最后以同一 ELF 作为 baseline 和 candidate 调用 `hia_evaluate`。工作负载期望值在编译和执行之前已经冻结。每个 accepted 操作按原始 job 身份取回结果，不另起一个运行来替换未知结果。

公开结果按仓库 `research/PRIVACY_REDACTION_NOTICE_20261224.md` 做明确的投影：保留全部纯数值输入/输出、原始产物及证据摘要哈希，省略环境、账户、主机路径和原始运行标识。完整原始 measurement 工件由服务留存；本次从每份工件前 327,680 字节提取了完整 `native_runs` 子对象，核对了两侧所有 512 条原生观测，没有继续下载后面的逐例 VM ledger。公开 JSON 不是原始运行回执，也不冒充完整 measurement 文件。

## 接入现有 owner 前仍需完成的工作

宿主应先在临时状态中完成四次资本更新，逐一拒绝哨兵，再做一次越界检查；任何一步非法都拒绝整次更新，不能写入半个新状态。五次纯函数调用本身不提供持久事务。

同一比较必须由 owner 绑定候选版本、基线版本、阈值、`D`、四资本、sticky 标志、证据顺序和持久身份。跨轮错误预算应先登记；看到结果后更换阈值、重置资本、重开比较或只保留有利样本，都不是本模块所验证的过程。结果读取、崩溃恢复、未知写回和采用回执需要与现有 ledger/journal 协议衔接。

生产采用还必须通过候选来源、独立评估、预算、当前代次与回退等已有 owner 门槛。原生 case qualification 没有完成这些接线，没有比较学习收益、速度或资源效率，没有修改生产 cell 的默认后端，也没有证明递归自我改进已经实现。资本核的独立 Core→ELF 精化仍是一个明确的后续证明缺口。
