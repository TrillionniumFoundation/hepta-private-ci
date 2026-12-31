# Masked57 的最小 CMOV 计划

## 方法与当前状态

本文件记录输入冻结、方法和随后取得的正式结果。CMOV plan 检查、独立机器精化
均已通过，正常 evaluate 也已完成。输入准备和本地 schema 检查本身不授予执行资格。

保持已 admission 的 57-op masked Core，只通过公开 machine-plan v3 将
`instruction_selection.scalar_select` 从 canonical `branch` 改为 `cmov_scalar`。
不新增 bool→u64 cast，不修改任何 Core 操作、guard、参数、返回或数值域。
所需独立机器精化仍必须针对新发射的确切 object/final ELF 字节取得。

## 冻结身份

- canonical Core SHA：`1cedc468b4b2fc84b263b7d6c78429e74f5fc071c1690e0a1718701a1bf3cf83`。
- 原 masked 输入 SHA：`3620991e412afecd2c7b47d5267451fe9552f7b1f953fa9dfec28ca4dd58ddc5`。
  两者区别为 canonical 序列化；计划必须绑定前者。
- context：`ctx-8363791fa9364f92b71a37d7e5f338c7`，
  SHA `11b903feb5901ffac555172b8153006d86c5c666bdfab7acbca348ee5bd49eaa`。
- [计划实际字节](inputs/CMOV_PLAN.json)：458 bytes，
  SHA `841dcfb1552b773928ee4c3a49ed50cd368108af1d8ea1e5f877b11d3454027f`。
- workload：原 512 例（399 个预期返回、113 个预期 trap），
  SHA `d42ea3db21ff6a884da8e4b4184eedd077402ec69c6cf8a767d3ef76ca5d73d0`。
- objective SHA：`6c87074873de013163a1f38711addbc1452b6966e6c7d287e581469026a64b5a`。
  required claims 仍为 core_admission、behavior_equivalence、encoding_check、lowering_refinement。

## 唯一机器选择变化

| 选择 | 本计划 |
|---|---|
| schema | hepta.hia.agent.machine-plan.v3 |
| block_order | {}，沿用原顺序 |
| function_order | [cell_fixed_gain_step] |
| scratch_registers | r10→r10、r11→r11 |
| move_immediate / alu_immediate | movabs / imm32 |
| function_alignment | 1 |
| value_registers | {} |
| scalar_select | cmov_scalar |

空 value map 保留栈位置，没有寄存器分配或 frame compaction。
公开 [guide](inputs/MACHINE_PLAN_GUIDE.md) 明确支持 v3 的 register-only CMOV；
TEST 后采用保留 flags 的 scalar MOV，再执行 CMOV，Core 操作数已求值。
安装源码核查了 canonical 默认对齐 1、movabs、imm32、identity scratch 和 branch。
因此唯一显式改变的选择为 scalar_select；实际新 ELF 的差异仍以发射回执为准。

## 请求和证据边界

公开 [plan schema](inputs/PLAN_SCHEMA.json) 与 [plan profile](inputs/PLAN_PROFILE.json)
均已完整只读取回并重算 SHA，与冻结 discovery 一致。
本地 JSON Schema 检查通过，仅确认字段/类型/枚举合法，不替代服务端语义检查。
`agent_machine_plan` subject 精确包含 kind、backend_profile、plan_profile、plan；
target 由原 context 绑定。profile 引用见 [冻结引用](inputs/PROFILE_REFERENCES.json)。

发射前的 plan lowering_refinement 只检查相对于假设正确的 canonical lowering 的保持性。
它不能替代四项 required 中针对 exact native_artifact 的独立 lowering_refinement。
encoding_check 也要求 native_artifact subject，不能在尚未发射时以 plan receipt 代替。
独立机器检查若仍 unknown/unsupported，保留原失败结果并由正常 evaluate 拒绝。
没有降低原 proof/profile/资源要求，也没有绕过 evaluate 执行。

## 可复核材料

[输入清单](inputs/INPUT_MANIFEST.json) 列出计划、公开合同和读取记录的字节数及 SHA。
三个完整 *_READ_REPORT.json 保留 guide/schema/profile 的原 worker stdout；
[读取绑定](inputs/READ_OPERATION_BINDINGS.json) 记录原请求、job、分页及完整性。
guide 的两段读取连续且末段 eof=true；实际内容为 17281 bytes，SHA d1d8225f…。
tool catalog 仅为准备请求模板读取了所需前缀，未宣称取回完整 catalog。
安装源码和 catalog 大前缀只保留在临时准备目录，未复制到此输入目录。
本轮没有把其他人或历史测试计作本次验证，也没有把计划成立写成 native 或 RSI 收益。

## 正式结果

[WORKFLOW.json](WORKFLOW.json) 保留原 context/Core 准入与各次真实请求身份。
[PLAN_EVIDENCE.json](PLAN_EVIDENCE.json) 是上述相对保持检查；
[NATIVE_EVIDENCE.json](NATIVE_EVIDENCE.json) 则来自独立 supplied-byte 检查器，
其 native_artifact subject 绑定 Core、object 和最终 ELF，未以 producer 重发射代替证明。
独立验证在 13.828255715 秒完成；11 条 Core、11 条 machine 终止路径，
291 个符号机器步骤，五项检查全部达到各自预期结果。先前默认 branch 的
74 条机器路径及 unknown 记录仍保留在相邻 masked 目录。

最终 ELF SHA 为 `525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31`。
正常 evaluate 返回 completed、planned_workload_complete=true、outcome=unchanged，
baseline 与 candidate 为同一 ELF，未采用候选，也未证明净优化收益。
这是固定算术原语的资格；独立模型、调用方、ABI、loader、栈与 solver 假设仍按
原回执保留，不扩展到完整 HCSN、真实七族网络或整个 HIA 语言。
