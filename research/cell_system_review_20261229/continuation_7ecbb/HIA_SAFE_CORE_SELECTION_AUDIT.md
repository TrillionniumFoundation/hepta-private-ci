# HIA Safe Core：选择操作与 bool 转换的安装版本审计

本次仅只读检查 x230 的现有 HIA 安装及候选源码。
没有修改安装、类型规则、验证器或 profile；没有加载/执行未获资格的 native artifact。

## 1. 固定源码身份

安装目录：`/home/qian/hepta-hia-release-e8e4620c-270d-r3/hepta/hepta`。
目录名不替代下表的实际字节身份。

| 文件 | 本次依据的实际 SHA-256 |
|---|---|
| `hia_safe_core.py` | `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78` |
| `hia_safe_core_x64.py` | `dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9` |
| `hia_opcodes.py` | `89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75` |
| `hia_program.py` | `be01d89f00518a23ebd229a6fa906fec9fac00607f4b451b501a37c8b61ede11` |
| `hia_program_native.py` | `6af8724c9127b1357ec1d3906f5d5e0a732736fb8f5361b0237c82612dfc592c` |

新增只读源码请求为 `1a2c22d1b49-49c7-16e66`、`1a2c22e4c8c-49c7-16e90`。
Safe Core/decoder 的先前只读身份见
[安装观察](graph_gain/hia_generic/INSTALLED_SAFE_CORE_OBSERVATION.json)。
这些是源码审计记录，不是新的 admission、机器证明或 native 执行回执。

## 2. bool → u64 路线不受当前 Core 类型规则支持

`hia_opcodes.py` 的 16–18、36–38 行明确区分：

- `integer` 是 i/u8、i/u16、i/u32、i/u64、isize、usize。
- `bool` 属于 scalar，但不属于 integer。
- 173 行的 `int.cast` 是 `(integer) -> (declared:integer)`；
  `attrs.mode="wrap"` 只选择整数转换语义，不扩大输入类型。
- 166–168 行的 `compare.*` 输出固定为 bool。
- 169–171 行的 bool 运算仍输出 bool；162–164 行的 bit 运算接收同型 integer。
- 247–253 行对不匹配类型抛出 `E_HIA_TYPE`。
  `hia_program.py` 的 36–39 行导入这份共享 opcode 合同与检查器。

所以不能用 `int.cast` 把 compare 结果转为 u64，不能把 compare 输出直接改标 u64，
也没有在该闭合 opcode 表内发现专门的 bool-to-integer 指令。
`select(bool,u64,u64)->u64` 是当前相关指令中合法的条件选择。

**Safe Core 的 `WIDTHS` 包含 bool，不是允许 bool 整数 cast 的证据。**
它为独立模型表示合法 bool 值；候选还必须先满足完整 Core 的操作数/结果类型合同。
此转换路线停止，不通过解释器内部的 0/1 表示绕过类型检查。

## 3. u64 mode mask 使用的三个 opcode 确实受支持

下列操作同时出现在 Core 合同和当前 Safe Core 的 `OPERATIONS` 中：

| 操作 | 本候选精确类型 | 语义 |
|---|---|---|
| `int.sub.wrap` | `(u64,u64)->u64` | 减法模 \(2^{64}\) |
| `bit.xor` | `(u64,u64)->u64` | 逐位 XOR |
| `bit.and` | `(u64,u64)->u64` | 逐位 AND |

来源：`hia_opcodes.py` 153–164 行；`hia_safe_core.py` 66–69、513–524 行。
wrap subtraction 在 source model 中先作减法再按位宽规范化，不新增 overflow trap。
native bitwise lowering 在 `hia_program_native.py` 385–393 行直接发出相应整数运算。

原先 `1-mode` 的 checked guard 已将 mode 限定为 0/1。保留该 guard 和原顺序时：

\[
M=(0-mode)\bmod 2^{64},\qquad
\operatorname{choose}(mode,u,v)=v\oplus((u\oplus v)\land M).
\]

mode=0 时 M=0，结果为 v；mode=1 时 M 全为 1，结果为
\(v\oplus u\oplus v=u\)。恒等式对任意 u64 的 u、v 都成立。
mode 之外的输入仍必须先走原 guard 的 abort；不能删除该 guard 后扩大等价域。

两个 mode 选择可共享一个 M，各用三次按位运算。
这不提供 bool-to-u64 转换，六个 carry 条件选择仍需保留其合法类型与语义。

## 4. 源码 select 与实际机器分支须分清

`hia_program_native.py` 413–425 行有两种 producer 路径：
`scalar_select == "cmov_scalar"` 使用寄存器 CMOV；另一条路径使用 jcc/jmp。
因此“所有 select 必定产生控制分支”不是语言事实。

冻结 [discovery](graph_gain/hia_generic/DISCOVERY_MANIFEST.json) 正式公布 machine-plan v3。
其 `machine_plan_guide` 的实际 SHA-256 为
`d1d8225f87d9b1f226681337942435a57d8c0e8d1e75c9721a65cffecbb4ff84`；
本次完整只读取得该文档的 job 为 `1a2c237a1f4-49c7-16fad`。
文档明确要求 v3 的 `instruction_selection.scalar_select` 为 `branch` 或 `cmov_scalar`，
允许空 `value_registers` 保留原栈位置，并公开 retain plan → verify agent_machine_plan →
emit agent_plan → encoding/evaluate 流程。因此 CMOV 确有正式可申请的工具路径。
该 plan 的相对 canonical preservation 不替代四项 required claims 中的独立
`lowering_refinement`；新 ELF 必须独立获得自身资格。当前 canonical lowering profile
仍是 fixed stack/scratch/source-order（只读 job `1a2c237a1f4-49c7-16fae`）。
本次没有提交 plan、改变配置/profile，也没有据隐藏 producer 参数执行 native。

mode mask 移除的是指定候选中的 mode compare/两个源码 select。
实际 ELF 路径数、求解成本以及 lowering_refinement 是否成功，仍以新候选自己的
正式验证回执为准；这份恒等式审阅不授予 native 执行资格。

## 5. 冻结 masked 候选的独立只读复核

直接解析 [实际 Core JSON](graph_gain/hia_fixed_gain_masked_inputs/fixed_gain_masked.core.json)，
没有 import 作者解释器，也没有把作者测试计为本轮独立测试。
Core 为 6246 bytes，SHA-256：
`3620991e412afecd2c7b47d5267451fe9552f7b1f953fa9dfec28ca4dd58ddc5`。
builder 为 4917 bytes，SHA `c43e8b885e62cebe8929433f2a95cd56df8fe226a61f70ac8d06bc4d2c779ff7`；
test 为 8037 bytes，SHA `fdad862bac3dee4e8835a0847d126784a082a0eb00f4694be5ba45def8a17c3b`。

实际 57 ops 中新 7 个 u64 op 替换原 3 个 op，其余 50 个逐项及顺序完全相同。
两处精确接线分别为 `qy XOR ((qx XOR qy) AND mode_mask)` 和
`ry XOR ((rx XOR ry) AND mode_mask)`，共享 `mode_mask=0-mode` 的 u64 wrap。
全部 10 个 checked-sub guard 保留原相对顺序；`check_mode` 先于 mask。
故合法 mode 上由第 3 节恒等式保持所有返回；非法 mode 仍在原 guard abort，
其他非法输入仍由相同 guard 拒绝，新增 wrap/bitwise 不引入 trap。
六参数、返回类型、effects、block 参数及 ret 相同，六个 carry select 未改。
workload、objective、cost_policy、CONTRACT 与 guarded 版逐字节相同：
512 用例 SHA `d42ea3db21ff6a884da8e4b4184eedd077402ec69c6cf8a767d3ef76ca5d73d0`，
四项 required claims 保留。源码恒等性复核通过；机器证明仍由正式回执决定。
